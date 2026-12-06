"""Monthly ROI estimates from TaxSaathi's stored workflow results."""

import logging
import re
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from db.models import Activity, Case, Document, Reconciliation, User
from db.session import SessionLocal, get_db
from dependencies.auth import get_current_user
from reconciliation.counts import counts_from_summary

router = APIRouter(prefix="/api/roi", tags=["ROI"])
INDIA_TIME = timezone(timedelta(hours=5, minutes=30))
logger = logging.getLogger(__name__)
EXTRACTION_EVENT = "Standalone invoice extracted"
RECONCILIATION_EVENT = "Standalone reconciliation completed"
RECONCILIATION_TOTALS = re.compile(
    r"Standalone reconciliation completed: (?P<matched_total>\d+) matched, "
    r"(?P<mismatch_total>\d+) flagged\."
)

# Edit these assumptions to update both the API estimate and dashboard explanation.
MINUTES_PER_INVOICE = 3
MINUTES_PER_RECONCILED_ENTRY = 1
MINUTES_PER_NOTICE_DRAFT = 45
RUPEES_PER_HOUR = 300


def record_standalone_run(user: User, event_type: str, report: dict | None = None) -> None:
    """Record an ROI event in a separate transaction so failures stay local."""
    try:
        description = ""
        if report is not None:
            matched, unmatched, timing = counts_from_summary(report.get("summary"))
            description = (
                f"{RECONCILIATION_EVENT}: {matched} matched, {unmatched + timing} flagged."
            )
        with SessionLocal() as db:
            db.add(Activity(
                owner=user.email,
                firm_id=user.firm_id,
                type=event_type,
                description=description,
            ))
            db.commit()
    except Exception:
        logger.exception("Could not record a standalone ROI event")


@router.get("/summary")
def get_roi_summary(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    now = datetime.now(INDIA_TIME)
    start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    stop = (start + timedelta(days=32)).replace(day=1)
    # Stored workflow timestamps are UTC without a timezone.
    start_utc = start.astimezone(timezone.utc).replace(tzinfo=None)
    stop_utc = stop.astimezone(timezone.utc).replace(tzinfo=None)
    case_scope = (
        Case.firm_id == current_user.firm_id
        if current_user.firm_id
        else Case.owner == current_user.email
    )

    invoices = (
        db.query(Document)
        .join(Case)
        .filter(
            case_scope,
            Document.status == "extracted",
            Document.created_at >= start_utc,
            Document.created_at < stop_utc,
        )
        .count()
    )
    reports = (
        db.query(Reconciliation.result_json)
        .join(Case)
        .filter(
            case_scope,
            Reconciliation.created_at >= start_utc,
            Reconciliation.created_at < stop_utc,
        )
    )
    matched = 0
    mismatches = 0
    for (report,) in reports:
        if isinstance(report, dict):
            reconciled, unmatched, timing = counts_from_summary(report.get("summary"))
            matched += reconciled
            mismatches += unmatched + timing

    activity_scope = (
        Activity.firm_id == current_user.firm_id
        if current_user.firm_id
        else (Activity.firm_id.is_(None) & (Activity.owner == current_user.email))
    )
    events = db.query(Activity.type, Activity.description).filter(
        activity_scope,
        Activity.type.in_((EXTRACTION_EVENT, RECONCILIATION_EVENT)),
        Activity.timestamp >= start_utc,
        Activity.timestamp < stop_utc,
    )
    for event_type, description in events:
        if event_type == EXTRACTION_EVENT:
            invoices += 1
        else:
            totals = RECONCILIATION_TOTALS.fullmatch(description)
            if totals:
                matched += int(totals["matched_total"])
                mismatches += int(totals["mismatch_total"])

    # The current drafting workflow creates client emails. Notice drafts have no stored source yet.
    notice_drafts = 0
    minutes = (
        invoices * MINUTES_PER_INVOICE
        + matched * MINUTES_PER_RECONCILED_ENTRY
        + notice_drafts * MINUTES_PER_NOTICE_DRAFT
    )
    return {
        "month": start.strftime("%Y-%m"),
        "invoices_processed": invoices,
        "entries_reconciled": matched,
        "mismatches_caught": mismatches,
        "notice_drafts": notice_drafts,
        "estimated_hours_saved": minutes / 60,
        "estimated_value_saved": minutes * RUPEES_PER_HOUR / 60,
        "assumptions": {
            "minutes_per_invoice": MINUTES_PER_INVOICE,
            "minutes_per_reconciled_entry": MINUTES_PER_RECONCILED_ENTRY,
            "minutes_per_notice_draft": MINUTES_PER_NOTICE_DRAFT,
            "rupees_per_hour": RUPEES_PER_HOUR,
        },
    }
