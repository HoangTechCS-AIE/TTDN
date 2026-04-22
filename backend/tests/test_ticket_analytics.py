from datetime import date, datetime

import pytest

from app.agent.ticket_analytics import (
    TicketAnalyticsQueryPlan,
    build_ticket_analytics_query_result,
    parse_ticket_analytics_query_result,
)
from app.models.schemas import EmployeeORM, TicketORM
from app.services import ticket_analytics_service
from app.services.ticket_analytics_service import (
    _parse_message_analytics_hints,
    _parse_message_time_hints,
    run_ticket_analytics_query,
)


def build_sample_rows():
    alice = EmployeeORM(
        id=2,
        employee_code="NV001",
        full_name="Nguyen Van A",
        department="Engineering",
        role="employee",
    )
    bob = EmployeeORM(
        id=3,
        employee_code="NV002",
        full_name="Tran Thi B",
        department="HR",
        role="employee",
    )

    return [
        (
            TicketORM(
                employee_id=alice.id,
                ticket_type="leave",
                status="submitted",
                payload={"leave_type": "paid", "reason": "Ve que"},
                created_at=datetime(2026, 3, 5, 9, 0, 0),
            ),
            alice,
        ),
        (
            TicketORM(
                employee_id=alice.id,
                ticket_type="leave",
                status="approved",
                payload={"leave_type": "unpaid", "reason": "Nghi rieng"},
                created_at=datetime(2026, 3, 20, 9, 0, 0),
            ),
            alice,
        ),
        (
            TicketORM(
                employee_id=bob.id,
                ticket_type="missing_checkin",
                status="submitted",
                payload={"check_type": "check_in", "reason": "Quen cham cong"},
                created_at=datetime(2026, 4, 2, 9, 0, 0),
            ),
            bob,
        ),
        (
            TicketORM(
                employee_id=bob.id,
                ticket_type="missing_checkin",
                status="rejected",
                payload={"check_type": "check_out", "reason": "Quen checkout"},
                created_at=datetime(2026, 4, 10, 9, 0, 0),
            ),
            bob,
        ),
        (
            TicketORM(
                employee_id=alice.id,
                ticket_type="leave",
                status="submitted",
                payload={"leave_type": "paid", "reason": "Nghi phep"},
                created_at=datetime(2026, 4, 15, 9, 0, 0),
            ),
            alice,
        ),
    ]


def test_ticket_analytics_plan_round_trip_preserves_filters():
    raw = build_ticket_analytics_query_result(
        group_by="department",
        chart_type="bar",
        employee_scope="all",
        department="Engineering",
        status="submitted",
        date_from="2026-03-01",
        date_to="2026-04-30",
        relative_period="this_month",
        compare_previous=True,
        top_n=5,
    )

    parsed = parse_ticket_analytics_query_result(raw)

    assert parsed == TicketAnalyticsQueryPlan(
        metric="count",
        group_by="department",
        chart_type="bar",
        employee_scope="all",
        employee_id=None,
        employee_name=None,
        department="Engineering",
        status="submitted",
        date_from="2026-03-01",
        date_to="2026-04-30",
        relative_period="this_month",
        compare_previous=True,
        top_n=5,
    )


def test_message_time_hints_detect_current_vs_previous_period_pair():
    hints = _parse_message_time_hints("So sánh ticket tháng này và tháng trước")

    assert hints.relative_period == "this_month"
    assert hints.compare_previous is True


def test_message_analytics_hints_detect_group_by_and_chart_type():
    hints = _parse_message_analytics_hints("Show me a pie chart of ticket categories")

    assert hints.group_by == "ticket_category"
    assert hints.chart_type == "pie"


def test_message_analytics_hints_detect_ticket_type_comparison():
    hints = _parse_message_analytics_hints(
        "What percentage of tickets are leave requests vs attendance corrections?"
    )

    assert hints.group_by == "ticket_type"


@pytest.mark.asyncio
async def test_admin_can_query_ticket_category_distribution_as_pie_chart(monkeypatch):
    async def fake_fetch_ticket_rows(*args, **kwargs):
        return build_sample_rows()

    monkeypatch.setattr(ticket_analytics_service, "_fetch_ticket_rows", fake_fetch_ticket_rows)

    result = await run_ticket_analytics_query(
        db=object(),
        requester_employee_id=1,
        requester_role="admin",
        plan=TicketAnalyticsQueryPlan(
            metric="count",
            group_by="ticket_category",
            chart_type="pie",
            employee_scope="all",
        ),
    )

    assert "Hiện có 5 ticket" in result["response"]
    assert result["tool_call"]["chart_type"] == "pie"
    assert result["tool_call"]["series"] == [
        {"key": "leave_paid", "label": "Paid leave", "value": 2, "color": "#1d4ed8"},
        {"key": "leave_unpaid", "label": "Unpaid leave", "value": 1, "color": "#0f766e"},
        {"key": "missing_check_in", "label": "Miss check-in", "value": 1, "color": "#f59e0b"},
        {"key": "missing_check_out", "label": "Miss check-out", "value": 1, "color": "#e11d48"},
    ]


@pytest.mark.asyncio
async def test_admin_department_breakdown_uses_bar_chart(monkeypatch):
    async def fake_fetch_ticket_rows(*args, **kwargs):
        return build_sample_rows()

    monkeypatch.setattr(ticket_analytics_service, "_fetch_ticket_rows", fake_fetch_ticket_rows)

    result = await run_ticket_analytics_query(
        db=object(),
        requester_employee_id=1,
        requester_role="admin",
        plan=TicketAnalyticsQueryPlan(
            metric="count",
            group_by="department",
            chart_type="auto",
            employee_scope="all",
        ),
    )

    assert result["tool_call"]["chart_type"] == "bar"
    assert result["tool_call"]["series"] == [
        {"key": "engineering", "label": "Engineering", "value": 3, "color": "#2563eb"},
        {"key": "hr", "label": "HR", "value": 2, "color": "#0f766e"},
    ]


@pytest.mark.asyncio
async def test_admin_monthly_trend_uses_line_chart_and_compares_latest_month(monkeypatch):
    async def fake_fetch_ticket_rows(*args, **kwargs):
        return build_sample_rows()

    monkeypatch.setattr(ticket_analytics_service, "_fetch_ticket_rows", fake_fetch_ticket_rows)

    result = await run_ticket_analytics_query(
        db=object(),
        requester_employee_id=1,
        requester_role="admin",
        plan=TicketAnalyticsQueryPlan(
            metric="count",
            group_by="created_month",
            chart_type="auto",
            employee_scope="all",
            date_from="2026-03-01",
            date_to="2026-04-30",
        ),
    )

    assert result["tool_call"]["chart_type"] == "line"
    assert result["tool_call"]["series"] == [
        {"key": "2026-03", "label": "2026-03", "value": 2, "color": "#2563eb"},
        {"key": "2026-04", "label": "2026-04", "value": 3, "color": "#0f766e"},
    ]
    assert "tháng 04/2026 có 3 ticket, tăng 1 so với tháng 03/2026" in result["response"]


@pytest.mark.asyncio
async def test_relative_period_compare_previous_resolves_dates_deterministically(monkeypatch):
    captured_filters: dict[str, object] = {}

    async def fake_fetch_ticket_rows(*args, **kwargs):
        captured_filters.update(kwargs)
        return build_sample_rows()

    monkeypatch.setattr(ticket_analytics_service, "_fetch_ticket_rows", fake_fetch_ticket_rows)

    result = await run_ticket_analytics_query(
        db=object(),
        requester_employee_id=1,
        requester_role="admin",
        plan=TicketAnalyticsQueryPlan(
            metric="count",
            group_by="none",
            chart_type="auto",
            employee_scope="all",
            relative_period="this_month",
            compare_previous=True,
        ),
        today=date(2026, 4, 21),
    )

    assert captured_filters["date_from"] == date(2026, 3, 1)
    assert captured_filters["date_to"] == date(2026, 4, 30)
    assert result["tool_call"]["chart_type"] == "bar"
    assert result["tool_call"]["series"] == [
        {"key": "previous_period", "label": "March 2026", "value": 2, "color": "#94a3b8"},
        {"key": "current_period", "label": "April 2026", "value": 3, "color": "#2563eb"},
    ]
    assert "April 2026 has 3 tickets, up 1 from March 2026" in result["response"]


@pytest.mark.asyncio
async def test_user_message_can_fill_missing_relative_period_and_compare_previous(monkeypatch):
    captured_filters: dict[str, object] = {}

    async def fake_fetch_ticket_rows(*args, **kwargs):
        captured_filters.update(kwargs)
        return build_sample_rows()

    monkeypatch.setattr(ticket_analytics_service, "_fetch_ticket_rows", fake_fetch_ticket_rows)

    result = await run_ticket_analytics_query(
        db=object(),
        requester_employee_id=1,
        requester_role="admin",
        plan=TicketAnalyticsQueryPlan(
            metric="count",
            group_by="none",
            chart_type="auto",
            employee_scope="all",
        ),
        user_message="So sánh ticket tháng này và tháng trước",
        today=date(2026, 4, 21),
    )

    assert captured_filters["date_from"] == date(2026, 3, 1)
    assert captured_filters["date_to"] == date(2026, 4, 30)
    assert result["tool_call"]["chart_type"] == "bar"
    assert result["tool_call"]["series"] == [
        {"key": "previous_period", "label": "March 2026", "value": 2, "color": "#94a3b8"},
        {"key": "current_period", "label": "April 2026", "value": 3, "color": "#2563eb"},
    ]


@pytest.mark.asyncio
async def test_user_message_can_fill_single_relative_period_when_plan_has_no_dates(monkeypatch):
    captured_filters: dict[str, object] = {}

    async def fake_fetch_ticket_rows(*args, **kwargs):
        captured_filters.update(kwargs)
        return build_sample_rows()[2:]

    monkeypatch.setattr(ticket_analytics_service, "_fetch_ticket_rows", fake_fetch_ticket_rows)

    result = await run_ticket_analytics_query(
        db=object(),
        requester_employee_id=1,
        requester_role="admin",
        plan=TicketAnalyticsQueryPlan(
            metric="count",
            group_by="ticket_type",
            chart_type="auto",
            employee_scope="all",
        ),
        user_message="Show ticket trend for last month",
        today=date(2026, 5, 6),
    )

    assert captured_filters["date_from"] == date(2026, 4, 1)
    assert captured_filters["date_to"] == date(2026, 4, 30)
    assert result["tool_call"]["chart_type"] == "pie"
    assert "2026-04-01 đến 2026-04-30" in result["response"]


@pytest.mark.asyncio
async def test_user_message_can_fill_department_breakdown_when_plan_group_by_is_missing(monkeypatch):
    async def fake_fetch_ticket_rows(*args, **kwargs):
        return build_sample_rows()

    monkeypatch.setattr(ticket_analytics_service, "_fetch_ticket_rows", fake_fetch_ticket_rows)

    result = await run_ticket_analytics_query(
        db=object(),
        requester_employee_id=1,
        requester_role="admin",
        plan=TicketAnalyticsQueryPlan(
            metric="count",
            group_by="none",
            chart_type="auto",
            employee_scope="all",
        ),
        user_message="Breakdown tickets by department",
    )

    assert result["tool_call"]["chart_type"] == "bar"
    assert result["tool_call"]["title"] == "Ticket by Department"
    assert result["tool_call"]["series"] == [
        {"key": "engineering", "label": "Engineering", "value": 3, "color": "#2563eb"},
        {"key": "hr", "label": "HR", "value": 2, "color": "#0f766e"},
    ]


@pytest.mark.asyncio
async def test_user_message_can_fill_trend_group_by_when_plan_group_by_is_missing(monkeypatch):
    async def fake_fetch_ticket_rows(*args, **kwargs):
        return build_sample_rows()

    monkeypatch.setattr(ticket_analytics_service, "_fetch_ticket_rows", fake_fetch_ticket_rows)

    result = await run_ticket_analytics_query(
        db=object(),
        requester_employee_id=1,
        requester_role="admin",
        plan=TicketAnalyticsQueryPlan(
            metric="count",
            group_by="none",
            chart_type="auto",
            employee_scope="all",
        ),
        user_message="Show ticket trends over time",
    )

    assert result["tool_call"]["chart_type"] == "line"
    assert result["tool_call"]["title"] == "Ticket Trend by Month"
    assert result["tool_call"]["series"] == [
        {"key": "2026-03", "label": "2026-03", "value": 2, "color": "#2563eb"},
        {"key": "2026-04", "label": "2026-04", "value": 3, "color": "#0f766e"},
    ]


@pytest.mark.asyncio
async def test_user_message_can_fill_ticket_type_breakdown_when_plan_group_by_is_missing(monkeypatch):
    async def fake_fetch_ticket_rows(*args, **kwargs):
        return build_sample_rows()

    monkeypatch.setattr(ticket_analytics_service, "_fetch_ticket_rows", fake_fetch_ticket_rows)

    result = await run_ticket_analytics_query(
        db=object(),
        requester_employee_id=1,
        requester_role="admin",
        plan=TicketAnalyticsQueryPlan(
            metric="count",
            group_by="none",
            chart_type="auto",
            employee_scope="all",
        ),
        user_message="What percentage of tickets are leave requests vs attendance corrections?",
    )

    assert result["tool_call"]["series"] == [
        {"key": "leave", "label": "Leave", "value": 3, "color": "#2563eb"},
        {"key": "missing_checkin", "label": "Attendance correction", "value": 2, "color": "#f59e0b"},
    ]


@pytest.mark.asyncio
async def test_employee_query_is_limited_to_self_scope(monkeypatch):
    async def fake_fetch_ticket_rows(*args, **kwargs):
        return build_sample_rows()[:3]

    monkeypatch.setattr(ticket_analytics_service, "_fetch_ticket_rows", fake_fetch_ticket_rows)

    result = await run_ticket_analytics_query(
        db=object(),
        requester_employee_id=2,
        requester_role="employee",
        plan=TicketAnalyticsQueryPlan(
            metric="count",
            group_by="ticket_category",
            chart_type="pie",
            employee_scope="all",
        ),
    )

    assert "giới hạn thống kê vào dữ liệu ticket của riêng bạn" in result["response"]
    assert result["tool_call"]["series"] == [
        {"key": "leave_paid", "label": "Paid leave", "value": 1, "color": "#1d4ed8"},
        {"key": "leave_unpaid", "label": "Unpaid leave", "value": 1, "color": "#0f766e"},
        {"key": "missing_check_in", "label": "Miss check-in", "value": 1, "color": "#f59e0b"},
    ]


@pytest.mark.asyncio
async def test_employee_cannot_query_other_employee_or_department_breakdowns(monkeypatch):
    target_employee = EmployeeORM(
        id=3,
        employee_code="NV002",
        full_name="Tran Thi B",
        department="HR",
        role="employee",
    )

    async def fake_resolve_target_employee(*args, **kwargs):
        return target_employee, None

    monkeypatch.setattr(
        ticket_analytics_service,
        "_resolve_target_employee",
        fake_resolve_target_employee,
    )

    employee_result = await run_ticket_analytics_query(
        db=object(),
        requester_employee_id=2,
        requester_role="employee",
        plan=TicketAnalyticsQueryPlan(
            metric="count",
            group_by="ticket_category",
            chart_type="pie",
            employee_scope="employee",
            employee_id=3,
        ),
    )
    department_result = await run_ticket_analytics_query(
        db=object(),
        requester_employee_id=2,
        requester_role="employee",
        plan=TicketAnalyticsQueryPlan(
            metric="count",
            group_by="department",
            chart_type="bar",
            employee_scope="all",
        ),
    )

    assert employee_result["tool_call"] is None
    assert department_result["tool_call"] is None
    assert "cần quyền Admin" in employee_result["response"]
    assert "require admin access" in department_result["response"]
