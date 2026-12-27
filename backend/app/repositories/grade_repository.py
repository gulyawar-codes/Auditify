from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.grade import Grade


class GradeRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get_by_id(self, grade_id: int) -> Grade | None:
        return self.session.get(Grade, grade_id)

    def get_by_code(self, code: str) -> Grade | None:
        stmt = select(Grade).where(Grade.code == code.strip().upper())
        return self.session.scalars(stmt).first()

    def list_all(self) -> list[Grade]:
        stmt = select(Grade).order_by(Grade.id)
        return list(self.session.scalars(stmt).all())
