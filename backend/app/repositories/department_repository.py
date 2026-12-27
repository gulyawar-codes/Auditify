from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.department import Department


class DepartmentRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get_by_id(self, department_id: int) -> Department | None:
        return self.session.get(Department, department_id)

    def get_by_name(self, name: str) -> Department | None:
        stmt = select(Department).where(func.lower(Department.name) == name.strip().lower())
        return self.session.scalars(stmt).first()

    def list_all(self) -> list[Department]:
        stmt = select(Department).order_by(Department.id)
        return list(self.session.scalars(stmt).all())
