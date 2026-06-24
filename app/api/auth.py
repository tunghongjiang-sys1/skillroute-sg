from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field

from .. import auth
from ..config import ALLOW_EMAIL_LOGIN, COOKIE_SECURE, SESSION_COOKIE, SESSION_DAYS

router = APIRouter(prefix="/auth", tags=["auth"])


class EmailSignInRequest(BaseModel):
    name: str = Field(default="SkillRoute User", max_length=120)
    email: str = Field(max_length=200, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=SESSION_DAYS * 24 * 60 * 60,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="lax",
        path="/",
    )


@router.get("/session")
def session(request: Request) -> dict:
    return auth.public_account(request.state.account, request.state.authenticated)


@router.post("/email")
def email_sign_in(payload: EmailSignInRequest, response: Response) -> dict:
    if not ALLOW_EMAIL_LOGIN:
        raise HTTPException(status_code=403, detail="Email sign-in is disabled.")
    account = auth.upsert_account(
        provider="email",
        provider_sub=payload.email.lower(),
        email=payload.email,
        name=payload.name or payload.email,
    )
    set_session_cookie(response, auth.create_session(int(account["id"])))
    return auth.public_account(account, authenticated=True)


@router.post("/logout")
def logout(request: Request, response: Response) -> dict:
    auth.delete_session(request.cookies.get(SESSION_COOKIE))
    response.delete_cookie(SESSION_COOKIE, path="/")
    return auth.public_account(None, authenticated=False)
