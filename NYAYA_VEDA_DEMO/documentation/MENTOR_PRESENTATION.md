# NYAYAVEDA — Guide & Mentor Presentation Script

## 1. Opening (30 seconds)
"NYAYAVEDA is a privacy-first legal practice management and AI drafting platform built specifically for Indian advocates. Unlike generic chatbots that invent citations or leak client facts to third-party APIs, our **Personal Legal Knowledge Intelligence (PLKI)** architecture grounds every analysis and draft in the lawyer's own authorized, encrypted legal library — with explicit approval gates and zero Redis dependency."

## 2. Core Problem Solved in Phase 2 (1 minute)
- "In our independent Phase 1 audit, we discovered a classic RAG disconnect: `plki_found_judgment = true`, yet `draft_contains_plki_judgment = false`."
- "In Phase 2, we built a centralized **5-level Knowledge Orchestrator** (`plki_orchestrator.py`) and a **revision-pinned per-case approval gate** (`plki_case_approvals`)."
- "Now, when a lawyer approves a judgment for a specific case, `LegalDraftingAgent` weaves it directly into the legal grounds using the structured reasoning chain: **Case Fact → Supporting Evidence → Applicable Provision → Approved Authority → Legal Reasoning → Relief Connection**."
- "Unapproved notes, other lawyers' private documents, expired shares, and revoked approvals are mathematically excluded — even from cached `AIRun` outputs."

## 3. Live Demo Flow (5 minutes)
1. **Dashboard → Practice Tools → My Legal Knowledge:** Show the permanent card, real-time stats strip, honest `hash_lexical_fallback` badge, and all 8 quick actions.
2. **Add Personal Note & Upload PDF:** Upload a judgment/bare act; show encrypted storage, page/paragraph indexing, and bookmarks.
3. **5-Level Search & 7-Status Sufficiency:** Run a query; point out the sufficiency badge (`sufficient`, `potentially_outdated`, `conflicting_references`, etc.), reasoning explanation, and **Preview external query** showing automatic PII stripping (emails, phones, Aadhaar, FIR numbers, client names).
4. **Approve for Case → Drafting Studio:** Switch to a case's Drafting Studio, show the 30 petition templates, 4 drafting modes, 6 knowledge selection checkboxes, and approved reference pills. Generate an Anticipatory Bail Petition and show the approved judgment inside the substantive grounds.
5. **Security & Governance:** Show Senior → Junior expiring share, immediate revocation, and Admin-only Verified Authority review.

## 4. Technical Highlights & Honest Engineering (1 minute)
- **Zero Redis:** PostgreSQL-ready atomic rate limiting (`015_rate_limits.sql`).
- **Multilingual OCR:** Tesseract 5.4.0 with pure-Pillow deskew covering English + 6 Indic scripts (`tel`, `hin`, `tam`, `kan`, `mal`, `ben`).
- **Verified Quality:** 104/104 backend pytest passed, 3/3 Vitest passed, production build in 2.72s, 19/20 demos PASS (1 PARTIAL OCR bitmap test), Playwright E2E suite verified.
- **Transparency:** We explicitly disclose that live Neon migrations `015`/`016`, Brave Search API key, and local PyTorch transformer embeddings remain optional/pending production steps.
