from types import SimpleNamespace

import pytest

from app.models.schemas import TicketORM
from app.services import ticket_service
from app.services.ticket_service import (
    build_leave_date_set,
    build_ticket_type_chart_data,
    update_ticket_status,
    validate_ticket_payload,
)


def test_validate_leave_ticket_payload_normalizes_dates():
    payload = validate_ticket_payload(
        "leave",
        {
            "date_from": "2026-04-20",
            "date_to": "2026-04-21",
            "leave_type": "paid",
            "reason": "Nghi phep ca nhan",
        },
    )

    assert payload == {
        "date_from": "2026-04-20",
        "date_to": "2026-04-21",
        "leave_type": "paid",
        "reason": "Nghi phep ca nhan",
    }


def test_validate_leave_ticket_payload_rejects_inverted_date_range():
    with pytest.raises(ValueError, match="End date must be on or after the start date"):
        validate_ticket_payload(
            "leave",
            {
                "date_from": "2026-04-21",
                "date_to": "2026-04-20",
                "leave_type": "paid",
                "reason": "Nghi phep ca nhan",
            },
        )


def test_validate_missing_checkin_payload_rejects_invalid_time():
    with pytest.raises(ValueError, match="expected_time"):
        validate_ticket_payload(
            "missing_checkin",
            {
                "date": "2026-04-20",
                "expected_time": "25:99",
                "check_type": "check_in",
                "reason": "Quen cham cong",
            },
        )


def test_validate_leave_ticket_payload_rejects_legacy_leave_types():
    with pytest.raises(ValueError, match="leave_type"):
        validate_ticket_payload(
            "leave",
            {
                "date_from": "2026-04-20",
                "date_to": "2026-04-20",
                "leave_type": "sick",
                "reason": "Nghi om",
            },
        )


def test_build_ticket_type_chart_data_groups_tickets_into_four_categories():
    tickets = [
        SimpleNamespace(ticket_type="leave", payload={"leave_type": "paid"}),
        SimpleNamespace(ticket_type="leave", payload={"leave_type": "unpaid"}),
        SimpleNamespace(ticket_type="leave", payload={"leave_type": "maternity"}),
        SimpleNamespace(ticket_type="missing_checkin", payload={"check_type": "check_in"}),
        SimpleNamespace(ticket_type="missing_checkin", payload={"check_type": "check_out"}),
    ]

    chart_data = build_ticket_type_chart_data(tickets)

    assert chart_data == [
        {"key": "leave_paid", "label": "Paid Leave", "value": 2, "color": "#1d4ed8"},
        {"key": "leave_unpaid", "label": "Unpaid Leave", "value": 1, "color": "#0f766e"},
        {"key": "missing_check_in", "label": "Miss check-in", "value": 1, "color": "#f59e0b"},
        {"key": "missing_check_out", "label": "Miss check-out", "value": 1, "color": "#e11d48"},
    ]


def test_build_leave_date_set_trims_to_requested_window():
    leave_dates = build_leave_date_set(
        {
            "date_from": "2026-04-10",
            "date_to": "2026-04-15",
        },
        date_from=ticket_service.date(2026, 4, 12),
        date_to=ticket_service.date(2026, 4, 13),
    )

    assert leave_dates == {
        ticket_service.date(2026, 4, 12),
        ticket_service.date(2026, 4, 13),
    }


@pytest.mark.asyncio
async def test_update_ticket_status_rejects_overlapping_approved_leave(monkeypatch):
    candidate_ticket = TicketORM(
        id=10,
        employee_id=1,
        ticket_type="leave",
        status="submitted",
        payload={
            "date_from": "2026-04-20",
            "date_to": "2026-04-22",
            "leave_type": "paid",
            "reason": "Personal",
        },
    )
    approved_ticket = TicketORM(
        id=2,
        employee_id=1,
        ticket_type="leave",
        status="approved",
        payload={
            "date_from": "2026-04-21",
            "date_to": "2026-04-23",
            "leave_type": "paid",
            "reason": "Personal",
        },
    )

    async def fake_get_ticket_by_id(db, ticket_id):
        return candidate_ticket

    async def fake_get_overlapping_approved_leave_tickets(db, ticket):
        return [approved_ticket]

    class FakeDB:
        async def flush(self):
            return None

        async def refresh(self, _ticket):
            return None

    monkeypatch.setattr(ticket_service, "get_ticket_by_id", fake_get_ticket_by_id)
    monkeypatch.setattr(
        ticket_service,
        "get_overlapping_approved_leave_tickets",
        fake_get_overlapping_approved_leave_tickets,
    )

    with pytest.raises(ValueError, match="overlaps with existing approved leave ticket"):
        await update_ticket_status(FakeDB(), 10, "approved")
