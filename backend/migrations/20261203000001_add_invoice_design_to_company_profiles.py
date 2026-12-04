"""
add_invoice_design_to_company_profiles

How a company's A4 sales invoices look (#1307): the design (standard, modern or
classic), Modern's accent colour and the logo position.

Additive and safe on existing data: three nullable columns with no default, so no
row is rewritten. NULL means "never picked" and prints today's layout.
"""

from sqlalchemy import text

_CONSTRAINTS = (
    (
        "ck_company_profiles_invoice_design",
        "invoice_design IS NULL OR invoice_design IN ('standard', 'modern', 'classic')",
    ),
    (
        "ck_company_profiles_invoice_accent",
        "invoice_accent IS NULL OR invoice_accent IN ('blue', 'maroon', 'green', 'orange', 'purple', 'black')",
    ),
    (
        "ck_company_profiles_invoice_logo_position",
        "invoice_logo_position IS NULL OR invoice_logo_position IN ('left', 'centre')",
    ),
)


def up(conn) -> None:
    conn.execute(text("""
        ALTER TABLE company_profiles
        ADD COLUMN IF NOT EXISTS invoice_design VARCHAR(16),
        ADD COLUMN IF NOT EXISTS invoice_accent VARCHAR(16),
        ADD COLUMN IF NOT EXISTS invoice_logo_position VARCHAR(8)
    """))
    for name, check in _CONSTRAINTS:
        conn.execute(text(f"""
            DO $$
            BEGIN
                IF NOT EXISTS (
                    SELECT 1 FROM pg_constraint
                    WHERE conname = '{name}' AND conrelid = 'company_profiles'::regclass
                ) THEN
                    ALTER TABLE company_profiles ADD CONSTRAINT {name} CHECK ({check});
                END IF;
            END $$;
        """))


def down(conn) -> None:
    for name, _check in _CONSTRAINTS:
        conn.execute(text(f"ALTER TABLE company_profiles DROP CONSTRAINT IF EXISTS {name}"))
    conn.execute(text("""
        ALTER TABLE company_profiles
        DROP COLUMN IF EXISTS invoice_logo_position,
        DROP COLUMN IF EXISTS invoice_accent,
        DROP COLUMN IF EXISTS invoice_design
    """))
