from sqlalchemy import text

from app import models as _models  # noqa: F401
from app.db.base import Base
from app.db.session import engine
from app.domain.enums import CATEGORY_SQL_LIST

LEGACY_CATEGORY_MAP = {
    "MEAL": "FOOD",
    "TRAVEL": "CAB_FUEL",
    "LODGING": "BUSINESS",
    "SOFTWARE": "TRAINING",
    "OTHER": "MISC",
}


def init_db() -> list[str]:
    Base.metadata.create_all(bind=engine)
    _migrate_hybrid_schema()
    _migrate_e05_schema()
    return sorted(Base.metadata.tables.keys())


LEGACY_PRESERVATION_REASON = "Existing claim preserved during E05 migration"
PROJ_503_MIGRATION = "PROJ-503-company-limits"
PROJ_505_MIGRATION = "PROJ-505-finance-review"
PROJ_512_MIGRATION = "PROJ-512-organisation-model"
CLAIM_STATUS_CHECK = (
    "status IN ('SUBMITTED', 'AUTO_APPROVED', 'FLAGGED_FOR_AUDIT', "
    "'MANAGER_APPROVED', 'PENDING_FINANCE', 'FINANCE_APPROVED', 'REJECTED')"
)


def _migrate_e05_schema() -> None:
    with engine.begin() as connection:
        connection.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                  name VARCHAR(100) PRIMARY KEY,
                  applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
                )
                """
            )
        )
        connection.execute(
            text("ALTER TABLE expense_claims ADD COLUMN IF NOT EXISTS payable_amount NUMERIC(12, 2)")
        )
        connection.execute(
            text("ALTER TABLE expense_claims ADD COLUMN IF NOT EXISTS reimbursement_reason TEXT")
        )
        connection.execute(
            text(
                "ALTER TABLE expense_claims DROP CONSTRAINT IF EXISTS "
                "ck_expense_claims_payable_amount_range"
            )
        )
        connection.execute(
            text(
                "ALTER TABLE expense_claims ADD CONSTRAINT ck_expense_claims_payable_amount_range "
                "CHECK (payable_amount IS NULL OR (payable_amount >= 0 AND payable_amount <= amount))"
            )
        )

        already_applied = connection.execute(
            text("SELECT 1 FROM schema_migrations WHERE name = :name"),
            {"name": PROJ_503_MIGRATION},
        ).first()
        if already_applied is None:
            connection.execute(
                text(
                    "UPDATE policy_limits SET max_amount = 250.00, allow_weekend = TRUE "
                    "WHERE category = 'FOOD'"
                )
            )
            connection.execute(
                text(
                    "UPDATE policy_limits SET allow_weekend = TRUE "
                    "WHERE category = 'CAB_FUEL'"
                )
            )
            connection.execute(
                text(
                    "UPDATE expense_claims SET payable_amount = amount "
                    "WHERE payable_amount IS NULL"
                )
            )
            connection.execute(
                text(
                    "UPDATE expense_claims SET reimbursement_reason = :reason "
                    "WHERE reimbursement_reason IS NULL"
                ),
                {"reason": LEGACY_PRESERVATION_REASON},
            )
            connection.execute(
                text("INSERT INTO schema_migrations (name) VALUES (:name)"),
                {"name": PROJ_503_MIGRATION},
            )

        _migrate_proj_505(connection)
        _migrate_proj_511(connection)
        _migrate_proj_512(connection)
        _migrate_proj_513(connection)
        _migrate_proj_509(connection)


def _migrate_proj_505(connection) -> None:
    connection.execute(text("ALTER TABLE employees ADD COLUMN IF NOT EXISTS role VARCHAR(20)"))
    connection.execute(
        text(
            "UPDATE employees SET role = 'MANAGER' "
            "WHERE grade = 'MANAGER' AND (role IS NULL OR role = '')"
        )
    )
    connection.execute(
        text(
            "UPDATE employees SET role = 'EMPLOYEE' "
            "WHERE role IS NULL OR role = ''"
        )
    )
    connection.execute(text("ALTER TABLE employees ALTER COLUMN role SET NOT NULL"))
    connection.execute(text("ALTER TABLE employees DROP CONSTRAINT IF EXISTS ck_employees_role"))
    connection.execute(
        text(
            "ALTER TABLE employees ADD CONSTRAINT ck_employees_role "
            "CHECK (role IN ('EMPLOYEE', 'MANAGER', 'FINANCE'))"
        )
    )
    connection.execute(
        text(
            "ALTER TABLE expense_claims ADD COLUMN IF NOT EXISTS "
            "manager_approved_by INTEGER REFERENCES employees(id)"
        )
    )
    status_constraints = connection.execute(
        text(
            """
            SELECT con.conname
            FROM pg_constraint con
            JOIN pg_class rel ON rel.oid = con.conrelid
            WHERE rel.relname = 'expense_claims'
              AND con.contype = 'c'
              AND pg_get_constraintdef(con.oid) ILIKE '%status%'
              AND pg_get_constraintdef(con.oid) NOT ILIKE '%parse_status%'
            """
        )
    ).fetchall()
    for (constraint_name,) in status_constraints:
        connection.execute(
            text(f'ALTER TABLE expense_claims DROP CONSTRAINT IF EXISTS "{constraint_name}"')
        )
    connection.execute(
        text("ALTER TABLE expense_claims DROP CONSTRAINT IF EXISTS ck_expense_claims_status")
    )
    connection.execute(
        text(
            "ALTER TABLE expense_claims ADD CONSTRAINT ck_expense_claims_status "
            f"CHECK ({CLAIM_STATUS_CHECK})"
        )
    )

    already_applied = connection.execute(
        text("SELECT 1 FROM schema_migrations WHERE name = :name"),
        {"name": PROJ_505_MIGRATION},
    ).first()
    if already_applied is None:
        connection.execute(
            text(
                """
                UPDATE expense_claims c
                SET manager_approved_by = log.actor_id
                FROM claim_audit_log log
                WHERE c.manager_approved_by IS NULL
                  AND log.claim_id = c.id
                  AND log.from_status = 'FLAGGED_FOR_AUDIT'
                  AND log.to_status = 'MANAGER_APPROVED'
                """
            )
        )
        connection.execute(
            text("INSERT INTO schema_migrations (name) VALUES (:name)"),
            {"name": PROJ_505_MIGRATION},
        )


def _column_exists(connection, table_name: str, column_name: str) -> bool:
    return (
        connection.execute(
            text(
                """
                SELECT 1
                FROM information_schema.columns
                WHERE table_name = :table_name AND column_name = :column_name
                """
            ),
            {"table_name": table_name, "column_name": column_name},
        ).first()
        is not None
    )


def _migrate_proj_512(connection) -> None:
    connection.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS departments (
              id INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
              name VARCHAR(80) NOT NULL UNIQUE,
              is_active BOOLEAN NOT NULL DEFAULT TRUE
            )
            """
        )
    )
    connection.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS grades (
              id INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
              code VARCHAR(20) NOT NULL UNIQUE,
              name VARCHAR(80) NOT NULL
            )
            """
        )
    )
    connection.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS roles (
              id INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
              code VARCHAR(30) NOT NULL UNIQUE,
              name VARCHAR(80) NOT NULL
            )
            """
        )
    )
    connection.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS employee_roles (
              employee_id INTEGER NOT NULL REFERENCES employees(id),
              role_id INTEGER NOT NULL REFERENCES roles(id),
              PRIMARY KEY (employee_id, role_id)
            )
            """
        )
    )

    for name in ("Engineering", "Sales", "Finance", "HR", "SYSTEM"):
        connection.execute(
            text(
                "INSERT INTO departments (name, is_active) VALUES (:name, TRUE) "
                "ON CONFLICT (name) DO NOTHING"
            ),
            {"name": name},
        )
    for code, name in (
        ("JUNIOR", "Junior"),
        ("SENIOR", "Senior"),
        ("MANAGER", "Manager"),
        ("DIRECTOR", "Director"),
    ):
        connection.execute(
            text(
                "INSERT INTO grades (code, name) VALUES (:code, :name) "
                "ON CONFLICT (code) DO NOTHING"
            ),
            {"code": code, "name": name},
        )
    for code, name in (
        ("EMPLOYEE", "Employee"),
        ("FINANCE", "Finance"),
        ("HR_ADMIN", "HR Admin"),
        ("MD", "Managing Director"),
        ("SYS_ADMIN", "System Admin"),
    ):
        connection.execute(
            text(
                "INSERT INTO roles (code, name) VALUES (:code, :name) "
                "ON CONFLICT (code) DO NOTHING"
            ),
            {"code": code, "name": name},
        )

    connection.execute(text("ALTER TABLE employees DROP CONSTRAINT IF EXISTS ck_employees_grade"))
    connection.execute(
        text(
            "ALTER TABLE employees ADD CONSTRAINT ck_employees_grade "
            "CHECK (grade IN ('JUNIOR', 'SENIOR', 'MANAGER', 'DIRECTOR'))"
        )
    )
    connection.execute(text("ALTER TABLE policy_limits DROP CONSTRAINT IF EXISTS ck_policy_limits_grade"))
    connection.execute(
        text(
            "ALTER TABLE policy_limits ADD CONSTRAINT ck_policy_limits_grade "
            "CHECK (grade IN ('JUNIOR', 'SENIOR', 'MANAGER', 'DIRECTOR'))"
        )
    )

    connection.execute(text("ALTER TABLE employees ADD COLUMN IF NOT EXISTS employee_code VARCHAR(20)"))
    connection.execute(text("ALTER TABLE employees ADD COLUMN IF NOT EXISTS designation VARCHAR(80)"))
    connection.execute(text("ALTER TABLE employees ADD COLUMN IF NOT EXISTS department_id INTEGER"))
    connection.execute(text("ALTER TABLE employees ADD COLUMN IF NOT EXISTS grade_id INTEGER"))
    connection.execute(text("ALTER TABLE employees ADD COLUMN IF NOT EXISTS manager_id INTEGER"))

    connection.execute(
        text(
            """
            INSERT INTO departments (name, is_active)
            SELECT DISTINCT department, TRUE
            FROM employees
            WHERE department IS NOT NULL AND department <> ''
            ON CONFLICT (name) DO NOTHING
            """
        )
    )
    connection.execute(
        text("UPDATE employees SET employee_code = 'E' || id::text WHERE employee_code IS NULL")
    )
    connection.execute(
        text(
            """
            UPDATE employees
            SET designation = CASE grade
                WHEN 'JUNIOR' THEN 'Junior Associate'
                WHEN 'SENIOR' THEN 'Senior Associate'
                WHEN 'MANAGER' THEN 'Manager'
                WHEN 'DIRECTOR' THEN 'Director'
                ELSE 'Employee'
            END
            WHERE designation IS NULL OR designation = ''
            """
        )
    )
    connection.execute(
        text(
            """
            UPDATE employees e
            SET department_id = d.id
            FROM departments d
            WHERE e.department_id IS NULL AND d.name = e.department
            """
        )
    )
    connection.execute(
        text(
            """
            UPDATE employees e
            SET grade_id = g.id
            FROM grades g
            WHERE e.grade_id IS NULL AND g.code = e.grade
            """
        )
    )

    already_applied = connection.execute(
        text("SELECT 1 FROM schema_migrations WHERE name = :name"),
        {"name": PROJ_512_MIGRATION},
    ).first()
    if already_applied is None and _column_exists(connection, "employees", "role"):
        connection.execute(
            text(
                """
                INSERT INTO employee_roles (employee_id, role_id)
                SELECT e.id, r.id
                FROM employees e
                JOIN roles r ON r.code = CASE
                    WHEN e.id = 1 THEN 'SYS_ADMIN'
                    WHEN e.role = 'FINANCE' THEN 'FINANCE'
                    ELSE 'EMPLOYEE'
                END
                ON CONFLICT DO NOTHING
                """
            )
        )
        connection.execute(
            text(
                """
                INSERT INTO employee_roles (employee_id, role_id)
                SELECT e.id, r.id
                FROM employees e
                JOIN roles r ON r.code = 'EMPLOYEE'
                WHERE e.role = 'FINANCE'
                ON CONFLICT DO NOTHING
                """
            )
        )

    connection.execute(text("ALTER TABLE employees ALTER COLUMN employee_code SET NOT NULL"))
    connection.execute(text("ALTER TABLE employees ALTER COLUMN designation SET NOT NULL"))
    connection.execute(text("ALTER TABLE employees ALTER COLUMN department_id SET NOT NULL"))
    connection.execute(text("ALTER TABLE employees ALTER COLUMN grade_id SET NOT NULL"))
    connection.execute(
        text("ALTER TABLE employees DROP CONSTRAINT IF EXISTS employees_employee_code_key")
    )
    connection.execute(
        text(
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_employees_employee_code "
            "ON employees (employee_code)"
        )
    )
    connection.execute(
        text("ALTER TABLE employees DROP CONSTRAINT IF EXISTS employees_department_id_fkey")
    )
    connection.execute(
        text(
            "ALTER TABLE employees ADD CONSTRAINT employees_department_id_fkey "
            "FOREIGN KEY (department_id) REFERENCES departments(id)"
        )
    )
    connection.execute(
        text("ALTER TABLE employees DROP CONSTRAINT IF EXISTS employees_grade_id_fkey")
    )
    connection.execute(
        text(
            "ALTER TABLE employees ADD CONSTRAINT employees_grade_id_fkey "
            "FOREIGN KEY (grade_id) REFERENCES grades(id)"
        )
    )
    connection.execute(
        text("ALTER TABLE employees DROP CONSTRAINT IF EXISTS employees_manager_id_fkey")
    )
    connection.execute(
        text(
            "ALTER TABLE employees ADD CONSTRAINT employees_manager_id_fkey "
            "FOREIGN KEY (manager_id) REFERENCES employees(id)"
        )
    )

    if _column_exists(connection, "employees", "role"):
        connection.execute(text("ALTER TABLE employees DROP CONSTRAINT IF EXISTS ck_employees_role"))
        connection.execute(text("ALTER TABLE employees DROP COLUMN role"))

    if already_applied is None:
        connection.execute(
            text("INSERT INTO schema_migrations (name) VALUES (:name)"),
            {"name": PROJ_512_MIGRATION},
        )


def _migrate_proj_513(connection) -> None:
    connection.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS role_change_requests (
              id INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
              employee_id INTEGER NOT NULL REFERENCES employees(id),
              role_code VARCHAR(30) NOT NULL,
              requested_by INTEGER NOT NULL REFERENCES employees(id),
              status VARCHAR(20) NOT NULL,
              decided_by INTEGER REFERENCES employees(id),
              note VARCHAR(500),
              created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
              decided_at TIMESTAMPTZ,
              CONSTRAINT ck_role_change_requests_status
                CHECK (status IN ('PENDING', 'APPROVED', 'REJECTED'))
            )
            """
        )
    )


def _migrate_proj_509(connection) -> None:
    connection.execute(
        text(
            "CREATE INDEX IF NOT EXISTS ix_claim_audit_log_timestamp_id "
            "ON claim_audit_log (timestamp DESC, id DESC)"
        )
    )


def _migrate_proj_511(connection) -> None:
    connection.execute(
        text("ALTER TABLE employees ADD COLUMN IF NOT EXISTS password_hash VARCHAR(255)")
    )
    connection.execute(
        text(
            "ALTER TABLE employees ADD COLUMN IF NOT EXISTS "
            "is_active BOOLEAN NOT NULL DEFAULT TRUE"
        )
    )
    connection.execute(
        text("UPDATE employees SET is_active = TRUE WHERE is_active IS NULL")
    )


def _migrate_hybrid_schema() -> None:
    with engine.begin() as connection:
        _add_claim_columns(connection)
        _drop_category_checks(connection)
        _remap_legacy_categories(connection)
        _replace_category_checks(connection)


def _add_claim_columns(connection) -> None:
    statements = [
        "ALTER TABLE expense_claims ADD COLUMN IF NOT EXISTS no_of_people INTEGER NOT NULL DEFAULT 1",
        "ALTER TABLE expense_claims ADD COLUMN IF NOT EXISTS description VARCHAR(500)",
        "ALTER TABLE expense_claims ADD COLUMN IF NOT EXISTS receipt_id INTEGER",
        "ALTER TABLE expense_claims ADD COLUMN IF NOT EXISTS parse_status VARCHAR(10) NOT NULL DEFAULT 'PARSED'",
        "ALTER TABLE expense_claims ADD COLUMN IF NOT EXISTS parsed_merchant VARCHAR(160)",
        "ALTER TABLE expense_claims ADD COLUMN IF NOT EXISTS parsed_expense_date DATE",
        "ALTER TABLE expense_claims ADD COLUMN IF NOT EXISTS parsed_amount NUMERIC(12, 2)",
        "ALTER TABLE expense_claims ADD COLUMN IF NOT EXISTS parsed_category VARCHAR(20)",
        "ALTER TABLE expense_claims ALTER COLUMN raw_text DROP NOT NULL",
        "ALTER TABLE expense_claims ALTER COLUMN raw_text SET DEFAULT ''",
        "UPDATE expense_claims SET raw_text = '' WHERE raw_text IS NULL",
        "ALTER TABLE expense_claims ALTER COLUMN raw_text SET NOT NULL",
    ]
    for statement in statements:
        connection.execute(text(statement))


def _remap_legacy_categories(connection) -> None:
    for old, new in LEGACY_CATEGORY_MAP.items():
        connection.execute(
            text("UPDATE expense_claims SET category = :new WHERE category = :old"),
            {"old": old, "new": new},
        )
        connection.execute(
            text("UPDATE policy_limits SET category = :new WHERE category = :old"),
            {"old": old, "new": new},
        )


def _drop_category_checks(connection) -> None:
    connection.execute(
        text("ALTER TABLE expense_claims DROP CONSTRAINT IF EXISTS ck_expense_claims_category")
    )
    connection.execute(
        text("ALTER TABLE policy_limits DROP CONSTRAINT IF EXISTS ck_policy_limits_category")
    )


def _replace_category_checks(connection) -> None:
    connection.execute(
        text("ALTER TABLE expense_claims DROP CONSTRAINT IF EXISTS ck_expense_claims_category")
    )
    connection.execute(
        text(
            f"ALTER TABLE expense_claims ADD CONSTRAINT ck_expense_claims_category "
            f"CHECK (category IN ({CATEGORY_SQL_LIST}))"
        )
    )
    connection.execute(
        text("ALTER TABLE policy_limits DROP CONSTRAINT IF EXISTS ck_policy_limits_category")
    )
    connection.execute(
        text(
            f"ALTER TABLE policy_limits ADD CONSTRAINT ck_policy_limits_category "
            f"CHECK (category IN ({CATEGORY_SQL_LIST}))"
        )
    )
    connection.execute(
        text(
            "ALTER TABLE expense_claims DROP CONSTRAINT IF EXISTS ck_expense_claims_no_of_people_positive"
        )
    )
    connection.execute(
        text(
            "ALTER TABLE expense_claims ADD CONSTRAINT ck_expense_claims_no_of_people_positive "
            "CHECK (no_of_people >= 1)"
        )
    )
    connection.execute(
        text("ALTER TABLE expense_claims DROP CONSTRAINT IF EXISTS ck_expense_claims_parse_status")
    )
    connection.execute(
        text(
            "ALTER TABLE expense_claims ADD CONSTRAINT ck_expense_claims_parse_status "
            "CHECK (parse_status IN ('PARSED', 'FAILED'))"
        )
    )


if __name__ == "__main__":
    tables = init_db()
    print("Initialized tables:", ", ".join(tables))
