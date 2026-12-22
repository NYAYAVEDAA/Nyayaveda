"""Consultation SQLAlchemy model for Module 4 (Table 4.11)."""

from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Consultation(Base):
    """CONSULTATIONS table (Table 4.11) — tracks public-user to verified-lawyer requests."""

    __tablename__ = "consultations"

    consultation_id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    public_user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True
    )
    lawyer_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("lawyer_profiles.lawyer_id", ondelete="CASCADE"), nullable=False, index=True
    )
    consultation_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="Asia/Kolkata")
    case_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("cases.case_id", ondelete="SET NULL"), nullable=True, index=True
    )
    assigned_lawyer_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True, index=True
    )
    mode: Mapped[str] = mapped_column(String(50), nullable=False, default="online")
    detected_domain: Mapped[str | None] = mapped_column(String(120), nullable=True)
    details: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="requested", index=True)
    cancellation_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    reschedule_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    ai_summary_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    lawyer_response_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    rating: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    public_user = relationship("User", foreign_keys=[public_user_id])
    lawyer_profile = relationship("LawyerProfile", foreign_keys=[lawyer_id])
    assigned_lawyer = relationship("User", foreign_keys=[assigned_lawyer_id])
