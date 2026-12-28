from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class EmployeeRecord(BaseModel):
    id: int
    employee_code: str
    name: str
    email: EmailStr
    department_id: int
    department: str
    grade_id: int
    grade: str
    designation: str
    manager_id: int | None = None
    manager_name: str | None = None
    roles: list[str]
    is_active: bool


class EmployeeCreateRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    employee_code: str = Field(..., min_length=1, max_length=20)
    name: str = Field(..., min_length=1, max_length=120)
    email: EmailStr
    password: str = Field(..., min_length=1)
    department_id: int
    grade_id: int
    designation: str = Field(..., min_length=1, max_length=80)
    manager_id: int | None = None
    roles: list[str] = Field(..., min_length=1)

    @field_validator("employee_code", "name", "designation", "password")
    @classmethod
    def strip_required(cls, value: str) -> str:
        cleaned = (value or "").strip()
        if not cleaned:
            raise ValueError("value is required")
        return cleaned

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @field_validator("roles")
    @classmethod
    def normalize_roles(cls, value: list[str]) -> list[str]:
        cleaned = [str(item).strip().upper() for item in value if str(item).strip()]
        if not cleaned:
            raise ValueError("roles is required")
        return cleaned


class EmployeeUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    employee_code: str = Field(..., min_length=1, max_length=20)
    name: str = Field(..., min_length=1, max_length=120)
    email: EmailStr
    department_id: int
    grade_id: int
    designation: str = Field(..., min_length=1, max_length=80)
    manager_id: int | None = None
    roles: list[str] = Field(..., min_length=1)

    @field_validator("employee_code", "name", "designation")
    @classmethod
    def strip_required(cls, value: str) -> str:
        cleaned = (value or "").strip()
        if not cleaned:
            raise ValueError("value is required")
        return cleaned

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @field_validator("roles")
    @classmethod
    def normalize_roles(cls, value: list[str]) -> list[str]:
        cleaned = [str(item).strip().upper() for item in value if str(item).strip()]
        if not cleaned:
            raise ValueError("roles is required")
        return cleaned


class RoleChangeRequestResponse(BaseModel):
    id: int
    employee_id: int
    employee_name: str
    role_code: str
    requested_by: int
    status: str
    created_at: datetime


class RoleChangeDecisionRequest(BaseModel):
    decision: str
    note: str = Field(..., min_length=1, max_length=500)

    @field_validator("decision")
    @classmethod
    def validate_decision(cls, value: str) -> str:
        cleaned = (value or "").strip().upper()
        if cleaned not in {"APPROVE", "REJECT"}:
            raise ValueError("decision must be APPROVE or REJECT")
        return cleaned

    @field_validator("note")
    @classmethod
    def strip_note(cls, value: str) -> str:
        cleaned = (value or "").strip()
        if not cleaned:
            raise ValueError("note is required")
        return cleaned


class LookupItem(BaseModel):
    id: int
    code: str | None = None
    name: str


class TeamMemberRecord(BaseModel):
    id: int
    employee_code: str
    name: str
    email: EmailStr
    department: str
    grade: str
    designation: str
    is_active: bool
    pending_claims_count: int = 0
