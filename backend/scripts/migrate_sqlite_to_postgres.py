"""One-time safe schema creation and data copy from local SQLite (nyaya_veda.db) to PostgreSQL."""

from pathlib import Path

from sqlalchemy import create_engine, inspect, select, text
from sqlalchemy.orm import Session

from app.core.config import get_settings
import app.db.models  # noqa: F401
from app.db.session import Base, _normalize_database_url


def main() -> None:
    get_settings.cache_clear()
    settings = get_settings()
    pg_url, connect_args = _normalize_database_url(settings.DATABASE_URL)
    if pg_url.startswith("sqlite"):
        raise RuntimeError("DATABASE_URL is still pointing to SQLite. Set PostgreSQL URL in backend/.env.")

    pg_engine = create_engine(pg_url, connect_args=connect_args, future=True)
    Base.metadata.create_all(bind=pg_engine)
    print(f"Created/verified {len(Base.metadata.sorted_tables)} tables in PostgreSQL.")

    sqlite_path = Path("nyaya_veda.db")
    if not sqlite_path.exists():
        print("No local nyaya_veda.db found; fresh PostgreSQL schema is ready.")
        return

    sqlite_engine = create_engine(f"sqlite:///{sqlite_path}", future=True)
    sqlite_tables = set(inspect(sqlite_engine).get_table_names())

    with Session(sqlite_engine) as src_db, Session(pg_engine) as dst_db:
        for table in Base.metadata.sorted_tables:
            if table.name not in sqlite_tables:
                continue
            existing_count = dst_db.scalar(select(text("COUNT(*)")).select_from(table))
            if existing_count and existing_count > 0:
                print(f"Skipping {table.name}: PostgreSQL already has {existing_count} row(s).")
                continue

            rows = src_db.execute(select(table)).mappings().all()
            if not rows:
                continue

            dst_db.execute(table.insert(), [dict(r) for r in rows])
            dst_db.commit()
            print(f"Migrated {len(rows)} row(s) into {table.name}.")

            # Advance PostgreSQL SERIAL sequence past max primary key
            pk_cols = list(table.primary_key.columns)
            if len(pk_cols) == 1:
                pk_name = pk_cols[0].name
                dst_db.execute(
                    text(
                        f"SELECT setval(pg_get_serial_sequence(:tname, :pk), "
                        f"COALESCE((SELECT MAX({pk_name}) FROM {table.name}), 1), true)"
                    ),
                    {"tname": table.name, "pk": pk_name},
                )
                dst_db.commit()


if __name__ == "__main__":
    main()
