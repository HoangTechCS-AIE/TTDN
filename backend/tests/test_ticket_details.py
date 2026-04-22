from datetime import date, datetime

import pytest

from app.agent.ticket_details import (
    TicketDetailQueryPlan,
    build_ticket_detail_query_result,
    parse_ticket_detail_query_result,
)
from app.models.schemas import EmployeeORM, TicketORM
from app.services import ticket_details_service
from app.services.ticket_details_service import run_ticket_detail_query


def test_ticket_detail_plan_round_trip_preserves_filters():
    raw = build_ticket_detail_query_result(
        employee_scope="employee",
        employee_name="Le Van Nghia",
        department="HR",
        ticket_id=12,
        ticket_type="leave",
        status="submitted",
        date_from="2026-04-01",
        date_to="2026-04-30",
        relative_period="this_month",
        top_n=3,
    )

    parsed = parse_ticket_detail_query_result(raw)

    assert parsed == TicketDetailQueryPlan(
        employee_scope="employee",
        employee_id=None,
        employee_name="Le Van Nghia",
        department="HR",
        ticket_id=12,
        ticket_type="leave",
        status="submitted",
        date_from="2026-04-01",
        date_to="2026-04-30",
        relative_period="this_month",
        compare_previous=False,
        top_n=3,
    )


@pytest.mark.asyncio
async def test_admin_can_query_single_ticket_detail(monkeypatch):
    employee = EmployeeORM(
        id=7,
        employee_code="NV007",
        full_name="Le Van Nghia",
        department="HR",
        role="employee",
    )
    ticket = TicketORM(
        id=21,
        employee_id=employee.id,
        ticket_type="leave",
        status="submitted",
        payload={
            "date_from": "2026-04-22",
            "date_to": "2026-04-22",
            "leave_type": "unpaid",
            "reason": "Gia dinh co viec",
        },
        created_at=datetime(2026, 4, 22, 9, 30, 0),
    )

    async def fake_fetch_ticket_detail_rows(*args, **kwargs):
        return [(ticket, employee)]

    monkeypatch.setattr(ticket_details_service, "_fetch_ticket_detail_rows", fake_fetch_ticket_detail_rows)

    result = await run_ticket_detail_query(
        db=object(),
        requester_employee_id=1,
        requester_role="admin",
        plan=TicketDetailQueryPlan(
            employee_scope="all",
            status="submitted",
        ),
    )

    assert "Le Van Nghia (NV007)" in result["response"]
    assert "Ticket #21" in result["response"]
    assert "Gia dinh co viec" in result["response"]
    assert "2026-04-22" in result["response"]
    assert "nghỉ không lương" in result["response"]


@pytest.mark.asyncio
async def test_ticket_detail_list_is_limited(monkeypatch):
    employee = EmployeeORM(
        id=7,
        employee_code="NV007",
        full_name="Le Van Nghia",
        department="HR",
        role="employee",
    )
    rows = [
        (
            TicketORM(
                id=31,
                employee_id=employee.id,
                ticket_type="leave",
                status="submitted",
                payload={
                    "date_from": "2026-04-24",
                    "date_to": "2026-04-24",
                    "leave_type": "paid",
                    "reason": "Viec ca nhan",
                },
                created_at=datetime(2026, 4, 24, 10, 0, 0),
            ),
            employee,
        ),
        (
            TicketORM(
                id=30,
                employee_id=employee.id,
                ticket_type="missing_checkin",
                status="submitted",
                payload={
                    "date": "2026-04-23",
                    "expected_time": "08:30",
                    "check_type": "check_in",
                    "reason": "Quen cham cong",
                },
                created_at=datetime(2026, 4, 23, 8, 30, 0),
            ),
            employee,
        ),
        (
            TicketORM(
                id=29,
                employee_id=employee.id,
                ticket_type="leave",
                status="submitted",
                payload={
                    "date_from": "2026-04-22",
                    "date_to": "2026-04-23",
                    "leave_type": "unpaid",
                    "reason": "Viec gia dinh",
                },
                created_at=datetime(2026, 4, 22, 9, 0, 0),
            ),
            employee,
        ),
    ]

    async def fake_fetch_ticket_detail_rows(*args, **kwargs):
        return rows

    monkeypatch.setattr(ticket_details_service, "_fetch_ticket_detail_rows", fake_fetch_ticket_detail_rows)

    result = await run_ticket_detail_query(
        db=object(),
        requester_employee_id=1,
        requester_role="admin",
        plan=TicketDetailQueryPlan(
            employee_scope="all",
            status="submitted",
            top_n=2,
        ),
    )

    assert "Ticket #31" in result["response"]
    assert "Ticket #30" in result["response"]
    assert "Ticket #29" not in result["response"]
    assert "Còn 1 ticket khác chưa liệt kê" in result["response"]


@pytest.mark.asyncio
async def test_non_admin_cannot_query_other_employee_ticket_details(monkeypatch):
    target_employee = EmployeeORM(
        id=9,
        employee_code="NV009",
        full_name="Tran Thi B",
        department="HR",
        role="employee",
    )

    async def fake_resolve_target_employee(*args, **kwargs):
        return target_employee, None

    monkeypatch.setattr(ticket_details_service, "_resolve_target_employee", fake_resolve_target_employee)

    result = await run_ticket_detail_query(
        db=object(),
        requester_employee_id=2,
        requester_role="employee",
        plan=TicketDetailQueryPlan(
            employee_scope="employee",
            employee_name="Tran Thi B",
        ),
        today=date(2026, 4, 22),
    )

    assert "không có quyền" in result["response"].lower()
