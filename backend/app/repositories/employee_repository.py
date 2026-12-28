from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models.employee import Employee
from app.models.employee_role import EmployeeRole
from app.models.expense_claim import ExpenseClaim


class EmployeeRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def _with_roles(self, stmt):
        return stmt.options(
            selectinload(Employee.role_links).selectinload(EmployeeRole.role),
            selectinload(Employee.manager),
        )

    def get_by_id(self, employee_id: int) -> Employee | None:
        stmt = self._with_roles(select(Employee).where(Employee.id == employee_id))
        return self.session.scalars(stmt).first()

    def get_by_email(self, email: str) -> Employee | None:
        normalized = email.strip().lower()
        if not normalized:
            return None
        stmt = self._with_roles(
            select(Employee).where(func.lower(Employee.email) == normalized)
        )
        return self.session.scalars(stmt).first()

    def get_by_code(self, employee_code: str) -> Employee | None:
        stmt = self._with_roles(
            select(Employee).where(Employee.employee_code == employee_code.strip())
        )
        return self.session.scalars(stmt).first()

    def list_all(self) -> list[Employee]:
        stmt = self._with_roles(select(Employee).order_by(Employee.id))
        return list(self.session.scalars(stmt).all())

    def has_reports(self, employee_id: int) -> bool:
        stmt = select(Employee.id).where(Employee.manager_id == employee_id).limit(1)
        return self.session.scalars(stmt).first() is not None

    def list_report_ids(self, manager_id: int) -> list[int]:
        stmt = select(Employee.id).where(Employee.manager_id == manager_id)
        return list(self.session.scalars(stmt).all())

    def list_reports(self, manager_id: int) -> list[Employee]:
        stmt = self._with_roles(
            select(Employee)
            .where(Employee.manager_id == manager_id)
            .order_by(Employee.name, Employee.id)
        )
        return list(self.session.scalars(stmt).all())

    def get_by_ids(self, employee_ids: set[int] | list[int]) -> dict[int, Employee]:
        unique_ids = list(set(employee_ids))
        if not unique_ids:
            return {}
        stmt = select(Employee).where(Employee.id.in_(unique_ids))
        return {row.id: row for row in self.session.scalars(stmt).all()}

    def count_pending_claims_by_employee(
        self, employee_ids: set[int] | list[int]
    ) -> dict[int, int]:
        unique_ids = list(set(employee_ids))
        if not unique_ids:
            return {}
        stmt = (
            select(ExpenseClaim.employee_id, func.count(ExpenseClaim.id))
            .where(
                ExpenseClaim.employee_id.in_(unique_ids),
                ExpenseClaim.status.in_(
                    ("SUBMITTED", "FLAGGED_FOR_AUDIT", "MANAGER_APPROVED", "PENDING_FINANCE")
                ),
            )
            .group_by(ExpenseClaim.employee_id)
        )
        return {int(emp_id): int(count) for emp_id, count in self.session.execute(stmt).all()}

    def add(self, employee: Employee) -> Employee:
        self.session.add(employee)
        self.session.flush()
        return employee
