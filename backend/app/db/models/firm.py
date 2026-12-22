"""Firm and TeamMember SQLAlchemy models for Module 5 (Table 4.3 & Class Diagram)."""

from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Firm(Base):
    """FIRMS table (Table 4.3) — multi-tenant law firm workspace."""

    __tablename__ = "firms"

    firm_id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    owner_user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    city: Mapped[str | None] = mapped_column(String(120), nullable=True)
    practice_areas: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    owner = relationship("User", foreign_keys=[owner_user_id])
    members: Mapped[list["FirmMember"]] = relationship(
        "FirmMember", back_populates="firm", cascade="all, delete-orphan"
    )
    invitations: Mapped[list["FirmInvitation"]] = relationship(
        "FirmInvitation", back_populates="firm", cascade="all, delete-orphan"
    )


class FirmMember(Base):
    """TEAM_MEMBERS / FIRM_MEMBERS table — firm team roster & granular SaaS permissions."""

    __tablename__ = "firm_members"
    __table_args__ = (
        UniqueConstraint("firm_id", "user_id", name="uq_firm_member_user"),
        Index("ix_firm_members_firm_user_status", "firm_id", "user_id", "status"),
    )

    team_id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    firm_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("firms.firm_id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True
    )
    role_in_firm: Mapped[str] = mapped_column(String(80), nullable=False, default="junior_advocate")
    permissions_json: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default='{"can_create_cases": true, "can_manage_team": false, "can_approve_drafts": false, "can_view_all_cases": false}',
    )
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="active")
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    firm = relationship("Firm", back_populates="members")
    user = relationship("User", foreign_keys=[user_id])


class FirmInvitation(Base):
    """FIRM_INVITATIONS table — pending team invitations for unregistered lawyers."""

    __tablename__ = "firm_invitations"
    __table_args__ = (
        UniqueConstraint("firm_id", "email", name="uq_firm_invite_email"),
        Index("ix_firm_invitations_email_status", "email", "status"),
    )

    invitation_id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    firm_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("firms.firm_id", ondelete="CASCADE"), nullable=False, index=True
    )
    email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    role_in_firm: Mapped[str] = mapped_column(String(80), nullable=False, default="junior_advocate")
    permissions_json: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default='{"can_create_cases": true, "can_manage_team": false, "can_approve_drafts": false, "can_view_all_cases": false}',
    )
    invited_by: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    firm = relationship("Firm", back_populates="invitations")
    inviter = relationship("User", foreign_keys=[invited_by])
