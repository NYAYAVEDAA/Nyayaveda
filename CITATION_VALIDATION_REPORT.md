# Citation Validation & Fictional Authority Guard Report — Phase 3C

## Scope
All citation verification is performed locally against **authorized retrieved sources** (`approved_plki_sources`, authorized case documents, and tracked statutes) — external live legal reporter APIs remain disabled (`ENABLE_EXTERNAL_RESEARCH=false`).

## Safeguards Verified
1. **Live Source Traceability** (`validate_draft_citations` in `backend/app/services/citation_validation_service.py`):
   - Verifies `[S#]` markers and citations against the exact approved source set bound to the case.
   - Flags unverified markers and outdated provision warnings (e.g., historical IPC/CrPC/IEA vs BNS/BNSS/BSA 2023).
2. **Revocation Safety**:
   - Removing a `CaseApproval` immediately excludes that reference from subsequent generations (`test_revoked_plki_ref_excluded_and_edit_invalidates_approval` **PASSED**).
   - Unapproved private notes and outsider confidential notes never enter drafts (`test_proceeding_specific_structures_and_zero_mechanical_labels` **PASSED**).
3. **Fictional Training Authority Detection**:
   - `detect_fictional_authority()` flags synthetic/training markers (`FICTIONAL TRAINING`, `NOT A REAL COURT AUTHORITY`, `(Fictional)`) in:
     - Case Intelligence API (`fictional_sources_present: true` + `legal_verification` missing-info entry)
     - Draft court banner (`[DEMO NOTICE: Contains FICTIONAL TRAINING REFERENCE(S)...]`)
     - 14-Point Quality Review (`fictional_authority_guard` fails with `REVIEW` badge)
4. **Separate Internal Source Register**:
   - `GET /api/v1/drafts/{draft_id}/export-report` generates a standalone internal DOCX (`CONFIDENTIAL — FOR ADVOCATE REVIEW ONLY (DO NOT FILE IN COURT)`) containing the 14-point checklist and full traceable source table.
5. **Known Limitation**:
   - Because live external court reporter lookups are disabled, current-law validity (subsequent overruling or amendments) must be independently verified by a qualified advocate before court filing.
