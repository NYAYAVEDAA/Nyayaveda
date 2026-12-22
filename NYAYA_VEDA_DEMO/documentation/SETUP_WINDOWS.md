# NYAYAVEDA — Windows Setup Guide

## 1. Prerequisites
- **Python:** 3.12+ (tested on Python 3.14.7)
- **Node.js:** 20+ and `npm`
- **Tesseract OCR (optional, for scanned PDFs/images):** Install via `winget install UB-Mannheim.TesseractOCR`
- **Database:** SQLite (default for local dev/tests) or PostgreSQL 16–18 (Neon supported). **No Redis required.**

## 2. Backend Installation & Startup (PowerShell)
```powershell
cd "d:\final astra\Nyaya_Veda\backend"
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env   # Fill in local/staging values — NEVER commit .env
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### Optional Local Multilingual OCR Setup
```powershell
$env:PATH = "C:\Program Files\Tesseract-OCR;" + $env:PATH
$env:TESSDATA_PREFIX = "<path-to-tessdata-with-eng-tel-hin-tam-kan-mal-ben>"
```

### Optional Local Neural Transformer Embeddings
By default, NYAYAVEDA runs in honest `hash_lexical_fallback` mode (zero GPU required, works cleanly on Python 3.14 Windows). If running Python 3.11/3.12 with PyTorch wheels available:
```powershell
pip install sentence-transformers
# Set in backend/.env:
# EMBEDDING_PROVIDER=local_transformer
# EMBEDDING_MODEL=sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2
```

## 3. Frontend Installation & Startup
```powershell
cd "d:\final astra\Nyaya_Veda\frontend"
npm ci
npm run dev -- --host 127.0.0.1 --port 5173
```

## 4. Database Setup (Local / Staging)
For **fresh local SQLite or staging PostgreSQL**, FastAPI automatically creates tables and additive columns on startup (`ensure_schema_extensions`).
For **existing production PostgreSQL / Neon**, take a backup branch first and apply explicitly approved additive SQL migrations in order:
1. `backend/migrations/014_private_library.sql` (already applied on live Neon)
2. `backend/migrations/015_rate_limits.sql` (pending approval)
3. `backend/migrations/016_plki_advanced.sql` (pending approval)

## 5. External Research Configuration (Opt-In Only)
External research is **disabled by default** (`ENABLE_EXTERNAL_RESEARCH=false`). To enable sanitized official-domain fallback research:
1. Obtain a Brave Search API key.
2. Set `ENABLE_EXTERNAL_RESEARCH=true` and `BRAVE_SEARCH_KEY=<key>` in `backend/.env`.
3. External queries always pass through `sanitize_external_query()` (stripping emails, phones, Aadhaar/PAN, FIR/case numbers, addresses, INR amounts, and client names) and require explicit lawyer approval.

## 6. Key Tests
```powershell
# Backend tests (isolated SQLite, never touches Neon)
cd "d:\final astra\Nyaya_Veda\backend"
.\.venv\Scripts\python.exe -m pytest -q

# Frontend unit tests & production build
cd "d:\final astra\Nyaya_Veda\frontend"
npm test -- --run
npm run build
```
