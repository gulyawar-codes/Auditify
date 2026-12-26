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
from app.models.policy_limit import PolicyLimit
from app.models.policy_limit_change import PolicyLimitChange
from app.repositories.employee_repository import EmployeeRepository
from app.repositories.policy_repository import PolicyRepository
from app.schemas.policy import PolicyLimitUpdateRequest
from app.services.policy_service import PolicyService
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
    seed_database()


def _unique_merchant(prefix: str) -> str:
    letters = "".join(chr(ord("a") + (int(ch, 16) % 26)) for ch in uuid.uuid4().hex[:8])
    return f"{prefix}{letters}"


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


def _restore_policy(policy_id: int, max_amount: Decimal, allow_weekend: bool, change_ids: list[int]) -> None:
    session = SessionLocal()
    try:
        if change_ids:
            session.query(PolicyLimitChange).filter(PolicyLimitChange.id.in_(change_ids)).delete(
                synchronize_session=False
            )
        policy = session.get(PolicyLimit, policy_id)
        if policy is not None:
            policy.max_amount = max_amount
            policy.allow_weekend = allow_weekend
        session.commit()
    finally:
        session.close()


def test_policy_repository_has_no_change_update_or_delete() -> None:
    assert not hasattr(PolicyRepository, "update_change")
    assert not hasattr(PolicyRepository, "delete_change")


def test_policy_endpoints_access_control_and_validation() -> None:
    _require_postgres()
    client = TestClient(create_app())

    client._skip_test_auth = True
    assert client.get("/api/policy-limits").status_code == 401
    client._skip_test_auth = False
    assert client.get("/api/policy-limits", params={"viewer_id": 102}).status_code == 403
    assert client.get("/api/policy-limits", params={"viewer_id": 1}).status_code == 401
    assert client.get("/api/policy-limits", params={"viewer_id": 9999}).status_code == 401
    assert client.get("/api/policy-limits/changes", params={"viewer_id": 102}).status_code == 403
    assert client.get("/api/policy-limits/changes", params={"viewer_id": 1}).status_code == 401

    listing = client.get("/api/policy-limits", params={"viewer_id": 201})
    assert listing.status_code == 200
    rows = listing.json()
    assert len(rows) == 18
    junior_food = next(row for row in rows if row["grade"] == "JUNIOR" and row["category"] == "FOOD")

    # Employee and system actor cannot update.
    for actor_id in (102, 1):
        denied = client.patch(
            f"/api/policy-limits/{junior_food['id']}",
            json={
                "manager_id": actor_id,
                "max_amount": "300.00",
                "allow_weekend": True,
                "reason": "Unauthorized edit",
                "expected_max_amount": junior_food["max_amount"],
                "expected_allow_weekend": junior_food["allow_weekend"],
            },
        )
        assert denied.status_code in {401, 403}

    # Unknown policy returns 404.
    assert (
        client.patch(
            "/api/policy-limits/999999",
            json={
                "manager_id": 201,
                "max_amount": "300.00",
                "allow_weekend": True,
                "reason": "Missing row",
                "expected_max_amount": "250.00",
                "expected_allow_weekend": True,
            },
        ).status_code
        == 404
    )

    # Validation errors: negative, >2 decimals, too large, non-bool weekend, blank reason, extra field.
    base_payload = {
        "manager_id": 201,
        "max_amount": "300.00",
        "allow_weekend": True,
        "reason": "Valid reason",
        "expected_max_amount": junior_food["max_amount"],
        "expected_allow_weekend": junior_food["allow_weekend"],
    }
    bad_variants = [
        {**base_payload, "max_amount": "-1.00"},
        {**base_payload, "max_amount": "10.123"},
        {**base_payload, "max_amount": "10000000000.00"},
        {**base_payload, "allow_weekend": "true"},
        {**base_payload, "reason": "   "},
        {**base_payload, "grade": "SENIOR"},
    ]
    for variant in bad_variants:
        resp = client.patch(f"/api/policy-limits/{junior_food['id']}", json=variant)
        assert resp.status_code == 422


def test_manager_edits_policy_writes_history_detects_conflict_and_new_claims_use_it() -> None:
    _require_postgres()
    client = TestClient(create_app())
    rows = client.get("/api/policy-limits", params={"viewer_id": 201}).json()
    junior_food = next(row for row in rows if row["grade"] == "JUNIOR" and row["category"] == "FOOD")
    original_amount = Decimal(junior_food["max_amount"])
    original_weekend = bool(junior_food["allow_weekend"])
    policy_id = int(junior_food["id"])

    existing_changes = client.get("/api/policy-limits/changes", params={"viewer_id": 201}).json()
    before_change_ids = {entry["id"] for entry in existing_changes}
    created_claim_ids: list[int] = []
    created_change_ids: list[int] = []

    try:
        before_claim = submit_claim(
            client,
            102,
            f"{_unique_merchant('OldLimitCafe')} - {unique_weekday()} - Lunch - Total INR 280.00",
            category="FOOD",
        )
        created_claim_ids.append(before_claim["id"])
        assert before_claim["payable_amount"] == "250.00"
        assert "CATEGORY_CAP" in [flag["rule_code"] for flag in before_claim["flags"]]

        # Saving identical values succeeds without writing history.
        noop = client.patch(
            f"/api/policy-limits/{policy_id}",
            json={
                "manager_id": 201,
                "max_amount": f"{original_amount:.2f}",
                "allow_weekend": original_weekend,
                "reason": "No change",
                "expected_max_amount": f"{original_amount:.2f}",
                "expected_allow_weekend": original_weekend,
            },
        )
        assert noop.status_code == 200
        noop_changes = client.get("/api/policy-limits/changes", params={"viewer_id": 201}).json()
        assert {entry["id"] for entry in noop_changes} == before_change_ids

        # Update JUNIOR FOOD from 250.00 to 300.00.
        updated = client.patch(
            f"/api/policy-limits/{policy_id}",
            json={
                "manager_id": 201,
                "max_amount": "300.00",
                "allow_weekend": original_weekend,
                "reason": "Updated junior food allowance",
                "expected_max_amount": f"{original_amount:.2f}",
                "expected_allow_weekend": original_weekend,
            },
        )
        assert updated.status_code == 200
        assert updated.json()["max_amount"] == "300.00"

        after_changes = client.get("/api/policy-limits/changes", params={"viewer_id": 201}).json()
        created_change_ids = [
            entry["id"] for entry in after_changes if entry["id"] not in before_change_ids
        ]
        assert len(created_change_ids) == 1
        latest = after_changes[0]
        assert latest["id"] == created_change_ids[0]
        assert latest["actor_id"] == 201
        assert latest["actor_name"] == "Meera Kapoor"
        assert latest["old_max_amount"] == "250.00"
        assert latest["new_max_amount"] == "300.00"
        assert latest["reason"] == "Updated junior food allowance"

        # Stale expected values return 409.
        conflict = client.patch(
            f"/api/policy-limits/{policy_id}",
            json={
                "manager_id": 202,
                "max_amount": "350.00",
                "allow_weekend": original_weekend,
                "reason": "Stale edit",
                "expected_max_amount": f"{original_amount:.2f}",
                "expected_allow_weekend": original_weekend,
            },
        )
        assert conflict.status_code == 409

        # Reseeding preserves edited value.
        seed_database()
        reloaded = client.get("/api/policy-limits", params={"viewer_id": 201}).json()
        reloaded_food = next(row for row in reloaded if row["id"] == policy_id)
        assert reloaded_food["max_amount"] == "300.00"

        # New claim uses new limit; earlier claim snapshot is unchanged.
        after_claim = submit_claim(
            client,
            102,
            f"{_unique_merchant('NewLimitCafe')} - {unique_weekday()} - Lunch - Total INR 280.00",
            category="FOOD",
        )
        created_claim_ids.append(after_claim["id"])
        assert after_claim["payable_amount"] == "280.00"
        assert "CATEGORY_CAP" not in [flag["rule_code"] for flag in after_claim["flags"]]

        old_claim_reloaded = client.get(
            f"/api/claims/{before_claim['id']}",
            params={"viewer_id": 102},
        ).json()
        assert old_claim_reloaded["payable_amount"] == "250.00"
    finally:
        _delete_claims(created_claim_ids)
        _restore_policy(policy_id, original_amount, original_weekend, created_change_ids)


def test_history_insert_failure_rolls_back_policy_update() -> None:
    _require_postgres()
    session = SessionLocal()

    class _FailingChangeRepo(PolicyRepository):
        def add_change(self, change: PolicyLimitChange) -> PolicyLimitChange:
            raise SQLAlchemyError("history insert failed")

    try:
        policy = PolicyRepository(session).get_limit("JUNIOR", "FOOD")
        assert policy is not None
        original_amount = policy.max_amount
        original_weekend = policy.allow_weekend
        service = PolicyService(
            session=session,
            employee_repo=EmployeeRepository(session),
            policy_repo=_FailingChangeRepo(session),
        )
        with pytest.raises(Exception):
            service.update_policy(
                policy.id,
                PolicyLimitUpdateRequest(
                    manager_id=201,
                    max_amount=Decimal("400.00"),
                    allow_weekend=original_weekend,
                    reason="Should rollback",
                    expected_max_amount=original_amount,
                    expected_allow_weekend=original_weekend,
                ),
            )
        session.rollback()
        reloaded = session.get(PolicyLimit, policy.id)
        assert reloaded is not None
        assert reloaded.max_amount == original_amount
    finally:
        session.close()
