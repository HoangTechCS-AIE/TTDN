import pytest
import pytest_asyncio
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.agent import agent as agent_module
from app.config import settings
from app.models.database import Base
from app.models.schemas import EmployeeORM, LlmConfigUpdateRequest, RoleEnum
from app.routers.admin import get_llm_config, update_llm_config
from app.services import llm_settings_service

ENV_BASE_URL = "https://env.example.com/v1"
ENV_KEY = "sk-env-secret-0000"
NEW_KEY = "sk-admin-secret-a1b2"
ADMIN = EmployeeORM(employee_code="ADMIN01", full_name="Admin", role=RoleEnum.admin.value)


@pytest_asyncio.fixture
async def db(monkeypatch):
    monkeypatch.setattr(llm_settings_service, "_saved", None)
    monkeypatch.setattr(settings, "OPENAI_API_BASE_OAUTH", ENV_BASE_URL)
    monkeypatch.setattr(settings, "OPENAI_API_KEY_OAUTH", ENV_KEY)
    monkeypatch.setattr(settings, "OPENAI_MODEL_OAUTH", "gpt-env")
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)() as session:
        yield session
    await engine.dispose()


async def put(db, base_url, model, api_key=None):
    request = LlmConfigUpdateRequest(base_url=base_url, model=model, api_key=api_key)
    return await update_llm_config(request, current_user=ADMIN, db=db)


@pytest.mark.asyncio
async def test_get_with_env_only_does_not_leak_key(db, monkeypatch):
    config = await get_llm_config(current_user=ADMIN)

    assert config.source == "env" and config.base_url == ENV_BASE_URL and config.model == "gpt-env"
    assert config.has_api_key and config.api_key_hint == "…0000"
    assert config.updated_at is None and config.updated_by is None
    assert ENV_KEY not in config.model_dump_json()

    monkeypatch.setattr(settings, "OPENAI_API_KEY_OAUTH", "short-key")  # too short to hint safely
    assert (await get_llm_config(current_user=ADMIN)).api_key_hint is None


@pytest.mark.asyncio
async def test_put_saves_config_and_next_llm_uses_it(db):
    saved = await put(db, " https://new.example.com/v1 ", " gpt-new ", NEW_KEY)

    assert saved.source == "database" and saved.base_url == "https://new.example.com/v1" and saved.model == "gpt-new"
    assert saved.api_key_hint == "…a1b2" and saved.updated_by == "ADMIN01"
    assert saved.model_dump()["updated_at"].endswith("Z")
    assert NEW_KEY not in saved.model_dump_json()
    assert await get_llm_config(current_user=ADMIN) == saved

    llm = agent_module.get_base_llm()
    assert (llm.model_name, llm.openai_api_base) == ("gpt-new", "https://new.example.com/v1")
    assert llm.openai_api_key.get_secret_value() == NEW_KEY

    # Simulates a restart: the startup hook reloads the saved row.
    llm_settings_service._saved = None
    await llm_settings_service.load_llm_settings(db)
    assert llm_settings_service.get_effective_llm_config() == ("https://new.example.com/v1", NEW_KEY, "gpt-new")


@pytest.mark.asyncio
async def test_put_same_endpoint_with_blank_key_keeps_key(db):
    await put(db, ENV_BASE_URL, "gpt-other", "   ")
    await put(db, ENV_BASE_URL, "gpt-third", None)

    assert llm_settings_service.get_effective_llm_config() == (ENV_BASE_URL, ENV_KEY, "gpt-third")


@pytest.mark.asyncio
async def test_new_endpoint_without_key_is_rejected(db):
    with pytest.raises(HTTPException) as exc_info:
        await put(db, "https://attacker.example.com/v1", "gpt-env", "")

    assert exc_info.value.status_code == 400
    assert exc_info.value.detail == "Changing the endpoint requires re-entering the API key."
    assert llm_settings_service.get_saved_llm_settings() is None


@pytest.mark.asyncio
@pytest.mark.parametrize("base_url, model", [
    ("", "gpt"), ("not a url", "gpt"), ("ftp://host.example.com", "gpt"), ("https://", "gpt"),
    (ENV_BASE_URL, "   "),
])
async def test_invalid_input_is_rejected(db, base_url, model):
    with pytest.raises(HTTPException) as exc_info:
        await put(db, base_url, model, NEW_KEY)

    assert exc_info.value.status_code == 400
    assert llm_settings_service.get_saved_llm_settings() is None
