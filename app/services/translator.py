from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class ActivityRule:
    pattern: re.Pattern[str]
    skill_titles: tuple[str, ...]
    explanation: str
    suggested_level: int = 2


def rule(pattern: str, skills: tuple[str, ...], explanation: str, level: int = 2) -> ActivityRule:
    return ActivityRule(re.compile(pattern, re.IGNORECASE), skills, explanation, level)


ACTIVITY_RULES = (
    rule(
        r"organis(?:e|ed|ing)|coordinat(?:e|ed|ing)|school event|fundraiser|camp|club activity",
        ("Events Planning and Management", "Project Coordination", "Communication"),
        "Organising an activity can demonstrate planning, coordination and communication.",
    ),
    rule(
        r"budget|treasurer|tracked expenses|raised funds|managed money",
        ("Budgeting", "Financial Planning"),
        "Managing money or resources can provide evidence of budgeting and financial planning.",
    ),
    rule(
        r"captain|team lead|led a team|committee chair|club president|mentored|coached",
        ("Team Management", "Leadership Development", "Communication"),
        "Leading or supporting others can demonstrate team management and communication.",
        3,
    ),
    rule(
        r"volunteer|community service|helped residents|charity|peer support",
        ("Collaboration", "Communication", "Customer Orientation"),
        "Volunteering can provide evidence of collaboration, service and communication.",
    ),
    rule(
        r"coded|programmed|built (?:an app|a website|a bot)|hackathon|robotics|python|javascript|java\b",
        ("Programming and Coding", "Problem Solving", "Project Management"),
        "Building software or robotics projects can demonstrate coding and problem solving.",
    ),
    rule(
        r"spreadsheet|excel|dashboard|analys(?:e|ed|ing)|survey data|statistics|dataset",
        ("Data Analytics", "Research Data Analysis", "Data Visualisation"),
        "Working with data can demonstrate analysis and visual communication skills.",
    ),
    rule(
        r"present(?:ed|ation)|speech|debate|public speaking|pitched",
        ("Business Presentation Delivery", "Communication", "Advocacy and Representation"),
        "Presenting ideas can demonstrate communication and presentation delivery.",
    ),
    rule(
        r"wrote|newsletter|article|blog|school paper|report|proposal|script",
        ("Content Writing and Editing", "Report Writing", "Communication"),
        "Writing for an audience can demonstrate written communication and editing.",
    ),
    rule(
        r"research(?:ed|ing)?|literature review|science fair|investigat(?:e|ed|ion)",
        ("Research", "Research Design", "Research Findings Communication"),
        "Research activities can demonstrate investigation, evidence gathering and communication.",
    ),
    rule(
        r"customer|served|cashier|retail|front desk|answered enquiries|help desk",
        ("Customer Service Delivery", "Customer Orientation", "Communication"),
        "Serving customers can demonstrate service delivery, communication and customer orientation.",
    ),
    rule(
        r"designed|poster|logo|video|edited video|photography|animation|illustration",
        ("Visual Communication", "Design Conceptualisation", "Content Production"),
        "Creating visual media can demonstrate design and content production skills.",
    ),
    rule(
        r"resolved|fixed|debugged|troubleshot|found a solution|solved",
        ("Problem Solving",),
        "Resolving a concrete issue can provide evidence of problem solving.",
    ),
    rule(
        r"planned schedule|deadline|timeline|milestone|managed tasks",
        ("Project Timeline", "Project Plan", "Project Management"),
        "Planning work against deadlines can demonstrate project planning and timeline management.",
    ),
)
