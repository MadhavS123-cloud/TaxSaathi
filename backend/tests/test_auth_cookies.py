"""Refresh-token cookie auth: httpOnly refresh, short access JWT, rotation, logout."""
import os
import sys
from pathlib import Path

import pytest

_this_dir = Path(__file__).resolve().parent
_backend_dir = _this_dir.parent
if str(_backend_dir) not in sys.path:
    sys.path.insert(0, str(_backend_dir))

os.environ["JWT_SECRET"] = "test-secret-for-cookie-auth-32-characters-min"
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ.setdefault("ENV", "development")

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from fastapi.testclient import TestClient

from main import app
from db.session import Base, get_db
from dependencies.auth import (
    ACCESS_TOKEN_TTL_SECONDS,
    REFRESH_COOKIE_NAME,
    REFRESH_TOKEN_TTL_SECONDS,
)

test_engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


def _setup_database():
    import db.models  # noqa: F401
    Base.metadata.create_all(bind=test_engine)
    app.dependency_overrides[get_db] = override_get_db


def _teardown_database():
    app.dependency_overrides.pop(get_db, None)
    Base.metadata.drop_all(bind=test_engine)


@pytest.fixture
def client():
    _setup_database()
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        _teardown_database()


REGISTER = {
    "name": "CA Rajesh Sharma",
    "email": "rajesh@cookie-firm.in",
    "password": "FirmPassword123",
    "firm_name": "Cookie Associates LLP",
}


def _set_cookie_header(response) -> str:
    raw = response.headers.get("set-cookie") or ""
    if not raw:
        raw = ",".join(response.headers.get_list("set-cookie"))
    return raw


def _bearer(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def test_register_sets_httponly_refresh_cookie(client):
    registered = client.post("/auth/register", json=REGISTER)
    assert registered.status_code == 201, registered.text
    body = registered.json()
    assert body["access_token"]
    assert body["expires_in"] == ACCESS_TOKEN_TTL_SECONDS
    assert body["refresh_expires_in"] == REFRESH_TOKEN_TTL_SECONDS
    header = _set_cookie_header(registered).lower()
    assert f"{REFRESH_COOKIE_NAME}=" in header
    assert "httponly" in header
    assert "samesite=lax" in header
    assert "path=/auth" in header
    assert REFRESH_COOKIE_NAME in client.cookies


def test_access_token_required_for_me(client):
    registered = client.post("/auth/register", json=REGISTER)
    assert registered.status_code == 201, registered.text
    token = registered.json()["access_token"]
    assert client.get("/auth/me").status_code == 401
    me = client.get("/auth/me", headers=_bearer(token))
    assert me.status_code == 200, me.text
    assert me.json()["user"]["email"] == REGISTER["email"]


def test_refresh_issues_new_access_token(client):
    registered = client.post("/auth/register", json=REGISTER)
    first = registered.json()["access_token"]
    refreshed = client.post("/auth/refresh")
    assert refreshed.status_code == 200, refreshed.text
    second = refreshed.json()["access_token"]
    assert second
    assert second != first
    me = client.get("/auth/me", headers=_bearer(second))
    assert me.status_code == 200
    assert client.get("/dashboard/summary", headers=_bearer(second)).status_code == 200


def test_refresh_rotates_and_rejects_old_cookie(client):
    client.post("/auth/register", json=REGISTER)
    first_refresh = client.cookies.get(REFRESH_COOKIE_NAME)
    assert first_refresh

    rotated = client.post("/auth/refresh")
    assert rotated.status_code == 200
    second_refresh = client.cookies.get(REFRESH_COOKIE_NAME)
    assert second_refresh
    assert second_refresh != first_refresh

    client.cookies.set(REFRESH_COOKIE_NAME, first_refresh, path="/auth")
    reused = client.post("/auth/refresh")
    assert reused.status_code == 401


def test_logout_revokes_refresh_and_rejects_me(client):
    registered = client.post("/auth/register", json=REGISTER)
    token = registered.json()["access_token"]
    assert client.get("/auth/me", headers=_bearer(token)).status_code == 200

    logged_out = client.post("/auth/logout")
    assert logged_out.status_code == 200, logged_out.text
    assert logged_out.json()["ok"] is True
    assert client.post("/auth/refresh").status_code == 401


def test_bearer_fallback_without_refresh_cookie(client):
    registered = client.post("/auth/register", json=REGISTER)
    token = registered.json()["access_token"]
    client.cookies.clear()
    denied = client.get("/auth/me")
    assert denied.status_code == 401
    me = client.get("/auth/me", headers=_bearer(token))
    assert me.status_code == 200, me.text
    assert me.json()["user"]["email"] == REGISTER["email"]


def test_login_sets_refresh_cookie_and_wrong_password_does_not(client):
    client.post("/auth/register", json=REGISTER)
    client.cookies.clear()

    bad = client.post("/auth/login", json={
        "email": REGISTER["email"],
        "password": "wrong-password",
    })
    assert bad.status_code == 401
    header = _set_cookie_header(bad).lower()
    assert f"{REFRESH_COOKIE_NAME}=" not in header

    good = client.post("/auth/login", json={
        "email": REGISTER["email"],
        "password": REGISTER["password"],
    })
    assert good.status_code == 200, good.text
    header = _set_cookie_header(good).lower()
    assert f"{REFRESH_COOKIE_NAME}=" in header
    assert "httponly" in header
    token = good.json()["access_token"]
    assert client.get("/auth/me", headers=_bearer(token)).status_code == 200


def test_cross_site_origin_uses_samesite_none(client):
    registered = client.post(
        "/auth/register",
        json=REGISTER,
        headers={"Origin": "https://tax-saathi-gamma.vercel.app"},
    )
    assert registered.status_code == 201, registered.text
    header = _set_cookie_header(registered).lower()
    assert "samesite=none" in header
    assert "secure" in header


def test_localhost_to_loopback_ip_is_cross_site(client):
    registered = client.post(
        "/auth/register",
        json=REGISTER,
        headers={"Origin": "http://localhost:5173"},
    )
    assert registered.status_code == 201, registered.text
    header = _set_cookie_header(registered).lower()
    assert "samesite=none" in header
    assert "secure" in header
