"""Temporary loopback API for Playwright. Never load deployment credentials."""
if __name__ == "__main__":
    import os
    from pathlib import Path
    import sys
    from tempfile import TemporaryDirectory
    import uvicorn
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    with TemporaryDirectory() as temp:
        os.chdir(temp)
        os.environ.update(ENABLE_PLKI="true", ENABLE_SHARED_LIBRARY="true", ENABLE_KNOWLEDGE_DRAFTING="true",
                          ENABLE_VERIFIED_KNOWLEDGE="true", ENABLE_DRAFTING_STYLE_LEARNING="true",
                          ENABLE_CITATION_VERIFICATION="true", ENABLE_KNOWLEDGE_SUFFICIENCY_CHECK="true",
                          ENABLE_EXTERNAL_RESEARCH="false", ENVIRONMENT="test", DATABASE_URL="sqlite:///./browser.db",
                          STORAGE_DIR="./storage", SEED_DEFAULT_ADMIN="true",
                          DEFAULT_ADMIN_EMAIL="smoke@example.com", DEFAULT_ADMIN_PASSWORD="TestOnly#9274",
                          OTP_DELIVERY_CHANNEL="dev_sink", COOKIE_SECURE="false",
                          OPENROUTER_API_KEY="", GEMINI_API_KEY="")
        uvicorn.run("app.main:app", host="127.0.0.1", port=8000)
