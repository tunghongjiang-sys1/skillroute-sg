from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from . import auth as auth_service
from .api import applications, auth, journey, privacy, profile, roles, skills, system, tools
from .config import APP_NAME, APP_VERSION, STATIC_DIR
from .database import verify_database

@asynccontextmanager
async def lifespan(_: FastAPI):
    verify_database()
    yield


app = FastAPI(
    title=APP_NAME,
    version=APP_VERSION,
    description="Explainable jobs-and-skills navigation using SkillsFuture framework data.",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost", "http://localhost:8000", "http://127.0.0.1:8000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.middleware("http")(auth_service.bind_account_to_request)


@app.middleware("http")
async def no_store_frontend_assets(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-store"
    return response

for router in (
    auth.router,
    system.router,
    skills.router,
    profile.router,
    roles.router,
    journey.router,
    applications.router,
    tools.router,
    privacy.router,
):
    app.include_router(router, prefix="/api")

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html", headers={"Cache-Control": "no-store"})


@app.head("/", include_in_schema=False)
def index_head() -> Response:
    return Response(headers={"Cache-Control": "no-store"})


@app.exception_handler(Exception)
async def unhandled_exception(_: Request, exception: Exception) -> JSONResponse:
    return JSONResponse(
        status_code=500,
        content={"detail": "Unexpected server error", "error_type": type(exception).__name__},
    )


@app.get("/{path:path}", include_in_schema=False)
def spa_fallback(path: str):
    if path.startswith("api/"):
        return JSONResponse(status_code=404, content={"detail": "API route not found"})
    return FileResponse(STATIC_DIR / "index.html", headers={"Cache-Control": "no-store"})


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8080)
