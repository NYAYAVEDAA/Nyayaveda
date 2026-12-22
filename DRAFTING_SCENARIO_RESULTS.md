# Drafting Scenario Results — Phase 3C.1 (`90/90` Scenarios Passed)

Executed via `backend/tests/test_phase3c1_templates.py` against an isolated SQLite database with synthetic cases, documents, and fictional PLKI references.

## Matrix Execution Summary
- **Templates tested:** All **18** newly upgraded templates (`test_upgraded_template_5_scenarios`).
- **Scenarios per template:** **5** (`18 × 5 = 90` total scenarios).
- **Result:** **`90 / 90 PASSED` (`0` failed, `0` skipped)** inside `pytest` (`20 passed in 9.60s`).

## Five Scenarios Verified for Every Single Template
| Scenario | Test Verification | Result |
| --- | --- | :---: |
| **A — Complete Case** | Emits HTTP `201`, contains all 3 distinct archetype structural markers (proving genuine domain logic beyond renamed headings), and **`0` leaked mechanical labels** (`- Case Fact:`, `- Supporting Evidence:`, `- Relief Connection:`). | **18/18 PASS** |
| **B — Missing Information** | `GET /drafts/cases/{empty_cid}/intelligence` flags at least one `required` gap; `POST /review` approval gate rejects unresolved placeholders with HTTP `422`. | **18/18 PASS** |
| **C — Changed Case Facts** | Distinct alternate case (`Coastal Logistics`, `CS 999/2026`, `UNIQUE_CHANGED_FACT_ANCHOR_44123`) produces prose reflecting new facts with **zero cross-case contamination** (`record_bundle_808.pdf` absent). | **18/18 PASS** |
| **D — Approved Personal Knowledge** | Approved PLKI authority (`APPROVED_PLKI_TOKEN_3C1_7721`) is woven naturally into court-facing grounds/analysis prose. | **18/18 PASS** |
| **E — Unauthorized / Unapproved PLKI** | Unapproved note (`UNAPPROVED_SECRET_3C1_9988`), outsider private note (`OUTSIDER_SECRET_3C1_6655`), and cross-case approved PLKI are strictly absent from generated drafts. | **18/18 PASS** |

## Original 12 Specialized Templates Regression
- `test_original_12_specialized_templates_still_generate`: **12/12 PASS** (plus verified default `advocate` layout preserves `Between:-` cause title on `Counter Affidavit`, `Affidavit`, and `Written Statement`).
