from types import SimpleNamespace

import pytest

from app.services.ticket_service import build_ticket_type_chart_data, validate_ticket_payload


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
    with pytest.raises(ValueError, match="Ngày kết thúc phải sau hoặc bằng ngày bắt đầu"):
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
        {"key": "leave_paid", "label": "Nghi phep co luong", "value": 2, "color": "#1d4ed8"},
        {"key": "leave_unpaid", "label": "Nghi phep khong luong", "value": 1, "color": "#0f766e"},
        {"key": "missing_check_in", "label": "Miss check-in", "value": 1, "color": "#f59e0b"},
        {"key": "missing_check_out", "label": "Miss check-out", "value": 1, "color": "#e11d48"},
    ]
