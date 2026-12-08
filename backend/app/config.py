"""Centralized environment configuration using pydantic-settings."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_PERFIL_PATH = ROOT_DIR / "vault" / "perfil_base.json"


class Settings(BaseSettings):
    """Typed application settings loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # App & Security
    app_env: Literal["development", "production", "test"] = "development"
    app_secret_key: str = "dev-insecure-change-me-32-bytes-minimum"
    owner_access_password: str = "wmind-dev"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    jwt_algorithm: str = "HS256"
    jwt_exp_hours: int = 168  # 7 días para comodidad en PWA personal
    signed_url_ttl_seconds: int = 3600

    # Database
    database_url: str = f"sqlite:///{ROOT_DIR / 'wmind_dev.db'}"

    # Gemini LLM
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"

    # Voice Provider Adapter
    voice_provider: Literal["fish_audio", "elevenlabs", "mock"] = "fish_audio"
    fish_audio_api_key: str = ""
    fish_audio_model: str = "s2.1-pro"
    fish_audio_default_reference_id: str = ""
    elevenlabs_api_key: str = ""
    elevenlabs_default_voice_id: str = ""

    # Storage
    storage_backend: Literal["local", "supabase"] = "local"
    local_storage_dir: str = str(ROOT_DIR / "local_storage")
    supabase_url: str = ""
    supabase_service_key: str = ""
    supabase_bucket: str = "wmind-audios"

    # Web Push (VAPID)
    vapid_public_key: str = ""
    vapid_private_key: str = ""
    vapid_subject: str = "mailto:jairjjr@gmail.com"

    # Vault seed
    perfil_base_path: str = str(DEFAULT_PERFIL_PATH)

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
