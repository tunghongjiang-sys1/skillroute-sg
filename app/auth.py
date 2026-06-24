from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import HTTPException, Request

from .auth_context import LOCAL_ACCOUNT_ID, reset_current_account_id, set_current_account_id
from .config import SESSION_COOKIE, SESSION_DAYS
from .database import connection, rows_to_dicts, transaction


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def timestamp(value: datetime | None = None) -> str:
    return (value or now_utc()).isoformat(timespec="seconds")


def public_account(account: dict[str, Any] | None, authenticated: bool = False) -> dict[str, Any]:
    if not account:
        return {"authenticated": False, "account": None}
    return {
        "authenticated": authenticated and int(account["id"]) != LOCAL_ACCOUNT_ID,
        "account": {
            "id": int(account["id"]),
            "name": account.get("name", ""),
            "email": account.get("email", ""),
            "avatar_url": account.get("avatar_url", ""),
            "provider": account.get("provider", "local"),
        },
    }


def local_account() -> dict[str, Any]:
    with connection() as database:
        row = database.execute("SELECT * FROM user_accounts WHERE id = ?", (LOCAL_ACCOUNT_ID,)).fetchone()
        return dict(row) if row else {"id": LOCAL_ACCOUNT_ID, "provider": "local", "name": "Guest", "email": ""}


def account_for_session(token: str | None) -> dict[str, Any] | None:
    if not token:
        return None
    with transaction() as database:
        database.execute("DELETE FROM user_sessions WHERE expires_at <= ?", (timestamp(),))
        row = database.execute(
            """
            SELECT a.* FROM user_sessions s
            JOIN user_accounts a ON a.id = s.account_id
            WHERE s.token = ? AND s.expires_at > ?
            """,
            (token, timestamp()),
        ).fetchone()
        return dict(row) if row else None


async def bind_account_to_request(request: Request, call_next):
    account = account_for_session(request.cookies.get(SESSION_COOKIE))
    active_account = account or local_account()
    token = set_current_account_id(int(active_account["id"]))
    request.state.account = active_account
    request.state.authenticated = account is not None and int(active_account["id"]) != LOCAL_ACCOUNT_ID
    try:
        return await call_next(request)
    finally:
        reset_current_account_id(token)


def create_session(account_id: int) -> str:
    token = secrets.token_urlsafe(32)
    expires_at = timestamp(now_utc() + timedelta(days=SESSION_DAYS))
    with transaction() as database:
        database.execute("DELETE FROM user_sessions WHERE expires_at <= ?", (timestamp(),))
        database.execute(
            "INSERT INTO user_sessions(token, account_id, expires_at) VALUES (?, ?, ?)",
            (token, account_id, expires_at),
        )
    return token


def delete_session(token: str | None) -> None:
    if not token:
        return
    with transaction() as database:
        database.execute("DELETE FROM user_sessions WHERE token = ?", (token,))


def upsert_account(provider: str, provider_sub: str, email: str, name: str, avatar_url: str = "") -> dict[str, Any]:
    if not provider_sub:
        raise HTTPException(status_code=400, detail="Missing account identity")
    with transaction() as database:
        database.execute(
            """
            INSERT INTO user_accounts(provider, provider_sub, email, name, avatar_url)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(provider, provider_sub) DO UPDATE SET
                email = excluded.email,
                name = excluded.name,
                avatar_url = excluded.avatar_url,
                updated_at = CURRENT_TIMESTAMP
            """,
            (provider, provider_sub, email, name, avatar_url),
        )
        account = dict(
            database.execute(
                "SELECT * FROM user_accounts WHERE provider = ? AND provider_sub = ?",
                (provider, provider_sub),
            ).fetchone()
        )
        database.execute(
            """
            INSERT OR IGNORE INTO user_profile(id, name, email)
            VALUES (?, ?, ?)
            """,
            (account["id"], name, email),
        )
        database.execute(
            """
            UPDATE user_profile
            SET name = CASE WHEN name = '' THEN ? ELSE name END,
                email = CASE WHEN email = '' THEN ? ELSE email END,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (name, email, account["id"]),
        )
    copy_guest_data_if_empty(int(account["id"]))
    return account


def _account_has_data(database, account_id: int) -> bool:
    profile = database.execute(
        "SELECT bio, target_role_id, preferences_json FROM user_profile WHERE id = ?", (account_id,)
    ).fetchone()
    profile_has_data = bool(
        profile
        and (
            profile["bio"]
            or profile["target_role_id"] is not None
            or profile["preferences_json"] not in {"", "{}"}
        )
    )
    counts = [
        database.execute("SELECT COUNT(*) FROM user_skills WHERE account_id = ?", (account_id,)).fetchone()[0],
        database.execute("SELECT COUNT(*) FROM saved_roles WHERE account_id = ?", (account_id,)).fetchone()[0],
        database.execute("SELECT COUNT(*) FROM plans WHERE account_id = ?", (account_id,)).fetchone()[0],
        database.execute("SELECT COUNT(*) FROM applications WHERE account_id = ?", (account_id,)).fetchone()[0],
    ]
    return profile_has_data or any(int(value) for value in counts)


def copy_guest_data_if_empty(account_id: int) -> None:
    if account_id == LOCAL_ACCOUNT_ID:
        return
    with transaction() as database:
        if _account_has_data(database, account_id) or not _account_has_data(database, LOCAL_ACCOUNT_ID):
            return
        guest = database.execute("SELECT * FROM user_profile WHERE id = ?", (LOCAL_ACCOUNT_ID,)).fetchone()
        if guest:
            database.execute(
                """
                UPDATE user_profile
                SET bio = CASE WHEN bio = '' THEN ? ELSE bio END,
                    target_role_id = CASE WHEN target_role_id IS NULL THEN ? ELSE target_role_id END,
                    preferences_json = CASE WHEN preferences_json IN ('', '{}') THEN ? ELSE preferences_json END,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (guest["bio"], guest["target_role_id"], guest["preferences_json"], account_id),
            )
        database.execute(
            """
            INSERT OR IGNORE INTO user_skills(account_id, skill_id, level, evidence, source, verified, updated_at)
            SELECT ?, skill_id, level, evidence, source, verified, updated_at
            FROM user_skills WHERE account_id = ?
            """,
            (account_id, LOCAL_ACCOUNT_ID),
        )
        database.execute(
            """
            INSERT OR IGNORE INTO saved_roles(account_id, role_id, saved_at)
            SELECT ?, role_id, saved_at FROM saved_roles WHERE account_id = ?
            """,
            (account_id, LOCAL_ACCOUNT_ID),
        )
        database.execute(
            """
            INSERT INTO plans(account_id, role_id, title, plan_json, progress, created_at, updated_at)
            SELECT ?, role_id, title, plan_json, progress, created_at, updated_at
            FROM plans WHERE account_id = ?
            """,
            (account_id, LOCAL_ACCOUNT_ID),
        )
        database.execute(
            """
            INSERT INTO applications(
                account_id, company, role_title, status, deadline, next_step, notes,
                verified_listing, created_at, updated_at
            )
            SELECT ?, company, role_title, status, deadline, next_step, notes,
                   verified_listing, created_at, updated_at
            FROM applications WHERE account_id = ?
            """,
            (account_id, LOCAL_ACCOUNT_ID),
        )

def list_accounts() -> list[dict[str, Any]]:
    with connection() as database:
        return rows_to_dicts(database.execute("SELECT * FROM user_accounts ORDER BY updated_at DESC"))
