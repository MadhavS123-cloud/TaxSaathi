"""
dependencies/auth.py - JWT authentication dependencies for TaxSaathi.

Access tokens: short-lived HS256 JWTs (Authorization: Bearer).
Refresh tokens: opaque values in an httpOnly cookie, hashed in the database.

Exports:
- get_current_user / require_jwt_user
- set_refresh_cookie / clear_refresh_cookie
"""

import os
from datetime import datetime, timezone
from typing import Optional
from urllib.parse import urlparse

from fastapi import Depends, HTTPException, Request, Response, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session
import jwt

from db.session import get_db
from db.models import User

ACCESS_TOKEN_TTL_SECONDS = 15 * 60
REFRESH_TOKEN_TTL_SECONDS = 7 * 24 * 60 * 60
JWT_TTL_SECONDS = ACCESS_TOKEN_TTL_SECONDS
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_TYP = "access"

REFRESH_COOKIE_NAME = "taxsaathi_refresh"
REFRESH_COOKIE_PATH = "/auth"
# Legacy name from the httpOnly access-token cookie; still cleared on logout.
LEGACY_ACCESS_COOKIE_NAME = "taxsaathi_token"

_bearer = HTTPBearer(auto_error=False)


def cookie_settings(request: Request, max_age: int) -> dict:
    """HttpOnly cookie flags. SameSite=Lax same-site; None+Secure when cross-site."""
    origin = request.headers.get("origin", "")
    origin_host = urlparse(origin).hostname if origin else None
    api_host = request.url.hostname
    cross_site = bool(origin_host and api_host and origin_host != api_host)
    samesite = "none" if cross_site else "lax"
    env = os.getenv("ENV", "development").lower()
    secure = samesite == "none" or env == "production" or request.url.scheme == "https"
    return {
        "httponly": True,
        "secure": secure,
        "samesite": samesite,
        "max_age": max_age,
        "path": REFRESH_COOKIE_PATH,
    }


def set_refresh_cookie(response: Response, token: str, request: Request) -> None:
    settings = cookie_settings(request, REFRESH_TOKEN_TTL_SECONDS)
    kwargs = dict(settings)
    if settings["samesite"] == "none":
        kwargs["partitioned"] = True
    try:
        response.set_cookie(REFRESH_COOKIE_NAME, token, **kwargs)
    except TypeError:
        kwargs.pop("partitioned", None)
        response.set_cookie(REFRESH_COOKIE_NAME, token, **kwargs)


def _delete_cookie(response: Response, name: str, request: Request, path: str) -> None:
    settings = cookie_settings(request, 0)
    delete_kwargs = {
        "path": path,
        "secure": settings["secure"],
        "httponly": True,
        "samesite": settings["samesite"],
    }
    if settings["samesite"] == "none":
        delete_kwargs["partitioned"] = True
    try:
        response.delete_cookie(name, **delete_kwargs)
    except TypeError:
        delete_kwargs.pop("partitioned", None)
        response.delete_cookie(name, **delete_kwargs)


def clear_refresh_cookie(response: Response, request: Request) -> None:
    _delete_cookie(response, REFRESH_COOKIE_NAME, request, REFRESH_COOKIE_PATH)
    # Also expire a leftover access-token cookie from the previous auth design.
    _delete_cookie(response, LEGACY_ACCESS_COOKIE_NAME, request, "/")
    _delete_cookie(response, REFRESH_COOKIE_NAME, request, "/")


def as_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _extract_access_token(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials],
) -> Optional[str]:
    if credentials is not None and credentials.credentials:
        return credentials.credentials
    # Transitional: old httpOnly access cookie, if still present.
    legacy = request.cookies.get(LEGACY_ACCESS_COOKIE_NAME)
    if legacy:
        return legacy
    return None


def get_current_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer),
    db: Session = Depends(get_db),
) -> User:
    """Authenticate from Authorization: Bearer (short-lived access JWT)."""
    secret = os.getenv("JWT_SECRET", "").strip()
    if not secret:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Server misconfiguration: JWT_SECRET not set.",
        )

    token = _extract_access_token(request, credentials)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        payload = jwt.decode(
            token,
            secret,
            algorithms=[JWT_ALGORITHM],
        )
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired, please sign in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token_typ = payload.get("typ")
    if token_typ is not None and token_typ != ACCESS_TOKEN_TYP:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    email = payload.get("sub")
    uid = payload.get("uid")

    user = None
    if uid:
        user = db.query(User).filter(User.id == str(uid)).first()
    if not user and email:
        user = db.query(User).filter(User.email == email.strip().lower()).first()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or session invalid.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user


def require_jwt_user(
    current_user: User = Depends(get_current_user),
) -> str:
    """Return the authenticated caller email string (backward compatibility)."""
    return current_user.email
