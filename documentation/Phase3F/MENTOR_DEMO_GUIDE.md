# NYAYAVEDA — Phase 3F: Mentor Demo Guide

## Live Isolated Local Demo URLs
- **Frontend UI:** http://127.0.0.1:5173
- **Backend API & Docs:** http://127.0.0.1:8000/docs
- **Health Checks:** http://127.0.0.1:8000/health | http://127.0.0.1:8000/health/ready
- **Demo Accounts:** Stored strictly in `demo_data/demo_credentials_local.txt` (roles: `senior`, `junior`, `advocate`, `admin`, `public_user`). Never share or commit that file.

## Recommended 10-Minute Mentor Walkthrough
1. **Login & Cookie Security:** Sign in as `senior` at `/login` (inspect DevTools → zero JWT in `localStorage`; HttpOnly cookies + `X-CSRF-Token`).
2. **Dashboard & Privacy Controls:** Show `Practice Tools` → **My Legal Knowledge** permanent card, privacy mask toggle, and active device-session lock.
3. **Personal Legal Knowledge Intelligence (`/knowledge`):** Create a private note, filter/search, share one reference with `junior` with an expiry window, then revoke live access.
4. **Case Workspace & OCR Review (`/cases`):** Open a seeded case → **Documents & OCR** → click **OCR Review** to inspect page preview, legal field extraction, and `"Legacy Extraction (Not Scored)"` badge on pre-3E documents.
5. **Specialized Drafting Studio (30/30 Templates):** Open **Drafting** → generate a petition → verify encrypted autosave, placeholder blocking (`422`), advocate approval gate, and clean DOCX / Telugu PDF export (zero internal notes leaked).
6. **Evidence Directory:** Show screenshots inside `D:\final astra\Nyaya_Veda\NYAYA_VEDA_DEMO\phase3f\` and all 23 reports inside `D:\final astra\Nyaya_Veda\documentation\Phase3F\`.
