from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.employee import Employee
from app.models.policy_limit import PolicyLimit
from app.models.policy_limit_change import PolicyLimitChange


class PolicyRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get_limit(self, grade: str, category: str) -> PolicyLimit | None:
        stmt = select(PolicyLimit).where(
            PolicyLimit.grade == grade,
            PolicyLimit.category == category,
        )
        return self.session.scalars(stmt).first()

    def list_all(self) -> list[PolicyLimit]:
        stmt = select(PolicyLimit).order_by(PolicyLimit.grade, PolicyLimit.category)
        return list(self.session.scalars(stmt).all())

    def get_by_id_for_update(self, policy_id: int) -> PolicyLimit | None:
        stmt = (
            select(PolicyLimit)
            .where(PolicyLimit.id == policy_id)
            .with_for_update()
        )
        return self.session.scalars(stmt).first()

    def add_change(self, change: PolicyLimitChange) -> PolicyLimitChange:
        self.session.add(change)
        self.session.flush()
        return change

    def list_changes(
        self,
        limit: int = 50,
    ) -> list[tuple[PolicyLimitChange, PolicyLimit, Employee]]:
        stmt = (
            select(PolicyLimitChange, PolicyLimit, Employee)
            .join(PolicyLimit, PolicyLimit.id == PolicyLimitChange.policy_limit_id)
            .join(Employee, Employee.id == PolicyLimitChange.actor_id)
            .order_by(PolicyLimitChange.created_at.desc(), PolicyLimitChange.id.desc())
            .limit(limit)
        )
        return list(self.session.execute(stmt).all())
