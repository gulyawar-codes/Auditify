from fastapi import APIRouter, Depends, Query

from app.api.deps import get_current_user, get_notification_service
from app.models.employee import Employee
from app.services.notification_service import NotificationService

router = APIRouter(prefix="/api/notifications", tags=["notifications"])


@router.get("")
def list_notifications(
    limit: int = Query(20, ge=1, le=50),
    current_user: Employee = Depends(get_current_user),
    service: NotificationService = Depends(get_notification_service),
) -> list[dict[str, object]]:
    return service.list_notifications(current_user, limit=limit)
