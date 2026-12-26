from app.domain.enums import Severity
from app.domain.reimbursement_policy import (
    LATE_AFTER_DAYS,
    MAX_CLAIM_AGE_DAYS,
    today_ist,
)
from app.rules.base import BasePolicyRule, RuleViolation, violation
from app.rules.context import RuleContext


class LateSubmissionRule(BasePolicyRule):
    code = "LATE_SUBMISSION"

    def evaluate(self, context: RuleContext) -> RuleViolation | None:
        submission_date = (
            context.submission_date if context.submission_date is not None else today_ist()
        )
        age_days = (submission_date - context.expense_date).days
        if LATE_AFTER_DAYS < age_days <= MAX_CLAIM_AGE_DAYS:
            return violation(
                self.code,
                Severity.LOW,
                (
                    f"Claim submitted {age_days} days after the expense date. "
                    f"Claims older than {LATE_AFTER_DAYS} days are late."
                ),
            )
        return None
