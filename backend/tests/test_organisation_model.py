import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.main import create_app
from app.models.audit_flag import AuditFlag
from app.models.claim_audit_log import ClaimAuditLog
from app.models.employee import Employee
from app.models.expense_claim import ExpenseClaim
from app.repositories.policy_repository import PolicyRepository
from scripts.init_db import init_db
from scripts.seed import seed_database
from tests.claim_dates import unique_weekday
from tests.claim_submit import submit_claim
from tests.test_auth_login import PASSWORD, _login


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


def test_login_returns_organisation_profile() -> None:
    _require_postgres()
    client = TestClient(create_app())
    response = _login(client, "e102@company.com", PASSWORD)
    assert response.status_code == 200
    user = response.json()["user"]
    assert user["department"] == "Sales"
    assert user["grade"] == "JUNIOR"
    assert user["manager_id"] == 203
    assert user["manager_name"] == "Neha Sharma"
    assert user["roles"] == ["EMPLOYEE"]


def test_rahul_claim_appears_only_in_sales_manager_queue() -> None:
    _require_postgres()
    client = TestClient(create_app())
    created_ids: list[int] = []
    try:
        claim = submit_claim(
            client,
            102,
            f"UBER TRIP #ORG - {unique_weekday()} - Total INR 1200.00",
        )
        created_ids.append(claim["id"])
        assert claim["status"] == "FLAGGED_FOR_AUDIT"

        sales_manager = client.get(
            "/api/claims",
            params={"status": "FLAGGED_FOR_AUDIT", "viewer_id": 203},
        )
        finance_manager = client.get(
            "/api/claims",
            params={"status": "FLAGGED_FOR_AUDIT", "viewer_id": 201},
        )
        arjun = client.get(
            "/api/claims",
            params={"status": "FLAGGED_FOR_AUDIT", "viewer_id": 202},
        )
        assert sales_manager.status_code == 200
        assert claim["id"] in {row["id"] for row in sales_manager.json()}
        assert finance_manager.status_code == 200
        assert claim["id"] not in {row["id"] for row in finance_manager.json()}
        assert arjun.status_code == 200
        assert claim["id"] not in {row["id"] for row in arjun.json()}
    finally:
        _delete_claims(created_ids)


def test_arjun_cannot_approve_rahul_claim() -> None:
    _require_postgres()
    client = TestClient(create_app())
    created_ids: list[int] = []
    try:
        claim = submit_claim(
            client,
            102,
            f"UBER TRIP #ORG2 - {unique_weekday()} - Total INR 1200.00",
        )
        created_ids.append(claim["id"])
        denied = client.patch(
            f"/api/claims/{claim['id']}/review",
            json={
                "manager_id": 202,
                "decision": "APPROVE",
                "note": "Trying to approve another team",
            },
        )
        assert denied.status_code == 403
    finally:
        _delete_claims(created_ids)


def test_finance_permission_comes_from_role_not_department() -> None:
    _require_postgres()
    client = TestClient(create_app())
    finance_dept_employee = client.get("/api/finance/queue", params={"viewer_id": 104})
    finance_user = client.get("/api/finance/queue", params={"viewer_id": 301})
    assert finance_dept_employee.status_code == 403
    assert finance_user.status_code == 200


def test_director_grade_has_policy_rows() -> None:
    _require_postgres()
    session = SessionLocal()
    try:
        repo = PolicyRepository(session)
        food = repo.get_limit("DIRECTOR", "FOOD")
        cab = repo.get_limit("DIRECTOR", "CAB_FUEL")
        assert food is not None
        assert cab is not None
        assert str(food.max_amount) == "250.00"
    finally:
        session.close()


def test_finance_reporting_lines_stay_inside_finance() -> None:
    _require_postgres()
    session = SessionLocal()
    try:
        meera = session.get(Employee, 201)
        kavya = session.get(Employee, 301)
        vikram = session.get(Employee, 104)
        junior_finance = session.get(Employee, 105)
        senior_finance_manager = session.get(Employee, 302)
        rahul = session.get(Employee, 102)
        assert meera is not None and meera.manager_id == 302
        assert senior_finance_manager is not None
        assert senior_finance_manager.manager_id == 401
        assert kavya is not None and kavya.manager_id == 201
        assert vikram is not None and vikram.manager_id == 201
        assert junior_finance is not None and junior_finance.manager_id == 201
        assert rahul is not None and rahul.manager_id == 203
        finance_reports = (
            session.query(Employee)
            .filter(Employee.manager_id == 201)
            .all()
        )
        assert {row.id for row in finance_reports} == {104, 105, 301}
        assert all(row.department == "Finance" for row in finance_reports)
    finally:
        session.close()


def test_migration_runs_twice() -> None:
    _require_postgres()
    first = init_db()
    second = init_db()
    assert first == second
    session = SessionLocal()
    try:
        rahul = session.get(Employee, 102)
        assert rahul is not None
        assert rahul.employee_code == "E102"
        assert rahul.manager_id == 203
    finally:
        session.close()
