"""Application configuration using Pydantic Settings."""

from pathlib import Path
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional


BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    """Central configuration for ChatHRMS backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
    )

    # --- App ---
    APP_NAME: str = "ChatHRMS"
    DEBUG: bool = True

    # --- Database ---
    DATABASE_URL: str = "sqlite+aiosqlite:///./data/chathrms.db"

    # --- LLM ---
    OPENAI_API_KEY_OAUTH: str = ""
    OPENAI_API_BASE_OAUTH: str = "http://127.0.0.1:8317/v1"
    OPENAI_MODEL_OAUTH: str = "gpt-5.4"
    EMBEDDING_PROVIDER: str = "local"
    OPENAI_EMBEDDING_API_KEY_OAUTH: Optional[str] = None
    OPENAI_EMBEDDING_API_BASE_OAUTH: Optional[str] = None
    OPENAI_EMBEDDING_MODEL_OAUTH: str = "text-embedding-3-small"

    # --- ChromaDB ---
    CHROMA_PERSIST_DIR: str = "./data/chroma_db"
    CHROMA_COLLECTION_NAME: str = "hr_policies"

    # --- MinIO ---
    MINIO_ENDPOINT: str = "localhost:9000"
    MINIO_ACCESS_KEY: str = "minioadmin"
    MINIO_SECRET_KEY: str = "minioadmin"
    MINIO_BUCKET: str = "hr-documents"
    MINIO_SECURE: bool = False

    # --- Auth ---
    SECRET_KEY: str = "chathrms-secret-key-change-in-production"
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

settings = Settings()
