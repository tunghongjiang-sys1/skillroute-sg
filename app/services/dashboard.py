from __future__ import annotations

from datetime import date
from typing import Any

from .. import repository
from .matching import gap_analysis


def build_dashboard() -> dict[str, Any]:
    profile = repository.get_profile()
    applications = repository.list_applications()
    plans = repository.list_plans()
    next_action: dict[str, Any]
    if not profile["skills"]:
        next_action = {
            "title": "Add one experience",
            "description": "Describe a school, work, volunteering, hobby or project activity so the app can suggest skills for you to confirm.",
            "view": "profile",
        }
    elif not profile.get("target_role_id"):
        next_action = {
            "title": "Choose a target role",
            "description": "Run the explainable role matcher and save one role to explore in depth.",
            "view": "explorer",
        }
    elif plans and plans[0]["progress"] < 100:
        milestone = plans[0]["plan"].get("milestones", [{}])[0]
        next_action = {
            "title": f'Continue: {milestone.get("skill", plans[0]["title"])}',
            "description": milestone.get("practice", plans[0]["plan"].get("next_action", "Continue your pathway.")),
            "view": "plan",
        }
    else:
        skills = [
            {"skill_id": item["skill_id"], "level": item["level"], "evidence": item["evidence"]}
            for item in profile["skills"]
        ]
        analysis = gap_analysis(int(profile["target_role_id"]), skills)
        if analysis and analysis["gaps"]:
            gap = analysis["gaps"][0]
            next_action = {
                "title": f'Build evidence for {gap["title"]}',
                "description": "Generate a learning plan with a course search, practice task and portfolio checkpoint.",
                "view": "plan",
            }
        else:
            next_action = {
                "title": "Prepare one tailored application",
                "description": "Use the CV builder to connect your confirmed evidence to the target role.",
                "view": "cv",
            }
    deadlines = [
        item for item in applications
        if item.get("deadline") and item["deadline"] >= date.today().isoformat()
    ][:3]
    return {
        "profile": profile,
        "stats": {
            "confirmed_skills": len(profile["skills"]),
            "saved_roles": len(profile["saved_roles"]),
            "active_plans": sum(1 for item in plans if item["progress"] < 100),
            "applications": len(applications),
        },
        "next_action": next_action,
        "upcoming_deadlines": deadlines,
        "plans": plans[:3],
    }
