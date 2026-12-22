"""Pydantic schemas for Module 6: Case Management."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

CaseStatusLiteral = Literal[
    "open",
    "in_progress",
    "review",
    "draft",
    "intake",
    "active",
    "awaiting_hearing",
    "pending_judgment",
    "disposed",
    "closed",
    "archived",
]
CasePriorityLiteral = Literal["low", "medium", "high", "urgent"]
CaseMemberRoleLiteral = Literal["lead_counsel", "co_counsel", "junior_counsel", "paralegal"]
CaseAccessLiteral = Literal["active", "restricted", "revoked"]


class CaseCreateRequest(BaseModel):
    firm_id: int | None = None
    client_id: int | None = None
    title: str = Field(min_length=3, max_length=255)
    category: str = Field(min_length=2, max_length=255)
    description: str | None = Field(default=None, max_length=4000)
    client_name: str | None = Field(default=None, max_length=255)
    court_name: str | None = Field(default=None, max_length=255)
    case_number: str | None = Field(default=None, max_length=120)
    status: CaseStatusLiteral = "open"
    priority: CasePriorityLiteral = "medium"


class CaseUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=255)
    category: str | None = Field(default=None, min_length=2, max_length=255)
    description: str | None = Field(default=None, max_length=4000)
    client_name: str | None = Field(default=None, max_length=255)
    client_id: int | None = None
    court_name: str | None = Field(default=None, max_length=255)
    case_number: str | None = Field(default=None, max_length=120)
    status: CaseStatusLiteral | None = None
    priority: CasePriorityLiteral | None = None
    status_reason: str | None = Field(default=None, max_length=500)


class CaseMemberAddRequest(BaseModel):
    email: EmailStr
    role: CaseMemberRoleLiteral = "junior_counsel"
    access_status: Literal["active", "restricted"] = "active"


class CaseMemberUpdateRequest(BaseModel):
    role: CaseMemberRoleLiteral | None = None
    access_status: CaseAccessLiteral | None = None


class CaseMemberResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    case_member_id: int
    case_id: int
    user_id: int
    user_name: str
    user_email: EmailStr
    user_role: str
    role: str
    access_status: str
    assigned_at: datetime


class CaseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    case_id: int
    firm_id: int | None = None
    firm_name: str | None = None
    owner_id: int
    owner_name: str
    title: str
    category: str
    description: str | None = None
    client_id: int | None = None
    client_name: str | None = None
    court_name: str | None = None
    case_number: str | None = None
    status: str
    priority: str = "medium"
    closed_at: datetime | None = None
    archived_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    members: list[CaseMemberResponse] = Field(default_factory=list)
