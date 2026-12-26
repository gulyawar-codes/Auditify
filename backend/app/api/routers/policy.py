from fastapi import APIRouter, Depends, Query

from app.api.deps import get_policy_service
from app.schemas.policy import (
    PolicyLimitChangeResponse,
    PolicyLimitResponse,
    PolicyLimitUpdateRequest,
)
from app.services.policy_service import PolicyService

router = APIRouter(prefix="/api/policy-limits", tags=["policy"])


@router.get("", response_model=list[PolicyLimitResponse])
def list_policy_limits(
    viewer_id: int = Query(...),
    service: PolicyService = Depends(get_policy_service),
) -> list[PolicyLimitResponse]:
    return service.list_policies(viewer_id)


@router.get("/changes", response_model=list[PolicyLimitChangeResponse])
def list_policy_limit_changes(
    viewer_id: int = Query(...),
    limit: int = Query(50, ge=1, le=100),
    service: PolicyService = Depends(get_policy_service),
) -> list[PolicyLimitChangeResponse]:
    return service.list_changes(viewer_id, limit=limit)


@router.patch(
    "/{policy_id}",
    response_model=PolicyLimitResponse,
    responses={
        403: {"description": "Only a manager can edit policy limits"},
        404: {"description": "Policy limit or manager not found"},
        409: {"description": "Policy limit changed concurrently"},
        422: {"description": "Validation error"},
    },
)
def update_policy_limit(
    policy_id: int,
    payload: PolicyLimitUpdateRequest,
    service: PolicyService = Depends(get_policy_service),
) -> PolicyLimitResponse:
    return service.update_policy(policy_id, payload)
