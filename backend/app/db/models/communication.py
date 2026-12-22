"""Phase 9 SQLAlchemy models: Lawyer Availability, Blackouts, Secure Consultation Messaging, Shared Docs & History."""

from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class LawyerAvailability(Base):
    """LAWYER_AVAILABILITIES table — weekly time windows and slot duration per lawyer profile."""

    __tablename__ = "lawyer_availabilities"
    __table_args__ = (
        UniqueConstraint("lawyer_id", "day_of_week", "start_time", "end_time", name="uq_lawyer_avail_window"),
    )

    availability_id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    lawyer_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("lawyer_profiles.lawyer_id", ondelete="CASCADE"), nullable=False, index=True
    )
    day_of_week: Mapped[int] = mapped_column(Integer, nullable=False)  # 0=Mon .. 6=Sun
    start_time: Mapped[str] = mapped_column(String(10), nullable=False)  # "HH:MM" 24h
    end_time: Mapped[str] = mapped_column(String(10), nullable=False)
    slot_duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="Asia/Kolkata")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class LawyerBlackoutDate(Base):
    """LAWYER_BLACKOUT_DATES table — explicit unavailable calendar dates per lawyer."""

    __tablename__ = "lawyer_blackout_dates"
    __table_args__ = (
        UniqueConstraint("lawyer_id", "unavailable_date", name="uq_lawyer_blackout_date"),
    )

    blackout_id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    lawyer_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("lawyer_profiles.lawyer_id", ondelete="CASCADE"), nullable=False, index=True
    )
    unavailable_date: Mapped[str] = mapped_column(String(20), nullable=False)  # YYYY-MM-DD
    reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class ConsultationDocument(Base):
    """CONSULTATION_DOCUMENTS table — encrypted consultation attachments & case-document links with granular ACL."""

    __tablename__ = "consultation_documents"

    consult_doc_id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    consultation_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("consultations.consultation_id", ondelete="CASCADE"), nullable=False, index=True
    )
    case_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("cases.case_id", ondelete="SET NULL"), nullable=True, index=True
    )
    linked_case_doc_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("documents.document_id", ondelete="SET NULL"), nullable=True
    )
    uploaded_by: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True
    )
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    encrypted_storage_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    content_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    client_can_view: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    lawyer_can_view: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    uploader = relationship("User", foreign_keys=[uploaded_by])


class ConsultationMessage(Base):
    """CONSULTATION_MESSAGES table — encrypted 1:1 client-lawyer & case-linked messages with read status."""

    __tablename__ = "consultation_messages"
    __table_args__ = (
        Index("ix_consult_msg_conv_created", "consultation_id", "created_at"),
    )

    message_id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    consultation_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("consultations.consultation_id", ondelete="CASCADE"), nullable=False, index=True
    )
    case_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("cases.case_id", ondelete="SET NULL"), nullable=True, index=True
    )
    sender_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True
    )
    recipient_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True
    )
    encrypted_body: Mapped[str] = mapped_column(Text, nullable=False)
    attachment_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("consultation_documents.consult_doc_id", ondelete="SET NULL"), nullable=True
    )
    is_read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    sender = relationship("User", foreign_keys=[sender_id])
    recipient = relationship("User", foreign_keys=[recipient_id])


class ConsultationHistory(Base):
    """CONSULTATION_HISTORY table — audit-backed lifecycle history for requests, scheduling, reschedules & cancellations."""

    __tablename__ = "consultation_history"

    history_id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    consultation_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("consultations.consultation_id", ondelete="CASCADE"), nullable=False, index=True
    )
    action: Mapped[str] = mapped_column(String(80), nullable=False)
    from_status: Mapped[str] = mapped_column(String(40), nullable=False)
    to_status: Mapped[str] = mapped_column(String(40), nullable=False)
    actor_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    scheduled_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    actor = relationship("User", foreign_keys=[actor_id])
