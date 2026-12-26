from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Identity,
    Integer,
    Numeric,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class PolicyLimitChange(Base):
    __tablename__ = "policy_limit_changes"

    id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)
    policy_limit_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("policy_limits.id"),
        nullable=False,
        index=True,
    )
    actor_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("employees.id"),
        nullable=False,
    )
    old_max_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    new_max_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    old_allow_weekend: Mapped[bool] = mapped_column(Boolean, nullable=False)
    new_allow_weekend: Mapped[bool] = mapped_column(Boolean, nullable=False)
    reason: Mapped[str] = mapped_column(String(500), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
