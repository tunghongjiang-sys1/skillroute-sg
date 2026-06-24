from __future__ import annotations

import math
from typing import Any

from .. import repository
from .courses import recommend_for_gaps
from .matching import gap_analysis


def _practice_task(gap: dict[str, Any]) -> tuple[str, str, list[str]]:
    evidence_items = repository.get_knowledge_abilities(
        gap.get("skill_code", ""), int(gap.get("required_level") or 1), limit=6
    )
    abilities = [item["item"] for item in evidence_items if item.get("classification") == "ability"]
    knowledge = [item["item"] for item in evidence_items if item.get("classification") == "knowledge"]
    if abilities:
        practice = f'Create a small, safe project that demonstrates: {abilities[0].rstrip(".")}.'
        evidence = f'Publish a short project page explaining what you did, the result, and how it demonstrates “{gap["title"]}”.'
    else:
        practice = f'Complete a small project using “{gap["title"]}” and ask a teacher, mentor or peer for feedback.'
        evidence = "Keep the finished output, a short reflection, and the feedback you received."
    checkpoints = abilities[1:3] + knowledge[:2]
    if not checkpoints:
        checkpoints = [
            "Explain the approach in your own words.",
            "Show a finished output rather than only a completion certificate.",
        ]
    return practice, evidence, checkpoints


def create_plan(
    role_id: int,
    skills: list[dict[str, Any]],
    preferences: dict[str, Any],
) -> dict[str, Any] | None:
    analysis = gap_analysis(role_id, skills)
    if not analysis:
        return None
    weeks = max(2, min(24, int(preferences.get("weeks", 8))))
    hours_per_week = max(1, min(30, int(preferences.get("hours_per_week", 4))))
    gaps = analysis["gaps"][: min(6, max(3, weeks // 2))]
    course_groups = {
        item["skill_id"]: item for item in recommend_for_gaps(gaps, per_skill=3, max_skills=6)
    }
    milestones = []
    if gaps:
        span = max(1, math.floor(weeks / len(gaps)))
        current_week = 1
        for index, gap in enumerate(gaps):
            start_week = current_week
            end_week = weeks if index == len(gaps) - 1 else min(weeks, current_week + span - 1)
            practice, evidence, checkpoints = _practice_task(gap)
            course_options = course_groups.get(gap["skill_id"], {}).get("courses", [])
            milestones.append(
                {
                    "number": index + 1,
                    "weeks": f"{start_week}–{end_week}" if end_week > start_week else str(start_week),
                    "skill_id": gap["skill_id"],
                    "skill": gap["title"],
                    "objective": f'Progress from level {gap.get("current_level", 0) or "not evidenced"} toward level {gap["required_level"]}.',
                    "learn": course_options,
                    "practice": practice,
                    "evidence": evidence,
                    "checkpoints": checkpoints,
                    "hours_per_week": hours_per_week,
                    "done_when": [
                        "One learning activity is completed or reviewed.",
                        "A practical output is finished.",
                        "Evidence and reflection are added to the portfolio.",
                    ],
                }
            )
            current_week = end_week + 1
    else:
        milestones.append(
            {
                "number": 1,
                "weeks": f"1–{weeks}",
                "skill": "Portfolio proof and applications",
                "objective": "Turn already-matched skills into clear evidence for applications.",
                "learn": [],
                "practice": "Choose two role-relevant projects or experiences and improve how they are documented.",
                "evidence": "Create concise portfolio pages that show the situation, your action and the result.",
                "checkpoints": ["Ask someone to review clarity.", "Tailor evidence to the target role."],
                "hours_per_week": hours_per_week,
                "done_when": ["Two portfolio items are ready.", "One tailored application is submitted."],
            }
        )
    next_action = (
        f'Review the first learning option for “{milestones[0]["skill"]}” and save one that fits your schedule.'
        if milestones and milestones[0].get("learn")
        else milestones[0]["practice"]
    )
    return {
        "title": f'{weeks}-week pathway to {analysis["role"]["name"]}',
        "role": analysis["role"],
        "weeks": weeks,
        "hours_per_week": hours_per_week,
        "starting_match_percentage": analysis["match_percentage"],
        "preferences": preferences,
        "milestones": milestones,
        "next_action": next_action,
        "note": "Course completion is learning evidence, not a guarantee of proficiency or employment. Reassess each skill with practical evidence.",
    }
