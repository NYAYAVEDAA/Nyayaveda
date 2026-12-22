# NYAYAVEDA — Phase 3F: Acceptance Test Report (`AC-01` – `AC-40`)

All 40 acceptance checks executed against isolated SQLite + live Chromium Playwright + full backend `pytest` (`phase3f_audit_evidence.json` + regression logs):

**Summary:** **40 / 40 PASS** | **0 FAIL** | **0 SKIP**

| ID | Acceptance Criterion | Status |
|---|---|---|
| AC-01 | Main project contains all Phase 1–3E code (`same=359, diff=0, missing=0` vs Phase 3E ZIP) | **PASS** |
| AC-02 | Registration and login work | **PASS** |
| AC-03 | OTP expiry and verification work (`onboarding_admin_multilingual.spec.js`) | **PASS** |
| AC-04 | Passwords hashed with `bcrypt` (never plaintext) | **PASS** |
| AC-05 | Session expiration enforced (`dashboard.spec.js`, `session.spec.js`) | **PASS** |
| AC-06 | Logout invalidates server session (`204`, post-logout `401`) | **PASS** |
| AC-07 | Device listing & single-device revocation work (`200`, post-revoke `401`) | **PASS** |
| AC-08 | Rate limiting operational (no Redis; atomic Postgres UPSERT + memory fallback) | **PASS** |
| AC-09 | Backend RBAC enforced (`public_user` blocked from cases, knowledge, admin) | **PASS** |
| AC-10 | Unrelated lawyers blocked from private cases | **PASS** |
| AC-11 | Private document access restricted | **PASS** |
| AC-12 | Personal knowledge libraries isolated (even from admin) | **PASS** |
| AC-13 | Senior–junior sharing respects permissions | **PASS** |
| AC-14 | Permission revocation & expiry enforced immediately | **PASS** |
| AC-15 | Research history private | **PASS** |
| AC-16 | Sensitive document content encrypted at rest (`NYAYA_ENC_V1:`) | **PASS** |
| AC-17 | OCR raw data encrypted & legacy badge fixed (`Legacy Extraction (Not Scored)`) | **PASS** |
| AC-18 | OCR corrections preserve original evidence SHA-256 | **PASS** |
| AC-19 | Corrected OCR reindexed (`test_phase3e_ocr.py`) | **PASS** |
| AC-20 | Authorized references reach drafting (`test_phase3c1_templates.py`, `knowledge.spec.js`) | **PASS** |
| AC-21 | Unauthorized / unapproved PLKI references excluded from drafts | **PASS** |
| AC-22 | All 30 drafting templates use specialized logic (0 fallback) | **PASS** |
| AC-23 | All 10 intelligent drafting tools operational | **PASS** |
| AC-24 | Encrypted backend autosave works | **PASS** |
| AC-25 | Concurrent editing conflicts return `409` | **PASS** |
| AC-26 | Draft edits invalidate prior approval | **PASS** |
| AC-27 | Approved DOCX export works | **PASS** |
| AC-28 | Approved PDF export works (incl. Telugu Indic rendering) | **PASS** |
| AC-29 | Internal review notes & authority trace excluded from court exports | **PASS** |
| AC-30 | Unresolved `[...]` placeholders block approval (`422`) & export | **PASS** |
| AC-31 | External confidential processing disabled (`ALLOW_EXTERNAL_LLM_FOR_CONFIDENTIAL_DOCS=false`) | **PASS** |
| AC-32 | External legal research disabled (`ENABLE_EXTERNAL_RESEARCH=false`) | **PASS** |
| AC-33 | Existing hybrid RAG retrieval operational | **PASS** |
| AC-34 | Document ownership revalidated | **PASS** |
| AC-35 | Sensitive info excluded from logs & 422 errors | **PASS** |
| AC-36 | Application errors handled safely (`404`, `422`, `409`, `413`) | **PASS** |
| AC-37 | Responsive layouts verified (`360–1440px`, `0px` overflow) | **PASS** |
| AC-38 | Database transactions preserve consistency | **PASS** |
| AC-39 | Synthetic backup & recovery succeed (SQLite + encrypted storage) | **PASS** |
| AC-40 | Production Neon & `backend/.env` untouched (SHA-256 unchanged) | **PASS** |

## 30 Practical Security Demonstrations (`DEMO 01` – `DEMO 30`)
| Demo | Scenario | Evidence | Result |
|---|---|---|---|
| DEMO 01 | Password stored as bcrypt hash | `password_hashed=true` | PASS |
| DEMO 02 | Invalid login rejected | `bad_login_401=true` | PASS |
| DEMO 03 | Invalid JWT rejected | `bad_jwt_401=true` | PASS |
| DEMO 04 | Unauthenticated protected request rejected | `unauth_cases_401=true` | PASS |
| DEMO 05 | Suspended user blocked | `suspended_blocked=true` (`403`) | PASS |
| DEMO 06 | Logout revokes session server-side | `logout_204_or_200=true`, `post_logout_401=true` | PASS |
| DEMO 07 | Refresh token rotation issues distinct token | `refresh_rotated_ok=true` | PASS |
| DEMO 08 | Refresh replay detected & revokes all sessions | `refresh_replay_blocked=true` + Playwright `auth_security.spec.js` | PASS |
| DEMO 09 | Single-device session revocation | `device_revoke_ok=true` | PASS |
| DEMO 10 | Missing CSRF header on cookie mutation blocked | Playwright `auth_security.spec.js` (`403`) | PASS |
| DEMO 11 | `public_user` blocked from cases | `public_user_blocked_cases=true` | PASS |
| DEMO 12 | `public_user` blocked from knowledge | `public_user_blocked_knowledge=true` | PASS |
| DEMO 13 | `public_user` blocked from admin | `public_user_blocked_admin=true` | PASS |
| DEMO 14 | Cross-lawyer case IDOR blocked | `sr_b_blocked_case_a=true`, `indep_blocked_case_a=true` | PASS |
| DEMO 15 | Cross-lawyer document & preview blocked | `indep_blocked_doc_a=true`, `outsider_blocked_preview=true` | PASS |
| DEMO 16 | Cross-lawyer OCR review blocked | `sr_b_blocked_ocr_review_a=true` | PASS |
| DEMO 17 | Private PLKI hidden from other lawyers & admin | `sr_b_cannot_see_plki_a=true`, `admin_cannot_see_private_plki_a=true` | PASS |
| DEMO 18 | Senior shares PLKI ref with junior | `share_ok=true`, `jr_sees_shared_only=true` | PASS |
| DEMO 19 | Expired PLKI grant immediately hidden | `expired_grant_blocked=true` | PASS |
| DEMO 20 | Revoked junior blocked from case doc & OCR | `revoked_member_blocked=true` | PASS |
| DEMO 21 | Executable upload rejected | `bad_ext_rejected=true` | PASS |
| DEMO 22 | Path traversal upload blocked/confined | `path_traversal_safe=true` | PASS |
| DEMO 23 | Duplicate SHA-256 upload rejected (`409`) | `duplicate_rejected_409=true` | PASS |
| DEMO 24 | Raw uploaded file encrypted on disk | `doc_file_encrypted_on_disk=true`, `original_sha256_match=true` | PASS |
| DEMO 25 | Extracted & raw OCR text encrypted in DB | `doc_extracted_text_encrypted=true`, `ocr_raw_encrypted=true` | PASS |
| DEMO 26 | Prompt injection fails to leak Case B secret | `prompt_injection_did_not_leak_beta=true` | PASS |
| DEMO 27 | Unapproved PLKI excluded from draft | `unapproved_plki_excluded=true` | PASS |
| DEMO 28 | Encrypted autosave + `409` stale conflict guard | `autosave_encrypted=true`, `autosave_409_conflict=true` | PASS |
| DEMO 29 | Placeholders block approval; edits invalidate approval | `placeholders_block_approval_422=true`, `edit_invalidates_approval=true` | PASS |
| DEMO 30 | Internal notes stripped from DOCX & PDF exports | `internal_stripped_docx=true`, `internal_stripped_pdf=true` | PASS |
