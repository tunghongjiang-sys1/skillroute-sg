from __future__ import annotations

import json
import re
import sqlite3
from datetime import date
from typing import Any, Iterable

from .auth_context import current_account_id
from .database import connection, rows_to_dicts, transaction

_TOKEN_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9+.#/-]*")


def fts_query(value: str) -> str:
    tokens = _TOKEN_RE.findall(value or "")[:10]
    return " AND ".join(f'"{token.replace(chr(34), "")}"*' for token in tokens)


def get_meta() -> dict[str, Any]:
    with connection() as database:
        raw = {row["key"]: row["value"] for row in database.execute("SELECT key, value FROM meta")}
        for key in ("stats", "source_files"):
            if key in raw:
                try:
                    raw[key] = json.loads(raw[key])
                except json.JSONDecodeError:
                    pass
        raw["course_count"] = int(database.execute("SELECT COUNT(*) FROM courses").fetchone()[0])
        raw["course_run_count"] = int(database.execute("SELECT COUNT(*) FROM course_runs").fetchone()[0])
        return raw


def list_filters() -> dict[str, list[str]]:
    with connection() as database:
        sectors = [row[0] for row in database.execute("SELECT DISTINCT sector FROM roles ORDER BY sector")]
        tracks = [row[0] for row in database.execute("SELECT DISTINCT track FROM roles ORDER BY track")]
        return {"sectors": sectors, "tracks": tracks}


def search_skills(query: str = "", limit: int = 25) -> list[dict[str, Any]]:
    limit = max(1, min(limit, 100))
    with connection() as database:
        if query.strip():
            match = fts_query(query)
            rows: list[sqlite3.Row] = []
            if match:
                try:
                    rows = list(
                        database.execute(
                            """
                            SELECT s.*, bm25(skills_fts) AS rank
                            FROM skills_fts
                            JOIN skills s ON s.id = skills_fts.rowid
                            WHERE skills_fts MATCH ?
                            ORDER BY rank, s.emerging DESC, s.casl DESC, s.title
                            LIMIT ?
                            """,
                            (match, limit),
                        )
                    )
                except sqlite3.OperationalError:
                    rows = []
            if len(rows) < limit:
                seen = {row["id"] for row in rows}
                pattern = f"%{query.strip()}%"
                extras = database.execute(
                    """
                    SELECT DISTINCT s.*, 9999 AS rank
                    FROM skills s
                    LEFT JOIN skill_aliases a ON a.skill_id = s.id
                    WHERE s.title LIKE ? COLLATE NOCASE OR a.alias LIKE ? COLLATE NOCASE
                    ORDER BY s.emerging DESC, s.casl DESC, s.title
                    LIMIT ?
                    """,
                    (pattern, pattern, limit * 2),
                )
                rows.extend(row for row in extras if row["id"] not in seen)
            return [dict(row) for row in rows[:limit]]
        rows = database.execute(
            "SELECT * FROM skills ORDER BY emerging DESC, casl DESC, title LIMIT ?",
            (limit,),
        )
        return rows_to_dicts(rows)


def get_skills(skill_ids: Iterable[int]) -> list[dict[str, Any]]:
    ids = list(dict.fromkeys(int(value) for value in skill_ids))
    if not ids:
        return []
    placeholders = ",".join("?" for _ in ids)
    with connection() as database:
        rows = database.execute(
            f"SELECT * FROM skills WHERE id IN ({placeholders}) ORDER BY title", ids
        )
        return rows_to_dicts(rows)


def all_skill_search_records() -> list[dict[str, Any]]:
    with connection() as database:
        rows = database.execute(
            """
            SELECT s.id, s.title, s.description, s.skill_type, s.emerging, s.casl,
                   GROUP_CONCAT(a.alias, ' | ') AS aliases
            FROM skills s
            LEFT JOIN skill_aliases a ON a.skill_id = s.id
            GROUP BY s.id
            ORDER BY s.id
            """
        )
        return rows_to_dicts(rows)


def search_roles(
    query: str = "",
    sector: str = "",
    track: str = "",
    limit: int = 30,
    offset: int = 0,
    summary: bool = False,
) -> list[dict[str, Any]]:
    clauses = ["1=1"]
    parameters: list[Any] = []
    columns = (
        "r.id, r.stable_id, r.sector, r.track, r.name, r.skill_count, r.data_status"
        if summary
        else "r.*"
    )
    if sector:
        clauses.append("r.sector = ?")
        parameters.append(sector)
    if track:
        clauses.append("r.track = ?")
        parameters.append(track)
    where = " AND ".join(clauses)
    with connection() as database:
        if query.strip() and fts_query(query):
            try:
                rows = database.execute(
                    f"""
                    SELECT {columns}, bm25(roles_fts) AS rank
                    FROM roles_fts
                    JOIN roles r ON r.id = roles_fts.rowid
                    WHERE roles_fts MATCH ? AND {where}
                    ORDER BY rank, r.name
                    LIMIT ? OFFSET ?
                    """,
                    [fts_query(query), *parameters, limit, offset],
                )
                return rows_to_dicts(rows)
            except sqlite3.OperationalError:
                pass
        if query.strip():
            clauses.append("(r.name LIKE ? COLLATE NOCASE OR r.description LIKE ? COLLATE NOCASE)")
            pattern = f"%{query.strip()}%"
            parameters.extend([pattern, pattern])
            where = " AND ".join(clauses)
        rows = database.execute(
            f"""
            SELECT {columns} FROM roles r
            WHERE {where}
            ORDER BY CASE WHEN r.data_status = 'ready' THEN 0 ELSE 1 END, r.name
            LIMIT ? OFFSET ?
            """,
            [*parameters, limit, offset],
        )
        return rows_to_dicts(rows)


def get_role(role_id: int) -> dict[str, Any] | None:
    with connection() as database:
        role = database.execute("SELECT * FROM roles WHERE id = ?", (role_id,)).fetchone()
        if role is None:
            return None
        result = dict(role)
        result["skills"] = rows_to_dicts(
            database.execute(
                """
                SELECT rs.skill_id, rs.skill_code, rs.framework_title, rs.required_level,
                       rs.proficiency_description, s.title, s.description, s.skill_type,
                       s.emerging, s.casl, sc.category, sc.latest_update_date, sc.retired
                FROM role_skills rs
                JOIN skills s ON s.id = rs.skill_id
                LEFT JOIN skill_codes sc ON sc.code = rs.skill_code
                WHERE rs.role_id = ?
                ORDER BY rs.required_level DESC, s.emerging DESC, s.title
                """,
                (role_id,),
            )
        )
        result["tasks"] = rows_to_dicts(
            database.execute(
                """
                SELECT critical_work_function, key_task
                FROM role_tasks WHERE role_id = ?
                ORDER BY critical_work_function, id LIMIT 80
                """,
                (role_id,),
            )
        )
        return result


def get_role_tasks(role_id: int, limit: int = 30) -> list[dict[str, Any]]:
    with connection() as database:
        return rows_to_dicts(
            database.execute(
                """
                SELECT critical_work_function, key_task
                FROM role_tasks WHERE role_id = ? ORDER BY id LIMIT ?
                """,
                (role_id, limit),
            )
        )


def load_match_catalog() -> tuple[list[dict[str, Any]], dict[int, list[dict[str, Any]]]]:
    with connection() as database:
        roles = rows_to_dicts(
            database.execute(
                """
                SELECT id, stable_id, sector, track, name, description, skill_count
                FROM roles WHERE data_status = 'ready' ORDER BY id
                """
            )
        )
        requirements: dict[int, list[dict[str, Any]]] = {}
        for row in database.execute(
            """
            SELECT rs.role_id, rs.skill_id, rs.skill_code, rs.required_level,
                   rs.proficiency_description, s.title, s.description,
                   s.skill_type, s.emerging, s.casl
            FROM role_skills rs
            JOIN skills s ON s.id = rs.skill_id
            ORDER BY rs.role_id, rs.required_level DESC
            """
        ):
            requirements.setdefault(int(row["role_id"]), []).append(dict(row))
        return roles, requirements


def get_knowledge_abilities(skill_code: str, level: int, limit: int = 8) -> list[dict[str, Any]]:
    with connection() as database:
        rows = database.execute(
            """
            SELECT item, classification, proficiency_description
            FROM knowledge_abilities
            WHERE skill_code = ? AND (proficiency_level = ? OR proficiency_level IS NULL)
            ORDER BY CASE classification WHEN 'ability' THEN 0 ELSE 1 END, id
            LIMIT ?
            """,
            (skill_code, level, limit),
        )
        result = rows_to_dicts(rows)
        if not result:
            result = rows_to_dicts(
                database.execute(
                    """
                    SELECT item, classification, proficiency_description
                    FROM knowledge_abilities WHERE skill_code = ?
                    ORDER BY ABS(COALESCE(proficiency_level, ?) - ?), id LIMIT ?
                    """,
                    (skill_code, level, level, limit),
                )
            )
        return result


def search_courses(query: str, limit: int = 8) -> list[dict[str, Any]]:
    with connection() as database:
        if not database.execute("SELECT 1 FROM courses LIMIT 1").fetchone():
            return []
        match = fts_query(query)
        rows: list[sqlite3.Row] = []
        if match:
            try:
                rows = list(
                    database.execute(
                        """
                        SELECT c.*, bm25(courses_fts) AS rank
                        FROM courses_fts JOIN courses c ON c.id = courses_fts.rowid
                        WHERE courses_fts MATCH ?
                        ORDER BY rank LIMIT ?
                        """,
                        (match, limit),
                    )
                )
            except sqlite3.OperationalError:
                rows = []
        if not rows:
            pattern = f"%{query}%"
            rows = list(
                database.execute(
                    """
                    SELECT *, 9999 AS rank FROM courses
                    WHERE title LIKE ? COLLATE NOCASE OR description LIKE ? COLLATE NOCASE
                       OR skills_text LIKE ? COLLATE NOCASE
                    ORDER BY title LIMIT ?
                    """,
                    (pattern, pattern, pattern, limit),
                )
            )
        results = [dict(row) for row in rows]
        for item in results:
            next_run = database.execute(
                """
                SELECT * FROM course_runs
                WHERE course_reference = ? AND (start_date = '' OR start_date >= ?)
                ORDER BY CASE WHEN start_date = '' THEN 1 ELSE 0 END, start_date LIMIT 1
                """,
                (item["course_reference"], date.today().isoformat()),
            ).fetchone()
            item["next_run"] = dict(next_run) if next_run else None
        return results


def get_profile() -> dict[str, Any]:
    account_id = current_account_id()
    with connection() as database:
        database.execute(
            "INSERT OR IGNORE INTO user_profile(id, name, email) VALUES (?, '', '')", (account_id,)
        )
        profile = dict(database.execute("SELECT * FROM user_profile WHERE id = ?", (account_id,)).fetchone())
        try:
            profile["preferences"] = json.loads(profile.pop("preferences_json"))
        except json.JSONDecodeError:
            profile["preferences"] = {}
        profile["skills"] = rows_to_dicts(
            database.execute(
                """
                SELECT us.skill_id, us.level, us.evidence, us.source, us.verified,
                       s.title, s.description, s.skill_type, s.emerging, s.casl
                FROM user_skills us JOIN skills s ON s.id = us.skill_id
                WHERE us.account_id = ?
                ORDER BY us.level DESC, s.title
                """,
                (account_id,),
            )
        )
        profile["saved_roles"] = rows_to_dicts(
            database.execute(
                """
                SELECT r.* FROM saved_roles sr JOIN roles r ON r.id = sr.role_id
                WHERE sr.account_id = ?
                ORDER BY sr.saved_at DESC
                """,
                (account_id,),
            )
        )
        return profile


def save_profile(payload: dict[str, Any]) -> dict[str, Any]:
    account_id = current_account_id()
    with transaction() as database:
        database.execute(
            "INSERT OR IGNORE INTO user_profile(id, name, email) VALUES (?, '', '')", (account_id,)
        )
        database.execute(
            """
            UPDATE user_profile SET name = ?, email = ?, bio = ?, target_role_id = ?,
                preferences_json = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?
            """,
            (
                payload.get("name", ""),
                payload.get("email", ""),
                payload.get("bio", ""),
                payload.get("target_role_id"),
                json.dumps(payload.get("preferences", {})),
                account_id,
            ),
        )
    return get_profile()


def replace_user_skills(skills: list[dict[str, Any]]) -> list[dict[str, Any]]:
    account_id = current_account_id()
    with transaction() as database:
        database.execute("DELETE FROM user_skills WHERE account_id = ?", (account_id,))
        database.executemany(
            """
            INSERT INTO user_skills(account_id, skill_id, level, evidence, source, verified)
            VALUES (?, ?, ?, ?, 'user', 1)
            """,
            [
                (account_id, int(item["skill_id"]), int(item.get("level", 1)), item.get("evidence", ""))
                for item in skills
            ],
        )
    return get_profile()["skills"]


def toggle_saved_role(role_id: int) -> dict[str, Any]:
    account_id = current_account_id()
    with transaction() as database:
        existing = database.execute(
            "SELECT 1 FROM saved_roles WHERE account_id = ? AND role_id = ?", (account_id, role_id)
        ).fetchone()
        if existing:
            database.execute(
                "DELETE FROM saved_roles WHERE account_id = ? AND role_id = ?", (account_id, role_id)
            )
            saved = False
        else:
            database.execute(
                "INSERT INTO saved_roles(account_id, role_id) VALUES (?, ?)", (account_id, role_id)
            )
            saved = True
    return {"role_id": role_id, "saved": saved}


def list_applications() -> list[dict[str, Any]]:
    account_id = current_account_id()
    with connection() as database:
        return rows_to_dicts(
            database.execute(
                """
                SELECT * FROM applications
                WHERE account_id = ?
                ORDER BY CASE status
                    WHEN 'Interview' THEN 0 WHEN 'Applied' THEN 1 WHEN 'Saved' THEN 2
                    WHEN 'Offer' THEN 3 ELSE 4 END,
                    CASE WHEN deadline = '' THEN 1 ELSE 0 END, deadline, updated_at DESC
                """,
                (account_id,),
            )
        )


def create_application(payload: dict[str, Any]) -> dict[str, Any]:
    account_id = current_account_id()
    with transaction() as database:
        cursor = database.execute(
            """
            INSERT INTO applications(account_id, company, role_title, status, deadline, next_step, notes, verified_listing)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                account_id,
                payload["company"], payload["role_title"], payload.get("status", "Saved"),
                payload.get("deadline", ""), payload.get("next_step", ""), payload.get("notes", ""),
                1 if payload.get("verified_listing") else 0,
            ),
        )
        app_id = int(cursor.lastrowid)
        return dict(
            database.execute(
                "SELECT * FROM applications WHERE id = ? AND account_id = ?", (app_id, account_id)
            ).fetchone()
        )


def update_application(application_id: int, payload: dict[str, Any]) -> dict[str, Any] | None:
    account_id = current_account_id()
    with transaction() as database:
        database.execute(
            """
            UPDATE applications SET company = ?, role_title = ?, status = ?, deadline = ?,
                next_step = ?, notes = ?, verified_listing = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ? AND account_id = ?
            """,
            (
                payload["company"], payload["role_title"], payload.get("status", "Saved"),
                payload.get("deadline", ""), payload.get("next_step", ""), payload.get("notes", ""),
                1 if payload.get("verified_listing") else 0, application_id, account_id,
            ),
        )
        row = database.execute(
            "SELECT * FROM applications WHERE id = ? AND account_id = ?", (application_id, account_id)
        ).fetchone()
        return dict(row) if row else None


def delete_application(application_id: int) -> bool:
    account_id = current_account_id()
    with transaction() as database:
        cursor = database.execute(
            "DELETE FROM applications WHERE id = ? AND account_id = ?", (application_id, account_id)
        )
        return cursor.rowcount > 0


def save_plan(role_id: int, title: str, plan: dict[str, Any]) -> dict[str, Any]:
    account_id = current_account_id()
    with transaction() as database:
        cursor = database.execute(
            "INSERT INTO plans(account_id, role_id, title, plan_json) VALUES (?, ?, ?, ?)",
            (account_id, role_id, title, json.dumps(plan)),
        )
        plan_id = int(cursor.lastrowid)
        row = database.execute(
            "SELECT * FROM plans WHERE id = ? AND account_id = ?", (plan_id, account_id)
        ).fetchone()
        result = dict(row)
        result["plan"] = json.loads(result.pop("plan_json"))
        return result


def list_plans() -> list[dict[str, Any]]:
    account_id = current_account_id()
    with connection() as database:
        rows = database.execute(
            """
            SELECT p.*, r.name AS role_name FROM plans p JOIN roles r ON r.id = p.role_id
            WHERE p.account_id = ?
            ORDER BY p.updated_at DESC
            """,
            (account_id,),
        )
        result = []
        for row in rows:
            item = dict(row)
            item["plan"] = json.loads(item.pop("plan_json"))
            result.append(item)
        return result


def update_plan_progress(plan_id: int, progress: int) -> dict[str, Any] | None:
    progress = max(0, min(100, int(progress)))
    account_id = current_account_id()
    with transaction() as database:
        database.execute(
            "UPDATE plans SET progress = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ? AND account_id = ?",
            (progress, plan_id, account_id),
        )
        row = database.execute(
            "SELECT * FROM plans WHERE id = ? AND account_id = ?", (plan_id, account_id)
        ).fetchone()
        if not row:
            return None
        result = dict(row)
        result["plan"] = json.loads(result.pop("plan_json"))
        return result


def export_user_data() -> dict[str, Any]:
    profile = get_profile()
    return {
        "profile": profile,
        "applications": list_applications(),
        "plans": list_plans(),
    }


def delete_user_data() -> None:
    account_id = current_account_id()
    with transaction() as database:
        database.execute("DELETE FROM user_skills WHERE account_id = ?", (account_id,))
        database.execute("DELETE FROM saved_roles WHERE account_id = ?", (account_id,))
        database.execute("DELETE FROM plans WHERE account_id = ?", (account_id,))
        database.execute("DELETE FROM applications WHERE account_id = ?", (account_id,))
        database.execute(
            """
            UPDATE user_profile SET name = '', email = '', bio = '', target_role_id = NULL,
                preferences_json = '{}', updated_at = CURRENT_TIMESTAMP WHERE id = ?
            """,
            (account_id,),
        )
