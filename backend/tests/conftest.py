"""Keep integration tests isolated from any local deployment file and data."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory

_scratch = TemporaryDirectory(prefix="nyaya-tests-")
os.environ.update(DATABASE_URL="sqlite:///" + (Path(_scratch.name) / "tests.db").as_posix(),
                  STORAGE_DIR=_scratch.name, OPENROUTER_API_KEY="", GEMINI_API_KEY="",
                  OTP_DELIVERY_CHANNEL="dev_sink", BREVO_API_KEY="")
from app.core.config import Settings, get_settings
Settings.model_config["env_file"] = None
get_settings.cache_clear()


def pytest_sessionfinish(session, exitstatus):
    """Dispose SQLAlchemy pooled SQLite connections before TemporaryDirectory cleanup on Windows."""
    try:
        from app.db.session import engine
        engine.dispose()
    except Exception:
        pass
    try:
        _scratch.cleanup()
    except OSError:
        pass
