from types import SimpleNamespace

import pytest

from langchain_core.documents import Document

from app.agent import agent as agent_module
from app.services import rag_service


class FakeToolCallingLLM:
    """Always asks for one tool call, like a real model routing a question."""

    def __init__(self, tool_name: str):
        self.tool_name = tool_name

    def bind_tools(self, tools):
        return self

    async def ainvoke(self, messages):
        return SimpleNamespace(
            content="",
            tool_calls=[{"name": self.tool_name, "args": {}, "id": "call-1"}],
        )


async def run_chat(message: str, role: str = "employee") -> dict:
    trace: dict = {}
    await agent_module.process_chat(
        message=message,
        employee_id=1,
        employee_name="Tester",
        role=role,
        db=None,
        trace=trace,
    )
    return trace


@pytest.mark.asyncio
async def test_trace_marks_rule_based_salary_refusal(monkeypatch):
    monkeypatch.setattr(agent_module, "get_base_llm", lambda: object())

    trace = await run_chat("Lương tháng này của tôi bao nhiêu?")

    assert trace == {"route": "rule:salary", "tools": [], "context": []}


@pytest.mark.asyncio
async def test_trace_marks_fallback_when_llm_unreachable(monkeypatch):
    async def unreachable(*args, **kwargs):
        return False

    async def no_policy_hit(*args, **kwargs):
        return None

    monkeypatch.setattr(agent_module, "get_base_llm", lambda: object())
    monkeypatch.setattr(agent_module, "is_llm_endpoint_reachable", unreachable)
    monkeypatch.setattr(agent_module, "build_policy_search_fallback_without_llm", no_policy_hit)

    trace = await run_chat("xin chào")

    assert trace == {"route": "fallback:ai_unavailable", "tools": [], "context": []}


@pytest.mark.asyncio
async def test_trace_records_dispatched_tool(monkeypatch):
    async def reachable(*args, **kwargs):
        return True

    async def fake_analytics(*args, **kwargs):
        return {"response": "ok", "tool_call": None}

    monkeypatch.setattr(agent_module, "get_base_llm", lambda: FakeToolCallingLLM("query_ticket_analytics"))
    monkeypatch.setattr(agent_module, "is_llm_endpoint_reachable", reachable)
    monkeypatch.setattr(agent_module, "run_ticket_analytics_query", fake_analytics)

    trace = await run_chat("thống kê ticket theo loại", role="admin")

    assert trace == {"route": "tool", "tools": ["query_ticket_analytics"], "context": []}


@pytest.mark.asyncio
async def test_trace_keeps_policy_search_results(monkeypatch):
    async def unreachable(*args, **kwargs):
        return False

    chunk = Document(page_content="Nhân viên được làm việc từ xa 2 ngày/tuần.", metadata={"document_name": "KB01"})
    monkeypatch.setattr(agent_module, "get_base_llm", lambda: object())
    monkeypatch.setattr(agent_module, "is_llm_endpoint_reachable", unreachable)
    monkeypatch.setattr(rag_service, "lexical_search_policies", lambda query, k: [chunk])

    trace = await run_chat("làm việc từ xa mấy ngày")

    assert trace["route"] == "fallback:offline_policy_search"
    assert trace["context"] == ["--- Tài liệu 1 (Nguồn: KB01) ---\nNhân viên được làm việc từ xa 2 ngày/tuần."]
