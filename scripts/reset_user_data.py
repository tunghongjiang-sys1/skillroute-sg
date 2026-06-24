from __future__ import annotations

import argparse
import sqlite3
from pathlib import Path


def main(path: Path) -> None:
    connection = sqlite3.connect(path)
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        for table in ("user_skills", "saved_roles", "plans", "applications"):
            connection.execute(f"DELETE FROM {table} WHERE account_id = 1")
        connection.execute(
            "UPDATE user_profile SET name='', email='', bio='', target_role_id=NULL, preferences_json='{}', updated_at=CURRENT_TIMESTAMP WHERE id=1"
        )
        connection.commit()
    finally:
        connection.close()
    print(f"Reset saved user data in {path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--database", default=str(Path(__file__).resolve().parents[1] / "data" / "skillroute.db"))
    args = parser.parse_args()
    main(Path(args.database).resolve())
