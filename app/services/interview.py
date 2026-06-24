from __future__ import annotations

import re
from typing import Any

from .. import repository


STAR_TERMS = {
    "situation": ("situation", "context", "when", "during"),
    "task": ("task", "goal", "needed", "responsible"),
    "action": ("i did", "i created", "i organised", "i organized", "i analysed", "i built", "i decided", "i handled", "i worked", "my action"),
    "result": ("result", "outcome", "improved", "completed", "learned", "feedback", "achieved", "changed", "reduced", "increased"),
}

FOLLOW_UPS = {
    "situation": "Set the scene for me first: what was happening, who was involved, and why did it matter?",
    "task": "What were you personally responsible for in that moment?",
    "action": "Walk me through what you personally did. What did you decide, build, organise, say, check or change?",
    "result": "What changed because of your action? Give me an outcome, feedback, number, completed output, or lesson.",
}

VAGUE_WORDS = {"stuff", "things", "etc", "helped", "worked on", "handled it", "did my best", "many things"}
OWNERSHIP_RE = re.compile(r"\b(i|my|me)\b", re.IGNORECASE)
METRIC_RE = re.compile(r"\b(\d+%?|\$[\d,]+|[1-9]\d*\s*(?:people|students|users|customers|hours|days|weeks|dollars))\b", re.IGNORECASE)
UNCERTAIN_RE = re.compile(r"\b(i do not know|i don't know|not sure|no idea|can't think|cannot think)\b", re.IGNORECASE)


def generate_questions(role_id: int, limit: int = 8) -> dict[str, Any] | None:
    role = repository.get_role(role_id)
    if not role:
        return None
    tasks = role["tasks"][:12]
    skills = role["skills"][:10]
    questions = [
        {
            "type": "motivation",
            "question": f'What interests you about the {role["name"]} role, and which experience best shows your readiness to learn it?',
            "look_for": ["specific motivation", "relevant evidence", "learning mindset"],
        },
        {
            "type": "behavioural",
            "question": "Tell me about a time you had to work with other people to complete a difficult task.",
            "look_for": ["situation", "your own action", "result", "reflection"],
        },
    ]
    for task in tasks[:3]:
        questions.append(
            {
                "type": "role_task",
                "question": f'How would you approach this responsibility: {task["key_task"]}?',
                "look_for": [task["critical_work_function"], "clear steps", "checks or feedback"],
            }
        )
    for skill in skills[:3]:
        questions.append(
            {
                "type": "skill_evidence",
                "question": f'Give an example that demonstrates {skill["title"]}. What was your specific contribution?',
                "look_for": [skill["title"], "specific action", "evidence of outcome"],
            }
        )
    return {"role": {"id": role["id"], "name": role["name"]}, "questions": questions[:limit]}


def feedback(role_id: int, question: str, answer: str) -> dict[str, Any] | None:
    role = repository.get_role(role_id)
    if not role:
        return None
    lowered = answer.casefold()
    star = {
        section: any(term in lowered for term in terms)
        for section, terms in STAR_TERMS.items()
    }
    role_terms = []
    for skill in role["skills"][:20]:
        title = skill["title"].casefold()
        if title in lowered:
            role_terms.append(skill["title"])
        else:
            words = [word for word in re.findall(r"[a-z]{4,}", title) if word not in {"management", "operations"}]
            if words and sum(word in lowered for word in words) >= min(2, len(words)):
                role_terms.append(skill["title"])
    word_count = len(re.findall(r"\b\w+\b", answer))
    has_ownership = bool(OWNERSHIP_RE.search(answer))
    has_metric = bool(METRIC_RE.search(answer))
    vague_hits = [word for word in VAGUE_WORDS if word in lowered]
    uncertain = bool(UNCERTAIN_RE.search(answer))
    clarity_score = 100 if 70 <= word_count <= 220 else 75 if 35 <= word_count <= 320 else 50
    star_score = round(100 * sum(star.values()) / 4)
    relevance_score = min(100, 35 + 15 * len(role_terms)) if role_terms else 35
    ownership_score = 100 if has_ownership else 45
    evidence_score = 100 if has_metric or star["result"] else 55
    if vague_hits:
        clarity_score = max(35, clarity_score - 20)
    overall = round(0.34 * star_score + 0.24 * relevance_score + 0.18 * clarity_score + 0.12 * ownership_score + 0.12 * evidence_score)
    suggestions = []
    coaching_flags = []
    if not has_ownership:
        suggestions.append("Use first person and make your personal contribution clear.")
        coaching_flags.append("ownership_missing")
    if vague_hits:
        suggestions.append("Replace vague wording with specific actions, tools, people, decisions or constraints.")
        coaching_flags.append("too_vague")
    if uncertain:
        suggestions.append("If you are stuck, choose a smaller real example and talk through what you tried.")
        coaching_flags.append("uncertain")
    for section, present in star.items():
        if not present:
            suggestions.append(f"Make the {section} clearer.")
    if not role_terms:
        suggestions.append("Connect the answer to one or two named skills from the role profile.")
    if word_count < 35:
        suggestions.append("Add one concrete action and one result so the interviewer can judge the example.")
        coaching_flags.append("too_short")
    elif word_count > 320:
        suggestions.append("Trim background detail and focus on your action and result.")
        coaching_flags.append("too_long")
    if not has_metric and not star["result"]:
        suggestions.append("Add proof: a number, feedback, completed output, decision made, or lesson learned.")
        coaching_flags.append("proof_missing")
    return {
        "overall_score": overall,
        "star": star,
        "scores": {
            "structure": star_score,
            "relevance": relevance_score,
            "clarity": clarity_score,
            "ownership": ownership_score,
            "evidence": evidence_score,
        },
        "matched_role_terms": role_terms[:6],
        "suggestions": suggestions or ["The answer is structured and relevant. Add a measurable or observable result where truthful."],
        "coaching_flags": coaching_flags,
        "word_count": word_count,
        "note": "Feedback checks structure and role relevance; it does not verify whether an experience happened.",
    }


def _history_turn_count(history: list[dict[str, str]]) -> int:
    return sum(1 for item in history if item.get("role") == "user")


def _focus_terms(role: dict[str, Any], situation: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    lowered = situation.casefold()
    skills = role["skills"][:12]
    tasks = role["tasks"][:12]
    if lowered:
        scored_skills = []
        for skill in skills:
            words = re.findall(r"[a-z]{4,}", skill["title"].casefold())
            score = sum(word in lowered for word in words)
            scored_skills.append((score, skill))
        skills = [item for _, item in sorted(scored_skills, key=lambda pair: pair[0], reverse=True)]
        scored_tasks = []
        for task in tasks:
            words = re.findall(r"[a-z]{5,}", task["key_task"].casefold())
            score = sum(word in lowered for word in words[:10])
            scored_tasks.append((score, task))
        tasks = [item for _, item in sorted(scored_tasks, key=lambda pair: pair[0], reverse=True)]
    return skills, tasks


def _opening_question(role: dict[str, Any], situation: str) -> str:
    if situation.strip():
        return (
            f"Let us use that situation. Tell me about it like you would in a {role['name']} interview. "
            "What happened, what were you responsible for, what did you do, and how did it turn out?"
        )
    return (
        f"Let us start naturally. Tell me about a real experience that could show you are ready for a {role['name']} role. "
        "I am listening for your personal actions, judgment, and evidence."
    )


def chat_turn(role_id: int, situation: str, answer: str, history: list[dict[str, str]]) -> dict[str, Any] | None:
    role = repository.get_role(role_id)
    if not role:
        return None

    turn_count = _history_turn_count(history)
    if not answer.strip():
        question = _opening_question(role, situation)
        return {
            "role": {"id": role["id"], "name": role["name"]},
            "coach_message": "I will run this like a real interview: answer naturally, then I will challenge gaps and ask a sharper follow-up.",
            "next_question": question,
            "challenge_level": "Warm-up",
            "feedback": None,
        }

    last_question = next((item.get("content", "") for item in reversed(history) if item.get("role") == "assistant"), "")
    result = feedback(role_id, last_question or _opening_question(role, situation), answer)
    if result is None:
        return None

    skills, tasks = _focus_terms(role, f"{situation} {answer}")
    missing_star = [section for section, present in result["star"].items() if not present]
    flags = set(result.get("coaching_flags", []))
    if "too_short" in flags:
        next_question = "Give me the same answer again, but make it a real example: one sentence of context, two sentences on what you did, and one sentence on the result."
        challenge = "Not enough detail"
    elif "uncertain" in flags:
        next_question = "That is okay. Pick a smaller moment: a class project, CCA, part-time shift, family responsibility or personal project. What happened, and what did you try first?"
        challenge = "Find an example"
    elif "ownership_missing" in flags:
        next_question = "I understand the situation, but I still do not know your contribution. Start with 'I...' and tell me your exact part."
        challenge = "Ownership"
    elif "too_vague" in flags:
        next_question = "When you say it went well, what actually happened? Pick one moment and tell me exactly what you said, changed, built, checked or decided."
        challenge = "Specificity"
    elif missing_star:
        next_question = FOLLOW_UPS[missing_star[0]]
        challenge = "Structure"
    elif not result["matched_role_terms"] and skills:
        next_question = (
            f"I can follow the story. Now connect it to {role['name']}: which part of your answer proves you can do this kind of work?"
        )
        challenge = "Role relevance"
    elif turn_count < 2 and tasks:
        next_question = (
            "Let me push a bit. If I asked why this example matters for the job, what would you say without repeating the whole story?"
        )
        challenge = "Follow-up"
    elif turn_count < 4 and skills:
        next_question = (
            "Good. Now tell me about the tradeoff. What made the situation difficult, and why did you choose that approach?"
        )
        challenge = "Depth"
    else:
        next_question = (
            "Final round: give me a tighter, interview-ready version of your answer in under 120 words. "
            "Keep only the context, your strongest action, the result, and the role link."
        )
        challenge = "Concise close"

    coach_bits = []
    if result["overall_score"] >= 78:
        coach_bits.append("That answer has a believable shape. I would ask a harder follow-up now.")
    elif result["overall_score"] >= 58:
        coach_bits.append("This is usable, but as an interviewer I still need sharper proof.")
    else:
        coach_bits.append("Thanks. I would not be able to score that strongly yet because I cannot picture the example clearly.")
    coach_bits.extend(result["suggestions"][:2])

    return {
        "role": {"id": role["id"], "name": role["name"]},
        "coach_message": " ".join(coach_bits),
        "next_question": next_question,
        "challenge_level": challenge,
        "feedback": result,
    }
