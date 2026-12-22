# Intelligent Drafting Tools Report — Phase 3C

## API Endpoint
- `POST /api/v1/drafts/{draft_id}/tools` (`backend/app/api/v1/drafts.py`)
- Implementation: `execute_drafting_tool()` (`backend/app/agents/legal_drafting_agent.py`) → `run_drafting_tool()` (`backend/app/services/drafting_intelligence_service.py`)
- Frontend UI: `Tools (10)` collapsible panel in `frontend/src/components/CaseDraftingNotesTabs.jsx` with **Accept & Insert**, **Reject**, **inline edit textarea**, **Undo Apply**, and visible **`engine_source` badge**.
- Every tool execution writes a privacy-safe audit entry (`AI_DRAFT_TOOL_RUN`) without logging confidential draft text.

## Complete Tool Inventory (10/10 Implemented & Verified)
| # | Tool ID | Function | Honest `engine_source` |
| --- | --- | --- | --- |
| 1 | `strengthen_argument` | Connects selected paragraph to documentary annexure + approved PLKI reference | `retrieval_extraction` / `local_rule_based` |
| 2 | `expand_paragraph` | Adds available annexure references and extracted dates without inventing facts | `local_rule_based` |
| 3 | `find_weaknesses` | Audits missing evidence, missing dates, contradictions, clichés, placeholders, and lack of approved authorities | `local_rule_based` |
| 4 | `improve_legal_language` | Formalizes contractions/informal phrases into professional legal English | `local_rule_based` |
| 5 | `check_missing_grounds` | Compares draft against proceeding-specific legal ground hints | `local_rule_based` |
| 6 | `generate_counterarguments` | Lists **hypothetical** opposing contentions clearly labelled as non-actual submissions | `local_rule_based` |
| 7 | `validate_citations` | Runs `validate_draft_citations()` strictly against retrieved authorized sources | `local_rule_based` |
| 8 | `explain_draft` | Plain-language summary in **English, Telugu, and Hindi** (offline local template helper) | `template_processing` |
| 9 | `regenerate_section` | Regenerates only the named target section without touching unrelated manual edits | `local_rule_based` |
| 10 | `compare_drafts` | Exact line-by-line unified diff between baseline and current draft | `local_rule_based` |

## Verification
- Automated test: `test_all_ten_drafting_tools_honest_engine_and_languages` in `backend/tests/test_phase3c_drafting.py` (**PASSED**).
- Confirmed zero false LLM labels (`"openrouter"` never appears in offline `engine_source`).
