import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import get_settings
from app.core.security import DEMO_PASSWORD
from app.db.session import SessionLocal
from app.main import create_app
from app.models.audit_flag import AuditFlag
from app.models.claim_audit_log import ClaimAuditLog
from app.models.employee import Employee
from app.models.employee_role import EmployeeRole
from app.models.expense_claim import ExpenseClaim
from app.models.role_change_request import RoleChangeRequest
from scripts.create_hr_admin import create_hr_admin
from scripts.init_db import init_db
from scripts.seed import seed_database
from tests.claim_dates import unique_weekday
from tests.claim_submit import submit_claim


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


def _login(client: TestClient, email: str) -> dict[str, str]:
    response = client.post(
        "/api/auth/login",
        json={"email": email, "password": DEMO_PASSWORD},
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def _lookup_ids(client: TestClient, headers: dict[str, str]) -> tuple[int, int]:
    departments = client.get("/api/departments", headers=headers).json()
    grades = client.get("/api/grades", headers=headers).json()
    sales = next(row["id"] for row in departments if row["name"] == "Sales")
    junior = next(row["id"] for row in grades if row["code"] == "JUNIOR")
    return sales, junior


def _delete_employee(employee_id: int) -> None:
    session = SessionLocal()
    try:
        session.query(RoleChangeRequest).filter(
            RoleChangeRequest.employee_id == employee_id
        ).delete()
        session.query(EmployeeRole).filter(EmployeeRole.employee_id == employee_id).delete()
        session.query(Employee).filter(Employee.id == employee_id).delete()
        session.commit()
    finally:
        session.close()


def _delete_claims(claim_ids: list[int]) -> None:
    if not claim_ids:
        return
    session = SessionLocal()
    try:
        session.query(AuditFlag).filter(AuditFlag.claim_id.in_(claim_ids)).delete(
            synchronize_session=False
        )
        session.query(ClaimAuditLog).filter(ClaimAuditLog.claim_id.in_(claim_ids)).delete(
            synchronize_session=False
        )
        session.query(ExpenseClaim).filter(ExpenseClaim.id.in_(claim_ids)).delete(
            synchronize_session=False
        )
        session.commit()
    finally:
        session.close()


def test_create_hr_admin_is_idempotent() -> None:
    _require_postgres()
    first = create_hr_admin()
    second = create_hr_admin()
    assert "already exists" in first or "Created" in first or "Granted" in first
    assert "already exists" in second


def test_hr_can_create_edit_and_deactivate_employee() -> None:
    _require_postgres()
    client = TestClient(create_app())
    client._skip_test_auth = True
    headers = _login(client, "e501@company.com")
    sales_id, junior_id = _lookup_ids(client, headers)
    suffix = uuid.uuid4().hex[:8]
    created_id = None
    try:
        created = client.post(
            "/api/employees",
            headers=headers,
            json={
                "employee_code": f"E{suffix}",
                "name": "Asha Iyer",
                "email": f"asha.{suffix}@company.com",
                "password": DEMO_PASSWORD,
                "department_id": sales_id,
                "grade_id": junior_id,
                "designation": "Sales Executive",
                "manager_id": 201,
                "roles": ["EMPLOYEE"],
            },
        )
        assert created.status_code == 201
        body = created.json()
        created_id = body["id"]
        assert body["employee_code"] == f"E{suffix}"
        assert body["manager_id"] == 201
        assert body["roles"] == ["EMPLOYEE"]

        updated = client.patch(
            f"/api/employees/{created_id}",
            headers=headers,
            json={
                "employee_code": body["employee_code"],
                "name": "Asha Iyer Updated",
                "email": body["email"],
                "department_id": sales_id,
                "grade_id": junior_id,
                "designation": "Sales Lead",
                "manager_id": 201,
                "roles": ["EMPLOYEE"],
            },
        )
        assert updated.status_code == 200
        assert updated.json()["name"] == "Asha Iyer Updated"

        deactivated = client.post(
            f"/api/employees/{created_id}/deactivate",
            headers=headers,
        )
        assert deactivated.status_code == 200
        assert deactivated.json()["is_active"] is False

        login = client.post(
            "/api/auth/login",
            json={"email": body["email"], "password": DEMO_PASSWORD},
        )
        assert login.status_code == 401

        activated = client.post(
            f"/api/employees/{created_id}/activate",
            headers=headers,
        )
        assert activated.status_code == 200
        assert activated.json()["is_active"] is True

        login_after = client.post(
            "/api/auth/login",
            json={"email": body["email"], "password": DEMO_PASSWORD},
        )
        assert login_after.status_code == 200
    finally:
        if created_id is not None:
            _delete_employee(created_id)


def test_hr_cannot_deactivate_self_or_system_actor() -> None:
    _require_postgres()
    client = TestClient(create_app())
    client._skip_test_auth = True
    headers = _login(client, "e501@company.com")

    self_deactivate = client.post("/api/employees/501/deactivate", headers=headers)
    assert self_deactivate.status_code == 403

    sys_deactivate = client.post("/api/employees/1/deactivate", headers=headers)
    assert sys_deactivate.status_code == 403


def test_hr_cannot_change_own_grade_or_roles() -> None:
    _require_postgres()
    client = TestClient(create_app())
    client._skip_test_auth = True
    headers = _login(client, "e501@company.com")
    employees = client.get("/api/employees", headers=headers).json()
    hr = next(row for row in employees if row["id"] == 501)
    grades = client.get("/api/grades", headers=headers).json()
    junior_id = next(row["id"] for row in grades if row["code"] == "JUNIOR")
    response = client.patch(
        "/api/employees/501",
        headers=headers,
        json={
            "employee_code": hr["employee_code"],
            "name": hr["name"],
            "email": hr["email"],
            "department_id": hr["department_id"],
            "grade_id": junior_id,
            "designation": hr["designation"],
            "manager_id": hr["manager_id"],
            "roles": hr["roles"],
        },
    )
    assert response.status_code == 403


def test_finance_role_waits_for_md_approval() -> None:
    _require_postgres()
    client = TestClient(create_app())
    client._skip_test_auth = True
    hr_headers = _login(client, "e501@company.com")
    md_headers = _login(client, "e401@company.com")
    sales_id, junior_id = _lookup_ids(client, hr_headers)
    suffix = uuid.uuid4().hex[:8]
    created_id = None
    try:
        created = client.post(
            "/api/employees",
            headers=hr_headers,
            json={
                "employee_code": f"F{suffix}",
                "name": "Finance Candidate",
                "email": f"finance.{suffix}@company.com",
                "password": DEMO_PASSWORD,
                "department_id": sales_id,
                "grade_id": junior_id,
                "designation": "Analyst",
                "manager_id": 201,
                "roles": ["EMPLOYEE", "FINANCE"],
            },
        )
        assert created.status_code == 202
        created_id = created.json()["id"]
        assert "FINANCE" not in created.json()["roles"]

        pending = client.get("/api/role-change-requests", headers=md_headers)
        assert pending.status_code == 200
        request_row = next(
            row for row in pending.json() if row["employee_id"] == created_id
        )
        decided = client.post(
            f"/api/role-change-requests/{request_row['id']}/decision",
            headers=md_headers,
            json={"decision": "APPROVE", "note": "Finance access confirmed"},
        )
        assert decided.status_code == 200
        employees = client.get("/api/employees", headers=hr_headers).json()
        updated = next(row for row in employees if row["id"] == created_id)
        assert "FINANCE" in updated["roles"]
    finally:
        if created_id is not None:
            _delete_employee(created_id)


def test_manager_change_moves_pending_claims() -> None:
    _require_postgres()
    client = TestClient(create_app())
    created_ids: list[int] = []
    try:
        claim = submit_claim(
            client,
            102,
            f"UBER TRIP #HRMOVE - {unique_weekday()} - Total INR 1200.00",
        )
        created_ids.append(claim["id"])
        client._skip_test_auth = True
        hr_headers = _login(client, "e501@company.com")
        employees = client.get("/api/employees", headers=hr_headers).json()
        rahul = next(row for row in employees if row["id"] == 102)
        moved = client.patch(
            "/api/employees/102",
            headers=hr_headers,
            json={
                "employee_code": rahul["employee_code"],
                "name": rahul["name"],
                "email": rahul["email"],
                "department_id": rahul["department_id"],
                "grade_id": rahul["grade_id"],
                "designation": rahul["designation"],
                "manager_id": 202,
                "roles": rahul["roles"],
            },
        )
        assert moved.status_code == 200

        client._skip_test_auth = False
        arjun = client.get(
            "/api/claims",
            params={"status": "FLAGGED_FOR_AUDIT", "viewer_id": 202},
        )
        sales_manager = client.get(
            "/api/claims",
            params={"status": "FLAGGED_FOR_AUDIT", "viewer_id": 203},
        )
        assert claim["id"] in {row["id"] for row in arjun.json()}
        assert claim["id"] not in {row["id"] for row in sales_manager.json()}
    finally:
        seed_database()
        _delete_claims(created_ids)


def test_unknown_manager_returns_422() -> None:
    _require_postgres()
    client = TestClient(create_app())
    client._skip_test_auth = True
    headers = _login(client, "e501@company.com")
    sales_id, junior_id = _lookup_ids(client, headers)
    response = client.post(
        "/api/employees",
        headers=headers,
        json={
            "employee_code": "E777",
            "name": "Unknown Manager",
            "email": "unknown.manager@company.com",
            "password": DEMO_PASSWORD,
            "department_id": sales_id,
            "grade_id": junior_id,
            "designation": "Analyst",
            "manager_id": 9999,
            "roles": ["EMPLOYEE"],
        },
    )
    assert response.status_code == 422


def test_non_hr_cannot_list_employees() -> None:
    _require_postgres()
    client = TestClient(create_app())
    response = client.get("/api/employees", params={"viewer_id": 102})
    assert response.status_code == 403
