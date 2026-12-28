from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class FinanceReviewRequest(BaseModel):
    model_config = ConfigDict(
        extra="ignore",
        json_schema_extra={
            "example": {
                "finance_id": 301,
                "decision": "APPROVE",
                "note": "Receipt and business purpose verified",
            }
        },
    )

    finance_id: int | None = None
    decision: Literal["APPROVE", "REJECT"]
    note: str = Field(..., max_length=1000)

    @field_validator("note")
    @classmethod
    def note_must_not_be_blank(cls, value: str) -> str:
        trimmed = (value or "").strip()
        if not trimmed:
            raise ValueError("note is required")
        if len(trimmed) > 1000:
            raise ValueError("note must be at most 1000 characters")
        return trimmed
