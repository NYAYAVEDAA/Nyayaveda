"""User and LawyerProfile SQLAlchemy models (Tables 4.1 & 4.2)."""

from datetime import date, datetime, timezone

from sqlalchemy import Date, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    """USERS table (Table 4.1) — stores accounts across all roles."""

    __tablename__ = "users"

    user_id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(50), nullable=False, default="public_user")
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="active")
    token_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    lawyer_profile: Mapped["LawyerProfile | None"] = relationship(
        "LawyerProfile",
        back_populates="user",
        foreign_keys="LawyerProfile.user_id",
        uselist=False,
    )


class LawyerProfile(Base):
    """LAWYER_PROFILES table (Table 4.2) — professional details & verification state."""

    __tablename__ = "lawyer_profiles"

    lawyer_id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.user_id", ondelete="CASCADE"), unique=True, nullable=False
    )
    bar_council: Mapped[str] = mapped_column(String(255), nullable=False)
    enrollment_no: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    specialization: Mapped[str] = mapped_column(String(255), nullable=False)
    jurisdiction: Mapped[str] = mapped_column(String(255), nullable=False)
    location: Mapped[str] = mapped_column(String(255), nullable=False)
    experience_years: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    languages: Mapped[str] = mapped_column(String(255), nullable=False, default="English, Hindi")
    consultation_modes: Mapped[str] = mapped_column(
        String(100), nullable=False, default="online, in_person"
    )
    bio: Mapped[str | None] = mapped_column(Text, nullable=True)

    verification_doc_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    verification_doc_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    verification_status: Mapped[str] = mapped_column(String(50), nullable=False, default="pending")
    verification_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    verified_by: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True
    )
    verification_date: Mapped[date | None] = mapped_column(Date, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    user: Mapped["User"] = relationship(
        "User",
        back_populates="lawyer_profile",
        foreign_keys=[user_id],
    )


class LawyerOnboarding(Base):
    """LAWYER_ONBOARDING table (Table 4.14) — new-lawyer onboarding, Senior OTP & account linking."""

    __tablename__ = "lawyer_onboarding"
    __table_args__ = (
        Index("ix_onboarding_user_status", "user_id", "approval_status"),
    )

    onboarding_id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True
    )
    enrollment_no: Mapped[str] = mapped_column(String(255), nullable=False)
    bar_council: Mapped[str] = mapped_column(String(255), nullable=False, default="Bar Council of India")
    specialization: Mapped[str] = mapped_column(String(255), nullable=False, default="General Practice")
    location: Mapped[str] = mapped_column(String(255), nullable=False, default="India")
    senior_user_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True, index=True
    )
    senior_lawyer_id: Mapped[str] = mapped_column(String(255), nullable=False)
    otp_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    otp_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    otp_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    otp_locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    otp_status: Mapped[str] = mapped_column(String(50), nullable=False, default="pending_otp")
    document_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    document_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    ai_verification_status: Mapped[str] = mapped_column(String(50), nullable=False, default="pending")
    ai_verification_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    approval_status: Mapped[str] = mapped_column(String(50), nullable=False, default="pending")
    linked_status: Mapped[str] = mapped_column(String(50), nullable=False, default="unlinked")
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    new_lawyer = relationship("User", foreign_keys=[user_id])
    senior_user = relationship("User", foreign_keys=[senior_user_id])
