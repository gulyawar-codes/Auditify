from decimal import Decimal
from io import BytesIO, StringIO
import uuid

import pandas as pd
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
from app.models.employee_role import EmployeeRole
from app.models.role import Role
from app.models.expense_claim import ExpenseClaim
from app.models.policy_limit import PolicyLimit
from app.repositories.audit_log_repository import AuditLogRepository
from scripts.init_db import init_db
from scripts.seed import seed_database
from tests.claim_dates import unique_weekday, unique_weekend
from tests.claim_submit import submit_claim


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


def _audit_rows(claim_id: int) -> list[ClaimAuditLog]:
    session = SessionLocal()
    try:
        return AuditLogRepository(session).list_by_claim(claim_id)
    finally:
        session.close()


def _raise_junior_limit(category: str, amount: str) -> tuple[int, Decimal, bool]:
    session = SessionLocal()
    try:
        policy = (
            session.query(PolicyLimit)
            .filter(PolicyLimit.grade == "JUNIOR", PolicyLimit.category == category)
            .one()
        )
        original = (policy.id, Decimal(str(policy.max_amount)), bool(policy.allow_weekend))
        policy.max_amount = Decimal(amount)
        session.commit()
        return original
    finally:
        session.close()


def _submit_clean_amount(client: TestClient, amount: str) -> dict:
    day = unique_weekday()
    merchant = _unique_merchant("Cleancab")
    return submit_claim(
        client,
        102,
        f"UBER {merchant} - {day} - Total INR {amount}",
    )


def _restore_policy(policy_id: int, max_amount: Decimal, allow_weekend: bool) -> None:
    session = SessionLocal()
    try:
        policy = session.get(PolicyLimit, policy_id)
        if policy is not None:
            policy.max_amount = max_amount
            policy.allow_weekend = allow_weekend
        session.commit()
    finally:
        session.close()


def _manager_approve(client: TestClient, claim_id: int, manager_id: int = 203) -> dict:
    response = client.patch(
        f"/api/claims/{claim_id}/review",
        json={
            "manager_id": manager_id,
            "decision": "APPROVE",
            "note": "Manager reviewed",
        },
    )
    assert response.status_code == 200
    return response.json()


def test_clean_claim_under_finance_threshold_stays_manager_approved() -> None:
    _require_postgres()
    client = TestClient(create_app())
    created_ids: list[int] = []
    try:
        preview = _submit_clean_amount(client, "5000.00")
        created_ids.append(preview["id"])
        policy_id, original_amount, original_weekend = _raise_junior_limit(
            preview["category"],
            "6000.00",
        )
        _delete_claims(created_ids)
        created_ids = []
        body = _submit_clean_amount(client, "5000.00")
        created_ids.append(body["id"])
        reviewed = _manager_approve(client, body["id"])
        assert reviewed["status"] == "MANAGER_APPROVED"
        assert reviewed["manager_approved_by"] == 203
    finally:
        _restore_policy(policy_id, original_amount, original_weekend)
        _delete_claims(created_ids)


def test_amount_and_risk_route_to_finance_and_finance_can_decide() -> None:
    _require_postgres()
    client = TestClient(create_app())
    created_ids: list[int] = []
    preview = _submit_clean_amount(client, "5000.01")
    created_ids = [preview["id"]]
    policy_id, original_amount, original_weekend = _raise_junior_limit(
        preview["category"],
        "6000.00",
    )
    _delete_claims(created_ids)
    created_ids = []
    try:
        clean_large = _submit_clean_amount(client, "5000.01")
        created_ids.append(clean_large["id"])
        assert clean_large["flags"] == []
        assert clean_large["risk_score"] == 0
        large_reviewed = _manager_approve(client, clean_large["id"])
        assert large_reviewed["status"] == "PENDING_FINANCE"

        risky = submit_claim(
            client,
            102,
            f"TAJ CAFE - {unique_weekend()} - Client Dinner - Total INR 200.00",
            merchant=_unique_merchant("RiskyMeal"),
            category="CLIENT_MEAL",
        )
        created_ids.append(risky["id"])
        assert risky["risk_score"] > 0
        risky_reviewed = _manager_approve(client, risky["id"])
        assert risky_reviewed["status"] == "PENDING_FINANCE"

        queue = client.get("/api/finance/queue", params={"viewer_id": 301})
        assert queue.status_code == 200
        queue_ids = [row["id"] for row in queue.json()]
        assert clean_large["id"] in queue_ids
        assert risky["id"] in queue_ids

        blank = client.patch(
            f"/api/claims/{clean_large['id']}/finance-review",
            json={"finance_id": 301, "decision": "APPROVE", "note": "   "},
        )
        assert blank.status_code == 422

        approved = client.patch(
            f"/api/claims/{clean_large['id']}/finance-review",
            json={
                "finance_id": 301,
                "decision": "APPROVE",
                "note": "Receipt and business purpose verified",
            },
        )
        assert approved.status_code == 200
        assert approved.json()["status"] == "FINANCE_APPROVED"
        logs = _audit_rows(clean_large["id"])
        assert logs[-1].to_status == "FINANCE_APPROVED"
        assert logs[-1].actor_id == 301

        rejected = client.patch(
            f"/api/claims/{risky['id']}/finance-review",
            json={
                "finance_id": 301,
                "decision": "REJECT",
                "note": "Weekend client meal is not payable",
            },
        )
        assert rejected.status_code == 200
        assert rejected.json()["status"] == "REJECTED"

        viewed = client.get(
            f"/api/claims/{risky['id']}",
            params={"viewer_id": 301},
        )
        assert viewed.status_code == 200

        repeated = client.patch(
            f"/api/claims/{clean_large['id']}/finance-review",
            json={
                "finance_id": 301,
                "decision": "REJECT",
                "note": "Changed my mind",
            },
        )
        assert repeated.status_code == 409
    finally:
        _restore_policy(policy_id, original_amount, original_weekend)
        _delete_claims(created_ids)


def test_finance_separation_and_wrong_role_checks() -> None:
    _require_postgres()
    client = TestClient(create_app())
    created_ids: list[int] = []
    try:
        own = submit_claim(
            client,
            301,
            f"TAJ CAFE - {unique_weekend()} - Client Dinner - Total INR 200.00",
            merchant=_unique_merchant("FinanceOwn"),
            category="CLIENT_MEAL",
        )
        created_ids.append(own["id"])
        _manager_approve(client, own["id"], manager_id=201)
        self_review = client.patch(
            f"/api/claims/{own['id']}/finance-review",
            json={"finance_id": 301, "decision": "APPROVE", "note": "Self review"},
        )
        assert self_review.status_code == 403
        own_queue = client.get("/api/finance/queue", params={"viewer_id": 301})
        senior_queue = client.get("/api/finance/queue", params={"viewer_id": 302})
        assert own_queue.status_code == 200
        assert own["id"] not in {row["id"] for row in own_queue.json()}
        assert senior_queue.status_code == 200
        assert own["id"] in {row["id"] for row in senior_queue.json()}
        senior_review = client.patch(
            f"/api/claims/{own['id']}/finance-review",
            json={
                "finance_id": 302,
                "decision": "APPROVE",
                "note": "Senior finance manager reviewed",
            },
        )
        assert senior_review.status_code == 200
        assert senior_review.json()["status"] == "FINANCE_APPROVED"

        other = submit_claim(
            client,
            102,
            f"TAJ CAFE - {unique_weekend()} - Client Dinner - Total INR 200.00",
            merchant=_unique_merchant("NeedFinance"),
            category="CLIENT_MEAL",
        )
        created_ids.append(other["id"])
        _manager_approve(client, other["id"])

        manager_finance = client.patch(
            f"/api/claims/{other['id']}/finance-review",
            json={"finance_id": 201, "decision": "APPROVE", "note": "Manager acting as finance"},
        )
        employee_finance = client.patch(
            f"/api/claims/{other['id']}/finance-review",
            json={"finance_id": 104, "decision": "APPROVE", "note": "Finance department employee"},
        )
        finance_manager_review = client.patch(
            f"/api/claims/{other['id']}/review",
            json={"manager_id": 301, "decision": "APPROVE", "note": "Finance acting as manager"},
        )
        finance_policy = client.get("/api/policy-limits", params={"viewer_id": 301})
        assert manager_finance.status_code == 403
        assert employee_finance.status_code == 403
        assert finance_manager_review.status_code == 403
        assert finance_policy.status_code == 403

        session = SessionLocal()
        try:
            manager = session.get(Employee, 203)
            finance_role = session.query(Role).filter(Role.code == "FINANCE").one()
            assert manager is not None
            session.add(EmployeeRole(employee_id=203, role_id=finance_role.id))
            session.commit()
        finally:
            session.close()
        same_person = client.patch(
            f"/api/claims/{other['id']}/finance-review",
            json={"finance_id": 203, "decision": "APPROVE", "note": "Same person second review"},
        )
        assert same_person.status_code == 403
        session = SessionLocal()
        try:
            finance_role = session.query(Role).filter(Role.code == "FINANCE").one()
            session.query(EmployeeRole).filter(
                EmployeeRole.employee_id == 203,
                EmployeeRole.role_id == finance_role.id,
            ).delete()
            session.commit()
        finally:
            session.close()
    finally:
        seed_database()
        _delete_claims(created_ids)


def test_finance_reports_and_claim_register_exports() -> None:
    _require_postgres()
    client = TestClient(create_app())
    created_ids: list[int] = []
    preview = _submit_clean_amount(client, "5000.01")
    created_ids = [preview["id"]]
    policy_id, original_amount, original_weekend = _raise_junior_limit(
        preview["category"],
        "6000.00",
    )
    _delete_claims(created_ids)
    created_ids = []
    try:
        claim = _submit_clean_amount(client, "5000.01")
        created_ids.append(claim["id"])
        pending = _manager_approve(client, claim["id"])
        assert pending["status"] == "PENDING_FINANCE"

        spend_pending = client.get("/api/reports/monthly-spend", params={"viewer_id": 301})
        flags_pending = client.get("/api/reports/top-flags", params={"viewer_id": 301})
        assert spend_pending.status_code == 200
        assert flags_pending.status_code == 200
        assert flags_pending.json()["pending_finance_count"] >= 1
        month = claim["expense_date"][:7]
        pending_rows = [
            row
            for row in spend_pending.json()["rows"]
            if row["month"] == month
            and row["category"] == claim["category"]
            and row["department"] == "Sales"
        ]
        pending_total = sum(Decimal(row["total_amount"]) for row in pending_rows)

        approved = client.patch(
            f"/api/claims/{claim['id']}/finance-review",
            json={
                "finance_id": 301,
                "decision": "APPROVE",
                "note": "Approved for reimbursement",
            },
        )
        assert approved.status_code == 200

        spend_after = client.get("/api/reports/monthly-spend", params={"viewer_id": 201})
        after_rows = [
            row
            for row in spend_after.json()["rows"]
            if row["month"] == month
            and row["category"] == claim["category"]
            and row["department"] == "Sales"
        ]
        after_total = sum(Decimal(row["total_amount"]) for row in after_rows)
        assert after_total >= pending_total + Decimal(claim["payable_amount"])

        csv_export = client.get(
            "/api/reports/claims/export",
            params={"viewer_id": 301, "format": "csv"},
        )
        xlsx_export = client.get(
            "/api/reports/claims/export",
            params={"viewer_id": 201, "format": "xlsx"},
        )
        pdf_export = client.get(
            "/api/reports/claims/export",
            params={"viewer_id": 301, "format": "pdf"},
        )
        employee_export = client.get(
            "/api/reports/claims/export",
            params={"viewer_id": 102, "format": "csv"},
        )
        assert csv_export.status_code == 200
        assert xlsx_export.status_code == 200
        assert pdf_export.status_code == 200
        assert employee_export.status_code == 403
        frame = pd.read_csv(StringIO(csv_export.content.decode("utf-8")))
        assert "FINANCE_APPROVED" in set(frame["status"].astype(str))
        workbook = pd.read_excel(BytesIO(xlsx_export.content))
        assert "FINANCE_APPROVED" in set(workbook["status"].astype(str))
        assert pdf_export.content.startswith(b"%PDF")
    finally:
        _restore_policy(policy_id, original_amount, original_weekend)
        _delete_claims(created_ids)


def test_migration_is_idempotent() -> None:
    _require_postgres()
    first = init_db()
    second = init_db()
    assert first == second
    session = SessionLocal()
    try:
        role = session.execute(
            text(
                """
                SELECT r.code
                FROM employee_roles er
                JOIN roles r ON r.id = er.role_id
                WHERE er.employee_id = 301 AND r.code = 'FINANCE'
                """
            )
        ).scalar()
        assert role == "FINANCE"
    finally:
        session.close()
