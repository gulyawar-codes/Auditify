from fastapi import HTTPException, status
from sqlalchemy.exc import SQLAlchemyError

from app.core.security import create_access_token, verify_password
from app.domain.roles import role_of
from app.models.employee import Employee
from app.repositories.employee_repository import EmployeeRepository
from app.schemas.auth import LoginResponse, UserProfile

SYSTEM_ACTOR_ID = 1
INVALID_LOGIN = "Invalid email or password"


class AuthService:
    def __init__(self, employee_repo: EmployeeRepository) -> None:
        self.employee_repo = employee_repo

    def login(self, email: str, password: str) -> LoginResponse:
        try:
            employee = self.employee_repo.get_by_email(email)
        except SQLAlchemyError as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Database error",
            ) from exc

        if (
            employee is None
            or employee.id == SYSTEM_ACTOR_ID
            or not employee.is_active
            or not employee.password_hash
            or not verify_password(password, employee.password_hash)
        ):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=INVALID_LOGIN,
            )

        profile = self.to_profile(employee)
        return LoginResponse(
            access_token=create_access_token(employee_id=employee.id, role=profile.role),
            token_type="bearer",
            user=profile,
        )

    def to_profile(self, employee: Employee) -> UserProfile:
        return UserProfile(
            id=employee.id,
            name=employee.name,
            email=employee.email,
            grade=employee.grade,
            department=employee.department,
            role=role_of(employee),
        )
