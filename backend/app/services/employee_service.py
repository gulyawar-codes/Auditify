from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.exceptions import not_found_exception
from app.core.security import hash_password
from app.domain.enums import Role
from app.domain.roles import has_role, roles_of
from app.models.employee import Employee
from app.models.employee_role import EmployeeRole
from app.models.role_change_request import RoleChangeRequest
from app.repositories.department_repository import DepartmentRepository
from app.repositories.employee_repository import EmployeeRepository
from app.repositories.grade_repository import GradeRepository
from app.repositories.role_repository import RoleRepository
from app.schemas.employees import (
    EmployeeCreateRequest,
    EmployeeRecord,
    EmployeeUpdateRequest,
    LookupItem,
    RoleChangeDecisionRequest,
    RoleChangeRequestResponse,
    TeamMemberRecord,
)

KNOWN_ASSIGNABLE_ROLES = {item.value for item in Role}
SYSTEM_ACTOR_ID = 1


class EmployeeService:
    def __init__(
        self,
        session: Session,
        employee_repo: EmployeeRepository,
        department_repo: DepartmentRepository,
        grade_repo: GradeRepository,
        role_repo: RoleRepository,
    ) -> None:
        self.session = session
        self.employee_repo = employee_repo
        self.department_repo = department_repo
        self.grade_repo = grade_repo
        self.role_repo = role_repo

    def list_employees(self, actor: Employee) -> list[EmployeeRecord]:
        self._require_hr(actor)
        return [self._to_record(employee) for employee in self.employee_repo.list_all()]

    def list_my_team(self, actor: Employee) -> list[TeamMemberRecord]:
        try:
            reports = self.employee_repo.list_reports(actor.id)
            if not reports:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Only a reporting manager can view direct reports",
                )
            pending_counts = self.employee_repo.count_pending_claims_by_employee(
                [employee.id for employee in reports]
            )
        except HTTPException:
            raise
        except SQLAlchemyError as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Database error",
            ) from exc
        return [
            TeamMemberRecord(
                id=employee.id,
                employee_code=employee.employee_code,
                name=employee.name,
                email=employee.email,
                department=employee.department,
                grade=employee.grade,
                designation=employee.designation,
                is_active=employee.is_active,
                pending_claims_count=pending_counts.get(employee.id, 0),
            )
            for employee in reports
        ]

    def list_departments(self, actor: Employee) -> list[LookupItem]:
        self._require_hr(actor)
        return [
            LookupItem(id=row.id, name=row.name)
            for row in self.department_repo.list_all()
        ]

    def list_grades(self, actor: Employee) -> list[LookupItem]:
        self._require_hr(actor)
        return [
            LookupItem(id=row.id, code=row.code, name=row.name)
            for row in self.grade_repo.list_all()
        ]

    def create_employee(
        self,
        actor: Employee,
        payload: EmployeeCreateRequest,
    ) -> tuple[EmployeeRecord, bool]:
        self._require_hr(actor)
        department, grade, manager, requested_roles = self._validate_refs(payload)
        finance_requested = Role.FINANCE.value in requested_roles
        assigned_roles = [code for code in requested_roles if code != Role.FINANCE.value]
        if not assigned_roles:
            assigned_roles = [Role.EMPLOYEE.value]

        employee = Employee(
            employee_code=payload.employee_code,
            name=payload.name,
            email=str(payload.email).strip().lower(),
            grade=grade.code,
            department=department.name,
            designation=payload.designation,
            department_id=department.id,
            grade_id=grade.id,
            manager_id=manager.id if manager is not None else None,
            password_hash=hash_password(payload.password),
            is_active=True,
        )
        try:
            self._ensure_unique(employee.email, employee.employee_code)
            self.employee_repo.add(employee)
            self._replace_roles(employee.id, assigned_roles)
            if finance_requested:
                self._add_finance_request(employee.id, actor.id)
            self.session.commit()
        except HTTPException:
            self.session.rollback()
            raise
        except IntegrityError as exc:
            self.session.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Employee email or employee code already exists",
            ) from exc
        except SQLAlchemyError as exc:
            self.session.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Database error",
            ) from exc
        refreshed = self.employee_repo.get_by_id(employee.id)
        return self._to_record(refreshed or employee), finance_requested

    def update_employee(
        self,
        actor: Employee,
        employee_id: int,
        payload: EmployeeUpdateRequest,
    ) -> tuple[EmployeeRecord, bool]:
        self._require_hr(actor)
        employee = self.employee_repo.get_by_id(employee_id)
        if employee is None:
            raise not_found_exception("Employee not found")
        department, grade, manager, requested_roles = self._validate_refs(payload)
        if actor.id == employee.id and (
            payload.grade_id != employee.grade_id
            or set(requested_roles) != roles_of(employee)
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="HR cannot change their own grade or roles",
            )

        finance_requested = (
            Role.FINANCE.value in requested_roles
            and not has_role(employee, Role.FINANCE)
        )
        assigned_roles = [code for code in requested_roles if code != Role.FINANCE.value]
        if has_role(employee, Role.FINANCE) and Role.FINANCE.value in requested_roles:
            assigned_roles.append(Role.FINANCE.value)
        if not assigned_roles:
            assigned_roles = [Role.EMPLOYEE.value]

        try:
            self._ensure_unique(
                str(payload.email).strip().lower(),
                payload.employee_code,
                exclude_id=employee.id,
            )
            employee.employee_code = payload.employee_code
            employee.name = payload.name
            employee.email = str(payload.email).strip().lower()
            employee.department_id = department.id
            employee.department = department.name
            employee.grade_id = grade.id
            employee.grade = grade.code
            employee.designation = payload.designation
            employee.manager_id = manager.id if manager is not None else None
            self._replace_roles(employee.id, assigned_roles)
            if finance_requested:
                self._add_finance_request(employee.id, actor.id)
            self.session.commit()
        except HTTPException:
            self.session.rollback()
            raise
        except IntegrityError as exc:
            self.session.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Employee email or employee code already exists",
            ) from exc
        except SQLAlchemyError as exc:
            self.session.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Database error",
            ) from exc
        refreshed = self.employee_repo.get_by_id(employee.id)
        return self._to_record(refreshed or employee), finance_requested

    def deactivate_employee(self, actor: Employee, employee_id: int) -> EmployeeRecord:
        self._require_hr(actor)
        employee = self.employee_repo.get_by_id(employee_id)
        if employee is None:
            raise not_found_exception("Employee not found")
        if actor.id == employee.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="HR cannot deactivate their own account",
            )
        if employee.id == SYSTEM_ACTOR_ID:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="System actor cannot be deactivated",
            )
        try:
            employee.is_active = False
            self.session.commit()
        except SQLAlchemyError as exc:
            self.session.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Database error",
            ) from exc
        refreshed = self.employee_repo.get_by_id(employee.id)
        return self._to_record(refreshed or employee)

    def activate_employee(self, actor: Employee, employee_id: int) -> EmployeeRecord:
        self._require_hr(actor)
        employee = self.employee_repo.get_by_id(employee_id)
        if employee is None:
            raise not_found_exception("Employee not found")
        if employee.id == SYSTEM_ACTOR_ID:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="System actor cannot be modified",
            )
        try:
            employee.is_active = True
            self.session.commit()
        except SQLAlchemyError as exc:
            self.session.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Database error",
            ) from exc
        refreshed = self.employee_repo.get_by_id(employee.id)
        return self._to_record(refreshed or employee)

    def list_pending_role_requests(self, actor: Employee) -> list[RoleChangeRequestResponse]:
        self._require_md(actor)
        rows = (
            self.session.query(RoleChangeRequest)
            .filter(RoleChangeRequest.status == "PENDING")
            .order_by(RoleChangeRequest.id)
            .all()
        )
        result: list[RoleChangeRequestResponse] = []
        for row in rows:
            employee = self.employee_repo.get_by_id(row.employee_id)
            result.append(
                RoleChangeRequestResponse(
                    id=row.id,
                    employee_id=row.employee_id,
                    employee_name=employee.name if employee is not None else "",
                    role_code=row.role_code,
                    requested_by=row.requested_by,
                    status=row.status,
                    created_at=row.created_at,
                )
            )
        return result

    def decide_role_request(
        self,
        actor: Employee,
        request_id: int,
        payload: RoleChangeDecisionRequest,
    ) -> RoleChangeRequestResponse:
        self._require_md(actor)
        row = self.session.get(RoleChangeRequest, request_id)
        if row is None:
            raise not_found_exception("Role change request not found")
        if row.status != "PENDING":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Role change request is already decided",
            )
        try:
            row.status = "APPROVED" if payload.decision == "APPROVE" else "REJECTED"
            row.decided_by = actor.id
            row.note = payload.note
            row.decided_at = datetime.now(timezone.utc)
            if payload.decision == "APPROVE":
                self._grant_role(row.employee_id, row.role_code)
            self.session.commit()
        except SQLAlchemyError as exc:
            self.session.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Database error",
            ) from exc
        employee = self.employee_repo.get_by_id(row.employee_id)
        return RoleChangeRequestResponse(
            id=row.id,
            employee_id=row.employee_id,
            employee_name=employee.name if employee is not None else "",
            role_code=row.role_code,
            requested_by=row.requested_by,
            status=row.status,
            created_at=row.created_at,
        )

    def _require_hr(self, actor: Employee) -> None:
        if not has_role(actor, Role.HR_ADMIN):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only HR can manage employees",
            )

    def _require_md(self, actor: Employee) -> None:
        if not has_role(actor, Role.MD):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the MD can decide Finance-role requests",
            )

    def _validate_refs(self, payload: EmployeeCreateRequest | EmployeeUpdateRequest):
        department = self.department_repo.get_by_id(payload.department_id)
        grade = self.grade_repo.get_by_id(payload.grade_id)
        manager = None
        if payload.manager_id is not None:
            manager = self.employee_repo.get_by_id(payload.manager_id)
        unknown_roles = [
            code for code in payload.roles if code not in KNOWN_ASSIGNABLE_ROLES
        ]
        if department is None or grade is None or unknown_roles or (
            payload.manager_id is not None and manager is None
        ):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Unknown department, grade, manager, or role",
            )
        return department, grade, manager, payload.roles

    def _ensure_unique(
        self,
        email: str,
        employee_code: str,
        exclude_id: int | None = None,
    ) -> None:
        existing_email = self.employee_repo.get_by_email(email)
        existing_code = self.employee_repo.get_by_code(employee_code)
        if existing_email is not None and existing_email.id != exclude_id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Employee email or employee code already exists",
            )
        if existing_code is not None and existing_code.id != exclude_id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Employee email or employee code already exists",
            )

    def _replace_roles(self, employee_id: int, role_codes: list[str]) -> None:
        self.session.query(EmployeeRole).filter(
            EmployeeRole.employee_id == employee_id
        ).delete()
        self.session.flush()
        for code in role_codes:
            role = self.role_repo.get_by_code(code)
            if role is None:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Unknown department, grade, manager, or role",
                )
            self.session.add(EmployeeRole(employee_id=employee_id, role_id=role.id))
        self.session.flush()

    def _grant_role(self, employee_id: int, role_code: str) -> None:
        role = self.role_repo.get_by_code(role_code)
        if role is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Unknown department, grade, manager, or role",
            )
        existing = (
            self.session.query(EmployeeRole)
            .filter(
                EmployeeRole.employee_id == employee_id,
                EmployeeRole.role_id == role.id,
            )
            .first()
        )
        if existing is None:
            self.session.add(EmployeeRole(employee_id=employee_id, role_id=role.id))

    def _add_finance_request(self, employee_id: int, requested_by: int) -> None:
        pending = (
            self.session.query(RoleChangeRequest)
            .filter(
                RoleChangeRequest.employee_id == employee_id,
                RoleChangeRequest.role_code == Role.FINANCE.value,
                RoleChangeRequest.status == "PENDING",
            )
            .first()
        )
        if pending is None:
            self.session.add(
                RoleChangeRequest(
                    employee_id=employee_id,
                    role_code=Role.FINANCE.value,
                    requested_by=requested_by,
                    status="PENDING",
                )
            )

    def _to_record(self, employee: Employee) -> EmployeeRecord:
        manager = employee.manager
        if manager is None and employee.manager_id is not None:
            manager = self.employee_repo.get_by_id(employee.manager_id)
        return EmployeeRecord(
            id=employee.id,
            employee_code=employee.employee_code,
            name=employee.name,
            email=employee.email,
            department_id=employee.department_id,
            department=employee.department,
            grade_id=employee.grade_id,
            grade=employee.grade,
            designation=employee.designation,
            manager_id=employee.manager_id,
            manager_name=manager.name if manager is not None else None,
            roles=sorted(roles_of(employee)),
            is_active=employee.is_active,
        )
