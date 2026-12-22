# PLKI VERIFICATION REPORT — Section 10 Mandatory Acceptance Test

Executed against isolated SQLite (`scratch/sec10_acceptance.py` → `test_reports/mandatory_acceptance_report.json`):

## 9 Core Invariants
| Invariant | Actual Result |
|---|---|
| `plki_found_judgment` | **`true`** |
| `lawyer_approved_reference` | **`true`** |
| `authorized_context_reached_drafting_agent` | **`true`** |
| `draft_contains_approved_reference` | **`true`** |
| `citation_matches_original_source` | **`true`** |
| `legal_reasoning_uses_retrieved_context` | **`true`** |
| `unauthorized_data_included` | **`false`** |
| `unapproved_reference_included` | **`false`** |
| `external_confidential_data_leak` | **`false`** |

## All 7 Negative / Revocation Conditions
| # | Test Condition | Result |
|---|---|---|
| 1 | No approval provided | **PASS (`true`)** — excluded from draft |
| 2 | Approval revoked (after `LegalResearchAgent` cached it in `AIRun`) | **PASS (`true`)** — immediately invalidated & excluded |
| 3 | Shared document permission revoked | **PASS (`true`)** — Junior loses access & draft excludes it |
| 4 | Different lawyer account (`Adv. Priya Sharma`) | **PASS (`true`)** — isolated & excluded |
| 5 | Different unrelated case (`OS 88/2026`) | **PASS (`true`)** — excluded from unapproved case |
| 6 | Document updated to new revision (`v1` → `v2`) | **PASS (`true`)** — old approval automatically cleared |
| 7 | Sharing permission expired (`expires_at < now`) | **PASS (`true`)** — excluded immediately |
