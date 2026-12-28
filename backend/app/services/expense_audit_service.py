from datetime import date
from decimal import Decimal
from pathlib import Path

from fastapi import HTTPException, UploadFile, status
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import not_found_exception
from app.domain.enums import ClaimStatus, Role
from app.domain.reimbursement_policy import (
    AUTO_APPROVAL_LIMIT,
    FINANCE_REVIEW_THRESHOLD,
    is_manager_approval_exempt,
    today_ist,
    validate_submission_date,
)
from app.domain.roles import has_role
from app.models.audit_flag import AuditFlag
from app.models.claim_audit_log import ClaimAuditLog
from app.models.employee import Employee
from app.models.expense_claim import ExpenseClaim
from app.ocr.base import IOcrReader, ReceiptIngestError
from app.ocr.file_store import ingest_receipt_file, resolve_upload_dir
from app.parsers.base import IReceiptParser, ReceiptParseError
from app.models.receipt_upload import ReceiptUpload
from app.repositories.audit_flag_repository import AuditFlagRepository
from app.repositories.audit_log_repository import AuditLogRepository
from app.repositories.employee_repository import EmployeeRepository
from app.repositories.expense_repository import ExpenseRepository
from app.repositories.policy_repository import PolicyRepository
from app.repositories.receipt_repository import ReceiptRepository
from app.rules.base import RuleViolation
from app.rules.context import RuleContext
from app.rules.engine import PolicyEngine
from app.schemas.claims import (
    AuditLogEntryResponse,
    ClaimCreateHybrid,
    ClaimDetailResponse,
    ClaimFlagResponse,
    ClaimResponse,
    ExtractedReceiptFields,
    ReceiptParseResponse,
    ReviewRequest,
)
from app.scoring.risk_scorer import RiskScorer
from app.services.reimbursement import calculate_reimbursement
from app.summarizers.base import IAuditSummarizer
from app.summarizers.template_summarizer import TemplateSummarizer
from app.workflow.claim_state_machine import ClaimStateMachine, IllegalTransitionError

SYSTEM_ACTOR_ID = 1
LEGACY_PRESERVATION_REASON = "Existing claim preserved during E05 migration"


class _MemoryUpload:
    def __init__(self, filename: str | None, content_type: str | None, data: bytes) -> None:
        self.filename = filename
        self.content_type = content_type
        self.data = data


def _is_receipt_verified(
    *,
    amount: Decimal,
    expense_date: date,
    parse_status: str | None,
    parsed_amount: Decimal | None,
    parsed_expense_date: date | None,
) -> bool:
    return (
        parse_status == "PARSED"
        and parsed_amount is not None
        and parsed_expense_date is not None
        and parsed_amount == amount
        and parsed_expense_date == expense_date
    )


def auto_decision_status(
    score: int,
    *,
    amount: Decimal,
    parse_status: str | None,
    violations: list[RuleViolation],
    parsed_amount: Decimal | None,
    parsed_expense_date: date | None,
    expense_date: date,
    manager_exempt: bool = False,
) -> str:
    receipt_verified = _is_receipt_verified(
        amount=amount,
        expense_date=expense_date,
        parse_status=parse_status,
        parsed_amount=parsed_amount,
        parsed_expense_date=parsed_expense_date,
    )
    if manager_exempt:
        if score == 0 and not violations and receipt_verified:
            return ClaimStatus.AUTO_APPROVED
        return ClaimStatus.PENDING_FINANCE
    if (
        score == 0
        and not violations
        and receipt_verified
        and amount <= AUTO_APPROVAL_LIMIT
    ):
        return ClaimStatus.AUTO_APPROVED
    return ClaimStatus.FLAGGED_FOR_AUDIT


def _decision_audit_note(
    final_status: str,
    *,
    score: int,
    amount: Decimal,
    parse_status: str | None,
    violations: list[RuleViolation],
    parsed_amount: Decimal | None,
    parsed_expense_date: date | None,
    expense_date: date,
    manager_exempt: bool = False,
) -> str:
    receipt_verified = _is_receipt_verified(
        amount=amount,
        expense_date=expense_date,
        parse_status=parse_status,
        parsed_amount=parsed_amount,
        parsed_expense_date=parsed_expense_date,
    )
    if manager_exempt:
        if final_status == ClaimStatus.AUTO_APPROVED:
            return "MD claim auto-approved (exempt from manager approval)"
        if not receipt_verified and not violations and score == 0:
            return "Sent directly to Finance: claimant is exempt from manager approval and receipt was not successfully verified"
        return "Sent directly to Finance: claimant is exempt from manager approval"
    if final_status == ClaimStatus.AUTO_APPROVED or violations or score > 0:
        return "Automatic audit decision"
    if not receipt_verified:
        return "Manager approval required: receipt was not successfully verified"
    if amount > AUTO_APPROVAL_LIMIT:
        return (
            f"Manager approval required: claimed amount INR {amount:.2f} "
            f"exceeds the auto-approval limit of INR {AUTO_APPROVAL_LIMIT:.2f}"
        )
    return "Automatic audit decision"


class ExpenseAuditService:
    def __init__(
        self,
        session: Session,
        employee_repo: EmployeeRepository,
        expense_repo: ExpenseRepository,
        parser: IReceiptParser,
        ocr_reader: IOcrReader,
        engine: PolicyEngine,
        scorer: RiskScorer,
        summarizer: IAuditSummarizer,
        policy_repo: PolicyRepository,
        audit_flag_repo: AuditFlagRepository,
        audit_log_repo: AuditLogRepository,
        receipt_repo: ReceiptRepository,
    ) -> None:
        self.session = session
        self.employee_repo = employee_repo
        self.expense_repo = expense_repo
        self.parser = parser
        self.ocr_reader = ocr_reader
        self.engine = engine
        self.scorer = scorer
        self.summarizer = summarizer
        self.policy_repo = policy_repo
        self.audit_flag_repo = audit_flag_repo
        self.audit_log_repo = audit_log_repo
        self.receipt_repo = receipt_repo
        self.state_machine = ClaimStateMachine()

    def parse_from_text(self, employee_id: int, raw_text: str) -> ReceiptParseResponse:
        self._require_employee(employee_id)
        cleaned = (raw_text or "").strip()
        if not cleaned:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="raw_text is required",
            )
        receipt = self._store_parsed_receipt(
            employee_id=employee_id,
            source="TEXT",
            raw_text=cleaned,
            receipt_path=None,
            receipt_hash=None,
            extract_error=None,
        )
        self.session.commit()
        self.session.refresh(receipt)
        return self._to_parse_response(receipt)

    async def parse_from_file(self, employee_id: int, upload: UploadFile) -> ReceiptParseResponse:
        self._require_employee(employee_id)
        data = await upload.read()
        memory_upload = _MemoryUpload(upload.filename, upload.content_type, data)

        try:
            ingested = ingest_receipt_file(memory_upload, ocr_reader=self.ocr_reader)
        except ReceiptIngestError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=str(exc),
            ) from exc

        receipt = self._store_parsed_receipt(
            employee_id=employee_id,
            source="FILE",
            raw_text=ingested.raw_text,
            receipt_path=ingested.receipt_path,
            receipt_hash=ingested.receipt_hash,
            extract_error=ingested.extract_error,
        )
        self.session.commit()
        self.session.refresh(receipt)
        return self._to_parse_response(receipt)

    def submit_hybrid(self, payload: ClaimCreateHybrid) -> ClaimResponse:
        if payload.employee_id is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or missing token",
            )
        employee = self._require_employee(payload.employee_id)
        receipt = self._require_receipt(payload.receipt_id, payload.employee_id)
        submission_date = today_ist()
        validate_submission_date(payload.expense_date, submission_date)
        claim = ExpenseClaim(
            employee_id=payload.employee_id,
            merchant=payload.merchant,
            expense_date=payload.expense_date,
            amount=payload.amount,
            currency="INR",
            category=payload.category,
            no_of_people=payload.no_of_people,
            description=payload.description,
            raw_text=receipt.raw_text or "",
            receipt_id=receipt.id,
            receipt_path=receipt.receipt_path,
            receipt_hash=receipt.receipt_hash,
            parse_status=receipt.parse_status,
            parsed_merchant=receipt.parsed_merchant,
            parsed_expense_date=receipt.parsed_expense_date,
            parsed_amount=receipt.parsed_amount,
            parsed_category=receipt.parsed_category,
            status=ClaimStatus.SUBMITTED,
            risk_score=0,
            ai_summary=None,
        )
        response = self._save_and_decide(claim, employee, submission_date=submission_date)
        try:
            receipt.consumed_claim_id = response.id
            self.session.commit()
        except SQLAlchemyError:
            self.session.rollback()
        return response

    def submit_from_text(self, employee_id: int, raw_text: str) -> ClaimResponse:
        parsed = self.parse_from_text(employee_id, raw_text)
        if parsed.parse_status != "PARSED" or parsed.extracted is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=parsed.warning or "Receipt could not be parsed",
            )
        return self.submit_hybrid(
            ClaimCreateHybrid(
                employee_id=employee_id,
                receipt_id=parsed.receipt_id,
                merchant=parsed.extracted.merchant,
                expense_date=parsed.extracted.expense_date,
                amount=parsed.extracted.amount,
                category=parsed.extracted.category,
                no_of_people=1,
            )
        )

    def list_for_employee(self, employee_id: int) -> list[ClaimResponse]:
        employee = self._require_employee(employee_id)
        try:
            claims = self.expense_repo.list_by_employee(employee_id)
        except SQLAlchemyError as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Database error",
            ) from exc
        employee_map = {employee.id: employee}
        return [self._to_response(claim, employee_map=employee_map) for claim in claims]

    def list_claims(
        self,
        viewer_id: int,
        employee_id: int | None = None,
        status_filter: str | None = None,
    ) -> list[ClaimResponse]:
        if employee_id is None and status_filter is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="employee_id or status is required",
            )
        if status_filter is not None and status_filter not in {item.value for item in ClaimStatus}:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Unknown status",
            )

        viewer = self._require_viewer(viewer_id)

        manager_id = None
        if employee_id is None:
            if not self.employee_repo.has_reports(viewer.id):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Only a reporting manager can list claims by status",
                )
            manager_id = viewer.id
        else:
            target = self._require_employee(employee_id)
            if viewer.id != employee_id and target.manager_id != viewer.id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Employees can list only their own claims",
                )

        try:
            claims = self.expense_repo.list_filtered(
                employee_id=employee_id,
                status=status_filter,
                manager_id=manager_id,
            )
        except SQLAlchemyError as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Database error",
            ) from exc
        employee_map = self.employee_repo.get_by_ids(
            [claim.employee_id for claim in claims]
        )
        return [self._to_response(claim, employee_map=employee_map) for claim in claims]

    def get_claim(self, claim_id: int, viewer_id: int) -> ClaimDetailResponse:
        viewer = self._require_viewer(viewer_id)
        claim = self._require_claim(claim_id)
        self._authorize_claim_view(viewer, claim)
        return self._to_detail(claim)

    def get_audit_log(self, claim_id: int, viewer_id: int) -> list[AuditLogEntryResponse]:
        viewer = self._require_viewer(viewer_id)
        claim = self._require_claim(claim_id)
        self._authorize_claim_view(viewer, claim)
        try:
            rows = self.audit_log_repo.list_by_claim(claim.id)
        except SQLAlchemyError as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Database error",
            ) from exc

        entries: list[AuditLogEntryResponse] = []
        for row in rows:
            actor = self.employee_repo.get_by_id(row.actor_id)
            entries.append(
                AuditLogEntryResponse(
                    id=row.id,
                    claim_id=row.claim_id,
                    from_status=row.from_status,
                    to_status=row.to_status,
                    actor_id=row.actor_id,
                    actor_name=actor.name if actor is not None else "",
                    note=row.note,
                    timestamp=row.timestamp,
                )
            )
        return entries

    def review_claim(
        self,
        claim_id: int,
        payload: ReviewRequest,
        manager_id: int | None = None,
    ) -> ClaimResponse:
        try:
            claim = self.expense_repo.get_by_id_for_update(claim_id)
            if claim is None:
                raise not_found_exception("Claim not found")

            actor_id = manager_id if manager_id is not None else payload.manager_id
            if actor_id is None:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid or missing token",
                )
            manager = self.employee_repo.get_by_id(actor_id)
            if manager is None:
                raise not_found_exception("Manager not found")

            claimant = self.employee_repo.get_by_id(claim.employee_id)
            if (
                manager.id == SYSTEM_ACTOR_ID
                or claimant is None
                or claimant.manager_id != manager.id
            ):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Only the claimant's reporting manager can review a claim",
                )

            if manager.id == claim.employee_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Managers cannot review their own claims",
                )

            note = (payload.note or "").strip()
            if not note:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="note is required",
                )

            if payload.decision not in {"APPROVE", "REJECT"}:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="decision must be APPROVE or REJECT",
                )

            if claim.status != ClaimStatus.FLAGGED_FOR_AUDIT:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Claim is not awaiting review",
                )

            if payload.decision == "REJECT":
                target_status = ClaimStatus.REJECTED
            elif (
                claim.amount > FINANCE_REVIEW_THRESHOLD
                or claim.risk_score > 0
            ):
                target_status = ClaimStatus.PENDING_FINANCE
            else:
                target_status = ClaimStatus.MANAGER_APPROVED
            try:
                self.state_machine.transition(claim, target_status)
            except IllegalTransitionError as exc:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Claim is not awaiting review",
                ) from exc

            if payload.decision == "APPROVE":
                claim.manager_approved_by = actor_id

            self.audit_log_repo.add(
                ClaimAuditLog(
                    claim_id=claim.id,
                    from_status=ClaimStatus.FLAGGED_FOR_AUDIT,
                    to_status=target_status,
                    actor_id=actor_id,
                    note=note,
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
        return self._to_response(claim)

    def _require_viewer(self, viewer_id: int) -> Employee:
        try:
            viewer = self.employee_repo.get_by_id(viewer_id)
        except SQLAlchemyError as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Database error",
            ) from exc
        if viewer is None:
            raise not_found_exception("Viewer not found")
        return viewer

    def _require_claim(self, claim_id: int) -> ExpenseClaim:
        try:
            claim = self.expense_repo.get_by_id(claim_id)
        except SQLAlchemyError as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Database error",
            ) from exc
        if claim is None:
            raise not_found_exception("Claim not found")
        return claim

    def _authorize_claim_view(self, viewer: Employee, claim: ExpenseClaim) -> None:
        if viewer.id == claim.employee_id:
            return
        claimant = self.employee_repo.get_by_id(claim.employee_id)
        if claimant is not None and claimant.manager_id == viewer.id:
            return
        if has_role(viewer, Role.FINANCE) and self._finance_can_view(claim):
            return
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You cannot view this claim",
        )

    def _finance_can_view(self, claim: ExpenseClaim) -> bool:
        if claim.status in {ClaimStatus.PENDING_FINANCE, ClaimStatus.FINANCE_APPROVED}:
            return True
        if claim.status != ClaimStatus.REJECTED:
            return False
        try:
            return self.audit_log_repo.has_transition(
                claim.id,
                ClaimStatus.PENDING_FINANCE,
                ClaimStatus.REJECTED,
            )
        except SQLAlchemyError as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Database error",
            ) from exc

    def _require_employee(self, employee_id: int) -> Employee:
        try:
            employee = self.employee_repo.get_by_id(employee_id)
        except SQLAlchemyError as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Database error",
            ) from exc
        if employee is None:
            raise not_found_exception("Employee not found")
        return employee

    def _store_parsed_receipt(
        self,
        *,
        employee_id: int,
        source: str,
        raw_text: str,
        receipt_path: str | None,
        receipt_hash: str | None,
        extract_error: str | None,
    ) -> ReceiptUpload:
        parsed = None
        parse_error = extract_error
        cleaned = (raw_text or "").strip()
        if cleaned and extract_error is None:
            try:
                parsed = self.parser.parse(cleaned)
            except (ReceiptParseError, ValidationError) as exc:
                parse_error = str(exc).strip() or "Could not auto-fill. Please enter details manually."
        elif not cleaned:
            parse_error = parse_error or "Could not auto-fill. Please enter details manually."

        receipt = ReceiptUpload(
            employee_id=employee_id,
            source=source,
            receipt_path=receipt_path,
            receipt_hash=receipt_hash,
            raw_text=cleaned,
            parse_status="PARSED" if parsed is not None else "FAILED",
            parsed_merchant=parsed.merchant if parsed is not None else None,
            parsed_expense_date=parsed.expense_date if parsed is not None else None,
            parsed_amount=parsed.amount if parsed is not None else None,
            parsed_category=str(parsed.category) if parsed is not None else None,
            parse_error=None if parsed is not None else parse_error,
        )
        try:
            return self.receipt_repo.add(receipt)
        except SQLAlchemyError as exc:
            self.session.rollback()
            if receipt_path:
                self._delete_upload(receipt_path)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Database error",
            ) from exc

    def _require_receipt(self, receipt_id: int, employee_id: int) -> ReceiptUpload:
        try:
            receipt = self.receipt_repo.get_by_id(receipt_id)
        except SQLAlchemyError as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Database error",
            ) from exc
        if receipt is None:
            raise not_found_exception("Receipt not found")
        if receipt.employee_id != employee_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Receipt does not belong to this employee",
            )
        if receipt.consumed_claim_id is not None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Receipt was already used for a claim",
            )
        return receipt

    def _to_parse_response(self, receipt: ReceiptUpload) -> ReceiptParseResponse:
        extracted = None
        warning = None
        if receipt.parse_status == "PARSED" and receipt.parsed_merchant and receipt.parsed_expense_date:
            extracted = ExtractedReceiptFields(
                merchant=receipt.parsed_merchant,
                expense_date=receipt.parsed_expense_date,
                amount=receipt.parsed_amount,
                currency="INR",
                category=receipt.parsed_category or "MISC",
            )
        else:
            warning = "Could not auto-fill. Please enter details manually."
        return ReceiptParseResponse(
            receipt_id=receipt.id,
            parse_status=receipt.parse_status,
            warning=warning,
            extracted=extracted,
            raw_text=receipt.raw_text or "",
        )

    def _parse_receipt(self, raw_text: str):
        try:
            return self.parser.parse(raw_text)
        except ReceiptParseError as exc:
            detail = str(exc).strip() or "Receipt could not be parsed"
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=detail,
            ) from exc
        except ValidationError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Receipt could not be parsed",
            ) from exc

    def _save_and_decide(
        self,
        claim: ExpenseClaim,
        employee: Employee,
        *,
        submission_date: date | None = None,
    ) -> ClaimResponse:
        effective_submission_date = (
            submission_date if submission_date is not None else today_ist()
        )
        try:
            actor = self.employee_repo.get_by_id(SYSTEM_ACTOR_ID)
            if actor is None:
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="System actor is not configured",
                )

            saved = self.expense_repo.add(claim)
            policy_limit = self.policy_repo.get_limit(employee.grade, saved.category)

            def _cached_get_limit(grade: str, category: str):
                if grade == employee.grade and category == saved.category:
                    return policy_limit
                return self.policy_repo.get_limit(grade, category)

            payable_amount, reimbursement_reason = calculate_reimbursement(
                amount=saved.amount,
                no_of_people=saved.no_of_people,
                grade=employee.grade,
                category=saved.category,
                policy_limit=policy_limit,
            )
            saved.payable_amount = payable_amount
            saved.reimbursement_reason = reimbursement_reason

            context = RuleContext(
                employee_id=saved.employee_id,
                grade=employee.grade,
                merchant=saved.merchant,
                expense_date=saved.expense_date,
                amount=saved.amount,
                category=saved.category,
                raw_text=saved.raw_text,
                receipt_hash=saved.receipt_hash,
                claim_id=saved.id,
                no_of_people=saved.no_of_people,
                parse_status=saved.parse_status,
                parsed_merchant=saved.parsed_merchant,
                parsed_expense_date=saved.parsed_expense_date,
                parsed_amount=saved.parsed_amount,
                parsed_category=saved.parsed_category,
                submission_date=effective_submission_date,
                get_limit=_cached_get_limit,
                find_duplicates=self.expense_repo.find_duplicates,
                list_same_day_merchant_claims=self.expense_repo.list_same_day_merchant_claims,
            )
            violations = self.engine.run(context)
            score = self.scorer.score(violations)
            stored_flags: list[AuditFlag] = []
            for violation in violations:
                stored_flags.append(
                    self.audit_flag_repo.add(
                        AuditFlag(
                            claim_id=saved.id,
                            rule_code=violation.rule_code,
                            severity=violation.severity,
                            message=violation.message,
                        )
                    )
                )

            manager_exempt = is_manager_approval_exempt(employee)
            final_status = auto_decision_status(
                score,
                amount=saved.amount,
                parse_status=saved.parse_status,
                violations=violations,
                parsed_amount=saved.parsed_amount,
                parsed_expense_date=saved.parsed_expense_date,
                expense_date=saved.expense_date,
                manager_exempt=manager_exempt,
            )
            decision_note = _decision_audit_note(
                final_status,
                score=score,
                amount=saved.amount,
                parse_status=saved.parse_status,
                violations=violations,
                parsed_amount=saved.parsed_amount,
                parsed_expense_date=saved.parsed_expense_date,
                expense_date=saved.expense_date,
                manager_exempt=manager_exempt,
            )
            saved.risk_score = score
            self.state_machine.transition(saved, final_status)
            if score > 0:
                saved.ai_summary = self._summarize(saved, stored_flags, score)
            else:
                saved.ai_summary = None

            self.audit_log_repo.add(
                ClaimAuditLog(
                    claim_id=saved.id,
                    from_status=None,
                    to_status=ClaimStatus.SUBMITTED,
                    actor_id=SYSTEM_ACTOR_ID,
                    note="Claim submitted",
                )
            )
            self.audit_log_repo.add(
                ClaimAuditLog(
                    claim_id=saved.id,
                    from_status=ClaimStatus.SUBMITTED,
                    to_status=final_status,
                    actor_id=SYSTEM_ACTOR_ID,
                    note=decision_note,
                )
            )
            self.session.commit()
            self.session.refresh(saved)
        except HTTPException:
            self.session.rollback()
            raise
        except Exception as exc:
            self.session.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Database error",
            ) from exc
        return self._to_response(saved, stored_flags)

    def _summarize(self, claim: ExpenseClaim, flags: list[AuditFlag], score: int) -> str:
        try:
            summary = (self.summarizer.summarize(claim, flags, score) or "").strip()
            if summary:
                return summary
        except Exception:
            pass
        return TemplateSummarizer().summarize(claim, flags, score)

    def _to_response(
        self,
        claim: ExpenseClaim,
        flags: list[AuditFlag] | None = None,
        employee_map: dict[int, Employee] | None = None,
    ) -> ClaimResponse:
        stored_flags = flags
        if stored_flags is None:
            stored_flags = self.audit_flag_repo.list_by_claim(claim.id)
        claimant = (
            employee_map.get(claim.employee_id)
            if employee_map is not None
            else self.employee_repo.get_by_id(claim.employee_id)
        )
        return ClaimResponse(
            id=claim.id,
            employee_id=claim.employee_id,
            employee_name=claimant.name if claimant is not None else None,
            employee_code=claimant.employee_code if claimant is not None else None,
            department=claimant.department if claimant is not None else None,
            merchant=claim.merchant,
            expense_date=claim.expense_date,
            amount=claim.amount,
            claimed_amount=claim.amount,
            payable_amount=(
                claim.payable_amount if claim.payable_amount is not None else claim.amount
            ),
            reimbursement_reason=(
                claim.reimbursement_reason
                if claim.reimbursement_reason is not None
                else LEGACY_PRESERVATION_REASON
            ),
            manager_approved_by=claim.manager_approved_by,
            currency=claim.currency,
            category=claim.category,
            no_of_people=claim.no_of_people,
            description=claim.description,
            status=claim.status,
            risk_score=claim.risk_score,
            ai_summary=claim.ai_summary,
            receipt_id=claim.receipt_id,
            receipt_path=claim.receipt_path,
            receipt_hash=claim.receipt_hash,
            parse_status=claim.parse_status,
            parsed_merchant=claim.parsed_merchant,
            parsed_expense_date=claim.parsed_expense_date,
            parsed_amount=claim.parsed_amount,
            parsed_category=claim.parsed_category,
            flags=[
                ClaimFlagResponse(
                    rule_code=flag.rule_code,
                    severity=flag.severity,
                    message=flag.message,
                )
                for flag in stored_flags
            ],
            created_at=claim.created_at,
        )

    def _to_detail(self, claim: ExpenseClaim) -> ClaimDetailResponse:
        payload = self._to_response(claim)
        return ClaimDetailResponse(**payload.model_dump(), raw_text=claim.raw_text)

    def _delete_upload(self, receipt_path: str | None) -> None:
        if not receipt_path:
            return
        stored = resolve_upload_dir(get_settings().upload_dir) / Path(receipt_path).name
        if stored.exists():
            stored.unlink()
