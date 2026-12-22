-- Phase 3 Advanced RAG & PostgreSQL pgvector Migration
-- Safely upgrades documents & document_embeddings tables and conditionally activates pgvector HNSW index.

ALTER TABLE documents ADD COLUMN IF NOT EXISTS firm_id INTEGER REFERENCES firms(firm_id) ON DELETE SET NULL;
ALTER TABLE documents ADD COLUMN IF NOT EXISTS content_sha256 VARCHAR(64);
ALTER TABLE documents ADD COLUMN IF NOT EXISTS rag_status VARCHAR(50) NOT NULL DEFAULT 'pending';
ALTER TABLE documents ADD COLUMN IF NOT EXISTS rag_error TEXT;
ALTER TABLE documents ADD COLUMN IF NOT EXISTS doc_metadata_json TEXT;

ALTER TABLE document_embeddings ADD COLUMN IF NOT EXISTS firm_id INTEGER REFERENCES firms(firm_id) ON DELETE SET NULL;
ALTER TABLE document_embeddings ADD COLUMN IF NOT EXISTS owner_id INTEGER REFERENCES users(user_id) ON DELETE SET NULL;
ALTER TABLE document_embeddings ADD COLUMN IF NOT EXISTS section_heading VARCHAR(255);
ALTER TABLE document_embeddings ADD COLUMN IF NOT EXISTS embedding_vector TEXT;
ALTER TABLE document_embeddings ADD COLUMN IF NOT EXISTS embedding_model VARCHAR(120) NOT NULL DEFAULT 'nyaya-legal-multilingual-v1';
ALTER TABLE document_embeddings ADD COLUMN IF NOT EXISTS embedding_dim INTEGER NOT NULL DEFAULT 384;
ALTER TABLE document_embeddings ADD COLUMN IF NOT EXISTS token_count INTEGER NOT NULL DEFAULT 0;

CREATE INDEX IF NOT EXISTS ix_documents_case_sha256
    ON documents (case_id, content_sha256);

CREATE INDEX IF NOT EXISTS ix_embeddings_case_firm_doc
    ON document_embeddings (case_id, firm_id, document_id);

-- Enable pgvector extension, native vector(384) column, HNSW cosine index, and FTS support when installed
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_available_extensions WHERE name = 'vector') THEN
        CREATE EXTENSION IF NOT EXISTS vector;
        IF NOT EXISTS (
            SELECT 1 FROM information_schema.columns
            WHERE table_name = 'document_embeddings' AND column_name = 'embedding_vec'
        ) THEN
            ALTER TABLE document_embeddings ADD COLUMN embedding_vec vector(384);
        END IF;
        CREATE INDEX IF NOT EXISTS ix_embeddings_vec_cosine
            ON document_embeddings USING hnsw (embedding_vec vector_cosine_ops);
    END IF;
END $$;
