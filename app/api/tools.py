from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from ..schemas import CvRequest, InterviewChatRequest, InterviewFeedbackRequest, ScamCheckRequest
from ..services.cv import build_cv
from ..services.interview import chat_turn, feedback, generate_questions
from ..services.scam import check_message
from .utils import model_data

router = APIRouter(tags=["tools"])


@router.post("/cv/generate")
def generate_cv(payload: CvRequest) -> dict:
    return build_cv(model_data(payload))


@router.get("/interview/{role_id}/questions")
def interview_questions(role_id: int, limit: int = Query(default=8, ge=1, le=12)) -> dict:
    result = generate_questions(role_id, limit)
    if result is None:
        raise HTTPException(status_code=404, detail="Role not found")
    return result


@router.post("/interview/feedback")
def interview_feedback(payload: InterviewFeedbackRequest) -> dict:
    result = feedback(payload.role_id, payload.question, payload.answer)
    if result is None:
        raise HTTPException(status_code=404, detail="Role not found")
    return result


@router.post("/interview/chat")
def interview_chat(payload: InterviewChatRequest) -> dict:
    result = chat_turn(
        payload.role_id,
        payload.situation,
        payload.answer,
        [model_data(item) for item in payload.history],
    )
    if result is None:
        raise HTTPException(status_code=404, detail="Role not found")
    return result


@router.post("/scam/check")
def scam_check(payload: ScamCheckRequest) -> dict:
    return check_message(payload.text)
