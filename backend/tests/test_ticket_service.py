import pytest

from app.services.ticket_service import validate_ticket_payload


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
