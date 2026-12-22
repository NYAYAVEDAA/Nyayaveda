"""Pydantic schemas for Module 5: Firm & Team Management."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

FirmRoleLiteral = Literal["senior_partner", "partner", "associate", "junior_advocate", "paralegal"]
FirmStatusLiteral = Literal["active", "inactive"]


class FirmPermissions(BaseModel):
    can_create_cases: bool = True
    can_manage_team: bool = False
    can_approve_drafts: bool = False
    can_view_all_cases: bool = False


class FirmCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    description: str | None = Field(default=None, max_length=2000)
    city: str | None = Field(default=None, max_length=120)
    practice_areas: str | None = Field(default=None, max_length=255)


class FirmUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=255)
    description: str | None = Field(default=None, max_length=2000)
    city: str | None = Field(default=None, max_length=120)
    practice_areas: str | None = Field(default=None, max_length=255)
    status: FirmStatusLiteral | None = None


class FirmMemberAddRequest(BaseModel):
    email: EmailStr
    role_in_firm: FirmRoleLiteral = "junior_advocate"
    permissions: FirmPermissions = Field(default_factory=FirmPermissions)


class FirmMemberUpdateRequest(BaseModel):
    role_in_firm: FirmRoleLiteral | None = None
    permissions: FirmPermissions | None = None


class FirmMemberResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    team_id: int
    firm_id: int
    user_id: int
    user_name: str
    user_email: EmailStr
    user_role: str
    role_in_firm: str
    permissions: FirmPermissions
    status: str
    assigned_at: datetime


class FirmInvitationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    invitation_id: int
    firm_id: int
    email: EmailStr
    role_in_firm: str
    permissions: FirmPermissions
    status: str
    created_at: datetime


class FirmResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    firm_id: int
    name: str
    owner_user_id: int
    owner_name: str
    description: str | None = None
    city: str | None = None
    practice_areas: str | None = None
    status: str
    created_at: datetime
    updated_at: datetime
    members: list[FirmMemberResponse] = Field(default_factory=list)
    invitations: list[FirmInvitationResponse] = Field(default_factory=list)
