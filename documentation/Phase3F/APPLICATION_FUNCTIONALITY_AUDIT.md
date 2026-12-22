# NYAYAVEDA — Phase 3F: Application Functionality Audit

## End-to-End Module Status
| Module | Verification Method | Status |
|---|---|---|
| Authentication, Cookies, CSRF, Sessions & Device Lock | `phase3f_comprehensive_audit.py`, `auth_security.spec.js`, `dashboard.spec.js`, `session.spec.js` | **VERIFIED** |
| Onboarding, Registration & OTP Lockout | `onboarding_admin_multilingual.spec.js` | **VERIFIED** |
| Lawyer Discovery & Consultations | `discovery_consultations.spec.js` | **VERIFIED** |
| Firms, Team Roles & Admin Governance | `onboarding_admin_multilingual.spec.js`, `phase3f_comprehensive_audit.py` | **VERIFIED** |
| Case Management & Member ACLs | `cases_docs_ocr_rag.spec.js`, `phase3f_comprehensive_audit.py` | **VERIFIED** |
| Document Uploads, SHA-256 Dedupe & Preview | `cases_docs_ocr_rag.spec.js`, `phase3f_comprehensive_audit.py` | **VERIFIED** |
| Multilingual OCR (7 packs: `ben`, `eng`, `hin`, `kan`, `mal`, `tam`, `tel`) & Review Modal | `test_phase3e_ocr.py`, `cases_docs_ocr_rag.spec.js`, `phase3f_comprehensive_audit.py` | **VERIFIED** (legacy badge updated) |
| Hybrid RAG & Citations (`hash_lexical_fallback`) | `cases_docs_ocr_rag.spec.js`, `knowledge.spec.js`, `pytest` | **VERIFIED** (neural embeddings remain future scope) |
| Personal Legal Knowledge Intelligence (PLKI) & Permissions | `knowledge.spec.js`, `plki_permissions.spec.js`, `plki_visibility_screenshots.spec.js` | **VERIFIED** |
| Specialized Legal Drafting (**30/30 templates, 0 fallback**) | `phase3f_comprehensive_audit.py`, `test_phase3c1_templates.py`, `pleading.spec.js` | **VERIFIED** |
| Encrypted Backend Autosave & `409` Conflict Guard | `phase3f_comprehensive_audit.py` | **VERIFIED** |
| Court-Formatted DOCX & Telugu PDF Export | `drafting_export.spec.js`, `phase3f_comprehensive_audit.py` | **VERIFIED** |
| Multilingual Translation UI | `onboarding_admin_multilingual.spec.js` | **VERIFIED** |
| External Live Legal Research | Intentionally disabled (`ENABLE_EXTERNAL_RESEARCH=false`) | **DISABLED BY POLICY** |
| Neural Transformer Embeddings (E5/BGE-M3) | Intentionally deferred (future scope) | **NOT INSTALLED (BY DESIGN)** |

## Summary
- **Backend OpenAPI Surface:** 183 paths / 216 operations across 21 `/api/v1/*` modules + `/health` + `/health/ready`.
- **All 30 drafting templates** verified backed by specialized logic (`COURT_TYPES` + `"Police Custody Objections"` + `_PROCEEDING_PROFILES`).
