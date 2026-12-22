# REMAINING WORK & NEXT DEVELOPMENT PHASE

1. **Production Neon Migrations (Pending Explicit User Approval):**
   - Create verified Neon backup branch.
   - Apply `backend/migrations/015_rate_limits.sql`.
   - Apply `backend/migrations/016_plki_advanced.sql` **before** restarting any backend configured for Neon on Phase 2 code.
2. **Production Environment Hardening:**
   - Set `ENVIRONMENT=production`, `COOKIE_SECURE=true`, explicit HTTPS `CORS_ORIGINS`, `RATE_LIMIT_BACKEND=postgres`, dedicated `DATA_ENCRYPTION_KEY`.
3. **Optional Local Neural Transformer Embeddings:**
   - `sentence-transformers` & PyTorch are not installed on Python 3.14 Windows. On a Python 3.11/3.12 Linux/GPU deployment container (~1.5–2.5 GB disk, ~2 GB RAM), install `sentence-transformers` and switch `EMBEDDING_PROVIDER=local_transformer` (`paraphrase-multilingual-MiniLM-L12-v2`).
4. **PostgreSQL `pgvector` HNSW Integration for PLKI:**
   - Case `document_embeddings` supports `pgvector` HNSW on PostgreSQL when the `vector` extension is available; PLKI editions currently store encrypted JSON chunks scanned linearly per visible lawyer scope. Moving PLKI chunks to a dedicated encrypted/pgvector table is recommended above `10,000` docs per lawyer.
5. **Live External Legal Research (Opt-In Only):**
   - Configure a licensed `BRAVE_SEARCH_KEY` (or official court/India Code API) before enabling `ENABLE_EXTERNAL_RESEARCH=true`.
6. **Drafting Studio Accordion / Pagination UX:**
   - Collapse inactive drafts in `CaseDraftingNotesTabs.jsx` when a case holds many drafts.
7. **Telugu OCR Fine-Tuning:**
   - English & Hindi achieved 100% accuracy on crisp TrueType scans; Telugu achieved ~90% (`బెయిల్` misread as `Band`). Consider `tessdata_best/tel.traineddata` for higher accuracy on scanned Telugu pleadings.
8. **Qualified Advocate Review & DPDP Compliance:**
   - Independent legal validation of templates, BNS/BNSS/BSA mappings, privacy policy, backup drill, and external penetration testing before commercial launch.
