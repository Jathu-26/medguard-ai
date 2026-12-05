"""Application configuration loaded from environment variables."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    """Application settings. Values are read from environment or a .env file."""

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "MedGuard AI Backend"
    app_version: str = "1.0.0"
    debug: bool = False
    environment: str = "local"

    @field_validator("debug", mode="before")
    @classmethod
    def parse_debug_environment(cls, value):
        """Accept common deployment labels as well as boolean environment values."""
        if isinstance(value, str) and value.strip().lower() in {"release", "production", "prod"}:
            return False
        if isinstance(value, str) and value.strip().lower() in {"development", "dev"}:
            return True
        return value

    @field_validator("allow_public_registration", mode="before")
    @classmethod
    def parse_optional_bool(cls, value):
        """Treat blank env strings (e.g. ALLOW_PUBLIC_REGISTRATION=) as unset (None)."""
        if isinstance(value, str) and value.strip() == "":
            return None
        return value

    # Database
    database_url: str = "sqlite:///./medguard.db"
    auth_secret: str = ""
    auth_cookie_secure: bool = False
    trusted_proxy_ips: str = "127.0.0.1,::1"
    allow_public_registration: bool | None = None
    registration_invite_code: str = ""
    redact_phi_for_ai: bool = True

    # Directories
    upload_dir: str = "uploads"
    storage_encryption_key: str = ""
    processing_tmp_dir: str = ""
    malware_scan_command: str = ""
    demo_data_dir: str = "demo-data"

    # AI provider
    openai_api_key: str = ""
    ai_model: str = "gpt-4o-mini"
    embedding_model: str = "text-embedding-3-small"
    semantic_retrieval_enabled: bool = False

    vector_database_url: str = ""
    drug_interaction_api_url: str = ""
    drug_interaction_api_key: str = ""
    nominatim_base_url: str = "https://nominatim.openstreetmap.org/search"
    overpass_api_url: str = "https://overpass-api.de/api/interpreter"

    # Upload limits
    max_upload_size_mb: int = 15

    # CORS
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    @property
    def allowed_origins(self) -> list[str]:
        if self.cors_origins.strip() == "*":
            raise ValueError("Wildcard CORS is not permitted")
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def trusted_proxies(self) -> set[str]:
        return {ip.strip() for ip in self.trusted_proxy_ips.split(",") if ip.strip()}

    @property
    def public_registration_enabled(self) -> bool:
        if self.allow_public_registration is not None:
            return self.allow_public_registration
        return self.environment.lower() != "production"

    def validate_runtime(self) -> None:
        if len(self.auth_secret) < 32:
            raise RuntimeError("AUTH_SECRET must contain at least 32 characters")
        if self.environment.lower() == "production":
            if not self.database_url.startswith(("postgresql://", "postgresql+psycopg2://", "postgres://")):
                raise RuntimeError("Production requires PostgreSQL")
            if not self.auth_cookie_secure:
                raise RuntimeError("Production requires AUTH_COOKIE_SECURE=true")
            if any(not origin.startswith("https://") for origin in self.allowed_origins):
                raise RuntimeError("Production CORS origins must use HTTPS")
            if not self.storage_encryption_key or not self.processing_tmp_dir or not self.malware_scan_command:
                raise RuntimeError("Production requires encrypted storage, tmpfs processing directory, and malware scanner")
        if self.storage_encryption_key:
            import base64
            try:
                key = base64.b64decode(self.storage_encryption_key, validate=True)
            except ValueError as exc:
                raise RuntimeError("STORAGE_ENCRYPTION_KEY must be base64 encoded") from exc
            if len(key) != 32:
                raise RuntimeError("STORAGE_ENCRYPTION_KEY must decode to 32 bytes")

    @property
    def upload_path(self) -> Path:
        p = Path(self.upload_dir)
        if not p.is_absolute():
            p = Path(BASE_DIR) / p
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def demo_data_path(self) -> Path:
        p = Path(self.demo_data_dir)
        if not p.is_absolute():
            p = Path(BASE_DIR).parent / p
        return p


@lru_cache
def get_settings() -> Settings:
    return Settings()
