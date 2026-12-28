from decimal import Decimal

from app.domain.enums import Severity
from app.domain.reimbursement_policy import is_uncapped_grade
from app.rules.base import BasePolicyRule, RuleViolation, violation
from app.rules.context import RuleContext


class CategoryCapRule(BasePolicyRule):
    code = "CATEGORY_CAP"

    def evaluate(self, context: RuleContext) -> RuleViolation | None:
        if is_uncapped_grade(context.grade):
            return None
        if context.get_limit is None:
            return None

        limit = context.get_limit(context.grade, context.category)
        if limit is None:
            return violation(
                self.code,
                Severity.HIGH,
                f"No policy limit configured for {context.grade} {context.category}",
            )

        people = context.no_of_people if context.no_of_people and context.no_of_people > 0 else 1
        per_person_limit = Decimal(str(limit.max_amount))
        allowed_total = per_person_limit * Decimal(people)
        if context.amount > allowed_total:
            person_label = "person" if people == 1 else "people"
            return violation(
                self.code,
                Severity.MEDIUM,
                (
                    f"Claimed amount {context.amount:.2f} for {people} {person_label} exceeds "
                    f"{context.grade} {context.category} cap of {allowed_total:.2f} "
                    f"({per_person_limit:.2f} per person)"
                ),
            )
        return None
