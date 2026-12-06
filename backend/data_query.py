"""Validate and run read-only plans against a caller's TaxSaathi records."""
import json
import re
from datetime import date, datetime, time, timedelta, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import false, func
from sqlalchemy.orm import Session

from db.models import Case, Client, Document, ReviewItem, User

QUESTION_LIMIT = 500
ROW_LIMIT = 50
INDIA_TIME = timezone(timedelta(hours=5, minutes=30))
REVIEW_LABEL = "Draft - CA review required"
UNMAPPED = "I can't answer that from your data yet."

ENTITY_COLUMNS = {
    "clients": (Client, (Client.legal_name, Client.gstin, Client.created_at)),
    "cases": (Case, (Case.title, Case.client, Case.assessment_year, Case.status, Case.created_at)),
    "documents": (Document, (Document.filename, Document.status, Document.created_at)),
    "review_items": (ReviewItem, (ReviewItem.title, ReviewItem.item_type, ReviewItem.status, ReviewItem.created_at)),
}
CONTAINS_FIELDS = {"legal_name", "title", "client", "filename"}


class DataFilter(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    field: str
    op: Literal["eq", "gt", "lt", "gte", "lte", "contains"]
    value: str = Field(min_length=1, max_length=200)


class DataSort(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    field: str
    direction: Literal["asc", "desc"]


class DataPlan(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    entity: str
    filters: list[DataFilter] = Field(max_length=12)
    sort: DataSort | None = None
    limit: int = Field(ge=1)


def parse_data_plan(content: str) -> DataPlan | None:
    text = content.strip().removeprefix("```").removesuffix("```")
    start = re.search(r"\{|\bnull\b", text)
    if start is None:
        raise ValueError("No query plan")
    payload, _ = json.JSONDecoder().raw_decode(text, start.start())
    return None if payload is None else DataPlan.model_validate(payload)


def plan_messages(question):
    today = datetime.now(INDIA_TIME).date().isoformat()
    entities = "\n".join(
        f"{entity}: {', '.join(column.key for column in columns)}"
        for entity, (_, columns) in ENTITY_COLUMNS.items()
    )
    return [
        (
            "system",
            f"""Translate the question into one read-only TaxSaathi record-listing plan.
Today in India is {today}. Resolve relative dates to explicit YYYY-MM-DD values.
Return only one JSON object of this shape:
{{"entity":"...", "filters":[{{"field":"...", "op":"eq", "value":"..."}}],
"sort":{{"field":"...", "direction":"asc"}}, "limit":50}}
Use an empty list for no filters and null for no sort. Combine filters with AND.
Allowed entities and fields:
{entities}
eq is allowed on all listed fields. contains is literal, case-insensitive and only allowed
on legal_name, title, client and filename. gt, lt, gte and lte are allowed only on created_at.
Use ascending or descending sorting on a listed field only (asc or desc).
Documents are file records. created_at is the record date, never the invoice date.
Use stored status values when specified: cases PENDING, MATCHED or EXCEPTION;
documents processing, extracted or failed; review items pending, approved or rejected.
Users can query only their own authorized records. Never add a firm or owner filter.
For tax law, aggregates, writes, cross-firm requests, or any request you cannot map using
these fields and operations, return only JSON null. Do not write SQL, code or prose.""",
        ),
        ("human", question),
    ]


def empty_result():
    return {
        "interpreted_as": UNMAPPED,
        "columns": [],
        "rows": [],
        "count": 0,
        "total_matches": 0,
        "review_label": REVIEW_LABEL,
    }


def _date_filter(column, op, value):
    day = date.fromisoformat(value)
    if day.isoformat() != value:
        raise ValueError("Expected YYYY-MM-DD")
    # The database stores naive UTC timestamps, while users ask about Indian calendar dates.
    start = datetime.combine(day, time.min, INDIA_TIME).astimezone(timezone.utc).replace(tzinfo=None)
    if op == "lt":
        return column < start
    if op == "gte":
        return column >= start
    end = start + timedelta(days=1)
    if op == "gt":
        return column >= end
    if op == "lte":
        return column < end
    return (column >= start) & (column < end)


def _filter_expression(columns, item):
    column = columns.get(item.field)
    if column is None or "\x00" in item.value:
        raise ValueError("Invalid filter")
    if item.op == "contains" and item.field in CONTAINS_FIELDS:
        return column.icontains(item.value, autoescape=True)
    if item.field == "created_at" and item.op != "contains":
        return _date_filter(column, item.op, item.value)
    if item.op == "eq":
        if item.field == "status":
            return func.lower(column) == item.value.lower()
        return column == item.value
    raise ValueError("Unsupported filter operator")


def _case_scope(user):
    if user.firm_id is not None:
        return Case.firm_id == user.firm_id
    return Case.firm_id.is_(None) & (Case.owner == user.email)


def run_data_query(db: Session, user: User, plan: DataPlan):
    if plan.entity not in ENTITY_COLUMNS:
        raise ValueError("Unknown entity")
    model, allowed = ENTITY_COLUMNS[plan.entity]
    columns = {column.key: column for column in allowed}
    constraints = [_filter_expression(columns, item) for item in plan.filters]
    ordering = []
    if plan.sort:
        column = columns.get(plan.sort.field)
        if column is None:
            raise ValueError("Unknown sort field")
        ordering.append(column.desc() if plan.sort.direction == "desc" else column.asc())

    query = db.query(*allowed)
    if model is Document:
        query = query.join(Case, Document.case_id == Case.id).filter(_case_scope(user))
    elif model is Case:
        query = query.filter(_case_scope(user))
    else:
        query = query.filter(model.firm_id == user.firm_id if user.firm_id is not None else false())
    query = query.filter(*constraints)
    total_matches = query.count()
    limit = min(plan.limit, ROW_LIMIT)
    found = query.order_by(*ordering, model.id.asc()).limit(limit).all()

    operators = {"eq": "is", "gt": "is after", "lt": "is before", "gte": "is on or after", "lte": "is on or before", "contains": "contains"}
    explanation = f"List up to {limit} {plan.entity.replace('_', ' ')}"
    if plan.filters:
        explanation += " where " + " and ".join(
            f'{item.field.replace("_", " ")} {operators[item.op]} "{item.value}"' for item in plan.filters
        )
    if plan.sort:
        direction = "ascending" if plan.sort.direction == "asc" else "descending"
        explanation += f' sorted by {plan.sort.field.replace("_", " ")} ({direction})'
    return {
        "interpreted_as": explanation,
        "columns": list(columns),
        "rows": [dict(zip(columns, row)) for row in found],
        "count": len(found),
        "total_matches": total_matches,
        "review_label": REVIEW_LABEL,
    }
