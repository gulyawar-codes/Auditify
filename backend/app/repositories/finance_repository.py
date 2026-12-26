from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.enums import ClaimStatus
from app.models.expense_claim import ExpenseClaim


class FinanceRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def list_pending_queue(self) -> list[ExpenseClaim]:
        stmt = (
            select(ExpenseClaim)
            .where(ExpenseClaim.status == ClaimStatus.PENDING_FINANCE)
            .order_by(ExpenseClaim.created_at.asc(), ExpenseClaim.id.asc())
        )
        return list(self.session.scalars(stmt).all())
