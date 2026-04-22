import pytest

from app.agent.agent import build_leave_confirmation_response
from app.agent.ticket_workflows import (
    PendingTicketWorkflow,
    LEAVE_REASON_CATEGORY_ANNUAL,
    LEAVE_REASON_CATEGORY_MEDICAL,
    LEAVE_REASON_CATEGORY_PREGNANCY,
    LEAVE_REASON_CATEGORY_UNSPECIFIED,
    WORKFLOW_KEY_LEAVE,
    WORKFLOW_KEY_MISSING_CHECKIN,
    build_ticket_workflow_result,
    decode_pending_ticket_workflow,
    encode_pending_ticket_workflow,
    extract_pending_ticket_workflow,
    find_rule_based_ticket_workflow,
    parse_ticket_workflow_result,
    resolve_leave_reason,
    strip_pending_ticket_marker,
)


def test_parse_ticket_workflow_result_preserves_defaults():
    raw = build_ticket_workflow_result(
        WORKFLOW_KEY_LEAVE,
        defaults={
            "date_from": "2026-04-22",
            "date_to": "2026-04-23",
            "reason": "Ve que",
        },
    )

    parsed = parse_ticket_workflow_result(raw)

    assert parsed == PendingTicketWorkflow(
        workflow_key=WORKFLOW_KEY_LEAVE,
        defaults={
            "date_from": "2026-04-22",
            "date_to": "2026-04-23",
            "reason": "Ve que",
        },
    )


def test_pending_ticket_marker_round_trip_works_with_chat_history():
    pending = PendingTicketWorkflow(
        workflow_key=WORKFLOW_KEY_LEAVE,
        defaults={
            "date_from": "2026-04-22",
            "reason": "Ve que",
        },
    )

    marker = encode_pending_ticket_workflow(pending)
    extracted = extract_pending_ticket_workflow(
        [
            {"role": "user", "content": "Toi muon xin nghi phep"},
            {"role": "assistant", "content": f"Tiếng Việt\n...\n\nEnglish\n...\n\n{marker}"},
        ]
    )

    assert decode_pending_ticket_workflow(marker.removeprefix("[[PENDING_TICKET:").removesuffix("]]")) == pending
    assert extracted == pending
    assert strip_pending_ticket_marker(f"Hello\n\n{marker}") == "Hello"


def test_find_rule_based_ticket_workflow_detects_missing_checkin():
    workflow = find_rule_based_ticket_workflow("Hom qua toi quen check in vi vao hop gap")

    assert workflow == PendingTicketWorkflow(
        workflow_key=WORKFLOW_KEY_MISSING_CHECKIN,
        defaults={},
    )


def test_resolve_leave_reason_marks_medical_cases_as_non_annual():
    resolution = resolve_leave_reason(
        "toi bi om roi mai toi khong di lam duoc",
        "Nghi om",
    )

    assert resolution.category == LEAVE_REASON_CATEGORY_MEDICAL
    assert resolution.should_reference_balance is False


def test_resolve_leave_reason_marks_pregnancy_cases_as_non_annual():
    resolution = resolve_leave_reason(
        "toi dang mang thai khong di lam duoc",
        "Nghi do mang thai",
    )

    assert resolution.category == LEAVE_REASON_CATEGORY_PREGNANCY
    assert resolution.should_reference_balance is False


def test_resolve_leave_reason_marks_unspecified_absence_as_non_annual():
    resolution = resolve_leave_reason(
        "mai toi khong di lam duoc",
        "Nghi phep ca nhan",
    )

    assert resolution.category == LEAVE_REASON_CATEGORY_UNSPECIFIED
    assert resolution.should_reference_balance is False


def test_resolve_leave_reason_keeps_generic_leave_as_annual():
    resolution = resolve_leave_reason(
        "toi muon xin nghi phep di ve que",
        "Ve que",
    )

    assert resolution.category == LEAVE_REASON_CATEGORY_ANNUAL
    assert resolution.should_reference_balance is True


@pytest.mark.asyncio
async def test_build_leave_confirmation_response_avoids_annual_leave_balance_for_medical_case():
    result = await build_leave_confirmation_response(
        db=None,
        employee_id=1,
        pending_workflow=PendingTicketWorkflow(
            workflow_key=WORKFLOW_KEY_LEAVE,
            defaults={
                "date_from": "2026-04-22",
                "date_to": "2026-04-22",
                "reason": "Nghi om",
                "_source_message": "toi bi om roi mai toi khong di lam duoc",
            },
        ),
    )

    assert "Phép năm" not in result["response"]
    assert "không phải là phép năm thông thường" in result["response"]
    assert "Bạn có muốn tôi mở phiếu xin nghỉ phép" in result["response"]
