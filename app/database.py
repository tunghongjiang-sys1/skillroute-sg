from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Generator, Iterable, Iterator, Sequence

from .config import DATABASE_PATH


def _connect(path: Path = DATABASE_PATH) -> sqlite3.Connection:
    if not path.exists():
        raise RuntimeError(
            f"Database not found at {path}. Run scripts/build_database.py first."
        )
    connection = sqlite3.connect(path, timeout=30, check_same_thread=False)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 5000")
    return connection


@contextmanager
def connection() -> Iterator[sqlite3.Connection]:
    database = _connect()
    try:
        yield database
    finally:
        database.close()


@contextmanager
def transaction() -> Iterator[sqlite3.Connection]:
    database = _connect()
    try:
        database.execute("BEGIN IMMEDIATE")
        yield database
        database.commit()
    except Exception:
        database.rollback()
        raise
    finally:
        database.close()


def get_db() -> Generator[sqlite3.Connection, None, None]:
    database = _connect()
    try:
        yield database
    finally:
        database.close()


def rows_to_dicts(rows: Iterable[sqlite3.Row]) -> list[dict]:
    return [dict(row) for row in rows]


def _columns(database: sqlite3.Connection, table: str) -> set[str]:
    return {row["name"] for row in database.execute(f"PRAGMA table_info({table})")}


def _table_sql(database: sqlite3.Connection, table: str) -> str:
    row = database.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = ?", (table,)
    ).fetchone()
    return str(row["sql"] or "") if row else ""


def ensure_account_schema(database: sqlite3.Connection) -> None:
    database.execute(
        """
        CREATE TABLE IF NOT EXISTS user_accounts (
            id INTEGER PRIMARY KEY,
            provider TEXT NOT NULL DEFAULT 'local',
            provider_sub TEXT NOT NULL,
            email TEXT NOT NULL DEFAULT '',
            name TEXT NOT NULL DEFAULT '',
            avatar_url TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(provider, provider_sub)
        )
        """
    )
    database.execute(
        """
        INSERT OR IGNORE INTO user_accounts(id, provider, provider_sub, name)
        VALUES (1, 'local', 'guest', 'Guest')
        """
    )
    database.execute(
        """
        CREATE TABLE IF NOT EXISTS user_sessions (
            token TEXT PRIMARY KEY,
            account_id INTEGER NOT NULL REFERENCES user_accounts(id) ON DELETE CASCADE,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            expires_at TEXT NOT NULL
        )
        """
    )

    profile_sql = _table_sql(database, "user_profile")
    if "CHECK (id = 1)" in profile_sql or "REFERENCES user_accounts" not in profile_sql:
        database.execute("ALTER TABLE user_profile RENAME TO user_profile_old")
        database.execute(
            """
            CREATE TABLE user_profile (
                id INTEGER PRIMARY KEY REFERENCES user_accounts(id) ON DELETE CASCADE,
                name TEXT NOT NULL DEFAULT '',
                email TEXT NOT NULL DEFAULT '',
                bio TEXT NOT NULL DEFAULT '',
                target_role_id INTEGER,
                preferences_json TEXT NOT NULL DEFAULT '{}',
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        database.execute(
            """
            INSERT INTO user_profile(id, name, email, bio, target_role_id, preferences_json, updated_at)
            SELECT 1, name, email, bio, target_role_id, preferences_json, updated_at
            FROM user_profile_old WHERE id = 1
            """
        )
        database.execute("DROP TABLE user_profile_old")
    database.execute(
        """
        INSERT OR IGNORE INTO user_profile(id, name, email)
        VALUES (1, '', '')
        """
    )

    if "account_id" not in _columns(database, "user_skills"):
        database.execute("ALTER TABLE user_skills RENAME TO user_skills_old")
        database.execute(
            """
            CREATE TABLE user_skills (
                account_id INTEGER NOT NULL DEFAULT 1 REFERENCES user_accounts(id) ON DELETE CASCADE,
                skill_id INTEGER NOT NULL REFERENCES skills(id),
                level INTEGER NOT NULL CHECK(level BETWEEN 1 AND 6),
                evidence TEXT NOT NULL DEFAULT '',
                source TEXT NOT NULL DEFAULT 'user',
                verified INTEGER NOT NULL DEFAULT 1,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY(account_id, skill_id)
            )
            """
        )
        database.execute(
            """
            INSERT INTO user_skills(account_id, skill_id, level, evidence, source, verified, updated_at)
            SELECT 1, skill_id, level, evidence, source, verified, updated_at FROM user_skills_old
            """
        )
        database.execute("DROP TABLE user_skills_old")

    if "account_id" not in _columns(database, "saved_roles"):
        database.execute("ALTER TABLE saved_roles RENAME TO saved_roles_old")
        database.execute(
            """
            CREATE TABLE saved_roles (
                account_id INTEGER NOT NULL DEFAULT 1 REFERENCES user_accounts(id) ON DELETE CASCADE,
                role_id INTEGER NOT NULL REFERENCES roles(id),
                saved_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY(account_id, role_id)
            )
            """
        )
        database.execute(
            """
            INSERT INTO saved_roles(account_id, role_id, saved_at)
            SELECT 1, role_id, saved_at FROM saved_roles_old
            """
        )
        database.execute("DROP TABLE saved_roles_old")

    if "account_id" not in _columns(database, "plans"):
        database.execute("ALTER TABLE plans ADD COLUMN account_id INTEGER NOT NULL DEFAULT 1")
        database.execute("CREATE INDEX IF NOT EXISTS idx_plans_account ON plans(account_id, updated_at)")

    if "account_id" not in _columns(database, "applications"):
        database.execute("ALTER TABLE applications ADD COLUMN account_id INTEGER NOT NULL DEFAULT 1")
        database.execute(
            "CREATE INDEX IF NOT EXISTS idx_applications_account ON applications(account_id, status, deadline)"
        )

    database.execute("CREATE INDEX IF NOT EXISTS idx_sessions_account ON user_sessions(account_id)")
    database.commit()


def verify_database() -> dict[str, int]:
    with connection() as database:
        ensure_account_schema(database)
        tables = ["roles", "skills", "role_skills", "role_tasks", "knowledge_abilities"]
        return {
            table: int(database.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
            for table in tables
        }
