"""Effective chat-LLM config: the admin-saved llm_settings row, else the OPENAI_* env vars."""

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.schemas import LlmSettingsORM

LLM_SETTINGS_ROW_ID = 1

# shortcut: per-process cache, assumes the single uvicorn worker; read the row per request if workers > 1.
_saved: Optional[LlmSettingsORM] = None


def get_saved_llm_settings() -> Optional[LlmSettingsORM]:
    return _saved


def get_effective_llm_config() -> tuple[str, str, str]:
    """Return (base_url, api_key, model) for the chat LLM."""
    if _saved is not None:
        return _saved.base_url, _saved.api_key, _saved.model
    return settings.OPENAI_API_BASE_OAUTH, settings.OPENAI_API_KEY_OAUTH, settings.OPENAI_MODEL_OAUTH


async def load_llm_settings(db: AsyncSession) -> None:
    """Load the saved row into the cache (called at startup)."""
    global _saved
    _saved = await db.get(LlmSettingsORM, LLM_SETTINGS_ROW_ID)


async def save_llm_settings(db: AsyncSession, base_url: str, api_key: str, model: str, updated_by: str) -> None:
    """Upsert the row and switch the cache to it; the next chat uses the new values."""
    global _saved
    row = await db.get(LlmSettingsORM, LLM_SETTINGS_ROW_ID) or LlmSettingsORM(id=LLM_SETTINGS_ROW_ID)
    row.base_url, row.api_key, row.model = base_url, api_key, model
    row.updated_at = datetime.now(timezone.utc)
    row.updated_by = updated_by
    db.add(row)
    await db.commit()
    _saved = row
