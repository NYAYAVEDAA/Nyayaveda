"""Deterministic SQL migration runner & base schema bootstrap for PostgreSQL and SQLite."""

from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from sqlalchemy import text

from app.core.config import get_settings
import app.db.models  # noqa: F401
from app.db.session import Base, _build_engine
from app.main import ensure_schema_extensions


def run_all_migrations(database_url: str | None = None) -> list[str]:
    """Create base SQLAlchemy tables, run ordered SQL migrations, and verify extensions/indexes."""
    settings = get_settings()
    if database_url:
        settings.DATABASE_URL = database_url
    target_engine = _build_engine()

    # Ensure core tables exist cleanly before applying incremental DDL
    Base.metadata.create_all(bind=target_engine)
    ensure_schema_extensions(target_engine)

    applied: list[str] = []
    mig_dir = ROOT_DIR / "migrations"
    sql_files = sorted(mig_dir.glob("*.sql"))

    if target_engine.dialect.name == "postgresql":
        with target_engine.begin() as conn:
            conn.execute(
                text(
                    "CREATE TABLE IF NOT EXISTS schema_migrations ("
                    "filename VARCHAR(255) PRIMARY KEY, "
                    "applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW())"
                )
            )
            already = {
                row[0] for row in conn.execute(text("SELECT filename FROM schema_migrations")).fetchall()
            }
            for sql_path in sql_files:
                vector = sql_path.name == "003_phase3_pgvector_rag.sql"
                if sql_path.name in already:
                    if not vector or conn.scalar(text(
                        "SELECT EXISTS (SELECT 1 FROM information_schema.columns "
                        "WHERE table_schema=current_schema() AND table_name='document_embeddings' "
                        "AND column_name='embedding_vec')"
                    )):
                        continue
                    # Repair legacy skip markers without dropping tables or data.
                    conn.execute(text("DELETE FROM schema_migrations WHERE filename=:fn"),
                                 {"fn": sql_path.name})
                if vector:
                    has_vec = conn.execute(
                        text("SELECT 1 FROM pg_available_extensions WHERE name = 'vector'")
                    ).scalar()
                    if not has_vec:
                        # Apply the portable DDL but leave the migration pending.
                        conn.exec_driver_sql(sql_path.read_text(encoding="utf-8"))
                        applied.append(f"{sql_path.name} (skipped vector extension - binary absent)")
                        continue
                sql_body = sql_path.read_text(encoding="utf-8")
                conn.exec_driver_sql(sql_body)
                conn.execute(
                    text("INSERT INTO schema_migrations (filename) VALUES (:fn)"),
                    {"fn": sql_path.name},
                )
                applied.append(sql_path.name)

    target_engine.dispose()
    return applied


if __name__ == "__main__":
    done = run_all_migrations()
    print("MIGRATIONS_COMPLETED:", done)
