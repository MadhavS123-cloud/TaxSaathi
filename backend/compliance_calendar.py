"""Load and expand the shared compliance deadline calendar."""
import logging
import re
from calendar import monthrange
from datetime import date, datetime
from pathlib import Path
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, field_validator, model_validator

CALENDAR_PATH = Path(__file__).with_name("compliance_calendar.json")
INDIA_TIME = ZoneInfo("Asia/Kolkata")
MIN_WINDOW_DAYS = 1
MAX_WINDOW_DAYS = 120
logger = logging.getLogger(__name__)

Month = Annotated[int, Field(ge=1, le=12)]
Day = Annotated[int, Field(ge=1, le=31)]
Period = Annotated[str, Field(pattern=r"^[0-9]{4}-(0[1-9]|1[0-2])$")]


def _iso_date(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError("Expected an ISO calendar date (YYYY-MM-DD)")
    return date.fromisoformat(value)


IsoDate = Annotated[date, BeforeValidator(_iso_date)]


class CalendarRule(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    form: str = Field(min_length=1)
    category: str = Field(min_length=1)
    frequency: Literal["monthly", "quarterly", "annual", "fixed"]
    due_day: Day | None = None
    due_dates: list[str] = Field(default_factory=list)
    months: list[Month] = Field(default_factory=list)
    due_day_by_month: dict[Month, Day] = Field(default_factory=dict)
    source_note: str = Field(min_length=1)
    verified_on: IsoDate | None = None

    @model_validator(mode="after")
    def validate_schedule(self):
        if (self.due_day is None) == (not self.due_dates):
            raise ValueError("Provide one due day or a list of due dates")
        if self.frequency == "fixed" and self.due_day is not None:
            raise ValueError("Fixed rules require full dates")
        if self.due_dates and (self.months or self.due_day_by_month):
            raise ValueError("Month settings require a due day")

        periods = set()
        for value in self.due_dates:
            if self.frequency == "fixed":
                parsed = date.fromisoformat(value)
                if parsed.isoformat() != value:
                    raise ValueError("Fixed dates must be YYYY-MM-DD")
                period = (parsed.year, parsed.month)
            else:
                if not re.fullmatch(r"(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01])", value):
                    raise ValueError("Recurring dates must be MM-DD")
                period = int(value[:2])
            if period in periods:
                raise ValueError("Only one deadline per rule and due month is supported")
            periods.add(period)

        if len(set(self.months)) != len(self.months):
            raise ValueError("Months must be unique")
        if self.months and not set(self.due_day_by_month) <= set(self.months):
            raise ValueError("Special due days must fall within the scheduled months")
        count = len(self.due_dates) or len(self.months) or 12
        if self.frequency == "quarterly" and count != 4:
            raise ValueError("Quarterly rules require four due months")
        if self.frequency == "annual" and count != 1:
            raise ValueError("Annual rules require one due month")
        return self


class CalendarOverride(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rule_id: str = Field(min_length=1)
    period: Period  # Original due month, YYYY-MM, before any extension.
    new_due_date: IsoDate
    note: str = Field(min_length=1)

    @field_validator("period")
    @classmethod
    def validate_period_year(cls, value):
        if value.startswith("0000"):
            raise ValueError("Override period year must be at least 0001")
        return value


class CalendarConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rules: list[CalendarRule]
    overrides: list[CalendarOverride]

    @model_validator(mode="after")
    def confirm_unique_rules(self):
        if len({rule.id for rule in self.rules}) != len(self.rules):
            raise ValueError("Rule IDs must be unique")
        return self


def load_calendar() -> CalendarConfig:
    return CalendarConfig.model_validate_json(CALENDAR_PATH.read_bytes())


def today_in_india() -> date:
    return datetime.now(INDIA_TIME).date()


def _rule_dates(rule, years):
    if rule.frequency == "fixed":
        yield from (date.fromisoformat(value) for value in rule.due_dates)
        return

    if rule.due_day is not None:
        dates = [(month, rule.due_day_by_month.get(month, rule.due_day)) for month in rule.months or range(1, 13)]
    else:
        dates = [tuple(map(int, value.split("-"))) for value in rule.due_dates]

    for year in years:
        for month, day in dates:
            yield date(year, month, min(day, monthrange(year, month)[1]))


def expand_deadlines(config: CalendarConfig, today: date, days: int) -> list[dict]:
    if not MIN_WINDOW_DAYS <= days <= MAX_WINDOW_DAYS:
        raise ValueError("Window must be between 1 and 120 days")

    rule_ids = {rule.id for rule in config.rules}
    overrides = {}
    # Include source years so an extension can move a deadline into this window.
    end_year = date.fromordinal(min(date.max.toordinal(), today.toordinal() + days - 1)).year
    years = set(range(today.year, end_year + 1))
    for override in config.overrides:
        if override.rule_id not in rule_ids:
            logger.warning("Ignoring compliance override for unknown rule %s", override.rule_id)
            continue
        overrides[override.rule_id, override.period] = override
        years.add(int(override.period[:4]))

    items = []
    for rule in config.rules:
        for nominal in _rule_dates(rule, years):
            period = f"{nominal.year:04d}-{nominal.month:02d}"
            override = overrides.get((rule.id, period))
            due_date = override.new_due_date if override else nominal
            days_left = (due_date - today).days
            if 0 <= days_left < days:
                items.append({
                    "id": rule.id,
                    "name": rule.name,
                    "form": rule.form,
                    "category": rule.category,
                    "due_date": due_date,
                    "days_left": days_left,
                    "source_note": rule.source_note,
                    "verified": rule.verified_on is not None,
                    "override_note": override.note if override else None,
                })
    return sorted(items, key=lambda item: (item["due_date"], item["name"]))
