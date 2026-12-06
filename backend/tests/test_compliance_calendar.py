from datetime import date
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from pydantic import ValidationError

import compliance_calendar as calendar
from db.session import get_db
from dependencies.auth import get_current_user
from routes import deadlines


def test_loads_real_config_and_expands_december_windows():
    config = calendar.load_calendar()
    assert len(config.rules) == 7
    assert all(rule.verified_on is None and "VERIFY" in rule.source_note for rule in config.rules)

    today = date(2026, 12, 6)
    month = calendar.expand_deadlines(config, today, 30)
    assert [(item["id"], item["due_date"], item["days_left"]) for item in month] == [
        ("tds-deposit", date(2026, 12, 7), 1),
        ("gstr-1", date(2026, 12, 11), 5),
        ("advance-tax", date(2026, 12, 15), 9),
        ("gstr-3b", date(2026, 12, 20), 14),
    ]
    assert calendar.expand_deadlines(config, today, 7) == month[:2]


def test_override_period_rejects_year_zero():
    with pytest.raises(ValidationError, match="year must be at least 0001"):
        calendar.CalendarOverride(
            rule_id="gstr-1", period="0000-12", new_due_date="2027-01-05", note="Fixture",
        )


def test_month_end_and_today():
    config = calendar.CalendarConfig.model_validate({
        "rules": [{
            "id": "end", "name": "Month end", "form": "Example", "category": "Test",
            "frequency": "monthly", "due_day": 31, "source_note": "VERIFY before use",
        }],
        "overrides": [],
    })
    items = calendar.expand_deadlines(config, date(2026, 4, 30), 1)
    assert [(item["due_date"], item["days_left"], item["verified"]) for item in items] == [
        (date(2026, 4, 30), 0, False),
    ]
    assert calendar.expand_deadlines(config, date(2026, 4, 29), 1) == []


def test_quarterly_expansion_and_march_deposit():
    config = calendar.load_calendar()
    items = calendar.expand_deadlines(config, date(2026, 10, 4), 120)
    assert [item["due_date"] for item in items if item["name"] == "TDS return quarterly"] == [
        date(2026, 10, 31), date(2027, 1, 31),
    ]
    spring = calendar.expand_deadlines(config, date(2027, 4, 1), 30)
    assert [item["due_date"] for item in spring if item["name"] == "TDS deposit"] == [
        date(2027, 4, 30),
    ]


def test_extension_crosses_year_and_unknown_rule_is_ignored(caplog):
    raw = calendar.load_calendar().model_dump()
    raw["overrides"] = [
        {"rule_id": "gstr-1", "period": "2026-12", "new_due_date": "2027-01-05", "note": "Extension fixture"},
        {"rule_id": "unknown", "period": "2026-12", "new_due_date": "2027-01-01", "note": "Ignore"},
    ]
    config = calendar.CalendarConfig.model_validate(raw)
    result = calendar.expand_deadlines(config, date(2027, 1, 1), 6)
    assert [(item["due_date"], item["override_note"]) for item in result] == [
        (date(2027, 1, 5), "Extension fixture"),
    ]
    assert "Ignoring compliance override for unknown rule unknown" in caplog.text
    assert not any(
        item["form"] == "GSTR-1" for item in calendar.expand_deadlines(config, date(2026, 12, 11), 1)
    )


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "temporary-deadline-test")
    result = FastAPI()
    result.include_router(deadlines.router)
    result.dependency_overrides[get_db] = lambda: None
    return result


def test_authentication_required(app):
    with TestClient(app) as client:
        assert client.get("/api/deadlines").status_code == 401


def test_window_limits(app):
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace()
    with TestClient(app) as client:
        for days in (1, 120):
            assert client.get("/api/deadlines", params={"days": days}).status_code == 200
        for days in (0, 121, 500):
            assert client.get("/api/deadlines", params={"days": days}).status_code == 422


@pytest.mark.parametrize("body", ["{", '{"rules":[{"id":"bad"}],"overrides":[]}'])
def test_malformed_config_is_friendly(app, monkeypatch, tmp_path, body):
    bad_config = tmp_path / "calendar.json"
    bad_config.write_text(body, encoding="utf-8")
    monkeypatch.setattr(calendar, "CALENDAR_PATH", bad_config)
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace()
    with TestClient(app) as client:
        response = client.get("/api/deadlines")
    assert response.status_code == 503
    assert response.json() == {"detail": "Compliance deadlines are temporarily unavailable."}
