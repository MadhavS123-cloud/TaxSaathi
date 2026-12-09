"""DATABASE_URL handling for PostgreSQL on the Vultr server."""
import pytest

from db.session import build_database_url, create_db_engine, normalize_database_url


def test_local_postgres_url_is_not_forced_onto_ssl(monkeypatch):
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql://taxsaathi:secret@127.0.0.1:5432/taxsaathi",
    )
    assert build_database_url() == (
        "postgresql+psycopg2://taxsaathi:secret@127.0.0.1:5432/taxsaathi"
    )


def test_postgres_scheme_alias_and_query_string(monkeypatch):
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgres://taxsaathi:secret@127.0.0.1:5432/taxsaathi?sslmode=disable",
    )
    url = build_database_url()
    assert url.startswith("postgresql+psycopg2://")
    assert url.endswith("?sslmode=disable")
    assert url.count("sslmode") == 1


def test_driver_url_is_left_alone():
    url = "postgresql+psycopg2://taxsaathi:secret@127.0.0.1:5432/taxsaathi"
    assert normalize_database_url(url) == url


def test_blank_url_uses_sqlite_in_development(monkeypatch):
    monkeypatch.setenv("ENV", "development")
    monkeypatch.setenv("DATABASE_URL", "  ")
    assert build_database_url().startswith("sqlite:///")


def test_production_requires_database_url(monkeypatch):
    monkeypatch.setenv("ENV", "production")
    monkeypatch.setenv("DATABASE_URL", "")
    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        build_database_url()


def test_postgres_failure_does_not_fall_back_to_sqlite(monkeypatch):
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql://taxsaathi:secret@127.0.0.1:1/taxsaathi",
    )
    with pytest.raises(RuntimeError, match="PostgreSQL") as raised:
        create_db_engine()
    assert "secret" not in str(raised.value)
