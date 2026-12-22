"""EvidenceItem SQLAlchemy model for Module 10 (Class Diagram Evidence entity)."""

from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class EvidenceItem(Base):
    """EVIDENCE_ITEMS table — maps documentary/physical evidence to case facts and legal issues."""

    __tablename__ = "evidence_items"

    evidence_id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    case_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("cases.case_id", ondelete="CASCADE"), nullable=False, index=True
    )
    document_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("documents.document_id", ondelete="SET NULL"), nullable=True, index=True
    )
    created_by: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    evidence_type: Mapped[str] = mapped_column(String(100), nullable=False, default="Documentary")
    description: Mapped[str] = mapped_column(Text, nullable=False)
    linked_fact: Mapped[str | None] = mapped_column(Text, nullable=True)
    linked_issue: Mapped[str | None] = mapped_column(Text, nullable=True)
    strength: Mapped[str] = mapped_column(String(40), nullable=False, default="moderate")
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="pending_review")
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    document = relationship("Document", foreign_keys=[document_id])
    creator = relationship("User", foreign_keys=[created_by])
