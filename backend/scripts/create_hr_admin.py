from sqlalchemy import select

from app.core.security import DEMO_PASSWORD, hash_password
from app.db.session import SessionLocal
from app.domain.roles import has_role
from app.models.department import Department
from app.models.employee import Employee
from app.models.employee_role import EmployeeRole
from app.models.grade import Grade
from app.models.role import Role
from app.repositories.employee_repository import EmployeeRepository
from scripts.init_db import init_db
from scripts.seed import seed_database

HR_EMAIL = "e501@company.com"
HR_NAME = "Nisha Verma"


def create_hr_admin() -> str:
    init_db()
    seed_database()
    session = SessionLocal()
    try:
        repo = EmployeeRepository(session)
        for employee in repo.list_all():
            if employee.is_active and has_role(employee, "HR_ADMIN"):
                return f"HR admin already exists: {employee.email}"

        existing = repo.get_by_email(HR_EMAIL)
        hr_role = session.scalars(select(Role).where(Role.code == "HR_ADMIN")).first()
        employee_role = session.scalars(select(Role).where(Role.code == "EMPLOYEE")).first()
        if hr_role is None or employee_role is None:
            raise RuntimeError("HR_ADMIN role is not seeded")

        if existing is not None:
            if existing.email != HR_EMAIL:
                raise RuntimeError(f"Email {HR_EMAIL} belongs to another employee")
            session.add(EmployeeRole(employee_id=existing.id, role_id=hr_role.id))
            existing.is_active = True
            session.commit()
            return f"Granted HR_ADMIN to {existing.email}"

        department = session.scalars(select(Department).where(Department.name == "HR")).first()
        grade = session.scalars(select(Grade).where(Grade.code == "SENIOR")).first()
        manager = repo.get_by_id(401)
        if department is None or grade is None:
            raise RuntimeError("HR department or SENIOR grade is missing")

        employee = Employee(
            employee_code="E501",
            name=HR_NAME,
            email=HR_EMAIL,
            grade=grade.code,
            department=department.name,
            designation="Senior Associate",
            department_id=department.id,
            grade_id=grade.id,
            manager_id=manager.id if manager is not None else None,
            password_hash=hash_password(DEMO_PASSWORD),
            is_active=True,
        )
        session.add(employee)
        session.flush()
        employee.employee_code = f"E{employee.id}"
        session.add(EmployeeRole(employee_id=employee.id, role_id=employee_role.id))
        session.add(EmployeeRole(employee_id=employee.id, role_id=hr_role.id))
        session.commit()
        return f"Created HR admin {employee.email}"
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


if __name__ == "__main__":
    print(create_hr_admin())
