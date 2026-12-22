"""Central export of all NYAYAVEDA SQLAlchemy models."""

from app.db.models.ai import AIDraft, AIRun, CaseReport, DraftAutosave, DraftVersion, OrchestrationRun
from app.db.models.audit import AuditLog
from app.db.models.case import Case, CaseMember
from app.db.models.communication import (
    ConsultationDocument,
    ConsultationHistory,
    ConsultationMessage,
    LawyerAvailability,
    LawyerBlackoutDate,
)
from app.db.models.compliance import (
    BackgroundJob,
    DataBreachIncident,
    DataSubjectRequest,
    PasswordResetOTP,
    PrivacyConsent,
    UserSession,
)
from app.db.models.consultation import Consultation
from app.db.models.document import Document, DocumentEmbedding, DocumentPermission
from app.db.models.evidence import EvidenceItem
from app.db.models.firm import Firm, FirmInvitation, FirmMember
from app.db.models.note import Note, NotePermission
from app.db.models.user import LawyerOnboarding, LawyerProfile, User
from app.db.models.workflow import (
    CaseActivity,
    CaseClientLink,
    CaseDeadline,
    CaseStatusHistory,
    CaseTask,
    CaseTaskComment,
    ClientProfile,
    CourtHearing,
    Notification,
    NotificationPreference,
)

__all__ = [
    "AIDraft",
    "AIRun",
    "AuditLog",
    "BackgroundJob",
    "Case",
    "CaseActivity",
    "CaseClientLink",
    "CaseDeadline",
    "CaseMember",
    "CaseReport",
    "CaseStatusHistory",
    "CaseTask",
    "CaseTaskComment",
    "ClientProfile",
    "Consultation",
    "ConsultationDocument",
    "ConsultationHistory",
    "ConsultationMessage",
    "CourtHearing",
    "DataBreachIncident",
    "DataSubjectRequest",
    "Document",
    "DocumentEmbedding",
    "DocumentPermission",
    "DraftAutosave",
    "DraftVersion",
    "EvidenceItem",
    "Firm",
    "FirmInvitation",
    "FirmMember",
    "LawyerAvailability",
    "LawyerBlackoutDate",
    "LawyerOnboarding",
    "LawyerProfile",
    "Note",
    "NotePermission",
    "Notification",
    "NotificationPreference",
    "OrchestrationRun",
    "PasswordResetOTP",
    "PrivacyConsent",
    "User",
    "UserSession",
]
from app.db.models.knowledge import (  # noqa: F401
    Bookmark,
    CaseApproval,
    DraftingStyle,
    Edition,
    Grant,
    Reference,
    ResearchHistory,
    VerifiedAuthority,
)
