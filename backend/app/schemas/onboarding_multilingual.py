"""Pydantic schemas for Module 15 (Multilingual AI) and Module 16 (New Lawyer Onboarding)."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

SupportedLanguage = Literal["English", "Hindi", "Telugu", "Tamil", "Kannada", "Malayalam", "Bengali", "Marathi"]


# --- Module 15: Multilingual AI ---
class LanguageDetectRequest(BaseModel):
    text: str = Field(min_length=2, max_length=20000)


class LanguageDetectResponse(BaseModel):
    detected_language: str


class TranslateRequest(BaseModel):
    text: str = Field(min_length=2, max_length=20000)
    target_language: SupportedLanguage
    source_language: str | None = Field(default=None, max_length=80)


class TranslateResponse(BaseModel):
    source_language: str
    target_language: str
    translated_text: str
    engine_source: Literal["openrouter_llm", "glossary_fallback"]


# --- Module 16: New Lawyer Onboarding & Verification ---
class OnboardingCreateRequest(BaseModel):
    enrollment_no: str = Field(min_length=3, max_length=255)
    bar_council: str = Field(default="Bar Council of India", min_length=2, max_length=255)
    specialization: str = Field(default="General Practice", min_length=2, max_length=255)
    location: str = Field(default="India", min_length=2, max_length=255)
    senior_identifier: str = Field(
        min_length=3,
        max_length=255,
        description="Registered Senior Lawyer email or Bar Council enrollment number",
    )


class SeniorOTPVerifyRequest(BaseModel):
    otp: str = Field(min_length=4, max_length=12)
    approve: bool = True


class AdminOnboardingDecisionRequest(BaseModel):
    approval_status: Literal["approved", "rejected"]
    notes: str | None = Field(default=None, max_length=500)


class OnboardingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    onboarding_id: int
    user_id: int
    applicant_name: str
    applicant_email: EmailStr
    enrollment_no: str
    bar_council: str
    specialization: str
    location: str
    senior_user_id: int | None = None
    senior_name: str | None = None
    senior_lawyer_id: str
    otp_status: str
    has_document: bool = False
    document_name: str | None = None
    ai_verification_status: str
    ai_verification_notes: str | None = None
    approval_status: str
    linked_status: str
    dev_otp_preview: str | None = None
    created_at: datetime
