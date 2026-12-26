from decimal import Decimal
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
from app.rules.category_cap import CategoryCapRule
from app.rules.context import RuleContext
from app.services.reimbursement import calculate_reimbursement
from scripts.seed import seed_database
from tests.claim_dates import unique_weekday, unique_weekend
from tests.claim_submit import submit_claim


class _FakeLimit:
    def __init__(self, max_amount: str, allow_weekend: bool = True) -> None:
        self.max_amount = Decimal(max_amount)
        self.allow_weekend = allow_weekend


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


def test_calculate_reimbursement_cases() -> None:
    limit = _FakeLimit("250.00")

    payable, reason = calculate_reimbursement(
        amount=Decimal("250.00"),
        no_of_people=1,
        grade="JUNIOR",
        category="FOOD",
        policy_limit=limit,
    )
    assert payable == Decimal("250.00")
    assert reason == "Within the INR 250.00 per person FOOD limit."

    payable, reason = calculate_reimbursement(
        amount=Decimal("250.01"),
        no_of_people=1,
        grade="JUNIOR",
        category="FOOD",
        policy_limit=limit,
    )
    assert payable == Decimal("250.00")
    assert reason == "Limited to INR 250.00 per person for 1 person (INR 250.00)."

    payable, reason = calculate_reimbursement(
        amount=Decimal("500.00"),
        no_of_people=2,
        grade="JUNIOR",
        category="FOOD",
        policy_limit=limit,
    )
    assert payable == Decimal("500.00")
    assert reason == "Within the INR 250.00 per person FOOD limit."

    payable, reason = calculate_reimbursement(
        amount=Decimal("600.00"),
        no_of_people=2,
        grade="JUNIOR",
        category="FOOD",
        policy_limit=limit,
    )
    assert payable == Decimal("500.00")
    assert reason == "Limited to INR 250.00 per person for 2 people (INR 500.00)."

    payable, reason = calculate_reimbursement(
        amount=Decimal("400.00"),
        no_of_people=1,
        grade="JUNIOR",
        category="FOOD",
        policy_limit=None,
    )
    assert payable == Decimal("0.00")
    assert reason == "No policy limit configured for JUNIOR FOOD."


def test_category_cap_rule_uses_exact_total_comparison() -> None:
    rule = CategoryCapRule()
    day = unique_weekday()
    from datetime import date

    expense_date = date.fromisoformat(day)
    limit = _FakeLimit("250.00")

    def _ctx(amount: str, people: int) -> RuleContext:
        return RuleContext(
            employee_id=102,
            grade="JUNIOR",
            merchant="Cafe",
            expense_date=expense_date,
            amount=Decimal(amount),
            category="FOOD",
            raw_text="CAFE",
            no_of_people=people,
            get_limit=lambda _g, _c: limit,
        )

    assert rule.evaluate(_ctx("250.00", 1)) is None
    assert rule.evaluate(_ctx("250.01", 1)) is not None
    assert rule.evaluate(_ctx("500.00", 2)) is None
    assert rule.evaluate(_ctx("600.00", 2)) is not None


def test_food_limit_and_payable_snapshot_api() -> None:
    _require_postgres()
    client = TestClient(create_app())
    created_ids: list[int] = []
    try:
        within = submit_claim(
            client,
            102,
            f"{_unique_merchant('LunchSpot')} - {unique_weekday()} - Lunch - Total INR 250.00",
            category="FOOD",
        )
        created_ids.append(within["id"])
        assert within["status"] == "AUTO_APPROVED"
        assert within["amount"] == "250.00"
        assert within["claimed_amount"] == "250.00"
        assert within["payable_amount"] == "250.00"
        assert within["reimbursement_reason"] == "Within the INR 250.00 per person FOOD limit."

        over = submit_claim(
            client,
            102,
            f"{_unique_merchant('TeamLunch')} - {unique_weekday()} - Dinner - Total INR 600.00",
            category="FOOD",
            no_of_people=2,
        )
        created_ids.append(over["id"])
        assert over["status"] == "FLAGGED_FOR_AUDIT"
        assert "CATEGORY_CAP" in [flag["rule_code"] for flag in over["flags"]]
        assert over["claimed_amount"] == "600.00"
        assert over["payable_amount"] == "500.00"
        assert over["reimbursement_reason"] == "Limited to INR 250.00 per person for 2 people (INR 500.00)."
    finally:
        _delete_claims(created_ids)


def test_weekend_food_and_cab_fuel_have_no_weekend_flag() -> None:
    _require_postgres()
    client = TestClient(create_app())
    created_ids: list[int] = []
    try:
        food = submit_claim(
            client,
            102,
            f"{_unique_merchant('WeekendBite')} - {unique_weekend()} - Lunch - Total INR 200.00",
            category="FOOD",
        )
        created_ids.append(food["id"])
        assert "WEEKEND_SPEND" not in [flag["rule_code"] for flag in food["flags"]]
        assert food["status"] == "AUTO_APPROVED"

        cab = submit_claim(
            client,
            102,
            f"{_unique_merchant('Wcab')} Cab - {unique_weekend()} - Trip - Total INR 400.00",
            category="CAB_FUEL",
        )
        created_ids.append(cab["id"])
        assert "WEEKEND_SPEND" not in [flag["rule_code"] for flag in cab["flags"]]
        assert cab["status"] == "AUTO_APPROVED"

        client_meal = submit_claim(
            client,
            102,
            f"{_unique_merchant('ClientDin')} - {unique_weekend()} - Client Dinner - Total INR 400.00",
            category="CLIENT_MEAL",
        )
        created_ids.append(client_meal["id"])
        assert "WEEKEND_SPEND" in [flag["rule_code"] for flag in client_meal["flags"]]
    finally:
        _delete_claims(created_ids)


def test_api_ignores_client_supplied_payable_amount() -> None:
    _require_postgres()
    client = TestClient(create_app())
    created_ids: list[int] = []
    try:
        day = unique_weekday()
        merchant = _unique_merchant("SnackBar")
        parsed = client.post(
            "/api/receipts/parse",
            json={
                "employee_id": 102,
                "raw_text": f"{merchant} - {day} - Lunch - Total INR 300.00",
            },
        )
        assert parsed.status_code == 200
        receipt_id = parsed.json()["receipt_id"]
        extracted = parsed.json()["extracted"]

        submitted = client.post(
            "/api/claims",
            json={
                "employee_id": 102,
                "receipt_id": receipt_id,
                "merchant": extracted["merchant"],
                "expense_date": day,
                "amount": "300.00",
                "payable_amount": "999.00",
                "category": "FOOD",
                "no_of_people": 1,
            },
        )
        assert submitted.status_code == 201
        body = submitted.json()
        created_ids.append(body["id"])
        assert body["claimed_amount"] == "300.00"
        assert body["payable_amount"] == "250.00"
    finally:
        _delete_claims(created_ids)
