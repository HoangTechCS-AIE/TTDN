from datetime import date, datetime

import pytest

from app.agent.leave_insights import (
    LeaveInsightsQueryPlan,
    build_leave_insights_query_result,
    parse_leave_insights_query_result,
)
from app.agent.workforce_analytics import WorkforceAnalyticsQueryPlan
from app.models.schemas import EmployeeORM, TicketORM
from app.services import leave_insights_service
from app.services.leave_insights_service import run_leave_insights_query


def build_target_employee() -> EmployeeORM:
    return EmployeeORM(
        id=2,
        employee_code="NV001",
        full_name="Nguyen Van A",
        department="Engineering",
        role="employee",
    )


def build_sample_leave_rows() -> list[tuple[TicketORM, EmployeeORM]]:
    employee = build_target_employee()
    return [
        (
            TicketORM(
                employee_id=employee.id,
                ticket_type="leave",
                status="approved",
                payload={
                    "date_from": "2026-04-20",
                    "date_to": "2026-04-21",
                    "leave_type": "paid",
                    "reason": "Ve que",
                },
                created_at=datetime(2026, 4, 18, 9, 0, 0),
            ),
            employee,
        ),
        (
            TicketORM(
                employee_id=employee.id,
                ticket_type="leave",
                status="approved",
                payload={
                    "date_from": "2026-04-10",
                    "date_to": "2026-04-12",
                    "leave_type": "paid",
                    "reason": "Ve que",
                },
                created_at=datetime(2026, 4, 9, 9, 0, 0),
            ),
            employee,
        ),
        (
            TicketORM(
                employee_id=employee.id,
                ticket_type="leave",
                status="approved",
                payload={
                    "date_from": "2026-04-25",
                    "date_to": "2026-04-26",
                    "leave_type": "paid",
                    "reason": "Cham con om",
                },
                created_at=datetime(2026, 4, 24, 9, 0, 0),
            ),
            employee,
        ),
        (
            TicketORM(
                employee_id=employee.id,
                ticket_type="leave",
                status="approved",
                payload={
                    "date_from": "2026-03-03",
                    "date_to": "2026-03-03",
                    "leave_type": "paid",
                    "reason": "Du lich",
                },
                created_at=datetime(2026, 3, 1, 9, 0, 0),
            ),
            employee,
        ),
    ]


def build_overlapping_reason_rows() -> list[tuple[TicketORM, EmployeeORM]]:
    employee = build_target_employee()
    return [
        (
            TicketORM(
                employee_id=employee.id,
                ticket_type="leave",
                status="approved",
                payload={
                    "date_from": "2026-04-10",
                    "date_to": "2026-04-12",
                    "leave_type": "paid",
                    "reason": "Ve que",
                },
                created_at=datetime(2026, 4, 9, 9, 0, 0),
            ),
            employee,
        ),
        (
            TicketORM(
                employee_id=employee.id,
                ticket_type="leave",
                status="approved",
                payload={
                    "date_from": "2026-04-11",
                    "date_to": "2026-04-13",
                    "leave_type": "paid",
                    "reason": "Ve que",
                },
                created_at=datetime(2026, 4, 10, 9, 0, 0),
            ),
            employee,
        ),
        (
            TicketORM(
                employee_id=employee.id,
                ticket_type="leave",
                status="approved",
                payload={
                    "date_from": "2026-04-20",
                    "date_to": "2026-04-21",
                    "leave_type": "paid",
                    "reason": "Cham con om",
                },
                created_at=datetime(2026, 4, 19, 9, 0, 0),
            ),
            employee,
        ),
    ]


def build_mixed_reason_priority_rows() -> list[tuple[TicketORM, EmployeeORM]]:
    employee = build_target_employee()
    return [
        (
            TicketORM(
                employee_id=employee.id,
                ticket_type="leave",
                status="approved",
                payload={
                    "date_from": "2026-04-14",
                    "date_to": "2026-04-24",
                    "leave_type": "paid",
                    "reason": "em bận",
                },
                created_at=datetime(2026, 4, 13, 9, 0, 0),
            ),
            employee,
        ),
        (
            TicketORM(
                employee_id=employee.id,
                ticket_type="leave",
                status="approved",
                payload={
                    "date_from": "2026-04-20",
                    "date_to": "2026-04-21",
                    "leave_type": "paid",
                    "reason": "Personal",
                },
                created_at=datetime(2026, 4, 19, 9, 0, 0),
            ),
            employee,
        ),
        (
            TicketORM(
                employee_id=employee.id,
                ticket_type="leave",
                status="approved",
                payload={
                    "date_from": "2026-04-20",
                    "date_to": "2026-04-21",
                    "leave_type": "paid",
                    "reason": "Personal",
                },
                created_at=datetime(2026, 4, 19, 10, 0, 0),
            ),
            employee,
        ),
        (
            TicketORM(
                employee_id=employee.id,
                ticket_type="leave",
                status="approved",
                payload={
                    "date_from": "2026-04-20",
                    "date_to": "2026-04-21",
                    "leave_type": "paid",
                    "reason": "Personal",
                },
                created_at=datetime(2026, 4, 19, 11, 0, 0),
            ),
            employee,
        ),
        (
            TicketORM(
                employee_id=employee.id,
                ticket_type="leave",
                status="approved",
                payload={
                    "date_from": "2026-04-20",
                    "date_to": "2026-04-21",
                    "leave_type": "paid",
                    "reason": "Personal",
                },
                created_at=datetime(2026, 4, 19, 12, 0, 0),
            ),
            employee,
        ),
    ]


def test_leave_insights_plan_round_trip_preserves_filters():
    raw = build_leave_insights_query_result(
        analysis_type="reason_summary",
        chart_type="bar",
        employee_scope="employee",
        employee_name="Nguyen Van A",
        department="Engineering",
        status="approved",
        date_from="2026-04-01",
        date_to="2026-04-30",
        relative_period="this_month",
        top_n=5,
    )

    parsed = parse_leave_insights_query_result(raw)

    assert parsed == LeaveInsightsQueryPlan(
        analysis_type="reason_summary",
        chart_type="bar",
        employee_scope="employee",
        employee_id=None,
        employee_name="Nguyen Van A",
        department="Engineering",
        status="approved",
        date_from="2026-04-01",
        date_to="2026-04-30",
        relative_period="this_month",
        top_n=5,
    )


@pytest.mark.asyncio
async def test_comparison_chart_delegates_to_workforce_leave_days(monkeypatch):
    captured: dict[str, object] = {}

    async def fake_run_workforce_analytics_query(*args, **kwargs):
        captured["plan"] = kwargs["plan"]
        return {
            "response": "Tiếng Việt\nOK\n\nEnglish\nOK",
            "tool_call": {"type": "chart", "chart_type": "bar", "series": []},
        }

    monkeypatch.setattr(
        leave_insights_service,
        "run_workforce_analytics_query",
        fake_run_workforce_analytics_query,
    )

    result = await run_leave_insights_query(
        db=object(),
        requester_employee_id=1,
        requester_role="admin",
        plan=LeaveInsightsQueryPlan(
            analysis_type="comparison_chart",
            chart_type="bar",
            employee_scope="all",
            department="Engineering",
            status="approved",
            relative_period="this_month",
            top_n=5,
        ),
        today=date(2026, 4, 21),
    )

    delegated_plan = captured["plan"]

    assert isinstance(delegated_plan, WorkforceAnalyticsQueryPlan)
    assert delegated_plan.metric == "leave_days"
    assert delegated_plan.group_by == "employee"
    assert delegated_plan.chart_type == "bar"
    assert delegated_plan.department == "Engineering"
    assert delegated_plan.status == "approved"
    assert result["tool_call"]["chart_type"] == "bar"


@pytest.mark.asyncio
async def test_reason_summary_aggregates_leave_reasons_for_target_employee(monkeypatch):
    async def fake_resolve_target_employee(*args, **kwargs):
        return build_target_employee(), None

    async def fake_fetch_leave_rows(*args, **kwargs):
        return build_sample_leave_rows()

    monkeypatch.setattr(
        leave_insights_service,
        "_resolve_target_employee",
        fake_resolve_target_employee,
    )
    monkeypatch.setattr(
        leave_insights_service,
        "_fetch_leave_rows",
        fake_fetch_leave_rows,
    )

    result = await run_leave_insights_query(
        db=object(),
        requester_employee_id=1,
        requester_role="admin",
        plan=LeaveInsightsQueryPlan(
            analysis_type="reason_summary",
            chart_type="auto",
            employee_scope="employee",
            employee_name="Nguyen Van A",
            status="approved",
            date_from="2026-04-01",
            date_to="2026-04-30",
        ),
    )

    assert "Nguyen Van A có 3 đơn nghỉ đã duyệt, tương ứng 7 ngày nghỉ thực tế sau khi gộp các ngày trùng nhau" in result["response"]
    assert "Các ngày nghỉ thực tế rơi vào: 2026-04-10 đến 2026-04-12; 2026-04-20 đến 2026-04-21; 2026-04-25 đến 2026-04-26." in result["response"]
    assert "Lý do lặp lại nhiều nhất theo số đơn là \"Ve que\" (2 đơn, 5 ngày sau khi gộp)." in result["response"]
    assert "Other notable reasons include \"Cham con om\" (1 request(s), 2 day(s))." in result["response"]
    assert result["tool_call"] is None


@pytest.mark.asyncio
async def test_reason_summary_handles_missing_created_at_without_crashing(monkeypatch):
    async def fake_resolve_target_employee(*args, **kwargs):
        return build_target_employee(), None

    async def fake_fetch_leave_rows(*args, **kwargs):
        rows = build_sample_leave_rows()
        rows[0][0].created_at = None
        return rows

    monkeypatch.setattr(
        leave_insights_service,
        "_resolve_target_employee",
        fake_resolve_target_employee,
    )
    monkeypatch.setattr(
        leave_insights_service,
        "_fetch_leave_rows",
        fake_fetch_leave_rows,
    )

    result = await run_leave_insights_query(
        db=object(),
        requester_employee_id=1,
        requester_role="admin",
        plan=LeaveInsightsQueryPlan(
            analysis_type="reason_summary",
            chart_type="auto",
            employee_scope="employee",
            employee_name="Nguyen Van A",
            status="approved",
            date_from="2026-04-01",
            date_to="2026-04-30",
        ),
    )

    assert "Nguyen Van A có 3 đơn nghỉ đã duyệt, tương ứng 7 ngày nghỉ thực tế sau khi gộp các ngày trùng nhau" in result["response"]
    assert result["tool_call"] is None


@pytest.mark.asyncio
async def test_reason_summary_deduplicates_overlapping_leave_days(monkeypatch):
    async def fake_resolve_target_employee(*args, **kwargs):
        return build_target_employee(), None

    async def fake_fetch_leave_rows(*args, **kwargs):
        return build_overlapping_reason_rows()

    monkeypatch.setattr(
        leave_insights_service,
        "_resolve_target_employee",
        fake_resolve_target_employee,
    )
    monkeypatch.setattr(
        leave_insights_service,
        "_fetch_leave_rows",
        fake_fetch_leave_rows,
    )

    result = await run_leave_insights_query(
        db=object(),
        requester_employee_id=1,
        requester_role="admin",
        plan=LeaveInsightsQueryPlan(
            analysis_type="reason_summary",
            chart_type="auto",
            employee_scope="employee",
            employee_name="Nguyen Van A",
            status="approved",
            date_from="2026-04-01",
            date_to="2026-04-30",
        ),
    )

    assert "Nguyen Van A có 3 đơn nghỉ đã duyệt, tương ứng 6 ngày nghỉ thực tế sau khi gộp các ngày trùng nhau" in result["response"]
    assert "Các đơn nghỉ bị chồng lấn khá nhiều, nên nếu cộng riêng từng đơn thì là 8 ngày, nhưng số ngày nghỉ thực tế chỉ là 6 ngày." in result["response"]
    assert "Lý do lặp lại nhiều nhất theo số đơn là \"Ve que\" (2 đơn, 4 ngày sau khi gộp)." in result["response"]


@pytest.mark.asyncio
async def test_reason_summary_separates_most_frequent_reason_from_longest_reason(monkeypatch):
    async def fake_resolve_target_employee(*args, **kwargs):
        return build_target_employee(), None

    async def fake_fetch_leave_rows(*args, **kwargs):
        return build_mixed_reason_priority_rows()

    monkeypatch.setattr(
        leave_insights_service,
        "_resolve_target_employee",
        fake_resolve_target_employee,
    )
    monkeypatch.setattr(
        leave_insights_service,
        "_fetch_leave_rows",
        fake_fetch_leave_rows,
    )

    result = await run_leave_insights_query(
        db=object(),
        requester_employee_id=1,
        requester_role="admin",
        plan=LeaveInsightsQueryPlan(
            analysis_type="reason_summary",
            chart_type="auto",
            employee_scope="employee",
            employee_name="Nguyen Van A",
            status="approved",
            date_from="2026-04-01",
            date_to="2026-04-30",
        ),
    )

    assert "Nguyen Van A có 5 đơn nghỉ đã duyệt, tương ứng 11 ngày nghỉ thực tế sau khi gộp các ngày trùng nhau" in result["response"]
    assert "Lý do lặp lại nhiều nhất theo số đơn là \"Personal\" (4 đơn, 2 ngày sau khi gộp)." in result["response"]
    assert "Lý do chiếm nhiều ngày nghỉ nhất là \"em bận\" (1 đơn, 11 ngày)." in result["response"]
    assert "Các ngày nghỉ thực tế rơi vào: 2026-04-14 đến 2026-04-24." in result["response"]


@pytest.mark.asyncio
async def test_non_admin_cannot_access_leave_insights():
    result = await run_leave_insights_query(
        db=object(),
        requester_employee_id=2,
        requester_role="employee",
        plan=LeaveInsightsQueryPlan(
            analysis_type="reason_summary",
            chart_type="auto",
            employee_scope="employee",
            employee_name="Nguyen Van A",
        ),
    )

    assert "chỉ dành cho Admin" in result["response"]
    assert result["tool_call"] is None
