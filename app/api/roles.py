from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from .. import repository
from ..schemas import GapRequest, MatchRequest
from ..services.matching import adjacent_roles, gap_analysis, match_roles
from .utils import model_data

router = APIRouter(tags=["roles"])


@router.get("/roles")
def roles(
    q: str = "",
    sector: str = "",
    track: str = "",
    limit: int = Query(default=30, ge=1, le=2500),
    offset: int = Query(default=0, ge=0),
    summary: bool = False,
) -> list[dict]:
    return repository.search_roles(q, sector, track, limit, offset, summary)


@router.get("/roles/{role_id}")
def role_detail(role_id: int) -> dict:
    role = repository.get_role(role_id)
    if role is None:
        raise HTTPException(status_code=404, detail="Role not found")
    return role


@router.get("/roles/{role_id}/adjacent")
def role_adjacent(role_id: int, limit: int = Query(default=8, ge=1, le=20)) -> list[dict]:
    if repository.get_role(role_id) is None:
        raise HTTPException(status_code=404, detail="Role not found")
    return adjacent_roles(role_id, limit)


@router.post("/roles/{role_id}/save")
def save_role(role_id: int) -> dict:
    if repository.get_role(role_id) is None:
        raise HTTPException(status_code=404, detail="Role not found")
    return repository.toggle_saved_role(role_id)


@router.post("/matches")
def matches(payload: MatchRequest) -> dict:
    skills = [model_data(item) for item in payload.skills]
    results = match_roles(skills, payload.limit, payload.sector, payload.track)
    return {
        "results": results,
        "logic": {
            "score": "84% weighted coverage of required skill levels plus 16% relevance of confirmed user skills.",
            "weights": "Higher proficiency requirements, emerging skills and CASL skills receive modestly higher weight.",
            "unknowns": "Skills not entered by the user are labelled not evidenced rather than treated as impossible.",
        },
    }


@router.post("/gaps")
def gaps(payload: GapRequest) -> dict:
    result = gap_analysis(payload.role_id, [model_data(item) for item in payload.skills])
    if result is None:
        raise HTTPException(status_code=404, detail="Role not found")
    return result
