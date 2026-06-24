from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TEMP_DIR = Path(tempfile.mkdtemp(prefix="skillroute-tests-"))
TEST_DB = TEMP_DIR / "skillroute.db"
shutil.copy2(ROOT / "data" / "skillroute.db", TEST_DB)
os.environ["SKILLROUTE_DB"] = str(TEST_DB)


@pytest.fixture(scope="session", autouse=True)
def remove_test_database():
    yield
    shutil.rmtree(TEMP_DIR, ignore_errors=True)
