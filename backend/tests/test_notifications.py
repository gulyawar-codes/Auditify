import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.main import create_app
from app.models.audit_flag import AuditFlag
from app.models.claim_audit_log import ClaimAuditLog
from app.models.expense_claim import ExpenseClaim
from app.models.policy_limit import PolicyLimit
from scripts.init_db import init_db
from scripts.seed import seed_database
from tests.claim_dates import unique_weekday
from tests.claim_submit import submit_claim
from tests.test_auth_login import PASSWORD, _login


def _unique_merchant(prefix: str) -> str:
    letters = "".join(chr(ord("a") + (int(ch, 16) % 26)) for ch in uuid.uuid4().hex[:8])
    return f"{prefix}{letters}"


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


def _auth_headers(client: TestClient, email: str) -> dict[str, str]:
    response = _login(client, email, PASSWORD)
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def _notifications(client: TestClient, email: str, limit: int | None = None) -> list[dict]:
    params = {}
    if limit is not None:
        params["limit"] = limit
    response = client.get(
        "/api/notifications",
        params=params,
        headers=_auth_headers(client, email),
    )
    assert response.status_code == 200
    return response.json()


def _raise_junior_limit(category: str, amount: str) -> tuple[int, str, bool]:
    session = SessionLocal()
    try:
        policy = (
            session.query(PolicyLimit)
            .filter(PolicyLimit.grade == "JUNIOR", PolicyLimit.category == category)
            .one()
        )
        original = (policy.id, str(policy.max_amount), bool(policy.allow_weekend))
        policy.max_amount = amount
        session.commit()
        return original
    finally:
        session.close()


def _restore_policy(policy_id: int, max_amount: str, allow_weekend: bool) -> None:
    session = SessionLocal()
    try:
        policy = session.get(PolicyLimit, policy_id)
        if policy is not None:
            policy.max_amount = max_amount
            policy.allow_weekend = allow_weekend
        session.commit()
    finally:
        session.close()


def test_auto_approval_notifies_reporting_manager() -> None:
    _require_postgres()
    client = TestClient(create_app())
    created_ids: list[int] = []
    try:
        claim = submit_claim(
            client,
            102,
            f"UBER TRIP #NOTE - {unique_weekday()} - Total INR 200.00",
        )
        created_ids.append(claim["id"])
        assert claim["status"] == "AUTO_APPROVED"

        employee_rows = _notifications(client, "e102@company.com")
        manager_rows = _notifications(client, "e203@company.com")
        other_manager_rows = _notifications(client, "e202@company.com")
        other_employee_rows = _notifications(client, "e101@company.com")

        employee_match = [row for row in employee_rows if row["claim_id"] == claim["id"]]
        manager_match = [row for row in manager_rows if row["claim_id"] == claim["id"]]
        assert employee_match
        assert employee_match[0]["message"] == f"Claim #{claim['id']} was auto-approved"
        assert employee_match[0]["status"] == "AUTO_APPROVED"
        assert "note" not in employee_match[0]
        assert manager_match
        assert (
            manager_match[0]["message"]
            == f"Claim #{claim['id']} from Rahul Mehta was auto-approved"
        )
        assert all(row["claim_id"] != claim["id"] for row in other_manager_rows)
        assert all(row["claim_id"] != claim["id"] for row in other_employee_rows)
        assert all(row["status"] != "SUBMITTED" for row in employee_rows)
    finally:
        _delete_claims(created_ids)


def test_manager_sees_claims_waiting_for_review() -> None:
    _require_postgres()
    client = TestClient(create_app())
    created_ids: list[int] = []
    try:
        claim = submit_claim(
            client,
            102,
            f"UBER TRIP #WAIT - {unique_weekday()} - Total INR 1200.00",
        )
        created_ids.append(claim["id"])
        assert claim["status"] == "FLAGGED_FOR_AUDIT"

        manager_rows = _notifications(client, "e203@company.com")
        finance_rows = _notifications(client, "e301@company.com")
        manager_match = [row for row in manager_rows if row["claim_id"] == claim["id"]]
        assert manager_match
        assert manager_match[0]["message"] == f"Claim #{claim['id']} is waiting for manager review"
        assert all(row["claim_id"] != claim["id"] for row in finance_rows)
    finally:
        _delete_claims(created_ids)


def test_finance_sees_claims_entering_finance_review() -> None:
    _require_postgres()
    client = TestClient(create_app())
    created_ids: list[int] = []
    policy_id = None
    original_amount = ""
    original_weekend = False
    try:
        preview = submit_claim(
            client,
            102,
            f"UBER {_unique_merchant('FinNote')} - {unique_weekday()} - Total INR 5000.01",
        )
        created_ids.append(preview["id"])
        policy_id, original_amount, original_weekend = _raise_junior_limit(
            preview["category"],
            "6000.00",
        )
        _delete_claims(created_ids)
        created_ids = []

        claim = submit_claim(
            client,
            102,
            f"UBER {_unique_merchant('FinNote')} - {unique_weekday()} - Total INR 5000.01",
        )
        created_ids.append(claim["id"])
        reviewed = client.patch(
            f"/api/claims/{claim['id']}/review",
            json={"manager_id": 203, "decision": "APPROVE", "note": "Ready for Finance"},
        )
        assert reviewed.status_code == 200
        assert reviewed.json()["status"] == "PENDING_FINANCE"

        finance_rows = _notifications(client, "e301@company.com")
        finance_match = [row for row in finance_rows if row["claim_id"] == claim["id"]]
        assert finance_match
        assert any(
            row["message"] == f"Claim #{claim['id']} is waiting for Finance review"
            for row in finance_match
        )
    finally:
        if policy_id is not None:
            _restore_policy(policy_id, original_amount, original_weekend)
        _delete_claims(created_ids)


def test_limit_ordering_and_invalid_limit() -> None:
    _require_postgres()
    client = TestClient(create_app())
    created_ids: list[int] = []
    try:
        first = submit_claim(
            client,
            102,
            f"UBER TRIP #LIM1 - {unique_weekday()} - Total INR 200.00",
        )
        second = submit_claim(
            client,
            102,
            f"UBER TRIP #LIM2 - {unique_weekday()} - Total INR 210.00",
        )
        created_ids.extend([first["id"], second["id"]])

        limited = _notifications(client, "e102@company.com", limit=1)
        assert len(limited) == 1
        assert limited[0]["claim_id"] == second["id"]

        ordered = _notifications(client, "e102@company.com", limit=20)
        claim_ids = [row["claim_id"] for row in ordered if row["claim_id"] in created_ids]
        assert claim_ids[0] == second["id"]
        timestamps = [(row["timestamp"], row["id"]) for row in ordered]
        assert timestamps == sorted(timestamps, reverse=True)

        invalid = client.get(
            "/api/notifications",
            params={"limit": 0},
            headers=_auth_headers(client, "e102@company.com"),
        )
        too_large = client.get(
            "/api/notifications",
            params={"limit": 51},
            headers=_auth_headers(client, "e102@company.com"),
        )
        assert invalid.status_code == 422
        assert too_large.status_code == 422
    finally:
        _delete_claims(created_ids)


def test_missing_token_returns_401() -> None:
    _require_postgres()
    client = TestClient(create_app())
    client._skip_test_auth = True
    response = client.get("/api/notifications")
    assert response.status_code == 401
