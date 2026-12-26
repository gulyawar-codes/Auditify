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
