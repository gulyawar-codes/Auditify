from fastapi import APIRouter, Depends

from app.api.deps import get_auth_service, get_current_user
from app.models.employee import Employee
from app.schemas.auth import LoginRequest, LoginResponse, LogoutResponse, UserProfile
from app.services.auth_service import AuthService

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post(
    "/login",
    response_model=LoginResponse,
    responses={
        401: {"description": "Invalid email or password"},
        422: {"description": "Validation error"},
        500: {"description": "Database or configuration error"},
    },
)
def login(
    payload: LoginRequest,
    auth_service: AuthService = Depends(get_auth_service),
) -> LoginResponse:
    return auth_service.login(str(payload.email), payload.password)


@router.get(
    "/me",
    response_model=UserProfile,
    responses={
        401: {"description": "Missing, expired, or invalid token"},
        500: {"description": "Database error"},
    },
)
def read_current_user(
    current_user: Employee = Depends(get_current_user),
    auth_service: AuthService = Depends(get_auth_service),
) -> UserProfile:
    return auth_service.to_profile(current_user)


@router.post(
    "/logout",
    response_model=LogoutResponse,
    responses={
        401: {"description": "Missing, expired, or invalid token"},
    },
)
def logout(
    current_user: Employee = Depends(get_current_user),
) -> LogoutResponse:
    return LogoutResponse()
