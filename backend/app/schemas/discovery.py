"""Pydantic schemas for Module 3: Public Lawyer Discovery & AI Matching."""

from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.lawyer import LawyerWithUserResponse

ConsultationModePreference = Literal["online", "in_person", "any"]


class LawyerDiscoveryRequest(BaseModel):
    problem_description: str = Field(min_length=10, max_length=4000)
    preferred_specialization: str | None = Field(default=None, max_length=120)
    location: str | None = Field(default=None, max_length=120)
    jurisdiction: str | None = Field(default=None, max_length=120)
    language: str | None = Field(default=None, max_length=80)
    consultation_mode: ConsultationModePreference = "any"
    limit: int = Field(default=10, ge=1, le=50)


class ProblemClassification(BaseModel):
    primary_domain: str
    secondary_domains: list[str] = Field(default_factory=list)
    urgency: Literal["low", "medium", "high"] = "medium"
    extracted_keywords: list[str] = Field(default_factory=list)
    summary: str
    classifier_source: Literal["openrouter_llm", "deterministic_nlp"]


class MatchedLawyerItem(BaseModel):
    lawyer: LawyerWithUserResponse
    match_score: int = Field(ge=0, le=100)
    match_reasons: list[str] = Field(default_factory=list)


class LawyerDiscoveryResponse(BaseModel):
    classification: ProblemClassification
    total_verified_evaluated: int
    matches: list[MatchedLawyerItem]
