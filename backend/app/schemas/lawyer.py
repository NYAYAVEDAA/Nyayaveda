"""Pydantic schemas for Module 2 (Lawyer Registration & Professional Verification)."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

VerificationDecisionLiteral = Literal["verified", "rejected", "under_review"]


class LawyerProfileUpsertRequest(BaseModel):
    bar_council: str = Field(min_length=2, max_length=255)
    enrollment_no: str = Field(min_length=3, max_length=255)
    specialization: str = Field(min_length=2, max_length=255)
    jurisdiction: str = Field(min_length=2, max_length=255)
    location: str = Field(min_length=2, max_length=255)
    experience_years: int = Field(default=0, ge=0, le=80)
    languages: str = Field(default="English, Hindi", min_length=2, max_length=255)
    consultation_modes: str = Field(default="online, in_person", min_length=2, max_length=100)
    bio: str | None = Field(default=None, max_length=2000)


class LawyerVerificationDecisionRequest(BaseModel):
    verification_status: VerificationDecisionLiteral
    verification_notes: str | None = Field(default=None, max_length=1000)


class LawyerProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    lawyer_id: int
    user_id: int
    bar_council: str
    enrollment_no: str
    specialization: str
    jurisdiction: str
    location: str
    experience_years: int
    languages: str = "English, Hindi"
    consultation_modes: str = "online, in_person"
    bio: str | None = None
    verification_doc_name: str | None = None
    has_verification_doc: bool = False
    verification_status: str
    verification_notes: str | None = None
    verified_by: int | None = None
    verification_date: date | None = None
    created_at: datetime
    updated_at: datetime


class LawyerWithUserResponse(LawyerProfileResponse):
    user_name: str
    user_email: EmailStr
    user_phone: str | None = None
    user_role: str
    user_status: str
