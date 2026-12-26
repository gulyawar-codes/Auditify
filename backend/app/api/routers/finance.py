from fastapi import APIRouter, Depends

from app.api.deps import get_current_user, get_finance_service
from app.models.employee import Employee
from app.schemas.claims import ClaimResponse
from app.services.finance_service import FinanceService

router = APIRouter(prefix="/api/finance", tags=["finance"])


@router.get(
    "/queue",
    response_model=list[ClaimResponse],
    responses={
        401: {"description": "Missing or invalid token"},
        403: {"description": "Viewer is not a Finance user"},
        404: {"description": "Viewer not found"},
        500: {"description": "Database error"},
    },
)
def get_finance_queue(
    current_user: Employee = Depends(get_current_user),
    service: FinanceService = Depends(get_finance_service),
) -> list[ClaimResponse]:
    return service.list_queue(current_user.id)
