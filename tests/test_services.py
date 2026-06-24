from __future__ import annotations

from app.services.scam import check_message
from app.services.skills import infer_level, normalise


def test_skill_text_helpers() -> None:
    assert normalise("Data-Driven Planning!") == "data-driven planning"
    assert infer_level("I led a project and mentored two teammates") == 3
    assert infer_level("I created a dashboard") == 2


def test_scam_checker_flags_payment_and_secrets() -> None:
    result = check_message("Pay using bitcoin and send your OTP now.")
    assert result["risk"] == "High"
    assert result["findings"]
