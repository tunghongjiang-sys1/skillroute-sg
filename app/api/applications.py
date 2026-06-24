from __future__ import annotations

from fastapi import APIRouter, HTTPException, Response, status

from .. import repository
from ..schemas import ApplicationCreate, ApplicationUpdate
from .utils import model_data

router = APIRouter(prefix="/applications", tags=["applications"])


@router.get("")
def list_items() -> list[dict]:
    return repository.list_applications()


@router.post("", status_code=status.HTTP_201_CREATED)
def create_item(payload: ApplicationCreate) -> dict:
    return repository.create_application(model_data(payload))


@router.put("/{application_id}")
def update_item(application_id: int, payload: ApplicationUpdate) -> dict:
    result = repository.update_application(application_id, model_data(payload))
    if result is None:
        raise HTTPException(status_code=404, detail="Application not found")
    return result


@router.delete("/{application_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_item(application_id: int) -> Response:
    if not repository.delete_application(application_id):
        raise HTTPException(status_code=404, detail="Application not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
