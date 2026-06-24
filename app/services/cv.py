from __future__ import annotations

import html
import re
from typing import Any

from .. import repository

_SENTENCE_SPLIT = re.compile(r"(?:\n+|(?<=[.!?])\s+)")


def clean_bullets(value: str, maximum: int = 5) -> list[str]:
    bullets = []
    for part in _SENTENCE_SPLIT.split(value or ""):
        item = part.strip().lstrip("-• ").strip()
        if not item:
            continue
        if item[-1:] not in ".!?":
            item += "."
        bullets.append(item)
        if len(bullets) >= maximum:
            break
    return bullets


def build_cv(payload: dict[str, Any]) -> dict[str, Any]:
    role = repository.get_role(payload["target_role_id"]) if payload.get("target_role_id") else None
    skill_rows = repository.get_skills(item["skill_id"] for item in payload.get("skills", []))
    level_map = {int(item["skill_id"]): int(item.get("level", 1)) for item in payload.get("skills", [])}
    evidence_map = {int(item["skill_id"]): item.get("evidence", "") for item in payload.get("skills", [])}
    confirmed_skills = [
        {
            "title": row["title"],
            "level": level_map.get(int(row["id"]), 1),
            "evidence": evidence_map.get(int(row["id"]), ""),
        }
        for row in skill_rows
    ]
    experience_contexts = [item.get("context", "experience") for item in payload.get("experiences", []) if item.get("title")]
    target = role["name"] if role else "the selected role"
    summary_parts = []
    if payload.get("summary_notes"):
        summary_parts.append(payload["summary_notes"].strip())
    elif confirmed_skills:
        names = ", ".join(item["title"] for item in confirmed_skills[:4])
        summary_parts.append(f"Candidate developing toward {target}, with confirmed evidence in {names}.")
    if experience_contexts:
        summary_parts.append(f"Experience includes {', '.join(dict.fromkeys(experience_contexts))} activities.")
    summary = " ".join(summary_parts).strip()

    experiences = []
    for item in payload.get("experiences", []):
        bullets = clean_bullets(item.get("description", ""))
        evidence_bullets = clean_bullets(item.get("evidence", ""), maximum=3)
        experiences.append(
            {
                "title": item.get("title", ""),
                "organisation": item.get("organisation", ""),
                "context": item.get("context", ""),
                "bullets": bullets + [bullet for bullet in evidence_bullets if bullet not in bullets],
            }
        )

    warnings = []
    if not payload.get("full_name"):
        warnings.append("Add your name before exporting.")
    if not experiences:
        warnings.append("Add at least one school, work, volunteering, hobby or project experience.")
    if not any(item["evidence"] for item in confirmed_skills):
        warnings.append("Add evidence for skills where possible; the CV will not invent examples.")

    markdown_lines = [f'# {payload.get("full_name") or "Your Name"}']
    contact = " · ".join(filter(None, [payload.get("email"), payload.get("phone"), payload.get("location")]))
    if contact:
        markdown_lines.append(contact)
    markdown_lines.extend(["", "## Profile", summary or "Add a short, evidence-based profile.", "", "## Experience"])
    for item in experiences:
        heading = " — ".join(filter(None, [item["title"], item["organisation"]]))
        markdown_lines.append(f'### {heading or "Experience"}')
        markdown_lines.extend(f'- {bullet}' for bullet in item["bullets"])
    markdown_lines.extend(["", "## Skills"])
    markdown_lines.extend(
        f'- {item["title"]} — self-assessed level {item["level"]}' + (f': {item["evidence"]}' if item["evidence"] else "")
        for item in confirmed_skills
    )
    markdown = "\n".join(markdown_lines)

    html_output = f"""
    <article class="cv-document">
      <header><h1>{html.escape(payload.get('full_name') or 'Your Name')}</h1><p>{html.escape(contact)}</p></header>
      <section><h2>Profile</h2><p>{html.escape(summary or 'Add a short, evidence-based profile.')}</p></section>
      <section><h2>Experience</h2>{''.join(_experience_html(item) for item in experiences)}</section>
      <section><h2>Skills</h2><ul>{''.join(f'<li><strong>{html.escape(item["title"])}</strong> — level {item["level"]}{": " + html.escape(item["evidence"]) if item["evidence"] else ""}</li>' for item in confirmed_skills)}</ul></section>
    </article>
    """.strip()
    portfolio_css = _portfolio_css()
    portfolio_embed = f"<style>\n{portfolio_css}\n</style>\n<section class=\"skillroute-portfolio\">\n{html_output}\n</section>"
    portfolio_html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(payload.get('full_name') or 'SkillRoute CV')}</title>
  <style>
{portfolio_css}
  </style>
</head>
<body>
  <section class="skillroute-portfolio">
{html_output}
  </section>
</body>
</html>"""

    cover_letter = {
        "opening": f"I am applying for {target}. My interest is based on the experiences and skills listed below, rather than qualifications I have not provided.",
        "evidence_points": [
            f'{item["title"]}: {item["evidence"]}' for item in confirmed_skills if item["evidence"]
        ][:4],
        "closing": "I would welcome the opportunity to explain how these experiences could contribute to the role and where I am continuing to learn.",
    }
    return {
        "summary": summary,
        "experiences": experiences,
        "skills": confirmed_skills,
        "markdown": markdown,
        "html": html_output,
        "portfolio_embed": portfolio_embed,
        "portfolio_html": portfolio_html,
        "portfolio_css": portfolio_css,
        "cover_letter": cover_letter,
        "warnings": warnings,
    }


def _experience_html(item: dict[str, Any]) -> str:
    heading = " — ".join(filter(None, [item["title"], item["organisation"]])) or "Experience"
    bullets = "".join(f"<li>{html.escape(bullet)}</li>" for bullet in item["bullets"])
    return f"<div class=\"experience-item\"><h3>{html.escape(heading)}</h3><p>{html.escape(item['context'])}</p><ul>{bullets}</ul></div>"


def _portfolio_css() -> str:
    return """
.skillroute-portfolio {
  --sr-bg: #f7f9fc;
  --sr-surface: #ffffff;
  --sr-surface-2: #f1f6f8;
  --sr-text: #14202b;
  --sr-muted: #5d6c7a;
  --sr-line: #d9e2ea;
  --sr-brand: #0f766e;
  --sr-sky: #2563eb;
  --sr-shadow: 0 16px 36px rgba(18, 32, 43, .10);
  box-sizing: border-box;
  max-width: 980px;
  margin: 0 auto;
  padding: clamp(20px, 4vw, 40px);
  background: linear-gradient(180deg, var(--sr-surface-2), var(--sr-bg));
  color: var(--sr-text);
  font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
}
@media (prefers-color-scheme: dark) {
  .skillroute-portfolio {
    --sr-bg: #111827;
    --sr-surface: #18212c;
    --sr-surface-2: #202b38;
    --sr-text: #eef4f8;
    --sr-muted: #a8b7c7;
    --sr-line: #334355;
    --sr-brand: #30b8a7;
    --sr-sky: #78a7ff;
    --sr-shadow: 0 18px 42px rgba(0, 0, 0, .34);
  }
}
.skillroute-portfolio *, .skillroute-portfolio *::before, .skillroute-portfolio *::after { box-sizing: border-box; }
.skillroute-portfolio .cv-document { display: grid; gap: 18px; }
.skillroute-portfolio .cv-document header {
  display: grid;
  gap: 8px;
  padding: clamp(24px, 5vw, 42px);
  border: 1px solid color-mix(in srgb, var(--sr-brand) 28%, var(--sr-line));
  border-radius: 8px;
  background: linear-gradient(135deg, color-mix(in srgb, var(--sr-brand) 18%, var(--sr-surface)), color-mix(in srgb, var(--sr-sky) 16%, var(--sr-surface)));
  box-shadow: var(--sr-shadow);
}
.skillroute-portfolio h1 { margin: 0; font-size: clamp(34px, 6vw, 58px); line-height: 1.04; letter-spacing: 0; }
.skillroute-portfolio header p { margin: 0; color: var(--sr-muted); font-weight: 700; }
.skillroute-portfolio section section,
.skillroute-portfolio .cv-document > section {
  padding: clamp(18px, 3vw, 24px);
  border: 1px solid var(--sr-line);
  border-radius: 8px;
  background: var(--sr-surface);
  box-shadow: 0 8px 22px rgba(18, 32, 43, .06);
}
.skillroute-portfolio h2 {
  margin: 0 0 12px;
  color: var(--sr-brand);
  font-size: 13px;
  letter-spacing: .08em;
  text-transform: uppercase;
}
.skillroute-portfolio h3 { margin: 0 0 4px; font-size: 18px; }
.skillroute-portfolio p { margin: 0 0 10px; color: var(--sr-muted); line-height: 1.62; }
.skillroute-portfolio ul { margin: 10px 0 0; padding-left: 20px; }
.skillroute-portfolio li { margin-top: 6px; line-height: 1.55; }
.skillroute-portfolio .experience-item + .experience-item {
  margin-top: 16px;
  padding-top: 16px;
  border-top: 1px solid var(--sr-line);
}
""".strip()
