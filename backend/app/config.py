"""Application configuration using Pydantic Settings."""

import json
from pathlib import Path
from typing import Annotated, Optional

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_DIR.parent
DEFAULT_PRIVATE_NETWORK_CORS_REGEX = (
    r"^https?://(?:"
    r"localhost|127\.0\.0\.1|"
    r"10\.\d+\.\d+\.\d+|"
    r"192\.168\.\d+\.\d+|"
    r"172\.(?:1[6-9]|2\d|3[0-1])\.\d+\.\d+"
    r")(?::\d+)?$"
)


class Settings(BaseSettings):
    """Central configuration for ChatHRMS backend."""

    model_config = SettingsConfigDict(
        env_file=(
            str(PROJECT_ROOT / ".env"),
            str(BACKEND_DIR / ".env"),
        ),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- App ---
    APP_NAME: str = "ChatHRMS"
    APP_DESCRIPTION: str = "Internal HR assistant and policy retrieval system."
    DEBUG: bool = False
    CORS_ALLOW_ORIGINS: Annotated[list[str], NoDecode] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]
    CORS_ALLOW_ORIGIN_REGEX: str = DEFAULT_PRIVATE_NETWORK_CORS_REGEX

    # --- Database ---
    DATABASE_URL: str = f"sqlite+aiosqlite:///{BACKEND_DIR / 'data' / 'chathrms.db'}"

    # --- LLM ---
    OPENAI_API_KEY_OAUTH: str = ""
    OPENAI_API_BASE_OAUTH: str = ""
    OPENAI_MODEL_OAUTH: str = "gpt-5.4"
    EMBEDDING_PROVIDER: str = "local"
    OPENAI_EMBEDDING_API_KEY_OAUTH: Optional[str] = None
    OPENAI_EMBEDDING_API_BASE_OAUTH: Optional[str] = None
    OPENAI_EMBEDDING_MODEL_OAUTH: str = "text-embedding-3-small"

    # --- ChromaDB ---
    CHROMA_PERSIST_DIR: str = str(BACKEND_DIR / "data" / "chroma_db")
    CHROMA_COLLECTION_NAME: str = "hr_policies"

    # --- MinIO ---
    MINIO_ENDPOINT: str = ""
    MINIO_ACCESS_KEY: str = ""
    MINIO_SECRET_KEY: str = ""
    MINIO_BUCKET: str = "hr-documents"
    MINIO_SECURE: bool = False

    # --- Auth ---
    SECRET_KEY: str = "change-me-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 480  # 8 hours

    # --- Document Processing ---
    CHUNK_SIZE: int = 1000
    CHUNK_OVERLAP: int = 200
    PUBLIC_DOCUMENTS_DIR: str = str(PROJECT_ROOT / "publics")
    LOCAL_UPLOAD_DIR: str = str(BACKEND_DIR / "data" / "uploaded_docs")

    @field_validator("DEBUG", mode="before")
    @classmethod
    def parse_debug_flag(cls, value):
        """Accept common deployment strings such as 'release' or 'debug'."""
        if isinstance(value, str):
            normalized = value.strip().lower()
            if normalized in {"release", "prod", "production", "false", "0", "no"}:
                return False
            if normalized in {"debug", "dev", "development", "true", "1", "yes"}:
                return True
        return value

    @field_validator("EMBEDDING_PROVIDER", mode="before")
    @classmethod
    def normalize_embedding_provider(cls, value):
        """Normalize embedding provider names from environment variables."""
        if value is None:
            return "local"
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @field_validator("CORS_ALLOW_ORIGINS", mode="before")
    @classmethod
    def parse_cors_allow_origins(cls, value):
        """Accept comma-separated strings or JSON arrays for CORS origins."""
        if value is None:
            return []

        if isinstance(value, str):
            normalized = value.strip()
            if not normalized:
                return []

            if normalized.startswith("["):
                try:
                    parsed = json.loads(normalized)
                except json.JSONDecodeError:
                    parsed = None
                if isinstance(parsed, list):
                    return [str(item).strip() for item in parsed if str(item).strip()]

            return [item.strip() for item in normalized.split(",") if item.strip()]

        return value

settings = Settings()
