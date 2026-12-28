from fastapi import HTTPException, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.exceptions import not_found_exception
from app.domain.enums import ClaimStatus, Role
from app.domain.reimbursement_policy import is_manager_approval_exempt
from app.domain.roles import has_role
from app.models.claim_audit_log import ClaimAuditLog
from app.models.employee import Employee
from app.repositories.audit_flag_repository import AuditFlagRepository
from app.repositories.audit_log_repository import AuditLogRepository
from app.repositories.employee_repository import EmployeeRepository
from app.repositories.expense_repository import ExpenseRepository
from app.repositories.finance_repository import FinanceRepository
from app.schemas.claims import ClaimResponse
from app.schemas.finance import FinanceReviewRequest
from app.services.expense_audit_service import ExpenseAuditService
from app.workflow.claim_state_machine import ClaimStateMachine, IllegalTransitionError

SYSTEM_ACTOR_ID = 1


class FinanceService:
    def __init__(
        self,
        session: Session,
        employee_repo: EmployeeRepository,
        expense_repo: ExpenseRepository,
        finance_repo: FinanceRepository,
        audit_flag_repo: AuditFlagRepository,
        audit_log_repo: AuditLogRepository,
        claim_serializer: ExpenseAuditService,
    ) -> None:
        self.session = session
        self.employee_repo = employee_repo
        self.expense_repo = expense_repo
        self.finance_repo = finance_repo
        self.audit_flag_repo = audit_flag_repo
        self.audit_log_repo = audit_log_repo
        self.claim_serializer = claim_serializer
        self.state_machine = ClaimStateMachine()

    def list_queue(self, viewer_id: int) -> list[ClaimResponse]:
        self._require_finance(viewer_id)
        try:
            claims = self.finance_repo.list_pending_queue()
        except SQLAlchemyError as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Database error",
            ) from exc
        visible = [claim for claim in claims if claim.employee_id != viewer_id]
        employee_map = self.employee_repo.get_by_ids(
            [claim.employee_id for claim in visible]
        )
        return [
            self.claim_serializer._to_response(claim, employee_map=employee_map)
            for claim in visible
        ]

    def review_claim(self, claim_id: int, payload: FinanceReviewRequest) -> ClaimResponse:
        try:
            if payload.finance_id is None:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid or missing token",
                )
            finance_user = self._require_finance(payload.finance_id, missing_detail="Finance user not found")
            claim = self.expense_repo.get_by_id_for_update(claim_id)
            if claim is None:
                raise not_found_exception("Claim not found")

            if finance_user.id == claim.employee_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Finance cannot review its own claim",
                )
            if claim.manager_approved_by is None:
                claimant = self.employee_repo.get_by_id(claim.employee_id)
                if claimant is None or not is_manager_approval_exempt(claimant):
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail="Manager approval record is missing",
                    )
            if finance_user.id == claim.manager_approved_by:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Finance cannot review a claim it approved as manager",
                )
            if claim.status != ClaimStatus.PENDING_FINANCE:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Claim is not awaiting Finance review",
                )

            target_status = (
                ClaimStatus.FINANCE_APPROVED
                if payload.decision == "APPROVE"
                else ClaimStatus.REJECTED
            )
            try:
                self.state_machine.transition(claim, target_status)
            except IllegalTransitionError as exc:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Claim is not awaiting Finance review",
                ) from exc

            self.audit_log_repo.add(
                ClaimAuditLog(
                    claim_id=claim.id,
                    from_status=ClaimStatus.PENDING_FINANCE,
                    to_status=target_status,
                    actor_id=finance_user.id,
                    note=payload.note,
                )
            )
            self.session.commit()
            self.session.refresh(claim)
        except HTTPException:
            self.session.rollback()
            raise
        except SQLAlchemyError as exc:
            self.session.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Database error",
            ) from exc
        except Exception as exc:
            self.session.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Database error",
            ) from exc
        return self.claim_serializer._to_response(claim)

    def _require_finance(
        self,
        actor_id: int,
        missing_detail: str = "Viewer not found",
    ) -> Employee:
        try:
            actor = self.employee_repo.get_by_id(actor_id)
        except SQLAlchemyError as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Database error",
            ) from exc
        if actor is None:
            raise not_found_exception(missing_detail)
        if actor.id == SYSTEM_ACTOR_ID or not has_role(actor, Role.FINANCE):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only a Finance user can perform this action",
            )
        return actor
