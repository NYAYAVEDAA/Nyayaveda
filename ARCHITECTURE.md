# NYAYAVEDA — System Architecture (Phase 2 Advanced PLKI)

> Last updated: 2026-12-19 | Stack: React 19 + Vite 6 + FastAPI + Python 3.14 + SQLAlchemy 2.0 + PostgreSQL 18 / SQLite (Zero Redis)

## 1. High-Level System Architecture

```mermaid
flowchart LR
    U[Lawyer / Junior / Senior / Admin] --> FE[React 19 + Vite 6 Frontend]
    FE -->|HTTPS + HttpOnly Cookie + CSRF| API[FastAPI Backend /api/v1]
    API --> AUTH[Auth / JWT / OTP / RBAC / Rate Limiter]
    API --> PLKI[PLKI Orchestrator]
    API --> AGT[AI Agents & Orchestrator]
    PLKI --> DB[(PostgreSQL 18 / SQLite)]
    AGT --> LLM[Centralized LLM Router / OpenRouter]
    PLKI --> OCR[Tesseract 5.4.0 Local OCR + Deskew]
    PLKI -.->|Explicit Opt-In + PII Redaction| EXT[External Legal Research - Brave]
    AUTH --> BREVO[Brevo Transactional OTP Email]
```

**Design Invariants:**
- **Zero Redis:** Rate limiting uses atomic fixed-window storage (`memory` for single-instance dev, `postgres` via `migrations/015_rate_limits.sql` for multi-worker deployments).
- **Local-First Confidentiality:** `ALLOW_EXTERNAL_LLM_FOR_CONFIDENTIAL_DOCS=false`, `ALLOW_EXTERNAL_EMBEDDINGS=false`, and `ENABLE_EXTERNAL_RESEARCH=false` by default.
- **No Fake Labels:** Active embedding/retrieval mode is honestly reported (`hash_lexical_fallback`, `neural_local_transformer`, or `remote_openai_compatible`).

## 2. Five-Level Knowledge Architecture

```mermaid
flowchart TD
    Q[Lawyer Query / Case Context] --> P1["Priority 1: Personal Legal Library<br/>(Notes, Law Books, Bare Acts, Judgments)"]
    P1 --> P2["Priority 2: Authorized Previous Cases<br/>(Case Docs, Notes, Previous Petitions)"]
    P2 --> P3["Priority 3: Shared Chamber Library<br/>(Active Firm Grant + Not Expired)"]
    P3 --> P4["Priority 4: Verified Legal Knowledge<br/>(plki_verified_authorities + Curated Baseline)"]
    P4 --> SUFF{"7-Status Knowledge<br/>Sufficiency Check"}
    SUFF -->|Sufficient| OUT[Grounded Brief & Citations]
    SUFF -->|Insufficient / Outdated / Current Law| GATE{"Sanitized Query +<br/>Lawyer Approval?"}
    GATE -->|Yes & Enabled| P5["Priority 5: External Legal Research<br/>(Official Domains First, Never Auto-Verified)"]
    GATE -->|No| OUT
    P5 --> OUT
```

## 3. AI Agent & Approval-Gated Drafting Workflow

```mermaid
sequenceDiagram
    participant L as Lawyer
    participant K as PLKI Library
    participant A as CaseApproval Table
    participant O as plki_orchestrator
    participant R as LegalResearchAgent
    participant D as LegalDraftingAgent
    participant V as Citation Validator

    L->>K: Upload / Index Judgment (encrypted)
    L->>K: Search & Review [S1] w/ Page/Para Citations
    L->>A: Approve Reference for Case #X (revision-pinned)
    L->>D: Generate Petition (drafting_mode + knowledge_options)
    D->>O: resolve_approved_case_context(case, user)
    O->>A: Verify status='approved' + live visible() + exact revision
    O-->>D: <untrusted_legal_source> blocks (unapproved/revoked excluded)
    D->>D: Weave Fact -> Evidence -> Provision -> Authority -> Reasoning -> Relief
    D->>V: validate_draft_citations(draft_text, approved_sources)
    V-->>D: Citation checks + outdated warnings
    D-->>L: Draft + Traceable Source References (lawyer review mandatory)
```

## 4. Updated Database Schema (PLKI Additive Extensions)

```mermaid
erDiagram
    users ||--o{ plki_references : owns
    plki_references ||--o{ plki_editions : versions
    plki_references ||--o{ plki_grants : shares
    plki_references ||--o{ plki_case_approvals : approved_for
    cases ||--o{ plki_case_approvals : receives
    users ||--o{ plki_bookmarks : stars
    plki_references ||--o{ plki_bookmarks : bookmarked
    users ||--o{ plki_research_history : searches
    users ||--o{ plki_drafting_styles : owns
    users ||--o{ plki_verified_authorities : verifies
```

- **Applied on live Neon (prior approved step):** `002`–`014` (`plki_references`, `plki_editions`, `plki_grants`).
- **Prepared additive migrations (NOT yet applied to live Neon — awaiting explicit user approval):**
  - `backend/migrations/015_rate_limits.sql` (PostgreSQL atomic rate limits).
  - `backend/migrations/016_plki_advanced.sql` (`plki_grants.expires_at`, `plki_case_approvals`, `plki_verified_authorities`, `plki_research_history`, `plki_bookmarks`, `plki_drafting_styles`).
