# NYAYAVEDA · Module 17 release review

This earlier module review describes the PLKI baseline. See RELEASE_REVIEW.md and TEST_RESULTS.txt for the current changes and verification results.

**Decision** — Suitable for a supervised demonstration with synthetic data. Hold real client deployment pending the checks below. This release extends Nyaya_Veda_Advocate.zip in a separate working tree. No production credentials, user uploads or database were imported.

## Architecture and scope

- Dashboard and case tabs open My Legal Knowledge. The original React routes, OTP, cookie sessions and existing agent outputs remain available. The feature is opt-in on existing installations.
- Existing case UI actions use a scoped request interceptor to check the library first, including drafting, research, case understanding, evidence, gaps, RAG and orchestration. The response appears in an ephemeral private review. The normal case request proceeds independently, including if review times out. Standalone knowledge search can additionally include current authorized case files and notes. Direct callers of the legacy agent APIs do not run the UI check. Use the new search endpoint explicitly in custom clients.
- Review modes highlight dates, potential evidence, missing dates, conflicting language, source types and drafting use. The drafting assistant does not automatically copy private passages into a pleading or train on a lawyer’s style. Existing petition templates and export paths remain intact.
- Indexing uses PDFium, python-docx, UTF-8 text and Tesseract. The importer separately encrypts original bytes, page text, metadata and chunk vectors using existing application encryption helpers. The local encoder is the existing 256-dimensional feature hashing implementation with legal concept features. Ranking reuses the existing hybrid scorer. Searches evaluate private materials, previous cases and notes, then chamber sources. Each group returns up to six distinct sources, one passage per item.
- Three tables are added by the existing SQLAlchemy bootstrap. plki_references holds ownership, digest, archive state and version pointer. plki_editions holds encrypted source revisions. plki_grants restricts each shared edition to a named active firm member. PostgreSQL migration 014 adds a reader index. Use scripts/run_migrations.py because the SQL file alone does not bootstrap the tables. SQLite uses the ORM schema. No Neon or live deployment was accessed.
- The server checks lawyer role, live firm eligibility and edition grants. Only the owner can see prior revisions or download originals. Membership removal, revision changes and archive clear grants. Access to existing case documents and notes uses the original case ACLs. Standalone uploads labeled Previous case are independent copies. Do not use this as a way to duplicate restricted case material. Use case-scoped retrieval for records subject to continuing case permissions.
- Audit entries log actor, action, source ID or case, result count and public topic where applicable. Search text is excluded from these entries. Ownership, version counters, content digest, grants and audit metadata remain visible to database administrators. Use a dedicated encryption key and protected backups. The existing key rotation process should be extended to cover library editions before retiring old keys.

## API under /api/v1/knowledge

| Method and suffix | Function |
|---|---|
| GET /settings | Authenticated lawyer feature capabilities and fixed public topics |
| GET base | List authorized references. Use archived=true for owner archive |
| POST base | Multipart metadata JSON, file or note. Supply rid and current version to edit or reindex |
| POST /search | Query, mode, case_id, include_cases, category, filter and optional topic |
| GET /{rid} | Read extracted text. Optional version and download parameters |
| POST /{rid}/share/{reader} | Require matching version and active firm |
| DELETE /{rid}/share/{reader} | Revoke |
| POST /{rid}/archive | Set archived true or false |
| DELETE /{rid} | Delete all editions and grants |

For a restored staging copy, keep the original encryption keys and authentication configuration. Set these values in backend/.env after backup and dependency installation. Fresh local setup enables the first four.

~~~ini
ENABLE_PLKI=true
ENABLE_PERSONAL_LIBRARY=true
ENABLE_SHARED_LIBRARY=true
ENABLE_KNOWLEDGE_DRAFTING=true
ENABLE_EXTERNAL_RESEARCH=false
PLKI_PUBLIC_MODEL=false
~~~

Disable ENABLE_PLKI and restart the API to hide the feature while preserving the tables. Use a database snapshot for rollback of data. Never drop tables that contain references.

## Web research and reliability

The legal research agent uses a Brave Search adapter. Configure BRAVE_SEARCH_KEY privately and enable ENABLE_EXTERNAL_RESEARCH to test in staging. A lawyer selects a fixed public topic for fallback. Only that topic and domain filters go to the provider. Five English topics are supported. The first request favors selected official domains. A broader request can follow an empty result. PLKI_PUBLIC_MODEL optionally allows the existing model router to pick a numbered public excerpt. Private text is excluded from this model call. Other existing workflows retain their separate provider settings.

An official domain label describes the host. It does not certify an authority. The adapter collects titles, links, access dates and result snippets. It heuristically extracts possible dates, case references and provisions where present. It does not fetch full judgments or establish judgment dates, effective law or binding status. Save a finding as an unchecked research note after review. Lawyer assessment is self-declared. Conflict and amendment warnings are prompts for verification. Official consolidation, case treatment and jurisdiction analysis require further work.

## Verification

See TEST_RESULTS.txt for captured summaries. Tests used temporary data and a local Chromium browser. The build ran on Linux. The Windows launcher and a live provider account were not exercised.

- The new suite covers books, private notes, judgments, templates, previous cases, multiple records, existing case ACLs, structured review modes, stale legislation, negation and conflicting sources, missing answers, role restrictions, chamber grants and revocation, encrypted storage, exact page citations, OCR on images and scanned PDFs, DOCX, duplicate rejection, revision failure, archive, deletion, disabled functionality and simulated model/search failure.
- The toy benchmark uses eight distinct keywords and eight corresponding records. Precision and recall count the exact expected titles. Excerpt accuracy checks the returned text. Unauthorized probes repeat the same queries from another account. This is a small deterministic smoke test. It does not measure real legal correctness, semantic recall or security across all tenants.
- Browser tests cover a complete library session, senior/junior access, PDF traceability and unavailable web research, structured petitions, custody objections and session recovery. A first pass found excess conflict alerts. A stricter pass missed a repeal note. The final detector compares the cited sentences and has a dedicated regression test.
- A disposable local PostgreSQL instance accepted migrations through 014 and a second run returned no pending migrations. Application tests used SQLite. Live Neon, distributed Redis limits, external delivery and production-scale OCR remain untested.

## Limits and next checks

Use files up to 10 MB, PDFs up to 350 pages with at most 30 image-only pages, and a maximum of 1.5 million extracted characters. Scanned pages need local Tesseract. Tests used English. The script detector recognizes selected scripts and cannot reliably infer language or handwriting. Mixed text and image pages may miss image text. DOCX and TXT have no invented page positions. Fields including subject, court, year, folder and tags can be entered manually. Folders are labels.

The index runs synchronously. A rejected upload returns an error and creates no new edition. No background progress queue is provided. The service decrypts authorized indexes in memory and recomputes case embeddings during retrieval. Profile full-sized libraries and concurrent workloads before production. Test long books, poor scans, cross-language searches, permission changes while reading, backup restoration, key rotation and legal acceptance with advocates. Server revocation applies to new requests and cannot recall text already viewed. Seek an independent privacy review before use with confidential data.

## Reproduce checks

The two backend warnings concern upcoming changes to AnyIO pytest integration and FastAPI TestClient. Track compatible dependency releases before upgrading pytest.

From backend, run python -m pytest -qs --tb=short. From frontend, after npm ci, run npm test and npm run build. Stop local demo servers before Playwright, activate the backend virtual environment, then run npx playwright install chromium and npm run test:e2e -- --workers=1 from frontend. The Playwright server creates a temporary database. For PostgreSQL staging only, run python scripts/run_migrations.py twice on a disposable restored copy and check the second result.

See CHANGES.txt for an exact file inventory against the advocate archive.

## Mentor demo scorecard

Nine of ten demonstration checks have direct evidence. This is a checklist designed for this demonstration, not an independent legal accuracy rating.

| Check | Evidence |
|---|---|
| 1. Add and retrieve personal documents | Browser and API tests |
| 2. Trace an excerpt to a PDF page | Page 2 in a two-page training file |
| 3. Search scanned material | Tesseract image and scanned PDF tests |
| 4. Revise, archive and remove references | Browser and API tests |
| 5. Preserve source priority | Multi-document ordering test |
| 6. Flag a conflict and old material | Fictional comparison plus regression test |
| 7. Enforce chamber boundaries | Separate senior and junior browser contexts |
| 8. Keep drafting functional | Structured petition and custody objection tests |
| 9. Handle unavailable services | Offline browser path and simulated model/provider failures |
| 10. Verify a live official reference | Pending provider configuration and advocate review |

Eight unique-token queries returned eight expected titles, eight exact passages and zero matches for the unauthorized reader. Observed precision, recall and exact excerpt match were each 8/8 on this fixture only. Median response time was 28.2 ms, maximum 31.8 ms in the recorded local run. One additional PDF check confirmed the exact page and passage. Do not extrapolate these figures to broad legal questions.
