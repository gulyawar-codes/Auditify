from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

MAX_EMAIL_LENGTH = 180


class LoginRequest(BaseModel):
    model_config = ConfigDict(
        extra="ignore",
        json_schema_extra={
            "example": {"email": "e102@company.com", "password": "DemoPass123!"}
        },
    )

    email: EmailStr
    password: str = Field(..., min_length=1)

    @field_validator("email", mode="before")
    @classmethod
    def strip_and_validate_email(cls, value: object) -> object:
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                raise ValueError("Email is required")
            if len(stripped) > MAX_EMAIL_LENGTH:
                raise ValueError(f"Email must be at most {MAX_EMAIL_LENGTH} characters")
            return stripped
        return value

    @field_validator("password")
    @classmethod
    def password_must_not_be_blank(cls, value: str) -> str:
        if value is None or not str(value).strip():
            raise ValueError("password is required")
        return value


class UserProfile(BaseModel):
    id: int
    employee_code: str
    name: str
    email: EmailStr
    department: str
    grade: str
    designation: str
    manager_id: int | None = None
    manager_name: str | None = None
    roles: list[str]
    has_reports: bool = False


class LoginResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "access_token": "<jwt>",
                "token_type": "bearer",
                "user": {
                    "id": 102,
                    "employee_code": "E102",
                    "name": "Rahul Mehta",
                    "email": "e102@company.com",
                    "department": "Sales",
                    "grade": "JUNIOR",
                    "designation": "Junior Associate",
                    "manager_id": 201,
                    "manager_name": "Meera Kapoor",
                    "roles": ["EMPLOYEE"],
                    "has_reports": False,
                },
            }
        }
    )

    access_token: str
    token_type: str = "bearer"
    user: UserProfile


class LogoutResponse(BaseModel):
    detail: str = "Logged out"
