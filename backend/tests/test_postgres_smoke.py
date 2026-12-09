"""Smoke test against a real PostgreSQL database.

Skipped unless TEST_DATABASE_URL is set. The database name must end with
`_test`. The test drops and recreates the public schema in that database.
"""
import os
import subprocess
import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine.url import make_url
from sqlalchemy.orm import Session

from db.models import Activity, Document, Firm, RefreshToken
from db.session import normalize_database_url
from scripts.migrate_neon_to_postgres import migrate_database
from tests.test_migrate_from_neon import _seed

pytestmark = pytest.mark.skipif(
    not os.getenv("TEST_DATABASE_URL"),
    reason="Set TEST_DATABASE_URL to a PostgreSQL database whose name ends with _test.",
)

BACKEND = Path(__file__).resolve().parents[1]


def _postgres_url() -> str:
    raw = os.environ["TEST_DATABASE_URL"]
    name = make_url(raw).database or ""
    if not name.endswith("_test"):
        pytest.skip("TEST_DATABASE_URL database name must end with _test")
    return normalize_database_url(raw)


def _reset_public(url: str) -> None:
    engine = create_engine(url, pool_pre_ping=True)
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
        conn.execute(text("GRANT ALL ON SCHEMA public TO CURRENT_USER"))
    engine.dispose()


def test_models_and_neon_copy_round_trip_on_postgres(tmp_path, monkeypatch):
    url = _postgres_url()
    _reset_public(url)
    monkeypatch.setenv("ENV", "production")
    monkeypatch.setenv("DATABASE_URL", os.environ["TEST_DATABASE_URL"])

    from db.session import create_db_engine

    app_engine = create_db_engine()
    try:
        with app_engine.connect() as conn:
            assert conn.execute(text("SELECT 1")).scalar() == 1
        assert app_engine.dialect.name == "postgresql"
    finally:
        app_engine.dispose()

    source_url = "sqlite:///" + (tmp_path / "neon.db").as_posix()
    source = create_engine(source_url)
    _seed(source)
    source.dispose()

    summary = migrate_database(source_url, url)
    assert summary["tables"]["firms"] == 1
    assert summary["tables"]["activities"] == 1
    assert summary["tables"]["refresh_tokens"] == 2

    engine = create_engine(url)
    with Session(engine) as db:
        assert db.get(Firm, "firm-1").name == "Sharma & Associates"
        document = db.get(Document, "doc-1")
        assert document.extracted_json["invoice_number"] == "INV-1001"
        assert db.get(RefreshToken, "token-old").replaced_by_id == "token-new"
        assert db.get(Activity, 42) is not None
        db.add(Activity(type="note", description="after copy", owner="rajesh@firm.in"))
        db.commit()
        created = db.query(Activity).filter_by(description="after copy").one()
        assert created.id == 43

    source = create_engine(source_url)
    with Session(source) as db:
        db.get(Firm, "firm-1").name = "Sharma LLP"
        db.commit()
    source.dispose()

    again = migrate_database(source_url, url)
    assert again["tables"]["firms"] == 1
    assert again["tables"]["activities"] == 1
    with Session(engine) as db:
        assert db.get(Firm, "firm-1").name == "Sharma LLP"
        assert db.get(Activity, 42) is not None
        assert db.query(Activity).filter_by(description="after copy").count() == 1
        assert db.query(Activity).count() == 2
    engine.dispose()


def test_alembic_upgrade_head_on_postgres():
    url = _postgres_url()
    alembic = Path(sys.executable).with_name("alembic")
    if not alembic.exists():
        pytest.skip("alembic is not installed in this environment")
    env = os.environ.copy()
    env["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]
    env["ENV"] = "development"
    for _ in range(2):
        result = subprocess.run(
            [str(alembic), "upgrade", "head"],
            cwd=BACKEND,
            env=env,
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, result.stderr

    engine = create_engine(url)
    with engine.connect() as conn:
        version = conn.execute(text("SELECT version_num FROM alembic_version")).scalar()
    engine.dispose()
    assert version == "b2c3d4e5f6a7"
