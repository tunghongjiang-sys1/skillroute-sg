from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
APP_NAME = "SkillRoute SG"
APP_VERSION = "1.0.0"
DATABASE_PATH = Path(os.getenv("SKILLROUTE_DB", BASE_DIR / "data" / "skillroute.db"))
STATIC_DIR = BASE_DIR / "app" / "static"
ALLOW_EMAIL_LOGIN = os.getenv("SKILLROUTE_ALLOW_EMAIL_LOGIN", "1").lower() not in {"0", "false", "no"}
SESSION_COOKIE = "skillroute_session"
SESSION_DAYS = int(os.getenv("SKILLROUTE_SESSION_DAYS", "30"))
COOKIE_SECURE = os.getenv("SKILLROUTE_COOKIE_SECURE", "0").lower() in {"1", "true", "yes"}
COURSE_DIRECTORY_DATASET_ID = "d_b5802b76f409764c16dde4bf2feb19cd"
COURSE_RUN_DATASET_ID = "d_60e4423c61d7bbe3c4cf07552197987b"
MYSKILLSFUTURE_URL = "https://www.myskillsfuture.gov.sg/trainingexchange"
MAX_MATCH_RESULTS = 30
MAX_SEARCH_RESULTS = 100
