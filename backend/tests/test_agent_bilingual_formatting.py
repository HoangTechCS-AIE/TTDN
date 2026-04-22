import logging

import pytest

from app.agent import agent as agent_module


@pytest.mark.asyncio
async def test_formatter_timeout_skips_translation_retry(monkeypatch, caplog):
    calls = 0

    async def fake_invoke_llm_text(*args, **kwargs):
        nonlocal calls
        calls += 1
        raise TimeoutError()

    monkeypatch.setattr(agent_module, "invoke_llm_text", fake_invoke_llm_text)

    with caplog.at_level(logging.WARNING):
        result = await agent_module.format_bilingual_response(object(), "Xin chao")

    assert calls == 1
    assert result == (
        "Tiếng Việt\nXin chao\n\nEnglish\nEnglish translation is temporarily unavailable."
    )
    assert "Bilingual formatter timed out after 10s; skipping translation retry" in caplog.text


@pytest.mark.asyncio
async def test_non_timeout_formatter_failure_still_retries_translation(monkeypatch):
    calls = 0

    async def fake_invoke_llm_text(*args, **kwargs):
        nonlocal calls
        calls += 1
        if calls == 1:
            raise ValueError("formatter parse failed")
        return "Hello"

    monkeypatch.setattr(agent_module, "invoke_llm_text", fake_invoke_llm_text)

    result = await agent_module.format_bilingual_response(object(), "Xin chao")

    assert calls == 2
    assert result == "Tiếng Việt\nXin chao\n\nEnglish\nHello"


@pytest.mark.asyncio
async def test_translation_timeout_logs_warning_without_exception(monkeypatch, caplog):
    async def fake_invoke_llm_text(*args, **kwargs):
        raise TimeoutError()

    monkeypatch.setattr(agent_module, "invoke_llm_text", fake_invoke_llm_text)

    with caplog.at_level(logging.WARNING):
        result = await agent_module.translate_to_english(object(), "Xin chao")

    assert result is None
    assert "English translation fallback timed out after 10s" in caplog.text
    assert "English translation fallback failed" not in caplog.text
