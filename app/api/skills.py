from __future__ import annotations

from fastapi import APIRouter, Query

from .. import repository
from ..schemas import ExtractSkillsRequest
from ..services.skills import extract_skills

router = APIRouter(prefix="/skills", tags=["skills"])


@router.get("")
def search_skills(q: str = "", limit: int = Query(default=25, ge=1, le=100)) -> list[dict]:
    return repository.search_skills(q, limit)


@router.post("/extract")
def extract(payload: ExtractSkillsRequest) -> dict:
    suggestions = extract_skills(payload.text, payload.limit)
    return {
        "suggestions": suggestions,
        "notice": "AI-assisted suggestions are ranked against the local SkillsFuture skills catalogue, aliases, descriptions and activity signals. Confirm, edit or remove each one before saving.",
    }
