from app.agent.ticket_forms import (
    FORM_TYPE_LEAVE,
    FORM_TYPE_MISSING_CHECKIN,
    build_form_tool_call,
    get_form_copy,
)


def test_build_form_tool_call_includes_shared_leave_copy_and_defaults():
    payload = build_form_tool_call(
        FORM_TYPE_LEAVE,
        defaults={
            "date_from": "2026-04-25",
            "reason": "Nghi phep ca nhan",
        },
    )

    assert payload["form_type"] == FORM_TYPE_LEAVE
    assert payload["title"] == get_form_copy(FORM_TYPE_LEAVE)["title"]
    assert payload["submit_label"] == "Submit Leave Request"
    assert payload["fields"]["date_from"]["default"] == "2026-04-25"
    assert payload["fields"]["reason"]["default"] == "Nghi phep ca nhan"
    assert "default" not in payload["fields"]["date_to"]


def test_build_form_tool_call_keeps_missing_checkin_field_options():
    payload = build_form_tool_call(FORM_TYPE_MISSING_CHECKIN)

    assert payload["form_type"] == FORM_TYPE_MISSING_CHECKIN
    assert payload["fields"]["check_type"]["options"] == [
        {"value": "check_in", "label": "Check-in"},
        {"value": "check_out", "label": "Check-out"},
    ]
