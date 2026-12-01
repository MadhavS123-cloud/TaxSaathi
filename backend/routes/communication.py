"""POST /api/communication/send-email sends a reviewed client note as plain text.

Delivery uses Brevo's HTTPS API. Render's free web service blocks outbound
SMTP on ports 25, 465, and 587, so the mailbox is not contacted directly.
"""

import os
import re

import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel

from db.models import User
from dependencies.auth import get_current_user

router = APIRouter(prefix="/api/communication", tags=["Communication"])

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_MAX_BODY = 10_000
_BREVO_URL = "https://api.brevo.com/v3/smtp/email"
_REQUIRED = ("BREVO_API_KEY", "EMAIL_FROM")


class SendEmailRequest(BaseModel):
    to_email: str
    subject: str
    body: str


class MailDeliveryError(Exception):
    def __init__(self, detail: str):
        super().__init__(detail)
        self.detail = detail


def _missing_mail_var() -> str | None:
    for name in _REQUIRED:
        if not os.getenv(name, "").strip():
            return name
    return None


def _validated(payload: SendEmailRequest) -> tuple[str, str, str]:
    to_email = (payload.to_email or "").strip()
    subject = (payload.subject or "").strip()
    body = payload.body if isinstance(payload.body, str) else ""
    if not _EMAIL_RE.fullmatch(to_email):
        raise HTTPException(status_code=400, detail="Enter a valid email address.")
    if not subject:
        raise HTTPException(status_code=400, detail="Subject is required.")
    if not body.strip():
        raise HTTPException(status_code=400, detail="Body is required.")
    if len(body) > _MAX_BODY:
        raise HTTPException(status_code=400, detail="Body must be 10,000 characters or fewer.")
    return to_email, subject, body


def _sender() -> tuple[str, str]:
    email = os.getenv("EMAIL_FROM", "").strip()
    if not _EMAIL_RE.fullmatch(email):
        raise HTTPException(status_code=500, detail="EMAIL_FROM is missing or is not an email address.")
    name = os.getenv("EMAIL_FROM_NAME", "").strip() or "TaxSaathi"
    return email, name


def _brevo_detail(response: httpx.Response, api_key: str) -> str:
    if response.status_code in (401, 403):
        return "Brevo rejected the API key. Check BREVO_API_KEY on the server."
    message = ""
    try:
        payload = response.json()
    except ValueError:
        payload = None
    if isinstance(payload, dict) and isinstance(payload.get("message"), str):
        message = " ".join(payload["message"].split())
    if (
        message
        and len(message) <= 240
        and api_key not in message
    ):
        return f"The email could not be sent. {message}"
    return "The email could not be sent."


def _send_plain(
    api_key: str,
    from_email: str,
    from_name: str,
    to_email: str,
    subject: str,
    body: str,
) -> None:
    try:
        response = httpx.post(
            _BREVO_URL,
            headers={"api-key": api_key, "accept": "application/json"},
            json={
                "sender": {"email": from_email, "name": from_name},
                "to": [{"email": to_email}],
                "subject": subject,
                "textContent": body,
            },
            timeout=15,
        )
    except httpx.HTTPError as exc:
        raise MailDeliveryError("Brevo could not be reached.") from exc
    if response.status_code >= 400:
        raise MailDeliveryError(_brevo_detail(response, api_key))


@router.post("/send-email")
async def send_email(
    payload: SendEmailRequest,
    current_user: User = Depends(get_current_user),
):
    """Send the reviewed draft. The caller must already be signed in."""
    del current_user
    missing = _missing_mail_var()
    if missing:
        raise HTTPException(status_code=500, detail=f"Missing environment variable: {missing}.")
    to_email, subject, body = _validated(payload)
    from_email, from_name = _sender()
    api_key = os.getenv("BREVO_API_KEY", "").strip()
    try:
        await run_in_threadpool(
            _send_plain, api_key, from_email, from_name, to_email, subject, body
        )
    except MailDeliveryError as exc:
        raise HTTPException(status_code=502, detail=exc.detail) from None
    return {"status": "sent"}
