from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.domain.enums import ClaimStatus, Role, Severity
from app.domain.reimbursement_policy import is_manager_approval_exempt, is_uncapped_grade
from app.rules.base import RuleViolation
from app.rules.category_cap import CategoryCapRule
from app.rules.context import RuleContext
from app.services.expense_audit_service import _decision_audit_note, auto_decision_status
from app.services.finance_service import FinanceService
from app.services.reimbursement import calculate_reimbursement
from app.workflow.claim_state_machine import ClaimStateMachine


def _emp(emp_id: int, roles: list[str], manager_id: int | None):
    return SimpleNamespace(id=emp_id, roles=roles, manager_id=manager_id)


def test_is_uncapped_grade() -> None:
    assert is_uncapped_grade("DIRECTOR") is True
    assert is_uncapped_grade("director") is True
    assert is_uncapped_grade("MANAGER") is False
    assert is_uncapped_grade("SENIOR") is False
    assert is_uncapped_grade("JUNIOR") is False
    assert is_uncapped_grade(None) is False


def test_is_manager_approval_exempt() -> None:
    assert is_manager_approval_exempt(_emp(401, [Role.EMPLOYEE.value, Role.MD.value], None)) is True
    assert is_manager_approval_exempt(_emp(402, [Role.EMPLOYEE.value, Role.MD.value], 401)) is False
    assert is_manager_approval_exempt(_emp(101, [Role.EMPLOYEE.value], None)) is False


def test_director_category_cap_and_reimbursement_uncapped() -> None:
    rule = CategoryCapRule()
    ctx = RuleContext(
        employee_id=401,
        grade="DIRECTOR",
        merchant="Taj Hotel",
        expense_date=date(2026, 12, 1),
        amount=Decimal("250000.00"),
        category="CLIENT_MEAL",
        raw_text="Taj Hotel 250000",
        receipt_hash="abc",
        claim_id=1,
        no_of_people=1,
        get_limit=lambda g, c: SimpleNamespace(max_amount=Decimal("15000.00")),
    )
    assert rule.evaluate(ctx) is None

    # Even with no policy row, DIRECTOR is uncapped.
    ctx_missing = RuleContext(
        employee_id=401,
        grade="DIRECTOR",
        merchant="Taj Hotel",
        expense_date=date(2026, 12, 1),
        amount=Decimal("50000.00"),
        category="FOOD",
        raw_text="Taj Hotel 50000",
        receipt_hash="def",
        claim_id=2,
        no_of_people=1,
        get_limit=lambda g, c: None,
    )
    assert rule.evaluate(ctx_missing) is None

    payable, reason = calculate_reimbursement(
        amount=Decimal("250000.00"),
        no_of_people=1,
        grade="DIRECTOR",
        category="CLIENT_MEAL",
        policy_limit=SimpleNamespace(max_amount=Decimal("15000.00")),
    )
    assert payable == Decimal("250000.00")
    assert "No expenditure cap" in reason


def test_state_machine_allows_submitted_to_pending_finance() -> None:
    sm = ClaimStateMachine()
    assert sm.can_transition(ClaimStatus.SUBMITTED, ClaimStatus.PENDING_FINANCE) is True


def test_md_auto_decision_routing_and_notes() -> None:
    day = date(2026, 12, 10)
    # Clean high-value MD claim -> AUTO_APPROVED
    clean_status = auto_decision_status(
        0,
        amount=Decimal("25000.00"),
        parse_status="PARSED",
        violations=[],
        parsed_amount=Decimal("25000.00"),
        parsed_expense_date=day,
        expense_date=day,
        manager_exempt=True,
    )
    assert clean_status == ClaimStatus.AUTO_APPROVED
    assert "exempt from manager approval" in _decision_audit_note(
        clean_status,
        score=0,
        amount=Decimal("25000.00"),
        parse_status="PARSED",
        violations=[],
        parsed_amount=Decimal("25000.00"),
        parsed_expense_date=day,
        expense_date=day,
        manager_exempt=True,
    )

    # Flagged MD claim -> PENDING_FINANCE
    dup_flag = [RuleViolation("DUPLICATE_CLAIM", Severity.HIGH, "Duplicate receipt")]
    flagged_status = auto_decision_status(
        50,
        amount=Decimal("800.00"),
        parse_status="PARSED",
        violations=dup_flag,
        parsed_amount=Decimal("800.00"),
        parsed_expense_date=day,
        expense_date=day,
        manager_exempt=True,
    )
    assert flagged_status == ClaimStatus.PENDING_FINANCE
    assert "Sent directly to Finance" in _decision_audit_note(
        flagged_status,
        score=50,
        amount=Decimal("800.00"),
        parse_status="PARSED",
        violations=dup_flag,
        parsed_amount=Decimal("800.00"),
        parsed_expense_date=day,
        expense_date=day,
        manager_exempt=True,
    )

    # Unverified receipt MD claim -> PENDING_FINANCE
    unverified_status = auto_decision_status(
        0,
        amount=Decimal("500.00"),
        parse_status="FAILED",
        violations=[],
        parsed_amount=None,
        parsed_expense_date=None,
        expense_date=day,
        manager_exempt=True,
    )
    assert unverified_status == ClaimStatus.PENDING_FINANCE
    assert "not successfully verified" in _decision_audit_note(
        unverified_status,
        score=0,
        amount=Decimal("500.00"),
        parse_status="FAILED",
        violations=[],
        parsed_amount=None,
        parsed_expense_date=None,
        expense_date=day,
        manager_exempt=True,
    )

    # Non-MD clean claim over auto-approval limit still goes to FLAGGED_FOR_AUDIT
    non_md_status = auto_decision_status(
        0,
        amount=Decimal("2500.00"),
        parse_status="PARSED",
        violations=[],
        parsed_amount=Decimal("2500.00"),
        parsed_expense_date=day,
        expense_date=day,
        manager_exempt=False,
    )
    assert non_md_status == ClaimStatus.FLAGGED_FOR_AUDIT


def _make_finance_service(employees: dict[int, object], claim: object) -> FinanceService:
    class _Session:
        def commit(self): pass
        def rollback(self): pass
        def refresh(self, obj): pass

    class _EmpRepo:
        def get_by_id(self, emp_id: int):
            return employees.get(emp_id)

    class _ExpRepo:
        def get_by_id_for_update(self, claim_id: int):
            return claim if claim.id == claim_id else None

    class _LogRepo:
        def __init__(self):
            self.rows = []
        def add(self, row):
            self.rows.append(row)

    class _Serializer:
        def _to_response(self, c):
            return SimpleNamespace(id=c.id, status=c.status)

    return FinanceService(
        session=_Session(),
        employee_repo=_EmpRepo(),
        expense_repo=_ExpRepo(),
        finance_repo=SimpleNamespace(),
        audit_flag_repo=SimpleNamespace(),
        audit_log_repo=_LogRepo(),
        claim_serializer=_Serializer(),
    )


def test_finance_review_allows_exempt_md_without_manager_approval() -> None:
    employees = {
        301: _emp(301, [Role.EMPLOYEE.value, Role.FINANCE.value], 201),
        401: _emp(401, [Role.EMPLOYEE.value, Role.MD.value], None),
        101: _emp(101, [Role.EMPLOYEE.value], 202),
    }

    md_claim = SimpleNamespace(
        id=900,
        employee_id=401,
        manager_approved_by=None,
        status=ClaimStatus.PENDING_FINANCE,
    )
    svc = _make_finance_service(employees, md_claim)
    res = svc.review_claim(
        900,
        SimpleNamespace(finance_id=301, decision="APPROVE", note="Verified receipt"),
    )
    assert res.status == ClaimStatus.FINANCE_APPROVED

    non_md_claim = SimpleNamespace(
        id=901,
        employee_id=101,
        manager_approved_by=None,
        status=ClaimStatus.PENDING_FINANCE,
    )
    svc2 = _make_finance_service(employees, non_md_claim)
    with pytest.raises(HTTPException) as exc:
        svc2.review_claim(
            901,
            SimpleNamespace(finance_id=301, decision="APPROVE", note="Attempting bypass"),
        )
    assert exc.value.status_code == 409
