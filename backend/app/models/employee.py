from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Identity, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Employee(Base):
    __tablename__ = "employees"
    __table_args__ = (
        CheckConstraint(
            "grade IN ('JUNIOR', 'SENIOR', 'MANAGER', 'DIRECTOR')",
            name="ck_employees_grade",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)
    employee_code: Mapped[str] = mapped_column(String(20), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(180), nullable=False, unique=True)
    grade: Mapped[str] = mapped_column(String(20), nullable=False)
    department: Mapped[str] = mapped_column(String(80), nullable=False)
    designation: Mapped[str] = mapped_column(String(80), nullable=False)
    department_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("departments.id"),
        nullable=False,
    )
    grade_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("grades.id"),
        nullable=False,
    )
    manager_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("employees.id"),
        nullable=True,
    )
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default="true",
    )

    role_links = relationship("EmployeeRole", cascade="all, delete-orphan")
    manager = relationship("Employee", remote_side=[id], foreign_keys=[manager_id])
