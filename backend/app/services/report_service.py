import re

from fastapi import HTTPException, status
from sqlalchemy.exc import SQLAlchemyError

from app.core.exceptions import not_found_exception
from app.domain.enums import Role
from app.domain.roles import has_role
from app.models.employee import Employee
from app.repositories.employee_repository import EmployeeRepository
from app.repositories.report_repository import ReportRepository
from app.schemas.reports import MonthlySpendResponse, TopFlagsResponse

MONTH_PATTERN = re.compile(r"^\d{4}-\d{2}$")


class ReportService:
    """Read-only manager and Finance reports. Never updates claims, flags, or audit rows."""

    def __init__(
        self,
        employee_repo: EmployeeRepository,
        report_repo: ReportRepository,
    ) -> None:
        self.employee_repo = employee_repo
        self.report_repo = report_repo

    def require_report_viewer(self, viewer_id: int) -> Employee:
        try:
            viewer = self.employee_repo.get_by_id(viewer_id)
        except SQLAlchemyError as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Database error",
            ) from exc
        if viewer is None:
            raise not_found_exception("Viewer not found")
        if not has_role(viewer, Role.FINANCE) and not self.employee_repo.has_reports(viewer.id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only a reporting manager or Finance user can view reports",
            )
        return viewer

    def monthly_spend(
        self,
        viewer_id: int,
        month: str | None = None,
    ) -> MonthlySpendResponse:
        self.require_report_viewer(viewer_id)
        validated_month = self._validate_month(month)
        try:
            rows = self.report_repo.monthly_spend(validated_month)
        except SQLAlchemyError as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Database error",
            ) from exc
        return MonthlySpendResponse(rows=rows)

    def top_flags(self, viewer_id: int) -> TopFlagsResponse:
        self.require_report_viewer(viewer_id)
        try:
            employees = self.report_repo.top_flagged_employees()
            rules = self.report_repo.most_triggered_rules()
            average_hours, pending_count, pending_finance_count, decided_count = (
                self.report_repo.turnaround_stats()
            )
        except SQLAlchemyError as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Database error",
            ) from exc
        return TopFlagsResponse(
            top_flagged_employees=employees,
            most_triggered_rules=rules,
            average_turnaround_hours=average_hours,
            pending_review_count=pending_count,
            pending_finance_count=pending_finance_count,
            decided_review_count=decided_count,
        )

    def claim_register(self, viewer_id: int) -> list[dict[str, object]]:
        self.require_report_viewer(viewer_id)
        try:
            return self.report_repo.claim_register()
        except SQLAlchemyError as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Database error",
            ) from exc

    def _validate_month(self, month: str | None) -> str | None:
        if month is None:
            return None
        cleaned = month.strip()
        if cleaned == "":
            return None
        if not MONTH_PATTERN.fullmatch(cleaned):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="month must be YYYY-MM",
            )
        year_text, month_text = cleaned.split("-")
        calendar_month = int(month_text)
        if calendar_month < 1 or calendar_month > 12:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="month must be a real calendar month",
            )
        if int(year_text) < 1:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="month must be a real calendar month",
            )
        return cleaned
