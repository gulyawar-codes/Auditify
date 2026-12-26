from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.claim_audit_log import ClaimAuditLog


class AuditLogRepository:
    """Insert-only repository for claim audit history."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def add(self, entry: ClaimAuditLog) -> ClaimAuditLog:
        self.session.add(entry)
        self.session.flush()
        return entry

    def list_by_claim(self, claim_id: int) -> list[ClaimAuditLog]:
        stmt = (
            select(ClaimAuditLog)
            .where(ClaimAuditLog.claim_id == claim_id)
            .order_by(ClaimAuditLog.timestamp.asc(), ClaimAuditLog.id.asc())
        )
        return list(self.session.scalars(stmt).all())

    def has_transition(self, claim_id: int, from_status: str, to_status: str) -> bool:
        stmt = (
            select(ClaimAuditLog.id)
            .where(
                ClaimAuditLog.claim_id == claim_id,
                ClaimAuditLog.from_status == from_status,
                ClaimAuditLog.to_status == to_status,
            )
            .limit(1)
        )
        return self.session.scalars(stmt).first() is not None
