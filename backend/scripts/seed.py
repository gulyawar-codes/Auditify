from decimal import Decimal

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app import models as _models  # noqa: F401
from app.core.security import DEMO_PASSWORD, hash_password
from app.db.session import SessionLocal
from app.models.department import Department
from app.models.employee import Employee
from app.models.employee_role import EmployeeRole
from app.models.grade import Grade
from app.models.policy_limit import PolicyLimit
from app.models.role import Role

SEED_DEPARTMENTS = ("Engineering", "Sales", "Finance", "HR", "SYSTEM")
SEED_GRADES = (
    ("JUNIOR", "Junior"),
    ("SENIOR", "Senior"),
    ("MANAGER", "Manager"),
    ("DIRECTOR", "Director"),
)
SEED_ROLES = (
    ("EMPLOYEE", "Employee"),
    ("FINANCE", "Finance"),
    ("HR_ADMIN", "HR Admin"),
    ("MD", "Managing Director"),
    ("SYS_ADMIN", "System Admin"),
)

SEED_EMPLOYEES: list[dict[str, object]] = [
    {
        "id": 1,
        "name": "System Actor",
        "email": "system@company.com",
        "grade": "MANAGER",
        "department": "SYSTEM",
        "designation": "System Actor",
        "manager_id": None,
        "roles": ["SYS_ADMIN"],
    },
    {
        "id": 101,
        "name": "Ananya Rao",
        "email": "e101@company.com",
        "grade": "JUNIOR",
        "department": "Engineering",
        "designation": "Junior Associate",
        "manager_id": 202,
        "roles": ["EMPLOYEE"],
    },
    {
        "id": 102,
        "name": "Rahul Mehta",
        "email": "e102@company.com",
        "grade": "JUNIOR",
        "department": "Sales",
        "designation": "Junior Associate",
        "manager_id": 203,
        "roles": ["EMPLOYEE"],
    },
    {
        "id": 103,
        "name": "Priya Nair",
        "email": "e103@company.com",
        "grade": "SENIOR",
        "department": "Engineering",
        "designation": "Senior Associate",
        "manager_id": 202,
        "roles": ["EMPLOYEE"],
    },
    {
        "id": 104,
        "name": "Vikram Shah",
        "email": "e104@company.com",
        "grade": "SENIOR",
        "department": "Finance",
        "designation": "Senior Associate",
        "manager_id": 201,
        "roles": ["EMPLOYEE"],
    },
    {
        "id": 105,
        "name": "Isha Gupta",
        "email": "e105@company.com",
        "grade": "JUNIOR",
        "department": "Finance",
        "designation": "Junior Associate",
        "manager_id": 201,
        "roles": ["EMPLOYEE"],
    },
    {
        "id": 106,
        "name": "Aman Khanna",
        "email": "e106@company.com",
        "grade": "JUNIOR",
        "department": "Engineering",
        "designation": "Junior Associate",
        "manager_id": 202,
        "roles": ["EMPLOYEE"],
    },
    {
        "id": 107,
        "name": "Riya Sen",
        "email": "e107@company.com",
        "grade": "SENIOR",
        "department": "Engineering",
        "designation": "Senior Associate",
        "manager_id": 202,
        "roles": ["EMPLOYEE"],
    },
    {
        "id": 108,
        "name": "Karan Malhotra",
        "email": "e108@company.com",
        "grade": "JUNIOR",
        "department": "Engineering",
        "designation": "Junior Associate",
        "manager_id": 204,
        "roles": ["EMPLOYEE"],
    },
    {
        "id": 109,
        "name": "Pooja Bhatt",
        "email": "e109@company.com",
        "grade": "SENIOR",
        "department": "Engineering",
        "designation": "Senior Associate",
        "manager_id": 204,
        "roles": ["EMPLOYEE"],
    },
    {
        "id": 110,
        "name": "Nikhil Bose",
        "email": "e110@company.com",
        "grade": "JUNIOR",
        "department": "Engineering",
        "designation": "Junior Associate",
        "manager_id": 205,
        "roles": ["EMPLOYEE"],
    },
    {
        "id": 111,
        "name": "Tara Singh",
        "email": "e111@company.com",
        "grade": "SENIOR",
        "department": "Engineering",
        "designation": "Senior Associate",
        "manager_id": 205,
        "roles": ["EMPLOYEE"],
    },
    {
        "id": 112,
        "name": "Aditi Rao",
        "email": "e112@company.com",
        "grade": "JUNIOR",
        "department": "Sales",
        "designation": "Junior Associate",
        "manager_id": 203,
        "roles": ["EMPLOYEE"],
    },
    {
        "id": 113,
        "name": "Manish Patel",
        "email": "e113@company.com",
        "grade": "SENIOR",
        "department": "Sales",
        "designation": "Senior Associate",
        "manager_id": 203,
        "roles": ["EMPLOYEE"],
    },
    {
        "id": 114,
        "name": "Sana Qureshi",
        "email": "e114@company.com",
        "grade": "JUNIOR",
        "department": "Sales",
        "designation": "Junior Associate",
        "manager_id": 203,
        "roles": ["EMPLOYEE"],
    },
    {
        "id": 115,
        "name": "Harsh Vardhan",
        "email": "e115@company.com",
        "grade": "SENIOR",
        "department": "Sales",
        "designation": "Senior Associate",
        "manager_id": 203,
        "roles": ["EMPLOYEE"],
    },
    {
        "id": 116,
        "name": "Leela Krishnan",
        "email": "e116@company.com",
        "grade": "JUNIOR",
        "department": "Sales",
        "designation": "Junior Associate",
        "manager_id": 203,
        "roles": ["EMPLOYEE"],
    },
    {
        "id": 117,
        "name": "Mohit Jain",
        "email": "e117@company.com",
        "grade": "SENIOR",
        "department": "Sales",
        "designation": "Senior Associate",
        "manager_id": 203,
        "roles": ["EMPLOYEE"],
    },
    {
        "id": 201,
        "name": "Meera Kapoor",
        "email": "e201@company.com",
        "grade": "MANAGER",
        "department": "Finance",
        "designation": "Finance Manager",
        "manager_id": 302,
        "roles": ["EMPLOYEE"],
    },
    {
        "id": 202,
        "name": "Arjun Iyer",
        "email": "e202@company.com",
        "grade": "MANAGER",
        "department": "Engineering",
        "designation": "Manager",
        "manager_id": 401,
        "roles": ["EMPLOYEE"],
    },
    {
        "id": 203,
        "name": "Neha Sharma",
        "email": "e203@company.com",
        "grade": "MANAGER",
        "department": "Sales",
        "designation": "Sales Manager",
        "manager_id": 401,
        "roles": ["EMPLOYEE"],
    },
    {
        "id": 204,
        "name": "Rohit Verma",
        "email": "e204@company.com",
        "grade": "MANAGER",
        "department": "Engineering",
        "designation": "Engineering Manager",
        "manager_id": 401,
        "roles": ["EMPLOYEE"],
    },
    {
        "id": 205,
        "name": "Sneha Pillai",
        "email": "e205@company.com",
        "grade": "MANAGER",
        "department": "Engineering",
        "designation": "Engineering Manager",
        "manager_id": 401,
        "roles": ["EMPLOYEE"],
    },
    {
        "id": 301,
        "name": "Kavya Menon",
        "email": "e301@company.com",
        "grade": "SENIOR",
        "department": "Finance",
        "designation": "Senior Associate",
        "manager_id": 201,
        "roles": ["EMPLOYEE", "FINANCE"],
    },
    {
        "id": 302,
        "name": "Aditya Rao",
        "email": "e302@company.com",
        "grade": "MANAGER",
        "department": "Finance",
        "designation": "Senior Finance Manager",
        "manager_id": 401,
        "roles": ["EMPLOYEE", "FINANCE"],
    },
    {
        "id": 401,
        "name": "Rohan Das",
        "email": "e401@company.com",
        "grade": "DIRECTOR",
        "department": "Engineering",
        "designation": "Director",
        "manager_id": None,
        "roles": ["EMPLOYEE", "MD"],
    },
    {
        "id": 501,
        "name": "Nisha Verma",
        "email": "e501@company.com",
        "grade": "SENIOR",
        "department": "HR",
        "designation": "Senior Associate",
        "manager_id": 401,
        "roles": ["EMPLOYEE", "HR_ADMIN"],
    },
    {
        "id": 502,
        "name": "Kabir Joshi",
        "email": "e502@company.com",
        "grade": "JUNIOR",
        "department": "HR",
        "designation": "Junior Associate",
        "manager_id": 501,
        "roles": ["EMPLOYEE"],
    },
    {
        "id": 503,
        "name": "Diya Menon",
        "email": "e503@company.com",
        "grade": "SENIOR",
        "department": "HR",
        "designation": "Senior Associate",
        "manager_id": 501,
        "roles": ["EMPLOYEE"],
    },
]

SEED_POLICY_LIMITS: list[dict[str, object]] = [
    {"grade": "JUNIOR", "category": "FOOD", "max_amount": Decimal("250.00"), "allow_weekend": True},
    {"grade": "JUNIOR", "category": "CLIENT_MEAL", "max_amount": Decimal("5000.00"), "allow_weekend": False},
    {"grade": "JUNIOR", "category": "CAB_FUEL", "max_amount": Decimal("3000.00"), "allow_weekend": True},
    {"grade": "JUNIOR", "category": "TRAINING", "max_amount": Decimal("2000.00"), "allow_weekend": True},
    {"grade": "JUNIOR", "category": "BUSINESS", "max_amount": Decimal("4000.00"), "allow_weekend": False},
    {"grade": "JUNIOR", "category": "MISC", "max_amount": Decimal("1500.00"), "allow_weekend": False},
    {"grade": "SENIOR", "category": "FOOD", "max_amount": Decimal("250.00"), "allow_weekend": True},
    {"grade": "SENIOR", "category": "CLIENT_MEAL", "max_amount": Decimal("8000.00"), "allow_weekend": False},
    {"grade": "SENIOR", "category": "CAB_FUEL", "max_amount": Decimal("6000.00"), "allow_weekend": True},
    {"grade": "SENIOR", "category": "TRAINING", "max_amount": Decimal("4000.00"), "allow_weekend": True},
    {"grade": "SENIOR", "category": "BUSINESS", "max_amount": Decimal("7000.00"), "allow_weekend": True},
    {"grade": "SENIOR", "category": "MISC", "max_amount": Decimal("2500.00"), "allow_weekend": False},
    {"grade": "MANAGER", "category": "FOOD", "max_amount": Decimal("250.00"), "allow_weekend": True},
    {"grade": "MANAGER", "category": "CLIENT_MEAL", "max_amount": Decimal("12000.00"), "allow_weekend": True},
    {"grade": "MANAGER", "category": "CAB_FUEL", "max_amount": Decimal("10000.00"), "allow_weekend": True},
    {"grade": "MANAGER", "category": "TRAINING", "max_amount": Decimal("8000.00"), "allow_weekend": True},
    {"grade": "MANAGER", "category": "BUSINESS", "max_amount": Decimal("12000.00"), "allow_weekend": True},
    {"grade": "MANAGER", "category": "MISC", "max_amount": Decimal("4000.00"), "allow_weekend": True},
    {"grade": "DIRECTOR", "category": "FOOD", "max_amount": Decimal("250.00"), "allow_weekend": True},
    {"grade": "DIRECTOR", "category": "CLIENT_MEAL", "max_amount": Decimal("15000.00"), "allow_weekend": True},
    {"grade": "DIRECTOR", "category": "CAB_FUEL", "max_amount": Decimal("12000.00"), "allow_weekend": True},
    {"grade": "DIRECTOR", "category": "TRAINING", "max_amount": Decimal("10000.00"), "allow_weekend": True},
    {"grade": "DIRECTOR", "category": "BUSINESS", "max_amount": Decimal("15000.00"), "allow_weekend": True},
    {"grade": "DIRECTOR", "category": "MISC", "max_amount": Decimal("5000.00"), "allow_weekend": True},
]


def _upsert_lookups(session: Session) -> tuple[dict[str, Department], dict[str, Grade], dict[str, Role]]:
    departments: dict[str, Department] = {}
    for name in SEED_DEPARTMENTS:
        row = session.scalars(select(Department).where(Department.name == name)).first()
        if row is None:
            row = Department(name=name, is_active=True)
            session.add(row)
            session.flush()
        departments[name] = row

    grades: dict[str, Grade] = {}
    for code, name in SEED_GRADES:
        row = session.scalars(select(Grade).where(Grade.code == code)).first()
        if row is None:
            row = Grade(code=code, name=name)
            session.add(row)
            session.flush()
        grades[code] = row

    roles: dict[str, Role] = {}
    for code, name in SEED_ROLES:
        row = session.scalars(select(Role).where(Role.code == code)).first()
        if row is None:
            row = Role(code=code, name=name)
            session.add(row)
            session.flush()
        roles[code] = row
    return departments, grades, roles


def _set_employee_roles(session: Session, employee: Employee, role_codes: list[str], roles: dict[str, Role]) -> None:
    session.query(EmployeeRole).filter(EmployeeRole.employee_id == employee.id).delete()
    session.flush()
    for code in role_codes:
        session.add(EmployeeRole(employee_id=employee.id, role_id=roles[code].id))
    session.flush()


def _upsert_employees(session: Session) -> None:
    password_hash = hash_password(DEMO_PASSWORD)
    departments, grades, roles = _upsert_lookups(session)

    # Insert managers before reports so manager_id foreign keys succeed.
    ordered = sorted(SEED_EMPLOYEES, key=lambda row: 0 if row["manager_id"] is None else 1)
    pending_managers: list[tuple[Employee, int | None]] = []

    for row in ordered:
        locked_id = int(row["id"])
        email = str(row["email"]).strip().lower()
        name = str(row["name"])
        grade = str(row["grade"])
        department = str(row["department"])
        designation = str(row["designation"])
        manager_id = row["manager_id"]
        manager_id = int(manager_id) if manager_id is not None else None

        existing = session.scalars(
            select(Employee).where(func.lower(Employee.email) == email)
        ).first()

        if existing is None:
            existing_by_id = session.get(Employee, locked_id)
            if existing_by_id is not None:
                raise ValueError(
                    f"Employee id {locked_id} is already assigned to "
                    f"{existing_by_id.email!r}, expected {email!r}."
                )
            existing = Employee(
                id=locked_id,
                employee_code=f"E{locked_id}",
                name=name,
                email=email,
                grade=grade,
                department=department,
                designation=designation,
                department_id=departments[department].id,
                grade_id=grades[grade].id,
                manager_id=None,
                password_hash=password_hash,
                is_active=True,
            )
            session.add(existing)
            session.flush()
        else:
            existing.email = email
            existing.name = name
            existing.employee_code = f"E{existing.id}"
            existing.grade = grade
            existing.department = department
            existing.designation = designation
            existing.department_id = departments[department].id
            existing.grade_id = grades[grade].id
            existing.is_active = True
            existing.password_hash = password_hash

        pending_managers.append((existing, manager_id))
        _set_employee_roles(session, existing, [str(code) for code in row["roles"]], roles)

    session.flush()
    for employee, manager_id in pending_managers:
        employee.manager_id = manager_id

    session.flush()
    session.execute(
        text(
            "SELECT setval("
            "pg_get_serial_sequence('employees', 'id'), "
            "(SELECT MAX(id) FROM employees)"
            ");"
        )
    )


def _upsert_policy_limits(session: Session) -> None:
    session.execute(
        text(
            "DELETE FROM policy_limits WHERE category IN "
            "('MEAL', 'TRAVEL', 'LODGING', 'SOFTWARE', 'OTHER')"
        )
    )
    for row in SEED_POLICY_LIMITS:
        grade = str(row["grade"])
        category = str(row["category"])
        max_amount = row["max_amount"]
        allow_weekend = bool(row["allow_weekend"])

        existing = session.scalars(
            select(PolicyLimit).where(
                PolicyLimit.grade == grade,
                PolicyLimit.category == category,
            )
        ).first()

        if existing is not None:
            continue

        session.add(
            PolicyLimit(
                grade=grade,
                category=category,
                max_amount=max_amount,
                allow_weekend=allow_weekend,
            )
        )

    session.flush()


def seed_database() -> tuple[int, int]:
    session = SessionLocal()
    try:
        _upsert_employees(session)
        _upsert_policy_limits(session)
        employee_count = session.scalar(select(func.count()).select_from(Employee)) or 0
        policy_count = session.scalar(select(func.count()).select_from(PolicyLimit)) or 0
        session.commit()
        return int(employee_count), int(policy_count)
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


if __name__ == "__main__":
    employees_total, policies_total = seed_database()
    print(f"Seeded employees: {employees_total}, policy_limits: {policies_total}")
