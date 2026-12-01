"""Client-note delivery through Brevo. No network."""

import httpx
import pytest
from fastapi import HTTPException

from routes.communication import (
    MailDeliveryError,
    SendEmailRequest,
    _brevo_detail,
    _missing_mail_var,
    _send_plain,
    _validated,
)


def test_missing_brevo_key_is_named(monkeypatch):
    monkeypatch.delenv("BREVO_API_KEY", raising=False)
    monkeypatch.setenv("EMAIL_FROM", "desk@firm.in")
    assert _missing_mail_var() == "BREVO_API_KEY"


def test_validated_rejects_a_blank_subject():
    with pytest.raises(HTTPException) as raised:
        _validated(SendEmailRequest(to_email="client@firm.in", subject="  ", body="Hello"))
    assert raised.value.status_code == 400
    assert raised.value.detail == "Subject is required."


def test_send_posts_plain_text_to_brevo(monkeypatch):
    captured = {}

    class Response:
        status_code = 201

        def json(self):
            return {"messageId": "<id@brevo>"}

    def fake_post(url, headers, json, timeout):
        captured["url"] = url
        captured["headers"] = headers
        captured["json"] = json
        captured["timeout"] = timeout
        return Response()

    monkeypatch.setattr("routes.communication.httpx.post", fake_post)
    _send_plain(
        "xkeysib-test",
        "desk@firm.in",
        "TaxSaathi",
        "client@firm.in",
        "Update from your CA firm",
        "Invoices reviewed: 2.",
    )
    assert captured["url"] == "https://api.brevo.com/v3/smtp/email"
    assert captured["headers"]["api-key"] == "xkeysib-test"
    assert captured["timeout"] == 15
    assert captured["json"] == {
        "sender": {"email": "desk@firm.in", "name": "TaxSaathi"},
        "to": [{"email": "client@firm.in"}],
        "subject": "Update from your CA firm",
        "textContent": "Invoices reviewed: 2.",
    }


def test_brevo_rejection_keeps_the_provider_message():
    response = httpx.Response(
        400,
        json={"message": "sender is not valid", "code": "invalid_parameter"},
        request=httpx.Request("POST", "https://api.brevo.com/v3/smtp/email"),
    )
    assert _brevo_detail(response, "xkeysib-test") == "The email could not be sent. sender is not valid"


def test_rejected_api_key_does_not_echo_the_key():
    response = httpx.Response(
        401,
        json={"message": "Key not found"},
        request=httpx.Request("POST", "https://api.brevo.com/v3/smtp/email"),
    )
    detail = _brevo_detail(response, "xkeysib-secret")
    assert "xkeysib-secret" not in detail
    assert "BREVO_API_KEY" in detail


def test_network_failure_is_a_delivery_error(monkeypatch):
    def fake_post(*args, **kwargs):
        raise httpx.ConnectError("timed out")

    monkeypatch.setattr("routes.communication.httpx.post", fake_post)
    with pytest.raises(MailDeliveryError) as raised:
        _send_plain("xkeysib-test", "desk@firm.in", "TaxSaathi", "client@firm.in", "Update", "Hello")
    assert str(raised.value) == "Brevo could not be reached."
