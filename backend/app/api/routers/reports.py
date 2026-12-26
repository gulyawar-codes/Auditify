from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response

from app.api.deps import get_current_user, get_report_export_service, get_report_service
from app.models.employee import Employee
from app.schemas.reports import MonthlySpendResponse, TopFlagsResponse
from app.services.report_export_service import ReportExportService
from app.services.report_service import ReportService

router = APIRouter(prefix="/api/reports", tags=["reports"])


def _require_format(export_format: str | None) -> str:
    if export_format is None or export_format.strip() == "":
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="format is required",
        )
    return export_format


def _download_response(content: bytes, media_type: str, filename: str) -> Response:
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get(
    "/monthly-spend",
    response_model=MonthlySpendResponse,
    responses={
        401: {"description": "Missing or invalid token"},
        403: {"description": "Viewer is not a manager or Finance user"},
        404: {"description": "Viewer not found"},
        422: {"description": "Invalid month"},
        500: {"description": "Database error"},
    },
)
def get_monthly_spend(
    month: str | None = Query(default=None),
    current_user: Employee = Depends(get_current_user),
    service: ReportService = Depends(get_report_service),
) -> MonthlySpendResponse:
    return service.monthly_spend(current_user.id, month)


@router.get(
    "/top-flags",
    response_model=TopFlagsResponse,
    responses={
        401: {"description": "Missing or invalid token"},
        403: {"description": "Viewer is not a manager or Finance user"},
        404: {"description": "Viewer not found"},
        500: {"description": "Database error"},
    },
)
def get_top_flags(
    current_user: Employee = Depends(get_current_user),
    service: ReportService = Depends(get_report_service),
) -> TopFlagsResponse:
    return service.top_flags(current_user.id)


@router.get(
    "/monthly-spend/export",
    responses={
        401: {"description": "Missing or invalid token"},
        403: {"description": "Viewer is not a manager or Finance user"},
        404: {"description": "Viewer not found"},
        422: {"description": "Missing format, invalid format, or invalid month"},
        500: {"description": "Database error"},
    },
)
def export_monthly_spend(
    format: str | None = Query(default=None),
    month: str | None = Query(default=None),
    current_user: Employee = Depends(get_current_user),
    service: ReportService = Depends(get_report_service),
    export_service: ReportExportService = Depends(get_report_export_service),
) -> Response:
    payload = service.monthly_spend(current_user.id, month)
    content, media_type, filename = export_service.export_monthly_spend(
        payload.rows,
        _require_format(format),
    )
    return _download_response(content, media_type, filename)


@router.get(
    "/top-flags/export",
    responses={
        401: {"description": "Missing or invalid token"},
        403: {"description": "Viewer is not a manager or Finance user"},
        404: {"description": "Viewer not found"},
        422: {"description": "Missing format or invalid format"},
        500: {"description": "Database error"},
    },
)
def export_top_flags(
    format: str | None = Query(default=None),
    current_user: Employee = Depends(get_current_user),
    service: ReportService = Depends(get_report_service),
    export_service: ReportExportService = Depends(get_report_export_service),
) -> Response:
    payload = service.top_flags(current_user.id)
    content, media_type, filename = export_service.export_top_flags(
        payload,
        _require_format(format),
    )
    return _download_response(content, media_type, filename)


@router.get(
    "/claims/export",
    responses={
        401: {"description": "Missing or invalid token"},
        403: {"description": "Viewer is not a manager or Finance user"},
        404: {"description": "Viewer not found"},
        422: {"description": "Missing format or invalid format"},
        500: {"description": "Database error"},
    },
)
def export_claim_register(
    format: str | None = Query(default=None),
    current_user: Employee = Depends(get_current_user),
    service: ReportService = Depends(get_report_service),
    export_service: ReportExportService = Depends(get_report_export_service),
) -> Response:
    rows = service.claim_register(current_user.id)
    content, media_type, filename = export_service.export_claim_register(
        rows,
        _require_format(format),
    )
    return _download_response(content, media_type, filename)
