from fastapi import APIRouter, Depends, Response, status

from app.api.deps import get_current_user, get_employee_service
from app.models.employee import Employee
from app.schemas.employees import (
    EmployeeCreateRequest,
    EmployeeRecord,
    EmployeeUpdateRequest,
    LookupItem,
    RoleChangeDecisionRequest,
    RoleChangeRequestResponse,
    TeamMemberRecord,
)
from app.services.employee_service import EmployeeService

router = APIRouter(tags=["employees"])


@router.get("/api/employees", response_model=list[EmployeeRecord])
def list_employees(
    current_user: Employee = Depends(get_current_user),
    service: EmployeeService = Depends(get_employee_service),
) -> list[EmployeeRecord]:
    return service.list_employees(current_user)


@router.get("/api/employees/me/team", response_model=list[TeamMemberRecord])
def list_my_team(
    current_user: Employee = Depends(get_current_user),
    service: EmployeeService = Depends(get_employee_service),
) -> list[TeamMemberRecord]:
    return service.list_my_team(current_user)


@router.get("/api/departments", response_model=list[LookupItem])
def list_departments(
    current_user: Employee = Depends(get_current_user),
    service: EmployeeService = Depends(get_employee_service),
) -> list[LookupItem]:
    return service.list_departments(current_user)


@router.get("/api/grades", response_model=list[LookupItem])
def list_grades(
    current_user: Employee = Depends(get_current_user),
    service: EmployeeService = Depends(get_employee_service),
) -> list[LookupItem]:
    return service.list_grades(current_user)


@router.post("/api/employees", response_model=EmployeeRecord)
def create_employee(
    payload: EmployeeCreateRequest,
    response: Response,
    current_user: Employee = Depends(get_current_user),
    service: EmployeeService = Depends(get_employee_service),
) -> EmployeeRecord:
    record, finance_pending = service.create_employee(current_user, payload)
    response.status_code = (
        status.HTTP_202_ACCEPTED if finance_pending else status.HTTP_201_CREATED
    )
    return record


@router.patch("/api/employees/{employee_id}", response_model=EmployeeRecord)
def update_employee(
    employee_id: int,
    payload: EmployeeUpdateRequest,
    response: Response,
    current_user: Employee = Depends(get_current_user),
    service: EmployeeService = Depends(get_employee_service),
) -> EmployeeRecord:
    record, finance_pending = service.update_employee(current_user, employee_id, payload)
    if finance_pending:
        response.status_code = status.HTTP_202_ACCEPTED
    return record


@router.post("/api/employees/{employee_id}/deactivate", response_model=EmployeeRecord)
def deactivate_employee(
    employee_id: int,
    current_user: Employee = Depends(get_current_user),
    service: EmployeeService = Depends(get_employee_service),
) -> EmployeeRecord:
    return service.deactivate_employee(current_user, employee_id)


@router.post("/api/employees/{employee_id}/activate", response_model=EmployeeRecord)
def activate_employee(
    employee_id: int,
    current_user: Employee = Depends(get_current_user),
    service: EmployeeService = Depends(get_employee_service),
) -> EmployeeRecord:
    return service.activate_employee(current_user, employee_id)


@router.get("/api/role-change-requests", response_model=list[RoleChangeRequestResponse])
def list_role_change_requests(
    current_user: Employee = Depends(get_current_user),
    service: EmployeeService = Depends(get_employee_service),
) -> list[RoleChangeRequestResponse]:
    return service.list_pending_role_requests(current_user)


@router.post(
    "/api/role-change-requests/{request_id}/decision",
    response_model=RoleChangeRequestResponse,
)
def decide_role_change_request(
    request_id: int,
    payload: RoleChangeDecisionRequest,
    current_user: Employee = Depends(get_current_user),
    service: EmployeeService = Depends(get_employee_service),
) -> RoleChangeRequestResponse:
    return service.decide_role_request(current_user, request_id, payload)
