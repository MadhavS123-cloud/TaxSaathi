"""Plan and run an authenticated, read-only data query."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from advisory import get_llm
from data_query import QUESTION_LIMIT, empty_result, parse_data_plan, plan_messages, run_data_query
from db.models import User
from db.session import get_db
from dependencies.auth import get_current_user

router = APIRouter(prefix="/api/ask-data", tags=["Ask your data"])


class AskDataRequest(BaseModel):
    question: str = Field(min_length=1, max_length=QUESTION_LIMIT)


@router.post("")
def ask_data(
    request: AskDataRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    unavailable = "I couldn't interpret your question right now. Please try again."
    question = request.question.strip()
    if not question:
        return empty_result()

    try:
        # Only the question and static planning instructions reach Groq.
        response = get_llm().invoke(plan_messages(question))
    except Exception:
        raise HTTPException(503, unavailable) from None

    content = getattr(response, "content", None)
    if not isinstance(content, str):
        return empty_result()
    try:
        plan = parse_data_plan(content)
        return empty_result() if plan is None else run_data_query(db, current_user, plan)
    except (ValueError, OverflowError, RecursionError):
        return empty_result()
    except SQLAlchemyError:
        raise HTTPException(503, unavailable) from None
