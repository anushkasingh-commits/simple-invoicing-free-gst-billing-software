"""The #1307 migration: three empty columns with checks; every company keeps today's invoice."""

import importlib.util
import uuid
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError

from src.core.config import settings

MIGRATION = Path(__file__).resolve().parents[2] / "migrations" / "20261203000001_add_invoice_design_to_company_profiles.py"

pytestmark = pytest.mark.skipif(
    not settings.DATABASE_URL.startswith("postgres"),
    reason="migrations are Postgres DDL",
)


def _load():
    spec = importlib.util.spec_from_file_location(MIGRATION.stem, MIGRATION)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def conn():
    schema = f"design_{uuid.uuid4().hex[:10]}"
    engine = create_engine(settings.DATABASE_URL, connect_args={"options": f"-csearch_path={schema}"})
    with engine.connect() as connection:
        transaction = connection.begin()
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
        yield connection
        transaction.rollback()
    engine.dispose()


def _columns(conn) -> dict:
    return dict(conn.execute(text(
        "SELECT column_name, is_nullable FROM information_schema.columns "
        "WHERE table_schema = current_schema() AND table_name = 'company_profiles' AND column_name LIKE 'invoice_%'"
    )).all())


def test_existing_companies_get_empty_columns_and_nothing_else_changes(conn):
    conn.execute(text("CREATE TABLE company_profiles (id INTEGER PRIMARY KEY, name VARCHAR NOT NULL)"))
    conn.execute(text("INSERT INTO company_profiles VALUES (1, 'Sharma Store'), (2, 'Mehta Traders')"))

    _load().up(conn)
    _load().up(conn)  # Runs twice harmlessly, as on a fresh database built from the models.

    assert _columns(conn) == {"invoice_design": "YES", "invoice_accent": "YES", "invoice_logo_position": "YES"}
    # NULL = never picked = the default design, which is today's layout.
    assert conn.execute(text(
        "SELECT id, name, invoice_design, invoice_accent, invoice_logo_position FROM company_profiles ORDER BY id"
    )).all() == [(1, "Sharma Store", None, None, None), (2, "Mehta Traders", None, None, None)]

    conn.execute(text(
        "UPDATE company_profiles SET invoice_design = 'classic', invoice_accent = 'maroon', "
        "invoice_logo_position = 'centre' WHERE id = 1"
    ))
    nested = conn.begin_nested()
    with pytest.raises(IntegrityError):
        conn.execute(text("UPDATE company_profiles SET invoice_accent = 'pink' WHERE id = 2"))
    nested.rollback()

    _load().down(conn)
    assert _columns(conn) == {}
