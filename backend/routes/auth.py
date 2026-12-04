"""
routes/auth.py — Email/password authentication for TaxSaathi.

Endpoints:
  POST /auth/register  — create firm + first user; access JWT + refresh cookie
  POST /auth/login     — access JWT in body; httpOnly refresh cookie
  POST /auth/refresh   — rotate refresh cookie; issue a new access JWT
  POST /auth/logout    — revoke refresh token and clear cookie
  GET  /auth/me        — current user + firm (Bearer access token)

Access JWT: HS256, 15 minutes.
Refresh token: opaque, 7 days, hashed in refresh_tokens, rotated on use.
"""
import hashlib
import os
import secrets
import uuid
from datetime import datetime, timezone, timedelta
from typing import Optional

import jwt
import bcrypt
from fastapi import APIRouter, HTTPException, Request, Response, status, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from db.session import get_db
from db.models import User, Firm, RefreshToken, utcnow
from dependencies.auth import (
    ACCESS_TOKEN_TTL_SECONDS,
    ACCESS_TOKEN_TYP,
    JWT_ALGORITHM,
    REFRESH_COOKIE_NAME,
    REFRESH_TOKEN_TTL_SECONDS,
    as_utc,
    clear_refresh_cookie,
    get_current_user,
    set_refresh_cookie,
)

router = APIRouter(prefix="/auth", tags=["Auth"])


def _hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def _verify_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))
    except Exception:
        return False


class RegisterRequest(BaseModel):
    name: str
    email: str
    password: str
    firm_name: str


class LoginRequest(BaseModel):
    email: str
    password: str


def _jwt_secret() -> str:
    secret = os.getenv("JWT_SECRET", "").strip()
    if not secret:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Server misconfiguration: JWT_SECRET not set.",
        )
    return secret


def _make_access_token(email: str, user_id: str) -> str:
    secret = _jwt_secret()
    now = datetime.now(tz=timezone.utc)
    payload = {
        "sub": email.strip().lower(),
        "uid": str(user_id),
        "typ": ACCESS_TOKEN_TYP,
        "jti": str(uuid.uuid4()),
        "iat": now,
        "exp": now + timedelta(seconds=ACCESS_TOKEN_TTL_SECONDS),
    }
    return jwt.encode(payload, secret, algorithm=JWT_ALGORITHM)


def _hash_refresh_token(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _session_body(user: User, firm: Optional[Firm], access_token: str) -> dict:
    firm_data = {"id": str(firm.id), "name": firm.name} if firm else {"id": "", "name": ""}
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in": ACCESS_TOKEN_TTL_SECONDS,
        "refresh_expires_in": REFRESH_TOKEN_TTL_SECONDS,
        "user": {"id": str(user.id), "name": user.name, "email": user.email, "role": user.role},
        "firm": firm_data,
    }


def _issue_refresh_row(db: Session, user: User, replaced: Optional[RefreshToken] = None) -> tuple[RefreshToken, str]:
    raw = secrets.token_urlsafe(48)
    now = utcnow()
    row = RefreshToken(
        user_id=str(user.id),
        token_hash=_hash_refresh_token(raw),
        expires_at=now + timedelta(seconds=REFRESH_TOKEN_TTL_SECONDS),
        created_at=now,
    )
    db.add(row)
    db.flush()
    if replaced is not None:
        replaced.revoked_at = now
        replaced.replaced_by_id = row.id
    return row, raw


def _revoke_all_refresh_tokens(db: Session, user_id: str) -> None:
    now = utcnow()
    db.query(RefreshToken).filter(
        RefreshToken.user_id == str(user_id),
        RefreshToken.revoked_at.is_(None),
    ).update({"revoked_at": now}, synchronize_session=False)


def _load_refresh_row(db: Session, raw: Optional[str]) -> Optional[RefreshToken]:
    if not raw:
        return None
    token_hash = _hash_refresh_token(raw)
    return db.query(RefreshToken).filter(RefreshToken.token_hash == token_hash).first()


def _attach_refresh(response: Response, request: Request, db: Session, user: User) -> None:
    _row, raw = _issue_refresh_row(db, user)
    db.commit()
    set_refresh_cookie(response, raw, request)


@router.post("/register", status_code=201)
def register(
    body: RegisterRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    """Create a new firm and its first user."""
    email = body.email.strip().lower()

    if not body.name.strip():
        raise HTTPException(status_code=422, detail="Name cannot be empty.")
    if not body.firm_name.strip():
        raise HTTPException(status_code=422, detail="Firm name cannot be empty.")
    if len(body.password) < 8:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Password must be at least 8 characters.",
        )

    if db.query(User).filter(User.email == email).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    firm = Firm(name=body.firm_name.strip())
    db.add(firm)
    db.flush()

    user = User(
        name=body.name.strip(),
        email=email,
        password_hash=_hash_password(body.password),
        firm_id=firm.id,
        role="admin",
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    db.refresh(firm)

    access = _make_access_token(email, str(user.id))
    _attach_refresh(response, request, db, user)
    return _session_body(user, firm, access)


@router.post("/login")
def login(
    body: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    """Authenticate, return a short-lived access JWT, and set the httpOnly refresh cookie."""
    email = body.email.strip().lower()
    user = db.query(User).filter(User.email == email).first()

    if not user or not _verify_password(body.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    firm = db.query(Firm).filter(Firm.id == user.firm_id).first()
    access = _make_access_token(email, str(user.id))
    _attach_refresh(response, request, db, user)
    return _session_body(user, firm, access)


@router.post("/refresh")
def refresh(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    """Validate the refresh cookie, rotate it, and issue a new access token."""
    raw = request.cookies.get(REFRESH_COOKIE_NAME)
    row = _load_refresh_row(db, raw)
    if row is None:
        clear_refresh_cookie(response, request)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired, please sign in again.",
        )

    if row.revoked_at is not None:
        # Reuse of a rotated token — treat as theft and revoke the family.
        _revoke_all_refresh_tokens(db, row.user_id)
        db.commit()
        clear_refresh_cookie(response, request)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired, please sign in again.",
        )

    expires_at = as_utc(row.expires_at)
    if expires_at is None or expires_at <= datetime.now(timezone.utc):
        row.revoked_at = utcnow()
        db.commit()
        clear_refresh_cookie(response, request)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired, please sign in again.",
        )

    user = db.query(User).filter(User.id == str(row.user_id)).first()
    if not user:
        row.revoked_at = utcnow()
        db.commit()
        clear_refresh_cookie(response, request)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or session invalid.",
        )

    _new_row, new_raw = _issue_refresh_row(db, user, replaced=row)
    db.commit()
    set_refresh_cookie(response, new_raw, request)

    firm = db.query(Firm).filter(Firm.id == user.firm_id).first()
    access = _make_access_token(user.email, str(user.id))
    return _session_body(user, firm, access)


@router.post("/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    """Revoke the current refresh token and clear auth cookies."""
    raw = request.cookies.get(REFRESH_COOKIE_NAME)
    row = _load_refresh_row(db, raw)
    if row is not None and row.revoked_at is None:
        row.revoked_at = utcnow()
        db.commit()
    clear_refresh_cookie(response, request)
    return {"ok": True}


@router.get("/me")
def me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Return the signed-in user and firm."""
    firm = db.query(Firm).filter(Firm.id == current_user.firm_id).first()
    return {
        "user": {
            "id": str(current_user.id),
            "name": current_user.name,
            "email": current_user.email,
            "role": current_user.role,
        },
        "firm": {"id": str(firm.id), "name": firm.name} if firm else {"id": "", "name": ""},
    }
