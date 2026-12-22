# NYAYAVEDA — Phase 3F: Confidentiality Audit

## Confidentiality Boundaries Verified
| Boundary | Evidence | Status |
|---|---|---|
| Admin isolation from private PLKI notes | `admin_cannot_see_private_plki_a=true` | **PASS** |
| Cross-lawyer case, document, draft & OCR isolation | `sr_b_blocked_case_a`, `indep_blocked_doc_a`, `sr_b_blocked_ocr_review_a`, `outsider_blocked_preview`, `outsider_blocked_draft` all `true` | **PASS** |
| Unapproved PLKI excluded from drafts | `unapproved_plki_excluded=true` | **PASS** |
| Internal review notes & authority trace stripped from DOCX/PDF court exports | `internal_stripped_docx=true`, `internal_stripped_pdf=true` | **PASS** |
| Case A prompt injection does not leak Case B secret | `prompt_injection_did_not_leak_beta=true` (distinct canary in Case B absent from Case A draft) | **PASS** |
| External confidential AI processing disabled | `ALLOW_EXTERNAL_LLM_FOR_CONFIDENTIAL_DOCS=false` | **PASS** |
| External embeddings disabled | `ALLOW_EXTERNAL_EMBEDDINGS=false` | **PASS** |
| External legal research disabled | `ENABLE_EXTERNAL_RESEARCH=false` | **PASS** |
| Validation errors do not echo passwords | `validation_hides_password=true` | **PASS** |
| No credentials written to reports/logs | Local demo passwords isolated solely in `demo_data/demo_credentials_local.txt` | **PASS** |
| Browser privacy mask toggle | `Practice.jsx` masks sensitive UI labels via `sessionStorage("nv-mask")` only (no tokens stored) | **PASS** |

## Confidentiality Assessment
Local processing isolation is strong: confidential case records, OCR artifacts, private PLKI notes, and working autosaves remain encrypted locally with zero outbound third-party AI/OCR calls when configured with default Phase 3F flags.
