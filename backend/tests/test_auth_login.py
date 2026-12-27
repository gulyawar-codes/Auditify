from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError, SQLAlchemyError

from app.api.deps import get_auth_service
from app.core.config import get_settings
from app.core.security import DEMO_PASSWORD, hash_password
from app.main import create_app
from app.services.auth_service import AuthService
from scripts.init_db import init_db
from scripts.seed import seed_database

PASSWORD = DEMO_PASSWORD


def _postgres_is_reachable() -> bool:
    settings = get_settings()
    probe_engine = create_engine(
        settings.database_url,
        connect_args={"connect_timeout": 2},
    )
    try:
        with probe_engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except SQLAlchemyError:
        return False
    finally:
        probe_engine.dispose()


def _require_postgres() -> None:
    if not _postgres_is_reachable():
        pytest.skip("PostgreSQL is not reachable")
    init_db()
    seed_database()


class _FailingEmployeeRepository:
    def get_by_email(self, email: str) -> None:
        raise OperationalError("SELECT 1", {}, Exception("db down"))


class _InvalidRoleEmployeeRepository:
    def get_by_email(self, email: str) -> SimpleNamespace:
        return SimpleNamespace(
            id=999,
            name="Bad Role",
            email=email.strip().lower(),
            grade="JUNIOR",
            department="Test",
            roles=["UNKNOWN"],
            password_hash=hash_password(PASSWORD),
            is_active=True,
        )


def _login(client: TestClient, email: str, password: str = PASSWORD):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def test_login_openapi_schema_documents_endpoint() -> None:
    client = TestClient(create_app())
    spec = client.get("/openapi.json").json()

    login_op = spec["paths"]["/api/auth/login"]["post"]
    assert "200" in login_op["responses"]
    assert "401" in login_op["responses"]
    assert "422" in login_op["responses"]
    assert "LoginRequest" in spec["components"]["schemas"]
    assert "LoginResponse" in spec["components"]["schemas"]


def test_login_junior_employee_returns_token_and_employee_role() -> None:
    _require_postgres()
    client = TestClient(create_app())

    response = _login(client, "e102@company.com")

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["user"] == {
        "id": 102,
        "employee_code": "E102",
        "name": "Rahul Mehta",
        "email": "e102@company.com",
        "department": "Sales",
        "grade": "JUNIOR",
        "designation": "Junior Associate",
        "manager_id": 203,
        "manager_name": "Neha Sharma",
        "roles": ["EMPLOYEE"],
        "has_reports": False,
    }


def test_login_manager_and_finance_succeed() -> None:
    _require_postgres()
    client = TestClient(create_app())

    manager = _login(client, "e201@company.com")
    finance = _login(client, "e301@company.com")
    assert manager.status_code == 200
    assert manager.json()["user"]["roles"] == ["EMPLOYEE"]
    assert manager.json()["user"]["has_reports"] is True
    assert finance.status_code == 200
    assert finance.json()["user"]["roles"] == ["EMPLOYEE", "FINANCE"]


def test_login_wrong_password_returns_401() -> None:
    _require_postgres()
    client = TestClient(create_app())

    response = _login(client, "e102@company.com", "wrong-password")
    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid email or password"}


def test_login_system_account_returns_401() -> None:
    _require_postgres()
    client = TestClient(create_app())

    response = _login(client, "system@company.com")
    assert response.status_code == 401


def test_login_mixed_case_and_whitespace_succeeds() -> None:
    _require_postgres()
    client = TestClient(create_app())

    response = _login(client, "  E102@Company.com  ")
    assert response.status_code == 200
    assert response.json()["user"]["id"] == 102


def test_login_unknown_email_returns_401() -> None:
    _require_postgres()
    client = TestClient(create_app())

    response = _login(client, "nobody@company.com")
    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid email or password"}


def test_login_missing_password_returns_422() -> None:
    client = TestClient(create_app())
    response = client.post("/api/auth/login", json={"email": "e102@company.com"})
    assert response.status_code == 422


def test_login_missing_email_returns_422() -> None:
    client = TestClient(create_app())
    response = client.post("/api/auth/login", json={"password": PASSWORD})
    assert response.status_code == 422


@pytest.mark.parametrize("email", ["", "   ", "not-an-email", "e102"])
def test_login_blank_or_invalid_email_returns_422(email: str) -> None:
    client = TestClient(create_app())
    response = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    assert response.status_code == 422


def test_me_and_protected_route_require_token() -> None:
    _require_postgres()
    client = TestClient(create_app())
    client._skip_test_auth = True

    missing = client.get("/api/auth/me")
    claims = client.get("/api/claims", params={"employee_id": 102})
    assert missing.status_code == 401
    assert claims.status_code == 401

    login = _login(client, "e102@company.com")
    token = login.json()["access_token"]
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["id"] == 102

    logout = client.post("/api/auth/logout", headers={"Authorization": f"Bearer {token}"})
    assert logout.status_code == 200


def test_forged_manager_id_cannot_approve_claim() -> None:
    _require_postgres()
    client = TestClient(create_app())
    from tests.claim_dates import unique_weekday
    from tests.claim_submit import submit_claim

    claim = submit_claim(
        client,
        102,
        f"UBER TRIP #JWT - {unique_weekday()} - Total INR 1200.00",
    )
    employee_login = _login(client, "e102@company.com")
    forged = client.patch(
        f"/api/claims/{claim['id']}/review",
        headers={"Authorization": f"Bearer {employee_login.json()['access_token']}"},
        json={
            "manager_id": 201,
            "decision": "APPROVE",
            "note": "Trying to approve with a forged manager id",
        },
    )
    assert forged.status_code == 403

    from app.db.session import SessionLocal
    from app.models.audit_flag import AuditFlag
    from app.models.claim_audit_log import ClaimAuditLog
    from app.models.expense_claim import ExpenseClaim

    session = SessionLocal()
    try:
        session.query(AuditFlag).filter(AuditFlag.claim_id == claim["id"]).delete()
        session.query(ClaimAuditLog).filter(ClaimAuditLog.claim_id == claim["id"]).delete()
        session.query(ExpenseClaim).filter(ExpenseClaim.id == claim["id"]).delete()
        session.commit()
    finally:
        session.close()


def test_login_database_error_returns_500_not_401() -> None:
    app = create_app()
    app.dependency_overrides[get_auth_service] = lambda: AuthService(
        _FailingEmployeeRepository()  # type: ignore[arg-type]
    )
    client = TestClient(app)

    response = _login(client, "e102@company.com")
    assert response.status_code == 500
    assert response.json() == {"detail": "Database error"}


def test_login_invalid_role_configuration_returns_500() -> None:
    app = create_app()
    app.dependency_overrides[get_auth_service] = lambda: AuthService(
        _InvalidRoleEmployeeRepository()  # type: ignore[arg-type]
    )
    client = TestClient(app)

    response = _login(client, "bad@company.com")
    assert response.status_code == 500
    assert response.json() == {"detail": "Invalid employee role configuration"}
