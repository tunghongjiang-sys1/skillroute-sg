from __future__ import annotations

from fastapi import APIRouter

from .. import repository
from ..config import APP_NAME, APP_VERSION, COURSE_DIRECTORY_DATASET_ID, COURSE_RUN_DATASET_ID
from ..database import verify_database
from ..services.dashboard import build_dashboard

router = APIRouter(tags=["system"])


@router.get("/health")
def health() -> dict:
    return {"status": "ok", "app": APP_NAME, "version": APP_VERSION, "database": verify_database()}


@router.get("/meta")
def meta() -> dict:
    data = repository.get_meta()
    data.update(
        {
            "app_name": APP_NAME,
            "app_version": APP_VERSION,
            "course_directory_dataset_id": COURSE_DIRECTORY_DATASET_ID,
            "course_run_dataset_id": COURSE_RUN_DATASET_ID,
        }
    )
    return data


@router.get("/filters")
def filters() -> dict:
    return repository.list_filters()


@router.get("/dashboard")
def dashboard() -> dict:
    return build_dashboard()
