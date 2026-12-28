from datetime import datetime
from decimal import Decimal, InvalidOperation

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    field_serializer,
    field_validator,
)

AMOUNT_QUANTUM = Decimal("0.01")
MAX_POLICY_AMOUNT = Decimal("9999999999.99")


def _parse_policy_amount(value: object) -> Decimal:
    if isinstance(value, bool):
        raise ValueError("amount must be a decimal number")
    if isinstance(value, str):
        value = value.strip()
        if not value:
            raise ValueError("amount is required")
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError("amount must be a decimal number") from exc
    if not amount.is_finite():
        raise ValueError("amount must be finite")
    exponent = amount.as_tuple().exponent
    if isinstance(exponent, int) and exponent < -2:
        raise ValueError("amount must have at most two decimal places")
    if amount < Decimal("0.00"):
        raise ValueError("amount cannot be negative")
    if amount > MAX_POLICY_AMOUNT:
        raise ValueError(f"amount cannot exceed {MAX_POLICY_AMOUNT}")
    return amount.quantize(AMOUNT_QUANTUM)


class PolicyLimitResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "id": 1,
                "grade": "JUNIOR",
                "category": "FOOD",
                "max_amount": "250.00",
                "allow_weekend": True,
            }
        }
    )

    id: int
    grade: str
    category: str
    max_amount: Decimal
    allow_weekend: bool

    @field_serializer("max_amount")
    def serialize_amount(self, value: Decimal) -> str:
        return f"{Decimal(str(value)):.2f}"


class PolicyLimitUpdateRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "example": {
                "manager_id": 201,
                "max_amount": "300.00",
                "allow_weekend": True,
                "reason": "Updated junior food allowance",
                "expected_max_amount": "250.00",
                "expected_allow_weekend": True,
            }
        },
    )

    manager_id: int | None = None
    max_amount: Decimal
    allow_weekend: StrictBool
    reason: str = Field(..., max_length=500)
    expected_max_amount: Decimal
    expected_allow_weekend: StrictBool

    @field_validator("max_amount", "expected_max_amount", mode="before")
    @classmethod
    def validate_amount(cls, value: object) -> Decimal:
        return _parse_policy_amount(value)

    @field_validator("reason")
    @classmethod
    def validate_reason(cls, value: str) -> str:
        trimmed = (value or "").strip()
        if not trimmed:
            raise ValueError("reason is required")
        if len(trimmed) > 500:
            raise ValueError("reason must be at most 500 characters")
        return trimmed


class PolicyLimitChangeResponse(BaseModel):
    id: int
    policy_limit_id: int
    grade: str
    category: str
    actor_id: int
    actor_name: str
    old_max_amount: Decimal
    new_max_amount: Decimal
    old_allow_weekend: bool
    new_allow_weekend: bool
    reason: str
    created_at: datetime

    @field_serializer("old_max_amount", "new_max_amount")
    def serialize_amounts(self, value: Decimal) -> str:
        return f"{Decimal(str(value)):.2f}"
