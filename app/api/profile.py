from __future__ import annotations

from fastapi import APIRouter

from .. import repository
from ..schemas import ProfileRequest, SaveSkillsRequest
from .utils import model_data

router = APIRouter(prefix="/profile", tags=["profile"])


@router.get("")
def get_profile() -> dict:
    return repository.get_profile()


@router.put("")
def update_profile(payload: ProfileRequest) -> dict:
    return repository.save_profile(model_data(payload))


@router.put("/skills")
def update_skills(payload: SaveSkillsRequest) -> dict:
    skills = [model_data(item) for item in payload.skills]
    return {"skills": repository.replace_user_skills(skills)}
