from __future__ import annotations

import math
import re
from collections import Counter
from functools import lru_cache
from typing import Any

from .. import repository
from .translator import ACTIVITY_RULES

WORD_RE = re.compile(r"[a-z0-9][a-z0-9+.#/-]*")
STOPWORDS = {
    "a", "an", "and", "as", "at", "be", "by", "for", "from", "in", "into", "is", "it",
    "of", "on", "or", "the", "to", "using", "with", "within", "management", "operations",
    "process", "systems", "skills", "skill", "work", "working", "job", "role", "thing",
    "things", "stuff", "helped",
}

SYNONYMS = {
    "analyse": {"analysis", "analytics", "evaluate", "insight"},
    "analysed": {"analysis", "analytics", "evaluate", "insight"},
    "analyze": {"analysis", "analytics", "evaluate", "insight"},
    "budget": {"budgeting", "financial", "finance", "cost", "funds", "resource"},
    "cashier": {"customer", "service", "payment"},
    "club": {"stakeholder", "team", "coordination"},
    "code": {"programming", "software", "debug"},
    "coded": {"programming", "software", "debug"},
    "coordinated": {"coordination", "project", "schedule", "stakeholder"},
    "coordinate": {"coordination", "project", "schedule", "stakeholder"},
    "dashboard": {"data", "visualisation", "analytics", "reporting"},
    "debugged": {"troubleshooting", "problem", "solving"},
    "designed": {"design", "visual", "creative"},
    "event": {"events", "planning", "coordination", "logistics"},
    "excel": {"spreadsheet", "data", "analytics"},
    "feedback": {"evaluation", "insight", "communication"},
    "fixed": {"troubleshooting", "problem", "solving"},
    "lead": {"leadership", "team", "supervision"},
    "led": {"leadership", "team", "supervision"},
    "managed": {"management", "coordination", "planning"},
    "organised": {"planning", "coordination", "events"},
    "organized": {"planning", "coordination", "events"},
    "planned": {"planning", "timeline", "schedule", "project"},
    "presented": {"presentation", "communication", "reporting"},
    "presentation": {"communication", "delivery", "public"},
    "research": {"investigation", "analysis", "findings"},
    "schedule": {"timeline", "planning", "coordination"},
    "spreadsheet": {"excel", "data", "analytics", "tracking"},
    "survey": {"research", "data", "analysis", "feedback"},
    "teacher": {"stakeholder", "communication"},
    "team": {"collaboration", "leadership"},
    "tracked": {"monitoring", "tracking", "data"},
    "tracker": {"monitoring", "tracking", "data", "spreadsheet"},
    "volunteer": {"collaboration", "service", "team"},
    "volunteers": {"collaboration", "service", "team", "coordination"},
    "website": {"web", "digital", "software", "design"},
}
GENERIC_SEMANTIC_TOKENS = {
    "activity", "activities", "business", "communication", "collaboration", "coordination",
    "event", "events", "manage", "management", "operation", "operations", "planning",
    "process", "project", "service", "stakeholder", "support", "system", "systems", "team",
}


def normalise(value: str) -> str:
    return " ".join(WORD_RE.findall((value or "").casefold()))


def tokens(value: str) -> set[str]:
    return {token for token in WORD_RE.findall((value or "").casefold()) if token not in STOPWORDS and len(token) > 1}


def stem(token: str) -> str:
    for suffix in ("isations", "izations", "ation", "ments", "ities", "ings", "ised", "ized", "ers", "ies", "ing", "ed", "es", "s"):
        if len(token) > len(suffix) + 3 and token.endswith(suffix):
            if suffix == "ies":
                return f"{token[:-3]}y"
            return token[: -len(suffix)]
    return token


def expanded_tokens(value: str) -> set[str]:
    result = set(tokens(value))
    for token in list(result):
        result.add(stem(token))
        result.update(SYNONYMS.get(token, ()))
        result.update(SYNONYMS.get(stem(token), ()))
    return {token for token in result if token not in STOPWORDS and len(token) > 1}


@lru_cache(maxsize=1)
def skill_records() -> tuple[dict[str, Any], ...]:
    records = []
    for item in repository.all_skill_search_records():
        title = item["title"]
        aliases = [part.strip() for part in (item.get("aliases") or "").split("|") if part.strip()]
        records.append(
            {
                **item,
                "normalised_title": normalise(title),
                "title_tokens": tokens(title),
                "title_semantic_tokens": expanded_tokens(title),
                "description_tokens": tokens(item.get("description", "")),
                "description_semantic_tokens": expanded_tokens(item.get("description", "")),
                "normalised_aliases": [normalise(alias) for alias in aliases],
                "semantic_tokens": expanded_tokens(" ".join([title, item.get("description", ""), *aliases])),
            }
        )
    return tuple(records)


@lru_cache(maxsize=1)
def skill_by_title() -> dict[str, dict[str, Any]]:
    return {item["title"].casefold(): item for item in skill_records()}


@lru_cache(maxsize=1)
def semantic_idf() -> dict[str, float]:
    records = skill_records()
    document_frequency = Counter(
        token for record in records for token in record["semantic_tokens"]
    )
    total = max(1, len(records))
    return {
        token: math.log((1 + total) / (1 + count)) + 1
        for token, count in document_frequency.items()
    }


def infer_level(text: str) -> int:
    value = text.casefold()
    if re.search(r"\b(led|managed|supervised|owned|trained|mentored|directed)\b", value):
        return 3
    if re.search(r"\b(built|created|completed|delivered|implemented|organised|organized)\b", value):
        return 2
    return 1


def extract_skills(text: str, limit: int = 12) -> list[dict[str, Any]]:
    normalised_text = normalise(text)
    text_tokens = tokens(text)
    text_semantic_tokens = expanded_tokens(text)
    idf = semantic_idf()
    suggested_level = infer_level(text)
    candidates: dict[int, dict[str, Any]] = {}

    def add(record: dict[str, Any], confidence: float, reason: str, source: str, level: int | None = None) -> None:
        confidence = max(0.0, min(0.99, confidence))
        existing = candidates.get(int(record["id"]))
        item = {
            "skill_id": int(record["id"]),
            "title": record["title"],
            "description": record.get("description", ""),
            "skill_type": record.get("skill_type", "tsc"),
            "emerging": bool(record.get("emerging")),
            "casl": bool(record.get("casl")),
            "confidence": round(confidence, 2),
            "reason": reason,
            "source": source,
            "suggested_level": level or suggested_level,
        }
        if existing is None or confidence > existing["confidence"]:
            candidates[int(record["id"])] = item

    for record in skill_records():
        title_phrase = record["normalised_title"]
        title_tokens = record["title_tokens"]
        if not title_tokens:
            continue
        if title_phrase and title_phrase in normalised_text:
            add(record, 0.97, f'The phrase “{record["title"]}” appears in your description.', "exact_title")
            continue
        alias_hit = next((alias for alias in record["normalised_aliases"] if alias and alias in normalised_text), None)
        if alias_hit:
            add(record, 0.91, "A recognised framework alias appears in your description.", "framework_alias")
            continue
        overlap = len(title_tokens & text_tokens)
        coverage = overlap / len(title_tokens)
        if len(title_tokens) == 1 and overlap == 1:
            token = next(iter(title_tokens))
            if len(token) >= 6:
                add(record, 0.68, f'Your description contains the key term “{token}”.', "keyword")
        elif overlap >= 2 and coverage >= 0.66:
            description_overlap = len(record["description_tokens"] & text_tokens)
            bonus = min(0.12, description_overlap * 0.015)
            add(
                record,
                0.54 + 0.34 * coverage + bonus,
                "Several distinctive terms match the skill title and definition.",
                "token_overlap",
            )
        semantic_overlap = record["semantic_tokens"] & text_semantic_tokens
        title_semantic_overlap = record["title_semantic_tokens"] & text_semantic_tokens
        specific_title_overlap = {
            stem(token) for token in title_semantic_overlap if stem(token) not in GENERIC_SEMANTIC_TOKENS
        }
        description_semantic_overlap = record["description_semantic_tokens"] & text_semantic_tokens
        weighted_overlap = sum(idf.get(token, 1.0) for token in semantic_overlap)
        weighted_title = sum(idf.get(token, 1.0) for token in title_semantic_overlap)
        if semantic_overlap and (
            len(specific_title_overlap) >= 2
            or (len(specific_title_overlap) >= 1 and weighted_overlap >= 10.0)
            or weighted_overlap >= 15.0
        ):
            matched_terms = sorted(
                semantic_overlap,
                key=lambda token: (idf.get(token, 1.0), token),
                reverse=True,
            )[:5]
            confidence = min(0.87, (
                0.43
                + min(0.24, weighted_title / 20)
                + min(0.20, weighted_overlap / 42)
                + min(0.08, len(description_semantic_overlap) * 0.018)
                + min(0.06, len(specific_title_overlap) * 0.025)
            ))
            add(
                record,
                confidence,
                f"AI semantic match across SkillsFuture skill data: {', '.join(matched_terms)}.",
                "semantic_dataset_rank",
            )

    title_lookup = skill_by_title()
    for activity_rule in ACTIVITY_RULES:
        if not activity_rule.pattern.search(text):
            continue
        for title in activity_rule.skill_titles:
            record = title_lookup.get(title.casefold())
            if record:
                add(
                    record,
                    0.88,
                    activity_rule.explanation,
                    "activity_translation",
                    activity_rule.suggested_level,
                )

    results = sorted(
        candidates.values(),
        key=lambda item: (item["confidence"], item["emerging"], item["casl"], item["title"]),
        reverse=True,
    )
    return results[: max(1, min(limit, 30))]
