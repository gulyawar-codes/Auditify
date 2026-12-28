from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import ValidationError

from app.api.deps import get_current_user, get_expense_audit_service, get_finance_service
from app.models.employee import Employee
from app.schemas.claims import (
    AuditLogEntryResponse,
    ClaimCreateHybrid,
    ClaimDetailResponse,
    ClaimResponse,
    ReviewRequest,
)
from app.schemas.finance import FinanceReviewRequest
from app.services.expense_audit_service import ExpenseAuditService
from app.services.finance_service import FinanceService

router = APIRouter(prefix="/api/claims", tags=["claims"])

CLAIMS_OPENAPI_EXTRA = {
    "requestBody": {
        "required": True,
        "content": {
            "application/json": {
                "schema": ClaimCreateHybrid.model_json_schema(),
                "example": {
                    "receipt_id": 41,
                    "merchant": "Uber",
                    "expense_date": "2026-12-05",
                    "amount": "1850.00",
                    "category": "CAB_FUEL",
                    "no_of_people": 1,
                    "description": "Airport drop",
                },
            }
        },
    }
}


@router.post(
    "",
    response_model=ClaimResponse,
    status_code=status.HTTP_201_CREATED,
    openapi_extra=CLAIMS_OPENAPI_EXTRA,
    responses={
        401: {"description": "Missing or invalid token"},
        404: {"description": "Employee not found"},
        422: {"description": "Validation error"},
        500: {"description": "Database error"},
    },
)
async def submit_claim(
    request: Request,
    current_user: Employee = Depends(get_current_user),
    service: ExpenseAuditService = Depends(get_expense_audit_service),
) -> ClaimResponse:
    content_type = (request.headers.get("content-type") or "").lower()
    if "application/json" not in content_type:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Content-Type must be application/json",
        )
    try:
        payload = ClaimCreateHybrid.model_validate(await request.json())
    except ValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Invalid claim payload",
        ) from exc
    payload.employee_id = current_user.id
    return service.submit_hybrid(payload)


@router.get(
    "",
    response_model=list[ClaimResponse],
    responses={
        401: {"description": "Missing or invalid token"},
        403: {"description": "Viewer is not allowed to list these claims"},
        404: {"description": "Viewer or employee not found"},
        422: {"description": "Missing filters or unknown status"},
        500: {"description": "Database error"},
    },
)
def list_claims(
    employee_id: int | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    current_user: Employee = Depends(get_current_user),
    service: ExpenseAuditService = Depends(get_expense_audit_service),
) -> list[ClaimResponse]:
    return service.list_claims(current_user.id, employee_id, status_filter)


@router.get(
    "/{claim_id}/audit-log",
    response_model=list[AuditLogEntryResponse],
    responses={
        401: {"description": "Missing or invalid token"},
        403: {"description": "Viewer cannot read this claim history"},
        404: {"description": "Claim or viewer not found"},
        500: {"description": "Database error"},
    },
)
def get_claim_audit_log(
    claim_id: int,
    current_user: Employee = Depends(get_current_user),
    service: ExpenseAuditService = Depends(get_expense_audit_service),
) -> list[AuditLogEntryResponse]:
    return service.get_audit_log(claim_id, current_user.id)


@router.patch(
    "/{claim_id}/review",
    response_model=ClaimResponse,
    responses={
        401: {"description": "Missing or invalid token"},
        403: {"description": "Actor is not a manager, is the system actor, or is reviewing own claim"},
        404: {"description": "Claim or manager not found"},
        409: {"description": "Claim is not awaiting review"},
        422: {"description": "Missing note, blank note, or invalid decision"},
        500: {"description": "Database error"},
    },
)
def review_claim(
    claim_id: int,
    payload: ReviewRequest,
    current_user: Employee = Depends(get_current_user),
    service: ExpenseAuditService = Depends(get_expense_audit_service),
) -> ClaimResponse:
    return service.review_claim(claim_id, payload, manager_id=current_user.id)


@router.patch(
    "/{claim_id}/finance-review",
    response_model=ClaimResponse,
    responses={
        401: {"description": "Missing or invalid token"},
        403: {"description": "Actor is not Finance, is the claimant, or approved the claim as manager"},
        404: {"description": "Claim or Finance user not found"},
        409: {"description": "Claim is not awaiting Finance review"},
        422: {"description": "Missing note, blank note, or invalid decision"},
        500: {"description": "Database error"},
    },
)
def finance_review_claim(
    claim_id: int,
    payload: FinanceReviewRequest,
    current_user: Employee = Depends(get_current_user),
    service: FinanceService = Depends(get_finance_service),
) -> ClaimResponse:
    payload.finance_id = current_user.id
    return service.review_claim(claim_id, payload)


@router.get(
    "/{claim_id}",
    response_model=ClaimDetailResponse,
    responses={
        401: {"description": "Missing or invalid token"},
        403: {"description": "Viewer cannot read this claim"},
        404: {"description": "Claim or viewer not found"},
        500: {"description": "Database error"},
    },
)
def get_claim(
    claim_id: int,
    current_user: Employee = Depends(get_current_user),
    service: ExpenseAuditService = Depends(get_expense_audit_service),
) -> ClaimDetailResponse:
    return service.get_claim(claim_id, current_user.id)
