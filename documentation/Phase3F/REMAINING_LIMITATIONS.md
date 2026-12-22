# NYAYAVEDA — Phase 3F: Remaining Limitations

1. **Neural Semantic Embeddings Deferred (Future Scope):** Retrieval uses local `hash_lexical_fallback` + BM25 + RRF (`ALLOW_EXTERNAL_EMBEDDINGS=false`). PyTorch, `sentence-transformers`, E5, and BGE-M3 are intentionally not installed.
2. **External Legal Research Disabled:** `ENABLE_EXTERNAL_RESEARCH=false`. Live web/court portal scraping and automated amendment checks are turned off pending provider credentials and governance sign-off.
3. **Production Migrations Pending Approval:** `015_rate_limits.sql`, `016_plki_advanced.sql`, and `017_draft_autosaves.sql` have been verified read-only and are **not** yet applied to live Neon PostgreSQL.
4. **Live External LLM Prompt-Injection Testing:** Prompt-injection containment was verified against local RAG scoping and deterministic composers with `OPENROUTER_API_KEY` disabled; live frontier-model adversarial red-teaming should be performed if external LLM routing is enabled for non-confidential queries.
5. **Local SQLite Performance Numbers:** Latencies (`plki_search` `360.7ms` avg) reflect single-process SQLite without `pgvector`/GIN indexing and do not predict multi-tenant Neon latency.
6. **Offline Dependency Audit:** `pip-audit` and `npm audit` require network access and should be executed in CI before production launch.
7. **In-Memory Rate Limiting in Local Demo:** `demo_server.py` uses `RATE_LIMIT_BACKEND=memory` (resets on restart, single-process only). Production multi-worker deployments must use `RATE_LIMIT_BACKEND=postgres` after applying `015_rate_limits.sql`.
8. **AI Legal Drafting Disclaimer:** Generated petitions require qualified advocate review before court filing.
