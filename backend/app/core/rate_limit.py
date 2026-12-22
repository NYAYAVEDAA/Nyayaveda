"""Rate limiter with atomic PostgreSQL-backed storage (multi-instance) + in-memory fallback.

Redis is intentionally NOT used in NYAYAVEDA.
- RATE_LIMIT_BACKEND=postgres: atomic single-statement UPSERT into `rate_limit_buckets`
  (shared across workers/replicas; requires migration 015_rate_limits.sql).
- RATE_LIMIT_BACKEND=memory: thread-safe in-memory sliding window for single-instance
  development/testing only (counters reset on restart and are not shared across processes).
"""

from collections import defaultdict, deque
import logging
from threading import Lock
import time

from fastapi import HTTPException, status
from sqlalchemy import text

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_LOCK = Lock()
_BUCKETS: dict[str, deque[float]] = defaultdict(deque)
_DB_CALL_COUNTER = 0
_CLEANUP_INTERVAL = 200
_MISSING_TABLE_WARNED = False

_UPSERT_SQL = text(
    "INSERT INTO rate_limit_buckets (bucket_key, window_start, count, expires_at) "
    "VALUES (:key, :now, 1, :expires) "
    "ON CONFLICT (bucket_key) DO UPDATE SET "
    "  window_start = CASE WHEN rate_limit_buckets.expires_at <= :now THEN :now ELSE rate_limit_buckets.window_start END, "
    "  count = CASE WHEN rate_limit_buckets.expires_at <= :now THEN 1 ELSE rate_limit_buckets.count + 1 END, "
    "  expires_at = CASE WHEN rate_limit_buckets.expires_at <= :now THEN :expires ELSE rate_limit_buckets.expires_at END "
    "RETURNING count"
)

_CLEANUP_SQL = text("DELETE FROM rate_limit_buckets WHERE expires_at <= :now")


def _try_db_incr(key: str, window_seconds: int) -> int | None:
    """Atomically increment a fixed-window counter in PostgreSQL (or SQLite 3.35+ in tests)."""
    global _DB_CALL_COUNTER, _MISSING_TABLE_WARNED
    from app.db.session import engine

    now = time.time()
    expires = now + max(1, int(window_seconds))
    bucket_key = key[:255]

    try:
        with engine.begin() as conn:
            count = conn.execute(
                _UPSERT_SQL,
                {"key": bucket_key, "now": now, "expires": expires},
            ).scalar_one()
            _DB_CALL_COUNTER += 1
            if _DB_CALL_COUNTER % _CLEANUP_INTERVAL == 0:
                conn.execute(_CLEANUP_SQL, {"now": now})
            return int(count)
    except Exception as exc:
        if not _MISSING_TABLE_WARNED:
            _MISSING_TABLE_WARNED = True
            logger.warning(
                "DB rate_limit_buckets unavailable (%s); falling back to in-memory limiter. "
                "Apply migrations/015_rate_limits.sql for distributed enforcement.",
                type(exc).__name__,
            )
        return None


def get_rate_limit_backend() -> str:
    """Return the configured rate-limiting backend name ('memory' or 'postgres')."""
    return get_settings().RATE_LIMIT_BACKEND


def check_rate_limit(key: str, *, max_requests: int, window_seconds: int, detail: str) -> None:
    """Enforce rate limit atomically via PostgreSQL when configured, else in-memory window."""
    if get_settings().RATE_LIMIT_BACKEND == "postgres":
        db_count = _try_db_incr(key, window_seconds)
        if db_count is not None:
            if db_count > max_requests:
                raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=detail)
            return

    now = time.monotonic()
    cutoff = now - window_seconds
    with _LOCK:
        bucket = _BUCKETS[key]
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= max_requests:
            raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=detail)
        bucket.append(now)


def clear_rate_limits() -> None:
    """Clear all in-memory buckets (and DB buckets when postgres backend is active)."""
    global _MISSING_TABLE_WARNED
    with _LOCK:
        _BUCKETS.clear()
        _MISSING_TABLE_WARNED = False
    if get_settings().RATE_LIMIT_BACKEND == "postgres":
        try:
            from app.db.session import engine

            with engine.begin() as conn:
                conn.execute(text("DELETE FROM rate_limit_buckets"))
        except Exception:
            pass
