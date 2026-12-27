from sqlalchemy import text
from sqlalchemy.orm import Session


class NotificationRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def list_visible_events(
        self,
        *,
        user_id: int,
        is_finance: bool,
        limit: int,
    ) -> list[dict[str, object]]:
        rows = self.session.execute(
            text(
                """
                SELECT
                  log.id,
                  claim.id AS claim_id,
                  claim.merchant,
                  log.to_status AS status,
                  log.from_status,
                  actor.name AS actor_name,
                  claimant.name AS claimant_name,
                  claim.employee_id,
                  claimant.manager_id,
                  log.timestamp
                FROM claim_audit_log log
                JOIN expense_claims claim ON claim.id = log.claim_id
                JOIN employees actor ON actor.id = log.actor_id
                JOIN employees claimant ON claimant.id = claim.employee_id
                WHERE log.to_status <> 'SUBMITTED'
                  AND (
                    claim.employee_id = :user_id
                    OR claimant.manager_id = :user_id
                    OR (
                      CAST(:is_finance AS BOOLEAN)
                      AND (
                        log.to_status IN ('PENDING_FINANCE', 'FINANCE_APPROVED')
                        OR (
                          log.from_status = 'PENDING_FINANCE'
                          AND log.to_status = 'REJECTED'
                        )
                      )
                    )
                  )
                ORDER BY log.timestamp DESC, log.id DESC
                LIMIT :limit
                """
            ),
            {"user_id": user_id, "is_finance": is_finance, "limit": limit},
        ).mappings()
        return [dict(row) for row in rows]
