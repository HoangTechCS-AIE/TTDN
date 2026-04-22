from datetime import date, datetime

import pytest

from app.agent.workforce_analytics import (
    WorkforceAnalyticsQueryPlan,
    build_workforce_analytics_query_result,
    parse_workforce_analytics_query_result,
)
from app.models.schemas import EmployeeORM, TicketORM
from app.services import workforce_analytics_service
from app.services.workforce_analytics_service import run_workforce_analytics_query


def build_sample_employees() -> list[EmployeeORM]:
    return [
        EmployeeORM(
            id=2,
            employee_code="NV001",
            full_name="Nguyen Van A",
            department="Engineering",
            role="employee",
        ),
        EmployeeORM(
            id=3,
            employee_code="NV002",
            full_name="Tran Thi B",
            department="Engineering",
            role="employee",
        ),
        EmployeeORM(
            id=4,
            employee_code="NV003",
            full_name="Le Van C",
            department="HR",
            role="employee",
        ),
    ]


def build_sample_leave_rows() -> list[tuple[TicketORM, EmployeeORM]]:
    alice, bob, carol = build_sample_employees()
    return [
        (
            TicketORM(
                employee_id=alice.id,
                ticket_type="leave",
                status="approved",
                payload={
                    "date_from": "2026-04-10",
                    "date_to": "2026-04-12",
                    "leave_type": "paid",
                    "reason": "Phep nam",
                },
                created_at=datetime(2026, 4, 5, 9, 0, 0),
            ),
            alice,
        ),
        (
            TicketORM(
                employee_id=bob.id,
                ticket_type="leave",
                status="approved",
                payload={
                    "date_from": "2026-03-30",
                    "date_to": "2026-04-02",
                    "leave_type": "paid",
                    "reason": "Ve que",
                },
                created_at=datetime(2026, 3, 29, 9, 0, 0),
            ),
            bob,
        ),
        (
            TicketORM(
                employee_id=carol.id,
                ticket_type="leave",
                status="approved",
                payload={
                    "date_from": "2026-04-30",
                    "date_to": "2026-05-03",
                    "leave_type": "paid",
                    "reason": "Du lich",
                },
                created_at=datetime(2026, 4, 28, 9, 0, 0),
            ),
            carol,
        ),
    ]


def build_overlapping_leave_rows() -> list[tuple[TicketORM, EmployeeORM]]:
    alice, bob, _carol = build_sample_employees()
    return [
        (
            TicketORM(
                employee_id=alice.id,
                ticket_type="leave",
                status="approved",
                payload={
                    "date_from": "2026-04-10",
                    "date_to": "2026-04-12",
                    "leave_type": "paid",
                    "reason": "Phep nam",
                },
                created_at=datetime(2026, 4, 5, 9, 0, 0),
            ),
            alice,
        ),
        (
            TicketORM(
                employee_id=alice.id,
                ticket_type="leave",
                status="approved",
                payload={
                    "date_from": "2026-04-11",
                    "date_to": "2026-04-13",
                    "leave_type": "paid",
                    "reason": "Phep nam",
                },
                created_at=datetime(2026, 4, 6, 9, 0, 0),
            ),
            alice,
        ),
        (
            TicketORM(
                employee_id=bob.id,
                ticket_type="leave",
                status="approved",
                payload={
                    "date_from": "2026-04-01",
                    "date_to": "2026-04-03",
                    "leave_type": "paid",
                    "reason": "Ve que",
                },
                created_at=datetime(2026, 4, 1, 9, 0, 0),
            ),
            bob,
        ),
    ]


def test_workforce_analytics_plan_round_trip_preserves_filters():
    raw = build_workforce_analytics_query_result(
        metric="leave_days",
        group_by="employee",
        chart_type="bar",
        employee_scope="employee",
        employee_name="Nguyen Van A",
        department="Engineering",
        status="approved",
        date_from="2026-04-01",
        date_to="2026-04-30",
        relative_period="this_month",
        compare_previous=True,
        top_n=5,
    )

    parsed = parse_workforce_analytics_query_result(raw)

    assert parsed == WorkforceAnalyticsQueryPlan(
        metric="leave_days",
        group_by="employee",
        chart_type="bar",
        employee_scope="employee",
        employee_id=None,
        employee_name="Nguyen Van A",
        department="Engineering",
        status="approved",
        date_from="2026-04-01",
        date_to="2026-04-30",
        relative_period="this_month",
        compare_previous=True,
        top_n=5,
    )


@pytest.mark.asyncio
async def test_admin_can_query_total_employee_count(monkeypatch):
    async def fake_fetch_employees(*args, **kwargs):
        return build_sample_employees()

    monkeypatch.setattr(workforce_analytics_service, "_fetch_employees", fake_fetch_employees)

    result = await run_workforce_analytics_query(
        db=object(),
        requester_employee_id=1,
        requester_role="admin",
        plan=WorkforceAnalyticsQueryPlan(
            metric="employee_count",
            group_by="none",
            chart_type="auto",
            employee_scope="all",
        ),
    )

    assert "Hiện tại có 3 nhân viên" in result["response"]
    assert result["tool_call"] is None


@pytest.mark.asyncio
async def test_admin_can_query_employee_count_by_department(monkeypatch):
    async def fake_fetch_employees(*args, **kwargs):
        return build_sample_employees()

    monkeypatch.setattr(workforce_analytics_service, "_fetch_employees", fake_fetch_employees)

    result = await run_workforce_analytics_query(
        db=object(),
        requester_employee_id=1,
        requester_role="admin",
        plan=WorkforceAnalyticsQueryPlan(
            metric="employee_count",
            group_by="department",
            chart_type="auto",
            employee_scope="all",
        ),
    )

    assert result["tool_call"]["chart_type"] == "bar"
    assert result["tool_call"]["series"] == [
        {"key": "engineering", "label": "Engineering", "value": 2, "color": "#2563eb"},
        {"key": "hr", "label": "HR", "value": 1, "color": "#0f766e"},
    ]


@pytest.mark.asyncio
async def test_admin_can_rank_approved_leave_days_this_month(monkeypatch):
    captured_filters: dict[str, object] = {}

    async def fake_fetch_leave_ticket_rows(*args, **kwargs):
        captured_filters.update(kwargs)
        return build_sample_leave_rows()

    monkeypatch.setattr(
        workforce_analytics_service,
        "_fetch_leave_ticket_rows",
        fake_fetch_leave_ticket_rows,
    )

    result = await run_workforce_analytics_query(
        db=object(),
        requester_employee_id=1,
        requester_role="admin",
        plan=WorkforceAnalyticsQueryPlan(
            metric="leave_days",
            group_by="employee",
            chart_type="auto",
            employee_scope="all",
            relative_period="this_month",
        ),
        today=date(2026, 4, 21),
    )

    assert captured_filters["status"] == "approved"
    assert result["tool_call"]["chart_type"] == "bar"
    assert result["tool_call"]["series"] == [
        {"key": "2", "label": "Nguyen Van A (NV001)", "value": 3, "color": "#2563eb"},
        {"key": "3", "label": "Tran Thi B (NV002)", "value": 2, "color": "#0f766e"},
        {"key": "4", "label": "Le Van C (NV003)", "value": 1, "color": "#f59e0b"},
    ]
    assert "Nguyen Van A đang có số ngày nghỉ đã duyệt cao nhất với 3 ngày" in result["response"]


@pytest.mark.asyncio
async def test_leave_day_overlap_is_trimmed_to_requested_period(monkeypatch):
    async def fake_fetch_leave_ticket_rows(*args, **kwargs):
        return build_sample_leave_rows()

    monkeypatch.setattr(
        workforce_analytics_service,
        "_fetch_leave_ticket_rows",
        fake_fetch_leave_ticket_rows,
    )

    result = await run_workforce_analytics_query(
        db=object(),
        requester_employee_id=1,
        requester_role="admin",
        plan=WorkforceAnalyticsQueryPlan(
            metric="leave_days",
            group_by="employee",
            chart_type="bar",
            employee_scope="all",
            date_from="2026-04-01",
            date_to="2026-04-30",
        ),
    )

    assert result["tool_call"]["series"] == [
        {"key": "2", "label": "Nguyen Van A (NV001)", "value": 3, "color": "#2563eb"},
        {"key": "3", "label": "Tran Thi B (NV002)", "value": 2, "color": "#0f766e"},
        {"key": "4", "label": "Le Van C (NV003)", "value": 1, "color": "#f59e0b"},
    ]


@pytest.mark.asyncio
async def test_overlapping_leave_tickets_are_deduplicated_per_employee(monkeypatch):
    async def fake_fetch_leave_ticket_rows(*args, **kwargs):
        return build_overlapping_leave_rows()

    monkeypatch.setattr(
        workforce_analytics_service,
        "_fetch_leave_ticket_rows",
        fake_fetch_leave_ticket_rows,
    )

    result = await run_workforce_analytics_query(
        db=object(),
        requester_employee_id=1,
        requester_role="admin",
        plan=WorkforceAnalyticsQueryPlan(
            metric="leave_days",
            group_by="employee",
            chart_type="bar",
            employee_scope="all",
            relative_period="this_month",
        ),
        today=date(2026, 4, 21),
    )

    assert result["tool_call"]["series"] == [
        {"key": "2", "label": "Nguyen Van A (NV001)", "value": 4, "color": "#2563eb"},
        {"key": "3", "label": "Tran Thi B (NV002)", "value": 3, "color": "#0f766e"},
    ]
    assert "Nguyen Van A đang có số ngày nghỉ đã duyệt cao nhất với 4 ngày" in result["response"]


@pytest.mark.asyncio
async def test_non_admin_cannot_query_company_wide_workforce_analytics():
    result = await run_workforce_analytics_query(
        db=object(),
        requester_employee_id=2,
        requester_role="employee",
        plan=WorkforceAnalyticsQueryPlan(
            metric="employee_count",
            group_by="none",
            chart_type="auto",
            employee_scope="all",
        ),
    )

    assert "chỉ dành cho Admin" in result["response"]
    assert result["tool_call"] is None
