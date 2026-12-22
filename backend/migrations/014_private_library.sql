-- run_migrations.py bootstraps the three additive tables from Base.metadata first.
CREATE INDEX IF NOT EXISTS ix_plki_reader ON plki_grants(reader, firm);
