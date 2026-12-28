from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.domain.reimbursement_policy import (
    LATE_AFTER_DAYS,
    MAX_CLAIM_AGE_DAYS,
    today_ist,
    validate_submission_date,
)
from app.main import create_app
from app.models.audit_flag import AuditFlag
from app.models.claim_audit_log import ClaimAuditLog
from app.models.expense_claim import ExpenseClaim
from app.models.receipt_upload import ReceiptUpload
from app.rules.context import RuleContext
from app.rules.late_submission import LateSubmissionRule
from scripts.seed import seed_database
from tests.claim_submit import parse_receipt_text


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


def _delete_receipts(receipt_ids: list[int]) -> None:
    if not receipt_ids:
        return
    session = SessionLocal()
    try:
        session.query(ReceiptUpload).filter(ReceiptUpload.id.in_(receipt_ids)).delete(
            synchronize_session=False
        )
        session.commit()
    finally:
        session.close()


def _recent_weekday(min_age: int, max_age: int, today: date) -> date:
    for age in range(min_age, max_age + 1):
        candidate = today - timedelta(days=age)
        if candidate.weekday() < 5:
            return candidate
    raise RuntimeError(f"No weekday found in age range {min_age}..{max_age}")


def test_validate_submission_date_boundaries() -> None:
    fixed_today = date(2026, 12, 27)
    validate_submission_date(fixed_today, fixed_today)
    validate_submission_date(fixed_today - timedelta(days=LATE_AFTER_DAYS), fixed_today)
    validate_submission_date(fixed_today - timedelta(days=LATE_AFTER_DAYS + 1), fixed_today)
    validate_submission_date(fixed_today - timedelta(days=MAX_CLAIM_AGE_DAYS), fixed_today)

    with pytest.raises(HTTPException) as future_exc:
        validate_submission_date(fixed_today + timedelta(days=1), fixed_today)
    assert future_exc.value.status_code == 422
    assert future_exc.value.detail == "Expense date cannot be in the future"

    with pytest.raises(HTTPException) as expired_exc:
        validate_submission_date(fixed_today - timedelta(days=MAX_CLAIM_AGE_DAYS + 1), fixed_today)
    assert expired_exc.value.status_code == 422
    assert expired_exc.value.detail == "Expense date is more than 60 days old"


def test_validate_submission_date_crosses_year_and_march_boundaries() -> None:
    jan_15 = date(2026, 1, 15)
    validate_submission_date(date(2025, 12, 16), jan_15)  # 30 days
    validate_submission_date(date(2025, 11, 16), jan_15)  # 60 days
    with pytest.raises(HTTPException):
        validate_submission_date(date(2025, 11, 15), jan_15)  # 61 days

    apr_15 = date(2026, 4, 15)
    validate_submission_date(date(2026, 3, 16), apr_15)  # 30 days
    validate_submission_date(date(2026, 2, 14), apr_15)  # 60 days
    with pytest.raises(HTTPException):
        validate_submission_date(date(2026, 2, 13), apr_15)  # 61 days


def test_today_ist_uses_india_calendar_date(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.domain.reimbursement_policy as policy

    class _FakeDateTime:
        @classmethod
        def now(cls, tz=None):
            # 2026-12-26 19:00 UTC is 2026-12-27 00:30 IST.
            utc_instant = datetime(2026, 12, 26, 19, 0, tzinfo=timezone.utc)
            return utc_instant.astimezone(tz) if tz is not None else utc_instant

    monkeypatch.setattr(policy, "datetime", _FakeDateTime)
    assert policy.today_ist() == date(2026, 12, 27)


@pytest.mark.parametrize("age_days,should_flag", [(0, False), (30, False), (31, True), (45, True), (60, True)])
def test_late_submission_rule_boundaries(age_days: int, should_flag: bool) -> None:
    fixed_today = date(2026, 12, 27)
    rule = LateSubmissionRule()
    context = RuleContext(
        employee_id=102,
        grade="JUNIOR",
        merchant="Uber",
        expense_date=fixed_today - timedelta(days=age_days),
        amount=Decimal("500.00"),
        category="CAB_FUEL",
        raw_text="UBER",
        submission_date=fixed_today,
    )
    result = rule.evaluate(context)
    if should_flag:
        assert result is not None
        assert result.rule_code == "LATE_SUBMISSION"
        assert result.severity == "LOW"
        assert (
            result.message
            == f"Claim submitted {age_days} days after the expense date. Claims older than 30 days are late."
        )
    else:
        assert result is None


def test_blocked_dates_do_not_save_claim_or_consume_receipt() -> None:
    _require_postgres()
    client = TestClient(create_app())
    today = today_ist()
    future_date = today + timedelta(days=1)
    expired_date = today - timedelta(days=61)
    receipt_ids: list[int] = []

    try:
        for bad_date, expected_detail in [
            (future_date, "Expense date cannot be in the future"),
            (expired_date, "Expense date is more than 60 days old"),
        ]:
            raw_text = f"UBER TRIP #DATEBLOCK - {bad_date.isoformat()} - Total INR 500.00"
            parsed = parse_receipt_text(client, 102, raw_text)
            assert parsed.status_code == 200
            parsed_body = parsed.json()
            receipt_ids.append(parsed_body["receipt_id"])

            session = SessionLocal()
            try:
                before_claims = session.query(ExpenseClaim).count()
                before_flags = session.query(AuditFlag).count()
                before_logs = session.query(ClaimAuditLog).count()
            finally:
                session.close()

            submitted = client.post(
                "/api/claims",
                json={
                    "employee_id": 102,
                    "receipt_id": parsed_body["receipt_id"],
                    "merchant": "Uber",
                    "expense_date": bad_date.isoformat(),
                    "amount": "500.00",
                    "category": "CAB_FUEL",
                    "no_of_people": 1,
                },
            )
            assert submitted.status_code == 422
            assert submitted.json() == {"detail": expected_detail}

            session = SessionLocal()
            try:
                assert session.query(ExpenseClaim).count() == before_claims
                assert session.query(AuditFlag).count() == before_flags
                assert session.query(ClaimAuditLog).count() == before_logs
                receipt = session.get(ReceiptUpload, parsed_body["receipt_id"])
                assert receipt is not None
                assert receipt.consumed_claim_id is None
            finally:
                session.close()
    finally:
        _delete_receipts(receipt_ids)


def test_45_day_old_claim_is_flagged_with_late_submission() -> None:
    _require_postgres()
    client = TestClient(create_app())
    today = today_ist()
    late_date = today - timedelta(days=45)
    raw_text = f"METRO CAB #LATE45 - {late_date.isoformat()} - Total INR 500.00"
    created_ids: list[int] = []
    try:
        parsed = parse_receipt_text(client, 102, raw_text)
        assert parsed.status_code == 200
        receipt_id = parsed.json()["receipt_id"]

        submitted = client.post(
            "/api/claims",
            json={
                "employee_id": 102,
                "receipt_id": receipt_id,
                "merchant": "Metro Cab",
                "expense_date": late_date.isoformat(),
                "amount": "500.00",
                "category": "CAB_FUEL",
                "no_of_people": 1,
            },
        )
        assert submitted.status_code == 201
        body = submitted.json()
        created_ids.append(body["id"])
        assert body["status"] == "FLAGGED_FOR_AUDIT"
        assert body["risk_score"] >= 10
        late_flags = [flag for flag in body["flags"] if flag["rule_code"] == "LATE_SUBMISSION"]
        assert len(late_flags) == 1
        assert late_flags[0]["severity"] == "LOW"
        assert (
            late_flags[0]["message"]
            == "Claim submitted 45 days after the expense date. Claims older than 30 days are late."
        )
    finally:
        _delete_claims(created_ids)


def test_valid_claimed_date_different_from_receipt_flags_date_mismatch() -> None:
    _require_postgres()
    client = TestClient(create_app())
    today = today_ist()
    receipt_date = today + timedelta(days=1)
    claimed_date = _recent_weekday(0, 10, today)
    raw_text = f"UBER TRIP #MISMATCHDATE - {receipt_date.isoformat()} - Total INR 400.00"
    created_ids: list[int] = []
    try:
        parsed = parse_receipt_text(client, 102, raw_text)
        assert parsed.status_code == 200
        assert parsed.json()["parse_status"] == "PARSED"
        receipt_id = parsed.json()["receipt_id"]

        submitted = client.post(
            "/api/claims",
            json={
                "employee_id": 102,
                "receipt_id": receipt_id,
                "merchant": "Uber",
                "expense_date": claimed_date.isoformat(),
                "amount": "400.00",
                "category": "CAB_FUEL",
                "no_of_people": 1,
            },
        )
        assert submitted.status_code == 201
        body = submitted.json()
        created_ids.append(body["id"])
        assert body["status"] == "FLAGGED_FOR_AUDIT"
        assert "DATE_MISMATCH" in [flag["rule_code"] for flag in body["flags"]]
    finally:
        _delete_claims(created_ids)
