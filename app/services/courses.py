from __future__ import annotations

from typing import Any

from .. import repository
from ..config import MYSKILLSFUTURE_URL


def recommend_for_gaps(gaps: list[dict[str, Any]], per_skill: int = 3, max_skills: int = 6) -> list[dict[str, Any]]:
    recommendations = []
    for gap in gaps[:max_skills]:
        title = gap["title"]
        courses = repository.search_courses(title, limit=per_skill)
        options = []
        for course in courses:
            skills_text = (course.get("skills_text") or "").casefold()
            direct = title.casefold() in skills_text
            options.append(
                {
                    "type": "catalog_course",
                    "course_reference": course["course_reference"],
                    "title": course["title"],
                    "provider": course.get("provider", ""),
                    "description": course.get("description", ""),
                    "delivery_mode": course.get("delivery_mode", ""),
                    "duration": course.get("duration", ""),
                    "fee": course.get("fee", ""),
                    "url": course.get("url", "") or MYSKILLSFUTURE_URL,
                    "next_run": course.get("next_run"),
                    "match_method": "direct_skill_tag" if direct else "inferred_from_course_text",
                    "why": (
                        f'The course data directly names “{title}”.'
                        if direct
                        else f'The course title or description is textually related to “{title}”; review the syllabus before enrolling.'
                    ),
                }
            )
        if not options:
            options.append(
                {
                    "type": "official_search",
                    "title": f"Find current courses for {title}",
                    "provider": "MySkillsFuture",
                    "description": "Open the official course directory and use the supplied skill keyword. Review entry requirements, fees and current course runs there.",
                    "delivery_mode": "Varies",
                    "duration": "Varies",
                    "fee": "Check provider",
                    "url": MYSKILLSFUTURE_URL,
                    "next_run": None,
                    "match_method": "official_keyword_search",
                    "search_keyword": title,
                    "why": "The local course catalogue has not been synced, so the app links to the official directory instead of inventing a course.",
                }
            )
        recommendations.append(
            {
                "skill_id": gap["skill_id"],
                "skill": title,
                "current_level": gap.get("current_level", 0),
                "required_level": gap.get("required_level", 1),
                "priority": gap.get("priority", "High"),
                "courses": options,
            }
        )
    return recommendations
