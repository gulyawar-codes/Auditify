from fastapi import APIRouter, Depends, Query

from app.api.deps import get_current_user, get_policy_service
from app.models.employee import Employee
from app.schemas.policy import (
    PolicyLimitChangeResponse,
    PolicyLimitResponse,
    PolicyLimitUpdateRequest,
)
from app.services.policy_service import PolicyService

router = APIRouter(prefix="/api/policy-limits", tags=["policy"])


@router.get("", response_model=list[PolicyLimitResponse])
def list_policy_limits(
    current_user: Employee = Depends(get_current_user),
    service: PolicyService = Depends(get_policy_service),
) -> list[PolicyLimitResponse]:
    return service.list_policies(current_user.id)


@router.get("/changes", response_model=list[PolicyLimitChangeResponse])
def list_policy_limit_changes(
    limit: int = Query(50, ge=1, le=100),
    current_user: Employee = Depends(get_current_user),
    service: PolicyService = Depends(get_policy_service),
) -> list[PolicyLimitChangeResponse]:
    return service.list_changes(current_user.id, limit=limit)


@router.patch(
    "/{policy_id}",
    response_model=PolicyLimitResponse,
    responses={
        401: {"description": "Missing or invalid token"},
        403: {"description": "Only a manager can edit policy limits"},
        404: {"description": "Policy limit or manager not found"},
        409: {"description": "Policy limit changed concurrently"},
        422: {"description": "Validation error"},
    },
)
def update_policy_limit(
    policy_id: int,
    payload: PolicyLimitUpdateRequest,
    current_user: Employee = Depends(get_current_user),
    service: PolicyService = Depends(get_policy_service),
) -> PolicyLimitResponse:
    payload.manager_id = current_user.id
    return service.update_policy(policy_id, payload)
