# Professional Drafting Report — Phase 3C

## Objective
Upgrade NYAYAVEDA legal drafting from short, generic bodies containing mechanical labels (`- Case Fact:`, `- Supporting Evidence:`, `- Relief Connection:`) into proceeding-specific, evidence-connected Indian advocate prose while strictly preserving authentic court-pleading copy (`court_format.py` / `pleading_service.py`) and zero-fabrication guardrails.

## Key Improvements
1. **Structured Case Dossier** (`backend/app/services/drafting_intelligence_service.py`, `build_structured_case_dossier`):
   - Separates established documentary facts (`established_from_documents`), instructing client assertions (`client_statements`), opposing allegations (`allegations`), and disputed points (`disputed_facts`).
   - Extracts dates, monetary amounts, chronological entries, and assigns `Annexure P-1..P-N` identifiers to authorized case documents.
   - Runs **4-tier Missing Information Detection** (`required`, `recommended`, `optional`, `legal_verification`).
2. **Proceeding-Specific Indian Advocate Composer** (`compose_professional_document`):
   - Dedicated profiles for `Regular Bail Petition`, `Anticipatory Bail Petition`, `Police Custody Objections`, `Property Partition Suit`, `Maintenance Petition`, `Writ Petition`, `Child Custody Petition`, `Consumer Complaint`, and `Legal Notice`, plus structured proceeding-aware framing for all remaining templates in the 30-template registry.
   - Preserves authentic advocate brief formatting for `Police Custody Objections`, `Petition`, `Civil Application`, and `Bail Application` via `court_format.py` / `pleading_service.py`.
3. **Natural Legal Reasoning Integration** (`_natural_ground_prose`):
   - Replaces bulleted mechanical labels inside `GROUNDS & LEGAL SUBMISSIONS` with cohesive advocate prose linking record fact → annexure evidence → approved PLKI authority (`[S#]`, page, para, revision) → legal application → prejudice/relief.
   - When `drafting_mode != "concise"` and approved PLKI sources are attached, appends a **clearly demarcated** `=== INTERNAL AUTHORITY TRACE (DETACH BEFORE COURT FILING) ===` section at the bottom for lawyer review.
   - `backend/app/services/draft_export_service.py` automatically strips `=== INTERNAL ... ===` sections from court-facing DOCX and PDF exports.
4. **Fictional Training Authority Guard** (`detect_fictional_authority`):
   - Automatically detects synthetic/training markers (`FICTIONAL TRAINING`, `NOT A REAL COURT AUTHORITY`, `(Fictional)`) and inserts a prominent top-level warning banner plus flags the `fictional_authority_guard` check in the 14-point Quality Review.

## Four Supported Drafting Modes
- `concise` — Short, focused court-ready structure without internal appendices.
- `standard_professional` (alias: `detailed_professional`) — Full proceeding-specific structured prose.
- `detailed_advocate` (aliases: `comprehensive_advocate`, `personalized`) — Expanded excerpts and cautionary review notes.
- `comprehensive_review` — Includes a separate `=== INTERNAL ADVOCATE REVIEW NOTES ===` appendix (automatically stripped from court DOCX/PDF exports).

## Offline Honesty & Disclaimers
When external LLMs are disabled (`ALLOW_EXTERNAL_LLM_FOR_CONFIDENTIAL_DOCS=false`), all drafts explicitly report `engine_source` as `template_processing` or `template_processing_with_plki_retrieval`. No draft is represented as filing-ready without qualified advocate review.
