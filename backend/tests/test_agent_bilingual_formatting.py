import logging
import asyncio

import pytest

from app.agent import agent as agent_module


@pytest.mark.asyncio
async def test_formatter_timeout_skips_translation_retry(monkeypatch, caplog):
    calls = 0

    async def fake_reachable(*args, **kwargs):
        return True

    async def fake_invoke_llm_text(*args, **kwargs):
        nonlocal calls
        calls += 1
        raise TimeoutError()

    monkeypatch.setattr(agent_module, "is_llm_endpoint_reachable", fake_reachable)
    monkeypatch.setattr(agent_module, "invoke_llm_text", fake_invoke_llm_text)

    with caplog.at_level(logging.WARNING):
        result = await agent_module.format_bilingual_response(object(), "Xin chao")

    assert calls == 1
    assert result == (
        "Tiếng Việt\nXin chao\n\nEnglish\nEnglish translation is temporarily unavailable."
    )
    # Read the budget from the module: it is tuned against real model latency,
    # so hardcoding it here would turn every retune into a false failure.
    assert (
        "Bilingual formatter timed out after "
        f"{agent_module.LLM_FALLBACK_TIMEOUT_SECONDS}s; skipping translation retry"
    ) in caplog.text


@pytest.mark.asyncio
async def test_non_timeout_formatter_failure_still_retries_translation(monkeypatch):
    calls = 0

    async def fake_reachable(*args, **kwargs):
        return True

    async def fake_invoke_llm_text(*args, **kwargs):
        nonlocal calls
        calls += 1
        if calls == 1:
            raise ValueError("formatter parse failed")
        return "Hello"

    monkeypatch.setattr(agent_module, "is_llm_endpoint_reachable", fake_reachable)
    monkeypatch.setattr(agent_module, "invoke_llm_text", fake_invoke_llm_text)

    result = await agent_module.format_bilingual_response(object(), "Xin chao")

    assert calls == 2
    assert result == "Tiếng Việt\nXin chao\n\nEnglish\nHello"


@pytest.mark.asyncio
async def test_translation_timeout_logs_warning_without_exception(monkeypatch, caplog):
    async def fake_reachable(*args, **kwargs):
        return True

    async def fake_invoke_llm_text(*args, **kwargs):
        raise TimeoutError()

    monkeypatch.setattr(agent_module, "is_llm_endpoint_reachable", fake_reachable)
    monkeypatch.setattr(agent_module, "invoke_llm_text", fake_invoke_llm_text)

    with caplog.at_level(logging.WARNING):
        result = await agent_module.translate_to_english(object(), "Xin chao")

    assert result is None
    assert (
        "English translation fallback timed out after "
        f"{agent_module.LLM_FALLBACK_TIMEOUT_SECONDS}s"
    ) in caplog.text
    assert "English translation fallback failed" not in caplog.text


@pytest.mark.asyncio
async def test_process_chat_returns_ai_unavailable_when_primary_llm_times_out(monkeypatch):
    class FakeLLM:
        def bind_tools(self, tools):
            return self

        async def ainvoke(self, messages):
            await asyncio.sleep(0.05)
            return None

    async def fake_reachable(*args, **kwargs):
        return True

    monkeypatch.setattr(agent_module, "PRIMARY_LLM_TIMEOUT_SECONDS", 0.01)
    monkeypatch.setattr(agent_module, "is_llm_endpoint_reachable", fake_reachable)
    monkeypatch.setattr(agent_module, "get_base_llm", lambda: FakeLLM())

    result = await agent_module.process_chat(
        message="Hello",
        employee_id=1,
        employee_name="Tester",
        role="admin",
        db=None,
        chat_history=[],
    )

    assert result == agent_module.build_ai_unavailable_response()


@pytest.mark.asyncio
async def test_format_bilingual_response_short_circuits_when_llm_endpoint_is_unreachable(monkeypatch):
    async def fake_reachable(*args, **kwargs):
        return False

    monkeypatch.setattr(agent_module, "is_llm_endpoint_reachable", fake_reachable)

    result = await agent_module.format_bilingual_response(object(), "Xin chao")

    assert result == (
        "Tiếng Việt\nXin chao\n\nEnglish\nEnglish translation is temporarily unavailable."
    )


@pytest.mark.asyncio
async def test_process_chat_uses_policy_fallback_when_llm_endpoint_is_unreachable(monkeypatch):
    class FakeLLM:
        def bind_tools(self, tools):
            return self

    async def fake_reachable(*args, **kwargs):
        return False

    async def fake_policy_fallback(message):
        return {"response": "fallback", "tool_call": None}

    monkeypatch.setattr(agent_module, "get_base_llm", lambda: FakeLLM())
    monkeypatch.setattr(agent_module, "is_llm_endpoint_reachable", fake_reachable)
    monkeypatch.setattr(agent_module, "build_policy_search_fallback_without_llm", fake_policy_fallback)

    result = await agent_module.process_chat(
        message="Noi quy nghi phep",
        employee_id=1,
        employee_name="Tester",
        role="admin",
        db=None,
        chat_history=[],
    )

    assert result == {"response": "fallback", "tool_call": None}
