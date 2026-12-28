from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.security import decode_access_token

from app.core.config import get_settings
from app.db.session import get_db
from app.ocr.tesseract_reader import TesseractOcrReader
from app.parsers.factory import build_receipt_parser
from app.repositories.audit_flag_repository import AuditFlagRepository
from app.repositories.audit_log_repository import AuditLogRepository
from app.repositories.department_repository import DepartmentRepository
from app.repositories.employee_repository import EmployeeRepository
from app.repositories.expense_repository import ExpenseRepository
from app.repositories.grade_repository import GradeRepository
from app.repositories.role_repository import RoleRepository
from app.repositories.finance_repository import FinanceRepository
from app.repositories.notification_repository import NotificationRepository
from app.repositories.policy_repository import PolicyRepository
from app.repositories.receipt_repository import ReceiptRepository
from app.repositories.report_repository import ReportRepository
from app.rules.engine import build_default_engine
from app.scoring.risk_scorer import RiskScorer
from app.services.auth_service import AuthService
from app.services.employee_service import EmployeeService
from app.services.expense_audit_service import ExpenseAuditService
from app.services.finance_service import FinanceService
from app.services.notification_service import NotificationService
from app.services.policy_service import PolicyService
from app.services.report_export_service import ReportExportService
from app.services.report_service import ReportService
from app.models.employee import Employee
from app.summarizers.factory import build_audit_summarizer

bearer_scheme = HTTPBearer(auto_error=False)


def get_employee_repository(db: Session = Depends(get_db)) -> EmployeeRepository:
    return EmployeeRepository(db)


def get_expense_repository(db: Session = Depends(get_db)) -> ExpenseRepository:
    return ExpenseRepository(db)


def get_finance_repository(db: Session = Depends(get_db)) -> FinanceRepository:
    return FinanceRepository(db)


def get_department_repository(db: Session = Depends(get_db)) -> DepartmentRepository:
    return DepartmentRepository(db)


def get_grade_repository(db: Session = Depends(get_db)) -> GradeRepository:
    return GradeRepository(db)


def get_role_repository(db: Session = Depends(get_db)) -> RoleRepository:
    return RoleRepository(db)


def get_policy_repository(db: Session = Depends(get_db)) -> PolicyRepository:
    return PolicyRepository(db)


def get_receipt_repository(db: Session = Depends(get_db)) -> ReceiptRepository:
    return ReceiptRepository(db)


def get_audit_flag_repository(db: Session = Depends(get_db)) -> AuditFlagRepository:
    return AuditFlagRepository(db)


def get_audit_log_repository(db: Session = Depends(get_db)) -> AuditLogRepository:
    return AuditLogRepository(db)


def get_report_repository(db: Session = Depends(get_db)) -> ReportRepository:
    return ReportRepository(db)


def get_notification_repository(db: Session = Depends(get_db)) -> NotificationRepository:
    return NotificationRepository(db)


def get_auth_service(
    employee_repo: EmployeeRepository = Depends(get_employee_repository),
) -> AuthService:
    return AuthService(employee_repo)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    employee_repo: EmployeeRepository = Depends(get_employee_repository),
) -> Employee:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or missing token",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise unauthorized
    try:
        payload = decode_access_token(credentials.credentials)
        employee_id = int(payload.get("sub"))
    except Exception as exc:
        raise unauthorized from exc
    try:
        employee = employee_repo.get_by_id(employee_id)
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error",
        ) from exc
    if employee is None or not employee.is_active:
        raise unauthorized
    return employee


def get_policy_service(
    db: Session = Depends(get_db),
    employee_repo: EmployeeRepository = Depends(get_employee_repository),
    policy_repo: PolicyRepository = Depends(get_policy_repository),
) -> PolicyService:
    return PolicyService(db, employee_repo, policy_repo)


def get_report_service(
    employee_repo: EmployeeRepository = Depends(get_employee_repository),
    report_repo: ReportRepository = Depends(get_report_repository),
) -> ReportService:
    return ReportService(employee_repo, report_repo)


def get_report_export_service() -> ReportExportService:
    return ReportExportService()


def get_receipt_parser():
    return build_receipt_parser(get_settings())


def get_ocr_reader() -> TesseractOcrReader:
    return TesseractOcrReader(get_settings().tesseract_cmd)


def get_policy_engine():
    return build_default_engine()


def get_risk_scorer() -> RiskScorer:
    return RiskScorer()


def get_audit_summarizer():
    return build_audit_summarizer(get_settings())


def get_expense_audit_service(
    db: Session = Depends(get_db),
    employee_repo: EmployeeRepository = Depends(get_employee_repository),
    expense_repo: ExpenseRepository = Depends(get_expense_repository),
    parser=Depends(get_receipt_parser),
    ocr_reader: TesseractOcrReader = Depends(get_ocr_reader),
    engine=Depends(get_policy_engine),
    scorer: RiskScorer = Depends(get_risk_scorer),
    summarizer=Depends(get_audit_summarizer),
    policy_repo: PolicyRepository = Depends(get_policy_repository),
    audit_flag_repo: AuditFlagRepository = Depends(get_audit_flag_repository),
    audit_log_repo: AuditLogRepository = Depends(get_audit_log_repository),
    receipt_repo: ReceiptRepository = Depends(get_receipt_repository),
) -> ExpenseAuditService:
    return ExpenseAuditService(
        session=db,
        employee_repo=employee_repo,
        expense_repo=expense_repo,
        parser=parser,
        ocr_reader=ocr_reader,
        engine=engine,
        scorer=scorer,
        summarizer=summarizer,
        policy_repo=policy_repo,
        audit_flag_repo=audit_flag_repo,
        audit_log_repo=audit_log_repo,
        receipt_repo=receipt_repo,
    )


def get_notification_service(
    notification_repo: NotificationRepository = Depends(get_notification_repository),
) -> NotificationService:
    return NotificationService(notification_repo)


def get_employee_service(
    db: Session = Depends(get_db),
    employee_repo: EmployeeRepository = Depends(get_employee_repository),
    department_repo: DepartmentRepository = Depends(get_department_repository),
    grade_repo: GradeRepository = Depends(get_grade_repository),
    role_repo: RoleRepository = Depends(get_role_repository),
) -> EmployeeService:
    return EmployeeService(db, employee_repo, department_repo, grade_repo, role_repo)


def get_finance_service(
    db: Session = Depends(get_db),
    employee_repo: EmployeeRepository = Depends(get_employee_repository),
    expense_repo: ExpenseRepository = Depends(get_expense_repository),
    finance_repo: FinanceRepository = Depends(get_finance_repository),
    audit_flag_repo: AuditFlagRepository = Depends(get_audit_flag_repository),
    audit_log_repo: AuditLogRepository = Depends(get_audit_log_repository),
    claim_serializer: ExpenseAuditService = Depends(get_expense_audit_service),
) -> FinanceService:
    return FinanceService(
        session=db,
        employee_repo=employee_repo,
        expense_repo=expense_repo,
        finance_repo=finance_repo,
        audit_flag_repo=audit_flag_repo,
        audit_log_repo=audit_log_repo,
        claim_serializer=claim_serializer,
    )


__all__ = [
    "get_db",
    "get_employee_repository",
    "get_expense_repository",
    "get_auth_service",
    "get_policy_repository",
    "get_policy_service",
    "get_receipt_parser",
    "get_ocr_reader",
    "get_expense_audit_service",
    "get_finance_repository",
    "get_finance_service",
    "get_report_repository",
    "get_report_service",
    "get_report_export_service",
]
