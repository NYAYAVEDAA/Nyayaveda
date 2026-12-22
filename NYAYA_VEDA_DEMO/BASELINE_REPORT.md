# BASELINE REPORT — NYAYAVEDA Local Isolated Demonstration

- **Inspection Timestamp:** 2026-12-19 (IST)
- **Project Root:** `d:\final astra\Nyaya_Veda`
- **Hardware Detected:** `16` logical CPUs · `16.8 GB` RAM (`4.0 GB` available) · `122.0 GB` free on `D:\`
- **Pre-Demo Source Backup:** `Nyaya_Veda_PreDemo_Backup.zip` (`311` files, `7,159.2 KB`)
- **Production `.env` SHA-256 (verified untouched):** `c1a51b111b12d8f3`
- **Ports Checked:** `5173` (free) · `8000` (free)
- **Redis Installed:** `False` (zero Redis dependencies anywhere)
- **Key Python Packages:** `pytesseract=True`, `pypdfium2=True`, `python-docx=True`, `reportlab=True`, `fpdf2=True`, `uharfbuzz=True`, `lxml=True`, `torch=False`, `sentence_transformers=False`, `psycopg=False`
- **Isolation Strategy:** `backend/scripts/demo_server.py` overrides all critical environment variables BEFORE importing `app.main`, switches working directory to `demo_data/`, refuses any non-SQLite `DATABASE_URL`, and keeps `ENABLE_EXTERNAL_RESEARCH=false`, `ALLOW_EXTERNAL_LLM_FOR_CONFIDENTIAL_DOCS=false`, `ALLOW_EXTERNAL_EMBEDDINGS=false`, and empty AI/email/search keys.
