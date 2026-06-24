from __future__ import annotations

from functools import lru_cache
from typing import Any, Iterable

from .. import repository


@lru_cache(maxsize=1)
def catalog() -> tuple[tuple[dict[str, Any], ...], dict[int, tuple[dict[str, Any], ...]]]:
    roles, raw_requirements = repository.load_match_catalog()
    aggregated: dict[int, tuple[dict[str, Any], ...]] = {}
    for role_id, items in raw_requirements.items():
        by_skill: dict[int, dict[str, Any]] = {}
        for item in items:
            skill_id = int(item["skill_id"])
            previous = by_skill.get(skill_id)
            if previous is None or int(item["required_level"]) > int(previous["required_level"]):
                by_skill[skill_id] = dict(item)
        aggregated[role_id] = tuple(by_skill.values())
    return tuple(roles), aggregated


def user_level_map(skills: Iterable[dict[str, Any]]) -> dict[int, int]:
    return {
        int(item["skill_id"]): max(1, min(6, int(item.get("level", 1))))
        for item in skills
    }


def requirement_weight(requirement: dict[str, Any]) -> float:
    level = int(requirement.get("required_level") or 1)
    return 1.0 + 0.14 * max(0, level - 1) + 0.28 * bool(requirement.get("emerging")) + 0.18 * bool(requirement.get("casl"))


def analyse_requirements(
    requirements: Iterable[dict[str, Any]], user_levels: dict[int, int]
) -> dict[str, Any]:
    matched: list[dict[str, Any]] = []
    missing: list[dict[str, Any]] = []
    total_weight = 0.0
    earned_weight = 0.0
    relevant_user_skills: set[int] = set()

    for requirement in requirements:
        item = dict(requirement)
        skill_id = int(item["skill_id"])
        required = max(1, int(item.get("required_level") or 1))
        current = user_levels.get(skill_id, 0)
        weight = requirement_weight(item)
        ratio = min(current / required, 1.0) if current else 0.0
        total_weight += weight
        earned_weight += weight * ratio
        item.update(
            {
                "current_level": current,
                "gap": max(0, required - current),
                "coverage": round(ratio * 100),
                "weight": round(weight, 2),
            }
        )
        if current:
            relevant_user_skills.add(skill_id)
        if ratio >= 1:
            item["status"] = "ready"
            matched.append(item)
        elif current:
            item["status"] = "developing"
            missing.append(item)
        else:
            item["status"] = "not_evidenced"
            missing.append(item)

    coverage = earned_weight / total_weight if total_weight else 0.0
    relevance = len(relevant_user_skills) / max(1, len(user_levels))
    score = 100 * (0.84 * coverage + 0.16 * relevance)
    missing.sort(
        key=lambda item: (
            item["gap"] / max(1, int(item["required_level"])),
            requirement_weight(item),
        ),
        reverse=True,
    )
    matched.sort(key=lambda item: (item["weight"], item["required_level"]), reverse=True)
    return {
        "score": round(min(score, 100.0)),
        "coverage_score": round(coverage * 100),
        "relevance_score": round(relevance * 100),
        "matched": matched,
        "missing": missing,
        "total_required": len(matched) + len(missing),
    }


def match_roles(
    skills: list[dict[str, Any]],
    limit: int = 12,
    sector: str = "",
    track: str = "",
) -> list[dict[str, Any]]:
    levels = user_level_map(skills)
    if not levels:
        return []
    roles, requirements_by_role = catalog()
    results = []
    for role in roles:
        if sector and role["sector"] != sector:
            continue
        if track and role["track"] != track:
            continue
        analysis = analyse_requirements(requirements_by_role.get(int(role["id"]), ()), levels)
        if analysis["score"] <= 0:
            continue
        top_matched = analysis["matched"][:5]
        top_missing = analysis["missing"][:5]
        reason = (
            f'{len(analysis["matched"])} required skills are already evidenced; '
            f'{len(analysis["missing"])} still need development or evidence.'
        )
        results.append(
            {
                **role,
                "match_percentage": analysis["score"],
                "coverage_percentage": analysis["coverage_score"],
                "matched_count": len(analysis["matched"]),
                "missing_count": len(analysis["missing"]),
                "matched_skills": top_matched,
                "missing_skills": top_missing,
                "why": reason,
            }
        )
    results.sort(
        key=lambda item: (item["match_percentage"], item["matched_count"], -item["missing_count"], item["name"]),
        reverse=True,
    )
    return results[: max(1, min(limit, 30))]


def gap_analysis(role_id: int, skills: list[dict[str, Any]]) -> dict[str, Any] | None:
    role = repository.get_role(role_id)
    if not role:
        return None
    levels = user_level_map(skills)
    _, requirements_by_role = catalog()
    analysis = analyse_requirements(requirements_by_role.get(role_id, ()), levels)
    high_priority = []
    for position, item in enumerate(analysis["missing"], start=1):
        priority_score = (
            item["gap"] / max(1, int(item["required_level"]))
            + 0.18 * bool(item.get("emerging"))
            + 0.12 * bool(item.get("casl"))
            + 0.03 * int(item["required_level"])
        )
        item["priority_score"] = round(priority_score, 2)
        item["priority"] = "High" if position <= 3 else "Medium" if position <= 7 else "Later"
        high_priority.append(item)
    return {
        "role": {key: role[key] for key in ("id", "stable_id", "sector", "track", "name", "description", "performance_expectation")},
        "match_percentage": analysis["score"],
        "coverage_percentage": analysis["coverage_score"],
        "ready_skills": analysis["matched"],
        "gaps": high_priority,
        "formula": {
            "description": "84% weighted requirement coverage plus 16% relevance of the user's confirmed skills.",
            "unknown_handling": "A missing profile entry is shown as not evidenced, not assumed impossible.",
        },
    }


def adjacent_roles(role_id: int, limit: int = 8) -> list[dict[str, Any]]:
    roles, requirements_by_role = catalog()
    target = {int(item["skill_id"]) for item in requirements_by_role.get(role_id, ())}
    if not target:
        return []
    results = []
    for role in roles:
        if int(role["id"]) == role_id:
            continue
        candidate = {int(item["skill_id"]) for item in requirements_by_role.get(int(role["id"]), ())}
        if not candidate:
            continue
        overlap = target & candidate
        union = target | candidate
        similarity = len(overlap) / len(union)
        transferable = len(overlap) / len(target)
        if similarity <= 0:
            continue
        results.append(
            {
                **role,
                "similarity_percentage": round(similarity * 100),
                "transferable_percentage": round(transferable * 100),
                "shared_skill_count": len(overlap),
            }
        )
    results.sort(key=lambda item: (item["similarity_percentage"], item["shared_skill_count"]), reverse=True)
    return results[: max(1, min(limit, 20))]
