from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from fastapi import HTTPException, status

from app.domain.enums import Grade, Role
from app.domain.roles import has_role

IST = timezone(timedelta(hours=5, minutes=30))
LATE_AFTER_DAYS = 30
MAX_CLAIM_AGE_DAYS = 60
AUTO_APPROVAL_LIMIT = Decimal("1000.00")
FINANCE_REVIEW_THRESHOLD = Decimal("5000.00")
UNLIMITED_CAP_GRADES: frozenset[str] = frozenset({Grade.DIRECTOR.value})


def is_uncapped_grade(grade: str | None) -> bool:
    if not grade:
        return False
    return str(grade).strip().upper() in UNLIMITED_CAP_GRADES


def is_manager_approval_exempt(employee: object) -> bool:
    return (
        has_role(employee, Role.MD)
        and getattr(employee, "manager_id", None) is None
    )


def today_ist() -> date:
    return datetime.now(IST).date()


def validate_submission_date(expense_date: date, today: date | None = None) -> None:
    effective_today = today if today is not None else today_ist()
    age_days = (effective_today - expense_date).days
    if age_days < 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Expense date cannot be in the future",
        )
    if age_days > MAX_CLAIM_AGE_DAYS:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Expense date is more than {MAX_CLAIM_AGE_DAYS} days old",
        )
