from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from .. import repository
from ..schemas import GapRequest, PlanRequest, SavePlanRequest
from ..services.courses import recommend_for_gaps
from ..services.matching import gap_analysis
from ..services.planner import create_plan
from .utils import model_data

router = APIRouter(tags=["journey"])


@router.post("/courses/recommend")
def recommend_courses(payload: GapRequest) -> dict:
    analysis = gap_analysis(payload.role_id, [model_data(item) for item in payload.skills])
    if analysis is None:
        raise HTTPException(status_code=404, detail="Role not found")
    return {
        "role": analysis["role"],
        "recommendations": recommend_for_gaps(analysis["gaps"]),
        "catalog": repository.get_meta().get("course_count", 0),
        "notice": "Text-inferred course matches must be checked against the current syllabus. Official-search cards appear when the local course data has not been synced.",
    }


@router.post("/plans/generate")
def generate_plan(payload: PlanRequest) -> dict:
    plan = create_plan(
        payload.role_id,
        [model_data(item) for item in payload.skills],
        model_data(payload.preferences),
    )
    if plan is None:
        raise HTTPException(status_code=404, detail="Role not found")
    return plan


@router.get("/plans")
def plans() -> list[dict]:
    return repository.list_plans()


@router.post("/plans")
def save_plan(payload: SavePlanRequest) -> dict:
    if repository.get_role(payload.role_id) is None:
        raise HTTPException(status_code=404, detail="Role not found")
    return repository.save_plan(payload.role_id, payload.title, payload.plan)


@router.patch("/plans/{plan_id}/progress")
def plan_progress(plan_id: int, progress: int = Query(ge=0, le=100)) -> dict:
    result = repository.update_plan_progress(plan_id, progress)
    if result is None:
        raise HTTPException(status_code=404, detail="Plan not found")
    return result
