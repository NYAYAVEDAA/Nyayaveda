# NYAYAVEDA — PLKI & Drafting API Documentation (Phase 2)

All `/api/v1/knowledge/*` endpoints require an authenticated lawyer (`advocate`, `junior`, `senior`, or `admin` where noted), enforce `Cache-Control: private, no-store`, and require `ENABLE_PLKI=true` + `ENABLE_PERSONAL_LIBRARY=true`.

## Knowledge Settings, Stats & Templates
| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/v1/knowledge/settings` | Feature flags, honest `retrieval_mode`, public topics, sharing status. |
| `GET` | `/api/v1/knowledge/stats` | Real-time library counts (total, notes, books, acts, judgments, previous cases, shared, review required, verified, bookmarks, retrieval mode). |
| `GET` | `/api/v1/knowledge/templates` | Lists all 30 legal drafting templates (including all 20 requested petition types). |

## Core Personal Library & Versioning
| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/v1/knowledge?archived=false` | Lists owned references + live, non-expired shared chamber references (with `is_favorite`). |
| `POST` | `/api/v1/knowledge` | Multipart upload or personal note (`metadata` JSON + `note` or `file`, optional `rid` & `version`). New revisions automatically clear shares & case approvals. |
| `GET` | `/api/v1/knowledge/{rid}?version=&download=` | Reads decrypted text/pages (logs recently viewed) or downloads original (owner only). |
| `POST` | `/api/v1/knowledge/{rid}/bookmark?favorite=true` | Toggle favorite/bookmark status. |
| `GET` | `/api/v1/knowledge/bookmarks?favorites_only=false` | Lists bookmarked & recently viewed authorized references. |
| `POST` | `/api/v1/knowledge/{rid}/share/{reader}?firm=&version=&expires_in_days=` | Shares current extracted text with an active chamber member, with optional expiry (1–365 days). |
| `DELETE` | `/api/v1/knowledge/{rid}/share/{reader}` | Revokes chamber grant AND all dependent `plki_case_approvals`. |
| `POST` | `/api/v1/knowledge/{rid}/archive?archived=true` | Archives/restores reference and clears grants & case approvals. |
| `DELETE` | `/api/v1/knowledge/{rid}` | Permanently deletes reference, editions, grants & approvals (owner only). |

## Five-Level Search, Sufficiency & External Preview
| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/v1/knowledge/search` | Runs expanded multi-query Hybrid RRF across P1 Personal → P2 Previous Cases → P3 Shared Chamber → P4 Verified Authorities → optional approved P5 External. Returns `sources`, `sufficiency` (7 statuses), `retrieval_mode`, `expanded_queries`, `external_query_preview`, `warnings`, `guide`. |
| `POST` | `/api/v1/knowledge/external/preview` | Returns PII-stripped `sanitized_query` and list of `redactions` before any external search. |
| `GET` | `/api/v1/knowledge/history?saved_only=false` | Lists owner-private encrypted search history. |
| `PATCH` | `/api/v1/knowledge/history/{hid}?saved=true` | Save/unsave a history record. |
| `DELETE` | `/api/v1/knowledge/history/{hid}` | Deletes owner's history record (404 for other lawyers). |

## Case-Level PLKI Approval Gate (Phase 2.13)
| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/v1/knowledge/cases/{case_id}/approvals` | Lists active, revision-pinned, live-authorized approved references for `case_id`. |
| `POST` | `/api/v1/knowledge/cases/{case_id}/approvals` | Approves `{ref_id, revision, purpose, notes}` for use by AI agents & drafting on `case_id`. |
| `DELETE` | `/api/v1/knowledge/cases/{case_id}/approvals/{approval_id}` | Immediately revokes approval and invalidates cached `AIRun` outputs that relied on it. |

## Priority 4 — Platform-Verified Authorities
| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/v1/knowledge/verified?domain=&include_pending=` | Lists platform-verified / superseded / repealed authorities (distinct from personal `Reviewed`). |
| `POST` | `/api/v1/knowledge/verified` | Senior/Admin submission (`senior` starts as `pending_review`; `admin` publishes `verified`). |
| `POST` | `/api/v1/knowledge/verified/{aid}/review` | **Admin-only** verification / superseded / repealed / rejected workflow. |

## Consent-Gated Drafting Styles
| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/v1/knowledge/styles` | Lists personal + active chamber-approved structural styles. |
| `POST` | `/api/v1/knowledge/styles` | Extracts structural conventions only (requires `consent_confirmed=true`; strips client names/facts). |
| `PATCH` | `/api/v1/knowledge/styles/{sid}` | Approve, enable/disable, or rename owner's style. |
| `DELETE` | `/api/v1/knowledge/styles/{sid}` | Delete owner's style. |

## Drafting Integration
- `POST /api/v1/drafts/cases/{case_id}/generate` accepts `drafting_mode` (`concise`, `detailed_professional`, `comprehensive_advocate`, `personalized`) and `knowledge_options` (`use_personal_knowledge`, `use_previous_cases`, `use_shared_chamber`, `use_verified_knowledge`, `allow_external_research`, `use_approved_templates`, `approved_ref_ids`, `style_id`).
- `POST /api/v1/agents/cases/{case_id}/research` / `understand` / `evidence` / `gaps` automatically consume live-authorized approved PLKI context and record `approved_plki_refs` in `AIRun.input_ref` for revocation enforcement.
