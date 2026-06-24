from __future__ import annotations

from contextvars import ContextVar, Token

LOCAL_ACCOUNT_ID = 1

_active_account_id: ContextVar[int] = ContextVar("active_account_id", default=LOCAL_ACCOUNT_ID)


def current_account_id() -> int:
    return _active_account_id.get()


def set_current_account_id(account_id: int) -> Token[int]:
    return _active_account_id.set(int(account_id or LOCAL_ACCOUNT_ID))


def reset_current_account_id(token: Token[int]) -> None:
    _active_account_id.reset(token)
