# Release checks for NYAYAVEDA

## Changes and regression coverage

| Area | What changed | How to verify |
| --- | --- | --- |
| Packaging | Distribution excludes live data, private settings, installed environments and cache directories. Both Docker build contexts have exclusion rules. | Inspect the archive and run the fresh demo. |
| Approval and draft exports | Approval checks template fields. Reopening clears the version approval, timestamps and reviewer. Export requires consistent approval records. | Generate an unfinished draft, fill the fields, approve it, reopen it and verify PDF and DOCX export are blocked until approval. |
| Version history | Earlier approved versions have version-specific PDF and DOCX actions. Saved edits clear stale comparison state. | Approve a draft, edit it, then download the prior approved version from Versions. |
| PDF and OCR | Drafts and reports use shaped fonts. Draft PDF sources appear as a numbered register. Tesseract filters the configured language list against installed packs. | Test a Telugu title and inspect the header, content and signature area. Test representative scans with your local OCR packs. |
| Authentication | Simultaneous requests share refresh and retry once. Sign-out errors are visible. Unsaved editor text stays in memory during token refresh. | Run the browser test. Closing the tab or leaving the page can still discard unsaved edits. |
| Retrieval | Chunking recognizes headings without blank lines. Indexing and ranked results retain source locations. Older cached chunks are refreshed. | Query the same clause on two pages. Both citations should be eligible within the requested result limit. |
| Agents | SQLite job execution is serialized within each wave. The time budget is measured inside the task. Workers check deadlines before commits and retries. | Run the orchestrator retry and timeout tests. A deadline cannot forcibly interrupt a blocking third-party call. |
| Background queue | A conditional database update claims each due job. Failed transactions roll back before retry bookkeeping. | Race two consumers against one job in the concurrency test. |
| Deployment | Pinned Python packages, fresh npm install, explicit Docker credentials, certificate instructions and retryable pgvector migrations. | Run the deployment checks in README.md in your own staging environment. |

## Repeat the checks

Use an isolated development environment with no real provider keys. From backend, run the following in Windows PowerShell.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Stop the local servers before the browser test. It starts a disposable API and frontend on ports 8000 and 5173. From frontend, run the following commands.

```powershell
$env:Path = (Resolve-Path ..\backend\.venv\Scripts).Path + ";" + $env:Path
npm ci
npm test
npm run build
npx playwright install chromium
npm run test:e2e
```

## Verification scope

- The Python tests cover API flows, role checks, OCR fallbacks, document retrieval, draft approvals, exports, orchestration and concurrent workers. The automated suite uses SQLite and mocked provider responses.
- A separate PostgreSQL 16 and pgvector check exercised migrations, a second migration run, readiness, login, registration, a new case, document upload and search. A repeated payment clause produced citations to both pages, with three non-null stored vectors across two sections.
- The production frontend build, session unit tests and Chromium sign-in, refresh and sign-out scenario ran from a separate extraction. Local configuration generation and first admin login were also checked on a clean database.
- Environment warnings concerned the pytest plugin API and FastAPI TestClient transport. They did not prevent the checks from running.
- Windows command execution, live external models, email delivery, Redis, real multilingual scans, public TLS and the Docker stack were not exercised. Review every legal output against original sources. This testing does not certify legal accuracy or production security.

The bundled Noto font subsets come from Fontsource. Corresponding OFL licenses are in backend/app/fonts.
