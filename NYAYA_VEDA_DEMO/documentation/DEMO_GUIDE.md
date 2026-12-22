# NYAYAVEDA — 20 Synthetic Demonstrations Guide

Executed live via `plki_phase2_demos_and_bench.py` on isolated SQLite (all synthetic lawyers, clients, and fictional training judgments; live Neon untouched):

| # | Demonstration | Status | Real Execution Evidence |
|---|---|---|---|
| 1 | Personal Notes Save/Index/Retrieve | **PASS** | `found=2, mode=hash_lexical_fallback` |
| 2 | Law Book Retrieval w/ Page Number | **PASS** | `page=2, para=1` |
| 3 | Property Partition Dispute Draft | **PASS** | `chars=2575, sources=2` (`preliminary decree` in draft) |
| 4 | Bail Petition (Approved vs Unapproved) | **PASS** | `excluded_when_unapproved=True, included_when_approved=True` |
| 5 | Police Custody Objections | **PASS** | `status=needs_information, chars=1155` |
| 6 | External Research Fallback (Sanitized Preview) | **PASS** | Redacted `['case_or_fir_no', 'client_name', 'email', 'phone']`, `live_enabled=False` |
| 7 | Outdated Legislation Detection | **PASS** | `sufficiency=potentially_outdated` |
| 8 | Senior → Junior Expiring Share | **PASS** | `expires_at=2027-01-02T...` (14-day expiry enforced) |
| 9 | Permission Revocation | **PASS** | `junior_still_sees=False` |
| 10 | Private Lawyer Isolation | **PASS** | `leaked=False` |
| 11 | Multilingual OCR Scan & Retrieval | **PARTIAL** | `indexed_langs=['Latin'], retrieved=False` (basic PIL bitmap font; full Tesseract 7-language deskew verified separately in `test_phase3_hardening.py`) |
| 12 | Conflicting Authorities Detection | **PASS** | `status=conflicting_references, conflicts=1` |
| 13 | Personalized Drafting Style (No Fact Leak) | **PASS** | `profile=Lettered (A., B., C.), old_client_leaked=False` |
| 14 | Hallucination Prevention (Citation Gate) | **PASS** | Flagged `['(2024) 99 SCC 4321', '[S88]']` |
| 15 | External Provider Unavailable Graceful Handling | **PASS** | `web='Web research unavailable or disabled'` |
| 16 | Backward Compatibility (PLKI Opt-Out) | **PASS** | `chars=1164` |
| 17 | Document Update Clears Old Approvals | **PASS** | `new_rev=2, stale_approvals=0` |
| 18 | Draft Export Approval Gate | **PASS** | `unapproved_export_http=400` |
| 19 | Research History Save & Delete | **PASS** | `before=7, after=6` |
| 20 | Complete Workflow (Stats + 20+ Templates) | **PASS** | `docs=8, templates=30, mode=hash_lexical_fallback` |

**Summary:** `19/20 PASS`, `1/20 PARTIAL`, `0 FAIL`.
Note: All fictional training judgments (e.g. `TRAINING-LOTUS-JUDGMENT-2025`, `(2025) 7 SCC 888`) are synthetic demonstration fixtures and NOT real court precedents.
