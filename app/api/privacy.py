from __future__ import annotations

from fastapi import APIRouter, Response, status
from fastapi.responses import JSONResponse

from .. import repository

router = APIRouter(prefix="/privacy", tags=["privacy"])


@router.get("/export")
def export_data() -> JSONResponse:
    return JSONResponse(
        repository.export_user_data(),
        headers={"Content-Disposition": 'attachment; filename="skillroute-user-data.json"'},
    )


@router.delete("/data", status_code=status.HTTP_204_NO_CONTENT)
def delete_data() -> Response:
    repository.delete_user_data()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
