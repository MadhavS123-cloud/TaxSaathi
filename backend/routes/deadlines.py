"""Authenticated, read-only compliance deadline list."""
import logging

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import ValidationError

from compliance_calendar import MAX_WINDOW_DAYS, MIN_WINDOW_DAYS, expand_deadlines, load_calendar, today_in_india
from dependencies.auth import get_current_user

router = APIRouter(prefix="/api/deadlines", tags=["Compliance deadlines"])
logger = logging.getLogger(__name__)


@router.get("", dependencies=[Depends(get_current_user)])
def list_deadlines(days: int = Query(default=30, ge=MIN_WINDOW_DAYS, le=MAX_WINDOW_DAYS)):
    try:
        config = load_calendar()
    except (OSError, ValidationError):
        logger.warning("Compliance calendar could not be loaded")
        raise HTTPException(503, "Compliance deadlines are temporarily unavailable.") from None
    return expand_deadlines(config, today_in_india(), days)
