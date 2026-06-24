"""Download and import MySkillsFuture course-directory and course-run datasets.

The script uses the documented data.gov.sg initiate-download and poll-download
flow. It imports columns defensively because public dataset headers can change.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sqlite3
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable

import requests

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from xlsx_reader import XlsxWorkbook

COURSE_DIRECTORY_ID = "d_b5802b76f409764c16dde4bf2feb19cd"
COURSE_RUN_ID = "d_60e4423c61d7bbe3c4cf07552197987b"
API_ROOT = "https://api-open.data.gov.sg/v1/public/api/datasets"


def clean(value: object | None) -> str:
    return str(value or "").strip()


def normalise_header(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", value.casefold())


def find_value(row: dict[str, Any], aliases: Iterable[str], contains: Iterable[str] = ()) -> str:
    normalised = {normalise_header(key): value for key, value in row.items()}
    for alias in aliases:
        key = normalise_header(alias)
        if key in normalised and clean(normalised[key]):
            return clean(normalised[key])
    for needle in contains:
        key_needle = normalise_header(needle)
        for key, value in normalised.items():
            if key_needle in key and clean(value):
                return clean(value)
    return ""


def excel_date(value: str) -> str:
    value = clean(value)
    if not value:
        return ""
    try:
        serial = float(value)
        if 1 <= serial <= 100000:
            return (datetime(1899, 12, 30) + timedelta(days=serial)).date().isoformat()
    except ValueError:
        pass
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%m/%d/%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(value[:10], fmt).date().isoformat()
        except ValueError:
            continue
    return value


def request_json(session: requests.Session, url: str) -> dict[str, Any]:
    response = session.get(url, timeout=90, headers={"Accept": "application/json"})
    response.raise_for_status()
    data = response.json()
    code = data.get("code")
    if code not in (0, None):
        raise RuntimeError(data.get("errorMsg") or data.get("errMsg") or str(data))
    return data


def download_dataset(session: requests.Session, dataset_id: str, destination: Path) -> Path:
    initiate_url = f"{API_ROOT}/{dataset_id}/initiate-download"
    poll_url = f"{API_ROOT}/{dataset_id}/poll-download"
    try:
        request_json(session, initiate_url)
    except requests.HTTPError as error:
        if error.response is None or error.response.status_code not in (400, 409):
            raise
    download_url = ""
    for attempt in range(30):
        data = request_json(session, poll_url)
        payload = data.get("data") or {}
        download_url = clean(payload.get("url"))
        status = clean(payload.get("status")).casefold()
        if download_url:
            break
        if status in {"failed", "error"}:
            raise RuntimeError(f"Dataset download failed: {payload}")
        time.sleep(min(8, 1 + attempt * 0.5))
    if not download_url:
        raise RuntimeError(f"No download URL returned for {dataset_id}")
    with session.get(download_url, timeout=180, stream=True) as response:
        response.raise_for_status()
        with destination.open("wb") as target:
            for chunk in response.iter_content(1024 * 1024):
                if chunk:
                    target.write(chunk)
    return destination


def choose_data_sheet(workbook: XlsxWorkbook) -> str:
    preferred = [name for name in workbook.sheet_names if "legend" not in name.casefold() and "readme" not in name.casefold()]
    return preferred[0] if preferred else workbook.sheet_names[0]


def import_directory(connection: sqlite3.Connection, workbook: XlsxWorkbook) -> int:
    sheet = choose_data_sheet(workbook)
    rows = []
    for row in workbook.iter_dicts(sheet):
        title = find_value(row, ("Course Title", "course_title", "Title"), ("coursetitle",))
        provider = find_value(row, ("Training Provider", "Training Provider Name", "provider_name", "Organisation Name"), ("provider", "trainingorganisation"))
        reference = find_value(row, ("Course Reference Number", "Course Reference", "course_reference_number", "Course Code"), ("coursereference", "coursecode"))
        if not title:
            continue
        if not reference:
            reference = "AUTO-" + hashlib.sha1(f"{provider}|{title}".encode()).hexdigest()[:16].upper()
        description_parts = [
            find_value(row, ("Course Description", "Course Objective", "course_description"), ("description", "objective")),
            find_value(row, ("Learning Outcomes", "Course Outline"), ("learningoutcome", "outline")),
        ]
        description = "\n".join(part for part in description_parts if part)
        skills_text = " | ".join(
            filter(
                None,
                [
                    find_value(row, ("Skills", "Skill Tags", "TSC", "TSC Codes"), ("skill", "tsc")),
                    find_value(row, ("Area of Training", "Course Category"), ("areaoftraining", "category")),
                ],
            )
        )
        mode = find_value(row, ("Mode of Training", "Delivery Mode", "Mode of Learning"), ("mode", "delivery"))
        duration = find_value(row, ("Course Duration", "Duration", "Training Hours"), ("duration", "hours"))
        fee = find_value(row, ("Full Fee", "Course Fee", "Fee"), ("fee",))
        url = find_value(row, ("Course URL", "URL", "Website"), ("url", "website"))
        rows.append(
            (
                reference,
                title,
                provider,
                description,
                skills_text,
                mode,
                duration,
                fee,
                url,
                datetime.now(timezone.utc).isoformat(),
                json.dumps(row, ensure_ascii=False, default=str),
            )
        )
    connection.execute("DELETE FROM courses_fts")
    connection.execute("DELETE FROM courses")
    connection.executemany(
        """
        INSERT OR REPLACE INTO courses(
            course_reference, title, provider, description, skills_text,
            delivery_mode, duration, fee, url, source_updated_at, raw_json
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        rows,
    )
    connection.execute(
        "INSERT INTO courses_fts(rowid, title, provider, description, skills_text) SELECT id, title, provider, description, skills_text FROM courses"
    )
    return len(rows)


def import_runs(connection: sqlite3.Connection, workbook: XlsxWorkbook) -> int:
    sheet = choose_data_sheet(workbook)
    rows = []
    for row in workbook.iter_dicts(sheet):
        course_reference = find_value(row, ("Course Reference Number", "Course Reference", "course_reference_number", "Course Code"), ("coursereference", "coursecode"))
        if not course_reference:
            continue
        run_reference = find_value(row, ("Course Run ID", "Course Run Code", "Run Reference", "run_id"), ("courserun", "runid"))
        start_date = excel_date(find_value(row, ("Course Start Date", "Start Date", "run_start_date"), ("startdate",)))
        end_date = excel_date(find_value(row, ("Course End Date", "End Date", "run_end_date"), ("enddate",)))
        location = find_value(row, ("Venue", "Location", "Training Location"), ("venue", "location"))
        mode = find_value(row, ("Mode of Training", "Delivery Mode", "Mode"), ("mode", "delivery"))
        status = find_value(row, ("Status", "Course Run Status"), ("status",))
        if not run_reference:
            run_reference = hashlib.sha1(f"{course_reference}|{start_date}|{location}".encode()).hexdigest()[:16]
        rows.append(
            (
                course_reference,
                run_reference,
                start_date,
                end_date,
                location,
                mode,
                status,
                json.dumps(row, ensure_ascii=False, default=str),
            )
        )
    connection.execute("DELETE FROM course_runs")
    connection.executemany(
        """
        INSERT OR REPLACE INTO course_runs(
            course_reference, run_reference, start_date, end_date,
            location, delivery_mode, status, raw_json
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        rows,
    )
    return len(rows)


def main(args: argparse.Namespace) -> None:
    database_path = Path(args.database).resolve()
    if not database_path.exists():
        raise FileNotFoundError(database_path)
    with tempfile.TemporaryDirectory(prefix="skillroute-courses-") as temporary:
        directory_path = Path(args.directory_file) if args.directory_file else Path(temporary) / "course-directory.xlsx"
        runs_path = Path(args.runs_file) if args.runs_file else Path(temporary) / "course-runs.xlsx"
        download_warnings: list[str] = []
        if not args.directory_file or not args.runs_file:
            session = requests.Session()
            if args.api_key:
                session.headers["X-API-Key"] = args.api_key
            if not args.directory_file:
                print("Downloading MySkillsFuture course directory…", flush=True)
                try:
                    download_dataset(session, COURSE_DIRECTORY_ID, directory_path)
                except Exception as error:
                    download_warnings.append(f"Course directory download failed: {error}")
                    directory_path = None
            if not args.runs_file:
                print("Downloading MySkillsFuture course runs…", flush=True)
                try:
                    download_dataset(session, COURSE_RUN_ID, runs_path)
                except Exception as error:
                    download_warnings.append(f"Course run download failed: {error}")
                    runs_path = None
        connection = sqlite3.connect(database_path)
        try:
            connection.execute("PRAGMA foreign_keys = ON")
            course_count = int(connection.execute("SELECT COUNT(*) FROM courses").fetchone()[0])
            run_count = int(connection.execute("SELECT COUNT(*) FROM course_runs").fetchone()[0])
            if directory_path:
                print("Importing course directory…", flush=True)
                import_directory(connection, XlsxWorkbook(directory_path))
                course_count = int(connection.execute("SELECT COUNT(*) FROM courses").fetchone()[0])
            if runs_path:
                print("Importing course runs…", flush=True)
                import_runs(connection, XlsxWorkbook(runs_path))
                run_count = int(connection.execute("SELECT COUNT(*) FROM course_runs").fetchone()[0])
            now = datetime.now(timezone.utc).isoformat()
            connection.execute("INSERT OR REPLACE INTO meta(key, value) VALUES ('course_sync_at', ?)", (now,))
            connection.execute(
                "INSERT OR REPLACE INTO meta(key, value) VALUES ('course_sync_counts', ?)",
                (json.dumps({"courses": course_count, "runs": run_count, "warnings": download_warnings}),),
            )
            connection.commit()
            connection.execute("ANALYZE")
            connection.commit()
            print(json.dumps({"courses": course_count, "runs": run_count, "synced_at": now, "warnings": download_warnings}, indent=2))
        finally:
            connection.close()


def parser() -> argparse.ArgumentParser:
    root = Path(__file__).resolve().parents[1]
    result = argparse.ArgumentParser(description=__doc__)
    result.add_argument("--database", default=str(root / "data" / "skillroute.db"))
    result.add_argument("--directory-file", help="Use an already-downloaded course directory XLSX")
    result.add_argument("--runs-file", help="Use an already-downloaded course-run XLSX")
    result.add_argument("--api-key", default="", help="Optional data.gov.sg API key")
    return result


if __name__ == "__main__":
    main(parser().parse_args())
