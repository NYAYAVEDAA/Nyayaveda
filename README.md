# NYAYAVEDA — Legal Practice Management & PLKI Platform

Privacy-first, source-grounded AI legal research, case management, and professional court drafting platform for Indian advocates. Built with **React 19 + Vite 6**, **FastAPI + Python 3.14**, **SQLAlchemy 2.0**, and **PostgreSQL 18 / SQLite** (**Zero Redis**).

## Key Highlights (Phase 2 Advanced PLKI)
- **My Legal Knowledge Workspace:** Permanent dashboard card, real-time stats strip, 8 quick actions, 12+ views (Personal Library, Notes, Law Books, Bare Acts, Judgments, Previous Petitions, Shared Chamber, Verified Knowledge, Bookmarks & Recent, Research History, Drafting Styles, Archived), drag-and-drop multi-upload with progress %, expiring shares, and favorites.
- **Five-Level Knowledge Architecture:** P1 Personal Library → P2 Authorized Previous Cases → P3 Shared Chamber (expiring grants) → P4 Platform-Verified Legal Knowledge (Admin-only review) → P5 Opt-In Sanitized External Research.
- **Approval-Gated AI & Drafting:** Lawyer-approved, revision-pinned PLKI references flow directly into `CaseUnderstandingAgent`, `LegalResearchAgent`, `EvidenceMapperAgent`, `GapContradictionAgent`, and `LegalDraftingAgent` using the chain **Case Fact → Evidence → Provision → Approved Authority → Legal Reasoning → Relief**. Revoking an approval immediately invalidates cached agent runs.
- **30 Legal Drafting Templates & 4 Modes:** Covers Bail, Anticipatory Bail, Police Custody Objections, Writ, Appeal, Property Partition, Family/Divorce/Maintenance/Child Custody, Legal Notice, Counter Affidavit, Written Statement, Interim/Injunction, Consumer Complaint, Criminal Revision, Discharge, and more.
- **Local-First Security & Multilingual OCR:** Fernet encryption at rest with key rotation, rotating refresh tokens + CSRF + HttpOnly cookies, atomic DB rate limiting (no Redis), PII-stripped external query preview, `<untrusted_legal_source>` prompt-injection delimiters, and Tesseract 5.4.0 deskew OCR across English, Telugu, Hindi, Tamil, Kannada, Malayalam, and Bengali.

## Documentation Index
- [PLKI_IMPLEMENTATION_REPORT.md](PLKI_IMPLEMENTATION_REPORT.md) — Phase 2 changes, acceptance proof & limitations
- [ARCHITECTURE.md](ARCHITECTURE.md) — System, 5-level PLKI, agent & DB ER diagrams
- [SETUP_WINDOWS.md](SETUP_WINDOWS.md) — Windows installation, run & migration guide
- [API_DOCUMENTATION.md](API_DOCUMENTATION.md) — PLKI & drafting endpoint reference
- [SECURITY_REVIEW.md](SECURITY_REVIEW.md) — Controls, key provisioning & production blockers
- [TEST_RESULTS.md](TEST_RESULTS.md) — Actual executed backend, Vitest, build & Playwright results
- [PERFORMANCE_REPORT.md](PERFORMANCE_REPORT.md) — Real measured 100-doc benchmark & before/after
- [DEMO_GUIDE.md](DEMO_GUIDE.md) — All 20 synthetic end-to-end demonstrations
- [MENTOR_PRESENTATION.md](MENTOR_PRESENTATION.md) — Guide & mentor presentation script
- [VIVA_QUESTIONS.md](VIVA_QUESTIONS.md) — Technical viva Q&A
- [COMMERCIAL_READINESS.md](COMMERCIAL_READINESS.md) — Staging vs production readiness verdict
- [CHANGELOG.md](CHANGELOG.md) — Version & phase changelog
- [ROLLBACK.md](ROLLBACK.md) — Backup archive & rollback procedures

> **Legal Disclaimer:** NYAYAVEDA assists legal research and drafting only. All outputs, citations, and generated instruments require independent verification by a qualified advocate prior to court filing or legal reliance.
