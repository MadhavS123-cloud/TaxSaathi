"""Authenticated, request-scoped notice drafting endpoint."""

import logging
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from langsmith import tracing_context
from starlette.exceptions import HTTPException as StarletteHTTPException

from dependencies.auth import get_current_user
from notice_reply import (
    BANNER,
    FILE_TYPES,
    MAX_FILE_SIZE,
    UNAVAILABLE,
    NoticeInputError,
    NoticeResult,
    NoticeStageError,
    draft_notice,
    read_notice,
)


logger = logging.getLogger(__name__)


class NoticeRoute(APIRoute):
    def get_route_handler(self):
        handler = super().get_route_handler()

        async def with_banner(request):
            try:
                response = await handler(request)
            except StarletteHTTPException as exc:
                response = JSONResponse(
                    {"detail": exc.detail, "banner": BANNER},
                    status_code=exc.status_code,
                    headers=exc.headers,
                )
            except RequestValidationError:
                response = JSONResponse({"detail": "Upload one PDF, PNG or JPG notice.", "banner": BANNER}, status_code=422)
            response.headers["Cache-Control"] = "no-store"
            return response

        return with_banner


router = APIRouter(prefix="/api/notice", tags=["Notice reply"], route_class=NoticeRoute)


@router.post("/draft", response_model=NoticeResult, dependencies=[Depends(get_current_user)])
def create_notice_draft(file: Annotated[list[UploadFile], File()]) -> NoticeResult:
    try:
        if len(file) != 1:
            raise NoticeInputError("Upload one PDF, PNG or JPG notice.")
        upload = file[0]
        file_type = FILE_TYPES.get(Path(upload.filename or "").suffix.lower())
        if not file_type:
            raise NoticeInputError("Upload a PDF, PNG or JPG notice.", 415)
        data = upload.file.read(MAX_FILE_SIZE + 1)
        if len(data) > MAX_FILE_SIZE:
            raise NoticeInputError("The notice exceeds the 10 MB upload limit.", 413)
        text, warnings = read_notice(data, file_type)
        with tracing_context(enabled=False):
            return draft_notice(text, warnings)
    except NoticeInputError as exc:
        logger.error("%s %s", "extract_text", type(exc).__name__)
        raise HTTPException(exc.status_code, str(exc)) from None
    except NoticeStageError as exc:
        logger.error("%s %s", exc.stage, exc.exception_class)
        raise HTTPException(503, UNAVAILABLE) from None
    except Exception as exc:
        logger.error("%s %s", "extract_text", type(exc).__name__)
        raise HTTPException(503, UNAVAILABLE) from None
    finally:
        for upload in file:
            upload.file.close()
