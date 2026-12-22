"""Document and DocumentPermission SQLAlchemy models for Module 7 (Tables 4.6 & 4.7)."""

from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Document(Base):
    """DOCUMENTS table (Table 4.6) — uploaded legal documents & OCR extracted text."""

    __tablename__ = "documents"
    __table_args__ = (
        Index("ix_documents_case_sha256", "case_id", "content_sha256"),
    )

    document_id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    case_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("cases.case_id", ondelete="CASCADE"), nullable=False, index=True
    )
    firm_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("firms.firm_id", ondelete="SET NULL"), nullable=True, index=True
    )
    owner_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True
    )
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_path: Mapped[str] = mapped_column(Text, nullable=False)
    content_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    type: Mapped[str] = mapped_column(String(100), nullable=False, default="Other")
    language: Mapped[str] = mapped_column(String(80), nullable=False, default="English")
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="uploaded")
    rag_status: Mapped[str] = mapped_column(String(50), nullable=False, default="pending")
    rag_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    ocr_engine: Mapped[str | None] = mapped_column(String(80), nullable=True)
    page_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    extracted_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    doc_metadata_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    owner = relationship("User", foreign_keys=[owner_id])
    permissions: Mapped[list["DocumentPermission"]] = relationship(
        "DocumentPermission", back_populates="document", cascade="all, delete-orphan"
    )


class DocumentPermission(Base):
    """DOCUMENT_PERMISSIONS table (Table 4.7) — fine-grained per-user document ACLs."""

    __tablename__ = "document_permissions"
    __table_args__ = (
        UniqueConstraint("document_id", "user_id", name="uq_doc_perm_user"),
        Index("ix_doc_perms_doc_user_view", "document_id", "user_id", "can_view"),
    )

    permission_id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    document_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("documents.document_id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True
    )
    can_view: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    can_download: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    can_edit: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    can_share: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    granted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    document = relationship("Document", back_populates="permissions")
    user = relationship("User", foreign_keys=[user_id])


class DocumentEmbedding(Base):
    """DOCUMENT_EMBEDDINGS table (Table 4.10) — stores chunked text, metadata & dense vectors for RAG."""

    __tablename__ = "document_embeddings"
    __table_args__ = (
        Index("ix_embeddings_case_firm_doc", "case_id", "firm_id", "document_id"),
    )

    chunk_id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    case_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("cases.case_id", ondelete="CASCADE"), nullable=False, index=True
    )
    firm_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("firms.firm_id", ondelete="SET NULL"), nullable=True, index=True
    )
    owner_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True, index=True
    )
    document_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("documents.document_id", ondelete="CASCADE"), nullable=True, index=True
    )
    note_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("notes.note_id", ondelete="CASCADE"), nullable=True, index=True
    )
    section_heading: Mapped[str | None] = mapped_column(String(255), nullable=True)
    chunk_text: Mapped[str] = mapped_column(Text, nullable=False)
    vector_ref: Mapped[str] = mapped_column(Text, nullable=False)
    embedding_vector: Mapped[str | None] = mapped_column(Text, nullable=True)
    embedding_model: Mapped[str] = mapped_column(String(120), nullable=False, default="nyaya-legal-multilingual-v1")
    embedding_dim: Mapped[int] = mapped_column(Integer, nullable=False, default=384)
    token_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    page_no: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    metadata_json: Mapped[str | None] = mapped_column(Text, nullable=True)
