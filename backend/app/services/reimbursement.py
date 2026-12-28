from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from app.domain.reimbursement_policy import is_uncapped_grade

AMOUNT_QUANTUM = Decimal("0.01")


def calculate_reimbursement(
    *,
    amount: Decimal,
    no_of_people: int,
    grade: str,
    category: str,
    policy_limit: Any | None,
) -> tuple[Decimal, str]:
    claimed = Decimal(str(amount)).quantize(AMOUNT_QUANTUM, rounding=ROUND_HALF_UP)
    people = no_of_people if no_of_people and no_of_people > 0 else 1

    if is_uncapped_grade(grade):
        return (
            claimed,
            f"No expenditure cap for {grade}.",
        )

    if policy_limit is None:
        return (
            Decimal("0.00"),
            f"No policy limit configured for {grade} {category}.",
        )

    per_person_limit = Decimal(str(policy_limit.max_amount)).quantize(
        AMOUNT_QUANTUM,
        rounding=ROUND_HALF_UP,
    )
    allowed_total = (per_person_limit * Decimal(people)).quantize(
        AMOUNT_QUANTUM,
        rounding=ROUND_HALF_UP,
    )

    if claimed <= allowed_total:
        return (
            claimed,
            f"Within the INR {per_person_limit:.2f} per person {category} limit.",
        )

    person_label = "person" if people == 1 else "people"
    return (
        allowed_total,
        (
            f"Limited to INR {per_person_limit:.2f} per person "
            f"for {people} {person_label} (INR {allowed_total:.2f})."
        ),
    )
