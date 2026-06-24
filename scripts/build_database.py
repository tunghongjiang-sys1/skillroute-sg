"""Build the application SQLite database from the three SkillsFuture workbooks."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sqlite3
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from xlsx_reader import XlsxWorkbook

SCHEMA = """
PRAGMA journal_mode = WAL;
PRAGMA synchronous = NORMAL;
PRAGMA foreign_keys = ON;

CREATE TABLE meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE skills (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL UNIQUE COLLATE NOCASE,
    description TEXT NOT NULL DEFAULT '',
    skill_type TEXT NOT NULL DEFAULT 'tsc',
    emerging INTEGER NOT NULL DEFAULT 0,
    casl INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE skill_aliases (
    alias TEXT NOT NULL COLLATE NOCASE,
    skill_id INTEGER NOT NULL REFERENCES skills(id) ON DELETE CASCADE,
    source TEXT NOT NULL DEFAULT 'framework',
    UNIQUE(alias, skill_id)
);

CREATE TABLE skill_codes (
    code TEXT PRIMARY KEY,
    skill_id INTEGER NOT NULL REFERENCES skills(id),
    framework_title TEXT NOT NULL,
    framework_description TEXT NOT NULL DEFAULT '',
    proficiency_level INTEGER,
    proficiency_description TEXT NOT NULL DEFAULT '',
    sector TEXT NOT NULL DEFAULT '',
    category TEXT NOT NULL DEFAULT '',
    latest_update_date TEXT NOT NULL DEFAULT '',
    retired_date TEXT NOT NULL DEFAULT '',
    retired INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE roles (
    id INTEGER PRIMARY KEY,
    stable_id TEXT NOT NULL UNIQUE,
    sector TEXT NOT NULL,
    track TEXT NOT NULL,
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    performance_expectation TEXT NOT NULL DEFAULT '',
    skill_count INTEGER NOT NULL DEFAULT 0,
    data_status TEXT NOT NULL DEFAULT 'ready',
    UNIQUE(sector, track, name)
);

CREATE TABLE role_tasks (
    id INTEGER PRIMARY KEY,
    role_id INTEGER NOT NULL REFERENCES roles(id) ON DELETE CASCADE,
    critical_work_function TEXT NOT NULL,
    key_task TEXT NOT NULL
);

CREATE TABLE role_skills (
    role_id INTEGER NOT NULL REFERENCES roles(id) ON DELETE CASCADE,
    skill_id INTEGER NOT NULL REFERENCES skills(id),
    skill_code TEXT NOT NULL,
    framework_title TEXT NOT NULL,
    skill_type TEXT NOT NULL DEFAULT 'tsc',
    required_level INTEGER NOT NULL DEFAULT 1,
    proficiency_description TEXT NOT NULL DEFAULT '',
    PRIMARY KEY(role_id, skill_code)
);

CREATE TABLE knowledge_abilities (
    id INTEGER PRIMARY KEY,
    skill_code TEXT NOT NULL,
    proficiency_level INTEGER,
    proficiency_description TEXT NOT NULL DEFAULT '',
    item TEXT NOT NULL,
    classification TEXT NOT NULL DEFAULT ''
);

CREATE TABLE courses (
    id INTEGER PRIMARY KEY,
    course_reference TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    provider TEXT NOT NULL DEFAULT '',
    description TEXT NOT NULL DEFAULT '',
    skills_text TEXT NOT NULL DEFAULT '',
    delivery_mode TEXT NOT NULL DEFAULT '',
    duration TEXT NOT NULL DEFAULT '',
    fee TEXT NOT NULL DEFAULT '',
    url TEXT NOT NULL DEFAULT '',
    source_updated_at TEXT NOT NULL DEFAULT '',
    raw_json TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE course_runs (
    id INTEGER PRIMARY KEY,
    course_reference TEXT NOT NULL,
    run_reference TEXT NOT NULL DEFAULT '',
    start_date TEXT NOT NULL DEFAULT '',
    end_date TEXT NOT NULL DEFAULT '',
    location TEXT NOT NULL DEFAULT '',
    delivery_mode TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT '',
    raw_json TEXT NOT NULL DEFAULT '{}',
    UNIQUE(course_reference, run_reference, start_date)
);

CREATE TABLE user_profile (
    id INTEGER PRIMARY KEY REFERENCES user_accounts(id) ON DELETE CASCADE,
    name TEXT NOT NULL DEFAULT '',
    email TEXT NOT NULL DEFAULT '',
    bio TEXT NOT NULL DEFAULT '',
    target_role_id INTEGER,
    preferences_json TEXT NOT NULL DEFAULT '{}',
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE user_accounts (
    id INTEGER PRIMARY KEY,
    provider TEXT NOT NULL DEFAULT 'local',
    provider_sub TEXT NOT NULL,
    email TEXT NOT NULL DEFAULT '',
    name TEXT NOT NULL DEFAULT '',
    avatar_url TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(provider, provider_sub)
);

CREATE TABLE user_sessions (
    token TEXT PRIMARY KEY,
    account_id INTEGER NOT NULL REFERENCES user_accounts(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expires_at TEXT NOT NULL
);

INSERT INTO user_accounts(id, provider, provider_sub, name) VALUES (1, 'local', 'guest', 'Guest');
INSERT INTO user_profile(id) VALUES (1);

CREATE TABLE user_skills (
    account_id INTEGER NOT NULL DEFAULT 1 REFERENCES user_accounts(id) ON DELETE CASCADE,
    skill_id INTEGER NOT NULL REFERENCES skills(id),
    level INTEGER NOT NULL CHECK(level BETWEEN 1 AND 6),
    evidence TEXT NOT NULL DEFAULT '',
    source TEXT NOT NULL DEFAULT 'user',
    verified INTEGER NOT NULL DEFAULT 1,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY(account_id, skill_id)
);

CREATE TABLE saved_roles (
    account_id INTEGER NOT NULL DEFAULT 1 REFERENCES user_accounts(id) ON DELETE CASCADE,
    role_id INTEGER NOT NULL REFERENCES roles(id),
    saved_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY(account_id, role_id)
);

CREATE TABLE plans (
    id INTEGER PRIMARY KEY,
    account_id INTEGER NOT NULL DEFAULT 1 REFERENCES user_accounts(id) ON DELETE CASCADE,
    role_id INTEGER NOT NULL REFERENCES roles(id),
    title TEXT NOT NULL,
    plan_json TEXT NOT NULL,
    progress INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE applications (
    id INTEGER PRIMARY KEY,
    account_id INTEGER NOT NULL DEFAULT 1 REFERENCES user_accounts(id) ON DELETE CASCADE,
    company TEXT NOT NULL,
    role_title TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Saved',
    deadline TEXT NOT NULL DEFAULT '',
    next_step TEXT NOT NULL DEFAULT '',
    notes TEXT NOT NULL DEFAULT '',
    verified_listing INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE VIRTUAL TABLE skills_fts USING fts5(title, description, content='skills', content_rowid='id');
CREATE VIRTUAL TABLE roles_fts USING fts5(name, sector, track, description, content='roles', content_rowid='id');
CREATE VIRTUAL TABLE tasks_fts USING fts5(critical_work_function, key_task, content='role_tasks', content_rowid='id');
CREATE VIRTUAL TABLE courses_fts USING fts5(title, provider, description, skills_text, content='courses', content_rowid='id');

CREATE INDEX idx_role_skills_skill ON role_skills(skill_id);
CREATE INDEX idx_role_skills_role ON role_skills(role_id);
CREATE INDEX idx_roles_sector_track ON roles(sector, track);
CREATE INDEX idx_tasks_role ON role_tasks(role_id);
CREATE INDEX idx_ka_code_level ON knowledge_abilities(skill_code, proficiency_level);
CREATE INDEX idx_course_runs_reference ON course_runs(course_reference, start_date);
CREATE INDEX idx_sessions_account ON user_sessions(account_id);
CREATE INDEX idx_plans_account ON plans(account_id, updated_at);
CREATE INDEX idx_applications_account ON applications(account_id, status, deadline);
"""


def text(value: object | None) -> str:
    return str(value or "").strip()


def integer(value: object | None, default: int | None = None) -> int | None:
    try:
        return int(float(str(value)))
    except (TypeError, ValueError):
        return default


def boolean(value: object | None) -> int:
    return 1 if str(value).strip().lower() in {"true", "1", "yes", "y"} else 0


def stable_role_id(sector: str, track: str, name: str) -> str:
    raw = f"{sector}|{track}|{name}".encode("utf-8")
    return hashlib.sha1(raw).hexdigest()[:16]


def create_schema(connection: sqlite3.Connection) -> None:
    connection.executescript(SCHEMA)


def get_or_create_skill(
    connection: sqlite3.Connection,
    cache: dict[str, int],
    title: str,
    description: str = "",
    skill_type: str = "tsc",
    emerging: int = 0,
    casl: int = 0,
) -> int:
    key = title.casefold().strip()
    if key in cache:
        return cache[key]
    cursor = connection.execute(
        """
        INSERT INTO skills(title, description, skill_type, emerging, casl)
        VALUES (?, ?, ?, ?, ?)
        """,
        (title, description, skill_type or "tsc", emerging, casl),
    )
    skill_id = int(cursor.lastrowid)
    cache[key] = skill_id
    return skill_id


def get_or_create_role(
    connection: sqlite3.Connection,
    cache: dict[tuple[str, str, str], int],
    sector: str,
    track: str,
    name: str,
    description: str = "",
    expectation: str = "",
) -> int:
    key = (sector, track, name)
    if key in cache:
        role_id = cache[key]
        if description or expectation:
            connection.execute(
                """
                UPDATE roles SET
                    description = CASE WHEN description = '' THEN ? ELSE description END,
                    performance_expectation = CASE WHEN performance_expectation = '' THEN ? ELSE performance_expectation END
                WHERE id = ?
                """,
                (description, expectation, role_id),
            )
        return role_id
    cursor = connection.execute(
        """
        INSERT INTO roles(stable_id, sector, track, name, description, performance_expectation)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (stable_role_id(*key), sector, track, name, description, expectation),
    )
    role_id = int(cursor.lastrowid)
    cache[key] = role_id
    return role_id


def load_unique_skills(connection: sqlite3.Connection, workbook: XlsxWorkbook) -> dict[str, int]:
    cache: dict[str, int] = {}
    rows = []
    for item in workbook.iter_dicts("Unique Skills List"):
        title = text(item.get("skill_title"))
        if not title:
            continue
        rows.append(
            (
                title,
                text(item.get("skill_description")),
                text(item.get("skill_type")) or "tsc",
                boolean(item.get("Emerging Skills")),
                boolean(item.get("CASL Skills")),
            )
        )
    connection.executemany(
        "INSERT INTO skills(title, description, skill_type, emerging, casl) VALUES (?, ?, ?, ?, ?)",
        rows,
    )
    for skill_id, title in connection.execute("SELECT id, title FROM skills"):
        cache[str(title).casefold()] = int(skill_id)
    return cache


def load_skill_mapping(
    connection: sqlite3.Connection,
    workbook: XlsxWorkbook,
    skill_cache: dict[str, int],
) -> dict[str, tuple[int, str]]:
    code_map: dict[str, tuple[int, str]] = {}
    batch_codes = []
    batch_aliases = []
    for item in workbook.iter_dicts("data"):
        code = text(item.get("skills_framework_skill_code"))
        updated_title = text(item.get("Unique skill_updated_skill_title"))
        if not code or not updated_title:
            continue
        updated_description = text(item.get("Unique skill_updated_skill_desc"))
        skill_id = get_or_create_skill(
            connection,
            skill_cache,
            updated_title,
            updated_description,
            text(item.get("Unique skill_updated_skill_type")) or "tsc",
            boolean(item.get("Unique skill_updated_skill_SFS_status")),
            boolean(item.get("Unique skill_updated_CASL_status")),
        )
        previous_title = text(item.get("Unique skill_previous_skill_title"))
        framework_title = text(item.get("skills_framework_skill_title")) or updated_title
        if previous_title and previous_title.casefold() != updated_title.casefold():
            batch_aliases.append((previous_title, skill_id, "previous_unique_title"))
        if framework_title.casefold() != updated_title.casefold():
            batch_aliases.append((framework_title, skill_id, "framework_title"))
        level_description = text(item.get("skills_framework_pl_desc"))
        batch_codes.append(
            (
                code,
                skill_id,
                framework_title,
                text(item.get("skills_framework_skill_desc")),
                integer(item.get("skills_framework_skill_pl")),
                level_description,
                text(item.get("Unique skill_updated_sector_tagging")),
                0,
            )
        )
        code_map[code] = (skill_id, level_description)
    connection.executemany(
        """
        INSERT OR REPLACE INTO skill_codes(
            code, skill_id, framework_title, framework_description,
            proficiency_level, proficiency_description, sector, retired
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        batch_codes,
    )
    connection.executemany(
        "INSERT OR IGNORE INTO skill_aliases(alias, skill_id, source) VALUES (?, ?, ?)",
        batch_aliases,
    )
    return code_map


def load_framework_skill_keys(
    connection: sqlite3.Connection,
    workbook: XlsxWorkbook,
    skill_cache: dict[str, int],
    code_map: dict[str, tuple[int, str]],
) -> None:
    for sheet_name, is_retired in (("TSC_CCS_Key", 0), ("TSC_CCS_Key_Retired", 1)):
        for item in workbook.iter_dicts(sheet_name):
            code = text(item.get("TSC Code"))
            title = text(item.get("TSC_CCS Title"))
            if not code or not title:
                continue
            skill_id = code_map.get(code, (None, ""))[0]
            if skill_id is None:
                skill_id = get_or_create_skill(
                    connection,
                    skill_cache,
                    title,
                    text(item.get("TSC_CCS Description")),
                    text(item.get("TSC_CCS Type")) or "tsc",
                )
                code_map[code] = (skill_id, "")
            existing = connection.execute(
                "SELECT proficiency_level, proficiency_description FROM skill_codes WHERE code = ?",
                (code,),
            ).fetchone()
            proficiency_level = existing[0] if existing else None
            proficiency_description = existing[1] if existing else ""
            connection.execute(
                """
                INSERT INTO skill_codes(
                    code, skill_id, framework_title, framework_description,
                    proficiency_level, proficiency_description, sector, category,
                    latest_update_date, retired_date, retired
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(code) DO UPDATE SET
                    framework_title = excluded.framework_title,
                    framework_description = excluded.framework_description,
                    sector = excluded.sector,
                    category = excluded.category,
                    latest_update_date = excluded.latest_update_date,
                    retired_date = excluded.retired_date,
                    retired = excluded.retired
                """,
                (
                    code,
                    skill_id,
                    title,
                    text(item.get("TSC_CCS Description")),
                    proficiency_level,
                    proficiency_description,
                    text(item.get("Sector")),
                    text(item.get("TSC_CCS Category")),
                    text(item.get("Latest Update Date")),
                    text(item.get("Retired Date")),
                    is_retired,
                ),
            )


def load_roles_and_tasks(
    connection: sqlite3.Connection,
    workbook: XlsxWorkbook,
) -> dict[tuple[str, str, str], int]:
    role_cache: dict[tuple[str, str, str], int] = {}
    for item in workbook.iter_dicts("Job Role_Description"):
        sector, track, name = (
            text(item.get("Sector")),
            text(item.get("Track")),
            text(item.get("Job Role")),
        )
        if not name:
            continue
        get_or_create_role(
            connection,
            role_cache,
            sector,
            track,
            name,
            text(item.get("Job Role Description")),
            text(item.get("Performance Expectation")),
        )
    task_batch = []
    for item in workbook.iter_dicts("Job Role_CWF_KT"):
        sector, track, name = (
            text(item.get("Sector")),
            text(item.get("Track")),
            text(item.get("Job Role")),
        )
        if not name:
            continue
        role_id = get_or_create_role(connection, role_cache, sector, track, name)
        task_batch.append(
            (
                role_id,
                text(item.get("Critical Work Function")),
                text(item.get("Key Tasks")),
            )
        )
        if len(task_batch) >= 5000:
            connection.executemany(
                "INSERT INTO role_tasks(role_id, critical_work_function, key_task) VALUES (?, ?, ?)",
                task_batch,
            )
            task_batch.clear()
    if task_batch:
        connection.executemany(
            "INSERT INTO role_tasks(role_id, critical_work_function, key_task) VALUES (?, ?, ?)",
            task_batch,
        )
    return role_cache


def load_role_skills(
    connection: sqlite3.Connection,
    workbook: XlsxWorkbook,
    role_cache: dict[tuple[str, str, str], int],
    skill_cache: dict[str, int],
    code_map: dict[str, tuple[int, str]],
) -> None:
    batch = []
    for item in workbook.iter_dicts("Job Role_TCS_CCS"):
        sector, track, name = (
            text(item.get("Sector")),
            text(item.get("Track")),
            text(item.get("Job Role")),
        )
        if not name:
            continue
        role_id = get_or_create_role(connection, role_cache, sector, track, name)
        code = text(item.get("TSC_CCS Code"))
        title = text(item.get("TSC_CCS Title"))
        if code in code_map:
            skill_id, level_description = code_map[code]
        else:
            skill_id = get_or_create_skill(
                connection,
                skill_cache,
                title or code,
                skill_type=text(item.get("TSC_CCS Type")) or "tsc",
            )
            level_description = ""
        batch.append(
            (
                role_id,
                skill_id,
                code or f"unmapped:{role_id}:{skill_id}",
                title,
                text(item.get("TSC_CCS Type")) or "tsc",
                integer(item.get("Proficiency Level"), 1) or 1,
                level_description,
            )
        )
        if len(batch) >= 5000:
            connection.executemany(
                """
                INSERT OR REPLACE INTO role_skills(
                    role_id, skill_id, skill_code, framework_title, skill_type,
                    required_level, proficiency_description
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                batch,
            )
            batch.clear()
    if batch:
        connection.executemany(
            """
            INSERT OR REPLACE INTO role_skills(
                role_id, skill_id, skill_code, framework_title, skill_type,
                required_level, proficiency_description
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            batch,
        )


def load_knowledge_abilities(connection: sqlite3.Connection, workbook: XlsxWorkbook) -> None:
    batch = []
    for item in workbook.iter_dicts("TSC_CCS_K&A"):
        code = text(item.get("TSC_CCS Code"))
        ability_item = text(item.get("Knowledge / Ability Items"))
        if not code or not ability_item:
            continue
        batch.append(
            (
                code,
                integer(item.get("Proficiency Level")),
                text(item.get("Proficiency Description")),
                ability_item,
                text(item.get("Knowledge / Ability Classification")),
            )
        )
        if len(batch) >= 10000:
            connection.executemany(
                """
                INSERT INTO knowledge_abilities(
                    skill_code, proficiency_level, proficiency_description, item, classification
                ) VALUES (?, ?, ?, ?, ?)
                """,
                batch,
            )
            batch.clear()
    if batch:
        connection.executemany(
            """
            INSERT INTO knowledge_abilities(
                skill_code, proficiency_level, proficiency_description, item, classification
            ) VALUES (?, ?, ?, ?, ?)
            """,
            batch,
        )


def finish_database(connection: sqlite3.Connection, source_paths: dict[str, str]) -> dict[str, int]:
    connection.execute(
        """
        UPDATE roles SET skill_count = (
            SELECT COUNT(*) FROM role_skills WHERE role_skills.role_id = roles.id
        )
        """
    )
    connection.execute(
        "UPDATE roles SET data_status = CASE WHEN skill_count = 0 THEN 'insufficient_data' ELSE 'ready' END"
    )
    connection.execute("INSERT INTO skills_fts(rowid, title, description) SELECT id, title, description FROM skills")
    connection.execute(
        "INSERT INTO roles_fts(rowid, name, sector, track, description) SELECT id, name, sector, track, description FROM roles"
    )
    connection.execute(
        "INSERT INTO tasks_fts(rowid, critical_work_function, key_task) SELECT id, critical_work_function, key_task FROM role_tasks"
    )
    counts = {
        table: int(connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
        for table in [
            "roles",
            "role_tasks",
            "role_skills",
            "skills",
            "skill_codes",
            "knowledge_abilities",
        ]
    }
    metadata = {
        "built_at": datetime.now(timezone.utc).isoformat(),
        "source_files": json.dumps(source_paths),
        "stats": json.dumps(counts),
        "matching_version": "1.0",
        "course_directory_dataset_id": "d_b5802b76f409764c16dde4bf2feb19cd",
        "course_run_dataset_id": "d_60e4423c61d7bbe3c4cf07552197987b",
    }
    connection.executemany("INSERT INTO meta(key, value) VALUES (?, ?)", metadata.items())
    connection.commit()
    connection.execute("ANALYZE")
    connection.execute("PRAGMA optimize")
    connection.commit()
    return counts


def build(args: argparse.Namespace) -> dict[str, int]:
    output = Path(args.output).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        output.unlink()
    connection = sqlite3.connect(output)
    try:
        create_schema(connection)
        unique_workbook = XlsxWorkbook(args.unique_skills)
        mapping_workbook = XlsxWorkbook(args.mapping)
        framework_workbook = XlsxWorkbook(args.framework)
        print("Loading normalised skills…", flush=True)
        skill_cache = load_unique_skills(connection, unique_workbook)
        print("Loading skill-code mappings…", flush=True)
        code_map = load_skill_mapping(connection, mapping_workbook, skill_cache)
        print("Loading current and retired framework skill keys…", flush=True)
        load_framework_skill_keys(connection, framework_workbook, skill_cache, code_map)
        print("Loading roles and work tasks…", flush=True)
        role_cache = load_roles_and_tasks(connection, framework_workbook)
        print("Loading role-to-skill requirements…", flush=True)
        load_role_skills(connection, framework_workbook, role_cache, skill_cache, code_map)
        print("Loading proficiency knowledge and ability evidence…", flush=True)
        load_knowledge_abilities(connection, framework_workbook)
        print("Building search indexes…", flush=True)
        counts = finish_database(
            connection,
            {
                "framework": Path(args.framework).name,
                "mapping": Path(args.mapping).name,
                "unique_skills": Path(args.unique_skills).name,
            },
        )
        print(json.dumps(counts, indent=2), flush=True)
        return counts
    finally:
        connection.close()


def parser() -> argparse.ArgumentParser:
    root = Path(__file__).resolve().parents[1]
    result = argparse.ArgumentParser()
    result.add_argument("--framework", required=True)
    result.add_argument("--mapping", required=True)
    result.add_argument("--unique-skills", required=True)
    result.add_argument("--output", default=str(root / "data" / "skillroute.db"))
    return result


if __name__ == "__main__":
    build(parser().parse_args())
