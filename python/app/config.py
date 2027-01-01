from __future__ import annotations

from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

PY_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = PY_ROOT.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(Path(__file__).resolve().parent.parent / ".env"),
        extra="ignore",
    )

    internal_api_key: str = "dev-internal-key"
    supabase_db_url: str = ""
    redis_url: str = "redis://127.0.0.1:6379"
    storage_root: str = str(REPO_ROOT / "storage" / "video-studio")
    render_concurrency: int = 1

    gemini_api_key: str = ""
    openai_api_key: str = ""
    anthropic_api_key: str = ""
    kie_api_key: str = ""
    pexels_api_key: str = ""
    pixabay_api_key: str = ""


settings = Settings()
