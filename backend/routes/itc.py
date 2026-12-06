"""Authenticated, request-local ITC file matching."""
from contextlib import suppress
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from db.models import User
from dependencies.auth import get_current_user
from itc_matcher import MAX_FILE_BYTES, match_invoices, read_invoices

router = APIRouter(prefix="/api/itc", tags=["ITC"])


def _read_upload(upload, label):
    suffix = Path(upload.filename or "").suffix.lower()
    if suffix not in {".csv", ".xlsx"}:
        raise HTTPException(422, f"{label}: upload a CSV or .xlsx file.")
    if upload.size is None:
        upload.file.seek(0, 2)
        size = upload.file.tell()
        upload.file.seek(0)
    else:
        size = upload.size
    if size > MAX_FILE_BYTES:
        raise HTTPException(413, f"{label}: file exceeds the {MAX_FILE_BYTES // (1024 * 1024)} MB limit.")
    try:
        return read_invoices(upload.file, suffix)
    except ValueError as exc:
        raise HTTPException(422, f"{label}: {exc}") from exc


@router.post("/match")
def match_itc(
    books_file: UploadFile = File(...),
    gstr2b_file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
):
    """Compare only this authenticated caller's uploads, without database writes."""
    try:
        books = _read_upload(books_file, "Purchase register")
        gstr2b = _read_upload(gstr2b_file, "GSTR-2B")
        return match_invoices(books, gstr2b)
    finally:
        # FastAPI's multipart files may spool to disk. Closing removes those files.
        for upload in (books_file, gstr2b_file):
            with suppress(Exception):
                upload.file.close()
