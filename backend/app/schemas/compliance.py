"""Pydantic schemas for Phase 10: DPDP Compliance, Consents, DSR, Breaches, Key Rotation & Security Monitoring."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class PrivacyNoticeResponse(BaseModel):
    notice_version: str
    applicable_frameworks: list[str]
    purposes: list[dict[str, str]]
    data_minimization_statement: str
    retention_days: int
    third_party_processors: list[dict[str, Any]]
    compliance_disclaimer: str


class ConsentCreateRequest(BaseModel):
    purpose: Literal["account_management", "legal_case_processing", "ai_assisted_analysis", "communications"]
    granted: bool = True


class ConsentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    consent_id: int
    user_id: int
    notice_version: str
    purpose: str
    granted: bool
    granted_at: datetime
    revoked_at: datetime | None = None


class DSRCreateRequest(BaseModel):
    request_type: Literal["access_export", "correction", "erasure"]
    details: str | None = Field(default=None, max_length=2000)


class DSRProcessRequest(BaseModel):
    status: Literal["in_review", "completed", "rejected"]
    response_summary: str | None = Field(default=None, max_length=2000)


class DSRResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    request_id: int
    user_id: int
    request_type: str
    details: str | None = None
    status: str
    response_summary: str | None = None
    processed_by: int | None = None
    created_at: datetime
    completed_at: datetime | None = None


class BreachCreateRequest(BaseModel):
    severity: Literal["low", "medium", "high", "critical"] = "high"
    summary: str = Field(min_length=5, max_length=2000)
    affected_scope: str = Field(min_length=3, max_length=255)
    containment_actions: str | None = Field(default=None, max_length=2000)
    authority_notified: bool = False


class BreachResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    incident_id: int
    severity: str
    summary: str
    affected_scope: str
    containment_actions: str | None = None
    authority_notified: bool
    status: str
    reported_by: int | None = None
    created_at: datetime
    resolved_at: datetime | None = None
