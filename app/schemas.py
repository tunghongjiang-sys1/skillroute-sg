from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class SkillInput(BaseModel):
    skill_id: int
    level: int = Field(default=1, ge=1, le=6)
    evidence: str = ""


class ExtractSkillsRequest(BaseModel):
    text: str = Field(min_length=3, max_length=8000)
    limit: int = Field(default=12, ge=1, le=30)


class SaveSkillsRequest(BaseModel):
    skills: list[SkillInput]


class MatchRequest(BaseModel):
    skills: list[SkillInput]
    sector: str = ""
    track: str = ""
    limit: int = Field(default=12, ge=1, le=30)


class GapRequest(BaseModel):
    role_id: int
    skills: list[SkillInput]


class PlanPreferences(BaseModel):
    weeks: int = Field(default=8, ge=2, le=24)
    hours_per_week: int = Field(default=4, ge=1, le=30)
    delivery_mode: str = "Any"
    budget: str = "Any"


class PlanRequest(BaseModel):
    role_id: int
    skills: list[SkillInput]
    preferences: PlanPreferences = Field(default_factory=PlanPreferences)


class SavePlanRequest(BaseModel):
    role_id: int
    title: str
    plan: dict[str, Any]


class ProfileRequest(BaseModel):
    name: str = Field(default="", max_length=120)
    email: str = Field(default="", max_length=200)
    bio: str = Field(default="", max_length=2000)
    target_role_id: int | None = None
    preferences: dict[str, Any] = Field(default_factory=dict)


class ExperienceInput(BaseModel):
    title: str = Field(default="", max_length=160)
    organisation: str = Field(default="", max_length=160)
    context: str = Field(default="Project", max_length=60)
    description: str = Field(default="", max_length=3000)
    evidence: str = Field(default="", max_length=2000)


class CvRequest(BaseModel):
    full_name: str = Field(default="", max_length=120)
    email: str = Field(default="", max_length=200)
    phone: str = Field(default="", max_length=80)
    location: str = Field(default="Singapore", max_length=120)
    target_role_id: int | None = None
    summary_notes: str = Field(default="", max_length=1600)
    experiences: list[ExperienceInput] = Field(default_factory=list)
    skills: list[SkillInput] = Field(default_factory=list)


class ApplicationCreate(BaseModel):
    company: str = Field(min_length=1, max_length=160)
    role_title: str = Field(min_length=1, max_length=160)
    status: str = Field(default="Saved", max_length=60)
    deadline: str = Field(default="", max_length=40)
    next_step: str = Field(default="", max_length=300)
    notes: str = Field(default="", max_length=2000)
    verified_listing: bool = False


class ApplicationUpdate(ApplicationCreate):
    pass


class ScamCheckRequest(BaseModel):
    text: str = Field(min_length=1, max_length=10000)


class InterviewFeedbackRequest(BaseModel):
    role_id: int
    question: str = Field(min_length=3, max_length=1000)
    answer: str = Field(min_length=1, max_length=10000)


class InterviewMessage(BaseModel):
    role: str = Field(pattern="^(assistant|user)$")
    content: str = Field(default="", max_length=4000)


class InterviewChatRequest(BaseModel):
    role_id: int
    situation: str = Field(default="", max_length=1600)
    answer: str = Field(default="", max_length=10000)
    history: list[InterviewMessage] = Field(default_factory=list, max_length=20)
