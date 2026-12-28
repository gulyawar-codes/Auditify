from fastapi import HTTPException, status
from sqlalchemy.exc import SQLAlchemyError

from app.domain.enums import Role
from app.domain.roles import has_role
from app.models.employee import Employee
from app.repositories.notification_repository import NotificationRepository


class NotificationService:
    def __init__(self, notification_repo: NotificationRepository) -> None:
        self.notification_repo = notification_repo

    def list_notifications(self, user: Employee, limit: int = 20) -> list[dict[str, object]]:
        if limit < 1 or limit > 50:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="limit must be between 1 and 50",
            )
        try:
            rows = self.notification_repo.list_visible_events(
                user_id=user.id,
                is_finance=has_role(user, Role.FINANCE),
                limit=limit,
            )
        except SQLAlchemyError as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Database error",
            ) from exc
        return [self._to_notification(user, row) for row in rows]

    def _to_notification(self, user: Employee, row: dict[str, object]) -> dict[str, object]:
        claim_id = int(row["claim_id"])
        claim_status = str(row["status"])
        claimant_name = str(row["claimant_name"])
        is_report = row["manager_id"] == user.id and row["employee_id"] != user.id
        if claim_status == "AUTO_APPROVED" and is_report:
            message = f"Claim #{claim_id} from {claimant_name} was auto-approved"
        elif claim_status == "AUTO_APPROVED":
            message = f"Claim #{claim_id} was auto-approved"
        elif claim_status == "FLAGGED_FOR_AUDIT":
            message = f"Claim #{claim_id} is waiting for manager review"
        elif claim_status == "MANAGER_APPROVED":
            message = f"Claim #{claim_id} was approved by the manager"
        elif claim_status == "PENDING_FINANCE":
            message = f"Claim #{claim_id} is waiting for Finance review"
        elif claim_status == "FINANCE_APPROVED":
            message = f"Claim #{claim_id} was approved by Finance"
        elif claim_status == "REJECTED":
            message = f"Claim #{claim_id} was rejected"
        else:
            message = f"Claim #{claim_id} is now {claim_status}"
        return {
            "id": int(row["id"]),
            "claim_id": claim_id,
            "merchant": str(row["merchant"]),
            "status": claim_status,
            "current_status": str(row.get("current_status") or claim_status),
            "message": message,
            "actor_name": str(row["actor_name"]),
            "timestamp": row["timestamp"],
        }
