from datetime import date
from decimal import Decimal
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.domain.enums import ClaimStatus, Severity
from app.main import create_app
from app.models.audit_flag import AuditFlag
from app.models.claim_audit_log import ClaimAuditLog
from app.models.expense_claim import ExpenseClaim
from app.repositories.audit_log_repository import AuditLogRepository
from app.rules.base import RuleViolation
from app.services.expense_audit_service import auto_decision_status
from scripts.seed import seed_database
from tests.claim_dates import unique_weekday
from tests.claim_submit import parse_receipt_text, submit_claim, submit_parsed_claim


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


def test_auto_decision_status_unit_rules() -> None:
    day = date(2026, 12, 20)
    assert (
        auto_decision_status(
            0,
            amount=Decimal("999.99"),
            parse_status="PARSED",
            violations=[],
            parsed_amount=Decimal("999.99"),
            parsed_expense_date=day,
            expense_date=day,
        )
        == ClaimStatus.AUTO_APPROVED
    )
    assert (
        auto_decision_status(
            0,
            amount=Decimal("1000.00"),
            parse_status="PARSED",
            violations=[],
            parsed_amount=Decimal("1000.00"),
            parsed_expense_date=day,
            expense_date=day,
        )
        == ClaimStatus.AUTO_APPROVED
    )
    assert (
        auto_decision_status(
            0,
            amount=Decimal("1000.01"),
            parse_status="PARSED",
            violations=[],
            parsed_amount=Decimal("1000.01"),
            parsed_expense_date=day,
            expense_date=day,
        )
        == ClaimStatus.FLAGGED_FOR_AUDIT
    )
    # Any violation blocks auto-approval even if score is 0.
    assert (
        auto_decision_status(
            0,
            amount=Decimal("200.00"),
            parse_status="PARSED",
            violations=[RuleViolation("UNKNOWN_ZERO", Severity.LOW, "note")],
            parsed_amount=Decimal("200.00"),
            parsed_expense_date=day,
            expense_date=day,
        )
        == ClaimStatus.FLAGGED_FOR_AUDIT
    )
    # Missing extracted amount or date blocks auto-approval.
    assert (
        auto_decision_status(
            0,
            amount=Decimal("200.00"),
            parse_status="PARSED",
            violations=[],
            parsed_amount=None,
            parsed_expense_date=day,
            expense_date=day,
        )
        == ClaimStatus.FLAGGED_FOR_AUDIT
    )
    assert (
        auto_decision_status(
            0,
            amount=Decimal("200.00"),
            parse_status="PARSED",
            violations=[],
            parsed_amount=Decimal("200.00"),
            parsed_expense_date=None,
            expense_date=day,
        )
        == ClaimStatus.FLAGGED_FOR_AUDIT
    )
    assert (
        auto_decision_status(
            0,
            amount=Decimal("200.00"),
            parse_status="FAILED",
            violations=[],
            parsed_amount=Decimal("200.00"),
            parsed_expense_date=day,
            expense_date=day,
        )
        == ClaimStatus.FLAGGED_FOR_AUDIT
    )


def _unique_merchant(prefix: str) -> str:
    letters = "".join(chr(ord("a") + (int(ch, 16) % 26)) for ch in uuid.uuid4().hex[:8])
    return f"{prefix}{letters}"


def test_clean_amounts_at_and_below_limit_auto_approve() -> None:
    _require_postgres()
    client = TestClient(create_app())
    created_ids: list[int] = []
    try:
        for amount_text in ["999.99", "1000.00"]:
            day = unique_weekday()
            merchant = _unique_merchant("AutoOkCab")
            body = submit_claim(
                client,
                102,
                f"{merchant} - {day} - Total INR {amount_text}",
            )
            created_ids.append(body["id"])
            assert body["status"] == "AUTO_APPROVED"
            assert body["risk_score"] == 0
            assert body["flags"] == []
            assert body["ai_summary"] is None
            logs = _audit_rows(body["id"])
            assert logs[-1].to_status == "AUTO_APPROVED"
            assert logs[-1].note == "Automatic audit decision"
    finally:
        _delete_claims(created_ids)


def test_clean_claim_above_limit_goes_to_manager_queue_with_note() -> None:
    _require_postgres()
    client = TestClient(create_app())
    created_ids: list[int] = []
    try:
        day = unique_weekday()
        merchant = _unique_merchant("OverLimitCab")
        body = submit_claim(
            client,
            102,
            f"{merchant} - {day} - Total INR 1,200.00",
        )
        created_ids.append(body["id"])
        assert body["status"] == "FLAGGED_FOR_AUDIT"
        assert body["risk_score"] == 0
        assert body["flags"] == []
        assert body["ai_summary"] is None

        logs = _audit_rows(body["id"])
        assert logs[-1].to_status == "FLAGGED_FOR_AUDIT"
        assert (
            logs[-1].note
            == "Manager approval required: claimed amount INR 1200.00 exceeds the auto-approval limit of INR 1000.00"
        )

        queue = client.get(
            "/api/claims",
            params={"status": "FLAGGED_FOR_AUDIT", "viewer_id": 201},
        )
        assert queue.status_code == 200
        assert body["id"] in {row["id"] for row in queue.json()}

        reviewed = client.patch(
            f"/api/claims/{body['id']}/review",
            json={
                "manager_id": 201,
                "decision": "APPROVE",
                "note": "Clean claim approved",
            },
        )
        assert reviewed.status_code == 200
        assert reviewed.json()["status"] == "MANAGER_APPROVED"
    finally:
        _delete_claims(created_ids)


def test_1000_01_and_shared_1200_go_to_manager() -> None:
    _require_postgres()
    client = TestClient(create_app())
    created_ids: list[int] = []
    try:
        edge = submit_claim(
            client,
            102,
            f"{_unique_merchant('EdgeCab')} - {unique_weekday()} - Total INR 1,000.01",
        )
        created_ids.append(edge["id"])
        assert edge["status"] == "FLAGGED_FOR_AUDIT"
        assert edge["risk_score"] == 0
        assert edge["flags"] == []

        shared = submit_claim(
            client,
            102,
            f"{_unique_merchant('SharedCab')} - {unique_weekday()} - Total INR 1,200.00",
            no_of_people=4,
        )
        created_ids.append(shared["id"])
        assert shared["status"] == "FLAGGED_FOR_AUDIT"
        assert shared["risk_score"] == 0
        assert shared["flags"] == []
    finally:
        _delete_claims(created_ids)


def test_small_claim_with_mismatch_or_failed_parse_goes_to_manager() -> None:
    _require_postgres()
    client = TestClient(create_app())
    created_ids: list[int] = []
    try:
        _, mismatched_resp = submit_parsed_claim(
            client,
            102,
            f"UBER TRIP #SMALLMIS - {unique_weekday()} - Total INR 200.00",
            amount="250.00",
        )
        assert mismatched_resp.status_code == 201
        mismatched = mismatched_resp.json()
        created_ids.append(mismatched["id"])
        assert mismatched["status"] == "FLAGGED_FOR_AUDIT"
        assert "AMOUNT_MISMATCH" in [flag["rule_code"] for flag in mismatched["flags"]]

        parsed = parse_receipt_text(client, 102, "unreadable receipt blob")
        assert parsed.status_code == 200
        manual_resp = client.post(
            "/api/claims",
            json={
                "employee_id": 102,
                "receipt_id": parsed.json()["receipt_id"],
                "merchant": "Corner Store",
                "expense_date": unique_weekday(),
                "amount": "200.00",
                "category": "MISC",
                "no_of_people": 1,
            },
        )
        assert manual_resp.status_code == 201
        manual = manual_resp.json()
        created_ids.append(manual["id"])
        assert manual["status"] == "FLAGGED_FOR_AUDIT"
        assert "RECEIPT_UNVERIFIED" in [flag["rule_code"] for flag in manual["flags"]]
    finally:
        _delete_claims(created_ids)
