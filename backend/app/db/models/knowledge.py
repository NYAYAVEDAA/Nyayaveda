"""Private reference material, immutable source revisions, approvals, verified authorities, history & drafting styles."""

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
)
from app.db.session import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Reference(Base):
    __tablename__ = "plki_references"
    id = Column(Integer, primary_key=True)
    owner = Column(
        ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True
    )
    digest = Column(Text, nullable=False)
    revision = Column(Integer, nullable=False)
    archived = Column(Boolean, nullable=False, default=False)
    __table_args__ = (UniqueConstraint("owner", "digest"),)
    __mapper_args__ = {"version_id_col": revision, "version_id_generator": False}


class Edition(Base):
    __tablename__ = "plki_editions"
    id = Column(Integer, primary_key=True)
    ref = Column(ForeignKey("plki_references.id", ondelete="CASCADE"), nullable=False)
    number = Column(Integer, nullable=False)
    original = Column(LargeBinary, nullable=False)
    description = Column(Text, nullable=False)
    pages = Column(Text, nullable=False)
    chunks = Column(Text, nullable=False)
    __table_args__ = (UniqueConstraint("ref", "number"),)


class Grant(Base):
    __tablename__ = "plki_grants"
    ref = Column(ForeignKey("plki_references.id", ondelete="CASCADE"), primary_key=True)
    reader = Column(ForeignKey("users.user_id", ondelete="CASCADE"), primary_key=True)
    firm = Column(ForeignKey("firms.firm_id", ondelete="CASCADE"), nullable=False)
    number = Column(Integer, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=True)


class CaseApproval(Base):
    """Explicit per-case, revision-pinned lawyer approval allowing a PLKI reference into agents & drafts."""

    __tablename__ = "plki_case_approvals"
    approval_id = Column(Integer, primary_key=True)
    case_id = Column(ForeignKey("cases.case_id", ondelete="CASCADE"), nullable=False, index=True)
    ref_id = Column(ForeignKey("plki_references.id", ondelete="CASCADE"), nullable=False)
    revision = Column(Integer, nullable=False)
    approved_by = Column(ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True)
    status = Column(String(30), nullable=False, default="approved")  # approved | revoked
    purpose = Column(String(80), nullable=False, default="drafting")
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)
    revoked_at = Column(DateTime(timezone=True), nullable=True)
    __table_args__ = (
        UniqueConstraint("case_id", "ref_id", "revision", "approved_by", name="uq_plki_case_approval_ref_rev"),
    )


class VerifiedAuthority(Base):
    """Priority 4 platform-verified legal knowledge (distinct from a lawyer's personal Reviewed label)."""

    __tablename__ = "plki_verified_authorities"
    authority_id = Column(Integer, primary_key=True)
    title = Column(String(300), nullable=False)
    category = Column(String(60), nullable=False, default="Act")
    citation = Column(String(255), nullable=False, default="")
    statute = Column(String(255), nullable=False, default="")
    section = Column(String(120), nullable=False, default="")
    jurisdiction = Column(String(160), nullable=False, default="India")
    court = Column(String(200), nullable=False, default="")
    domain = Column(String(100), nullable=False, default="General", index=True)
    status = Column(String(40), nullable=False, default="pending_review", index=True)  # pending_review | verified | superseded | repealed | rejected
    effective_date = Column(Date, nullable=True)
    superseded_by = Column(String(255), nullable=True)
    official_url = Column(Text, nullable=True)
    passage = Column(Text, nullable=False)
    verified_by = Column(ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True)
    verified_at = Column(DateTime(timezone=True), nullable=True)
    created_by = Column(ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)


class ResearchHistory(Base):
    """Owner-private persistent PLKI search/research history (encrypted summary text)."""

    __tablename__ = "plki_research_history"
    history_id = Column(Integer, primary_key=True)
    owner_id = Column(ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True)
    case_id = Column(ForeignKey("cases.case_id", ondelete="SET NULL"), nullable=True)
    mode = Column(String(40), nullable=False, default="research")
    query_text = Column(Text, nullable=False)
    sufficiency_status = Column(String(60), nullable=False, default="insufficient")
    sources_count = Column(Integer, nullable=False, default=0)
    external_used = Column(Boolean, nullable=False, default=False)
    saved = Column(Boolean, nullable=False, default=False)
    result_summary_json = Column(Text, nullable=False, default="{}")
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)


class Bookmark(Base):
    """Per-lawyer bookmarks, favorites, and recently viewed timestamps for PLKI references."""

    __tablename__ = "plki_bookmarks"
    bookmark_id = Column(Integer, primary_key=True)
    owner_id = Column(ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True)
    ref_id = Column(ForeignKey("plki_references.id", ondelete="CASCADE"), nullable=False)
    is_favorite = Column(Boolean, nullable=False, default=False)
    last_viewed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)
    __table_args__ = (UniqueConstraint("owner_id", "ref_id", name="uq_plki_bookmark_owner_ref"),)


class DraftingStyle(Base):
    """Consent-gated structural drafting preferences extracted without copying old client facts."""

    __tablename__ = "plki_drafting_styles"
    style_id = Column(Integer, primary_key=True)
    owner_id = Column(ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True)
    firm_id = Column(ForeignKey("firms.firm_id", ondelete="SET NULL"), nullable=True)
    name = Column(String(200), nullable=False)
    petition_type = Column(String(100), nullable=False, default="General")
    scope = Column(String(30), nullable=False, default="personal")  # personal | chamber
    consent_confirmed = Column(Boolean, nullable=False, default=False)
    approved = Column(Boolean, nullable=False, default=False)
    enabled = Column(Boolean, nullable=False, default=True)
    source_ref_id = Column(ForeignKey("plki_references.id", ondelete="SET NULL"), nullable=True)
    style_profile_json = Column(Text, nullable=False, default="{}")
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)
