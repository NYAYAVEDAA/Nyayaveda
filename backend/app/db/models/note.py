"""Note and NotePermission SQLAlchemy models for Module 12 (Tables 4.8 & 4.9)."""

from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Note(Base):
    """NOTES table (Table 4.8) — private or shared lawyer notes used by permission-aware RAG."""

    __tablename__ = "notes"

    note_id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    case_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("cases.case_id", ondelete="CASCADE"), nullable=False, index=True
    )
    owner_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False, default="Case Note")
    note_text: Mapped[str] = mapped_column(Text, nullable=False)
    visibility: Mapped[str] = mapped_column(String(50), nullable=False, default="private")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    owner = relationship("User", foreign_keys=[owner_id])
    permissions: Mapped[list["NotePermission"]] = relationship(
        "NotePermission", back_populates="note", cascade="all, delete-orphan"
    )


class NotePermission(Base):
    """NOTE_PERMISSIONS table (Table 4.9) — controls per-user access to notes."""

    __tablename__ = "note_permissions"
    __table_args__ = (
        UniqueConstraint("note_id", "user_id", name="uq_note_perm_user"),
        Index("ix_note_perms_note_user_view", "note_id", "user_id", "can_view"),
    )

    note_permission_id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    note_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("notes.note_id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True
    )
    can_view: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    can_edit: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    can_share: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    granted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    note = relationship("Note", back_populates="permissions")
    user = relationship("User", foreign_keys=[user_id])
