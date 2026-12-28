from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.role import Role


class RoleRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get_by_id(self, role_id: int) -> Role | None:
        return self.session.get(Role, role_id)

    def get_by_code(self, code: str) -> Role | None:
        stmt = select(Role).where(Role.code == code.strip().upper())
        return self.session.scalars(stmt).first()

    def list_all(self) -> list[Role]:
        stmt = select(Role).order_by(Role.id)
        return list(self.session.scalars(stmt).all())
