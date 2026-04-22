"""Shared ticket-form metadata for the agent and frontend GenUI."""

from copy import deepcopy
from typing import Any, Mapping

from app.models.schemas import TicketTypeEnum

FORM_TYPE_LEAVE = TicketTypeEnum.leave.value
FORM_TYPE_MISSING_CHECKIN = TicketTypeEnum.missing_checkin.value
FORM_TYPES = (FORM_TYPE_LEAVE, FORM_TYPE_MISSING_CHECKIN)

FORM_COPY: dict[str, dict[str, str]] = {
    FORM_TYPE_LEAVE: {
        "intro_vi": "Vui lòng điền thông tin nghỉ phép bên dưới:",
        "intro_en": "Please complete the leave request form below:",
        "confirm_vi": "Bạn có muốn tôi mở phiếu xin nghỉ phép để bạn kiểm tra và xác nhận trước khi gửi không?",
        "confirm_en": "Do you want me to open the leave request form so you can review and confirm it before submitting?",
        "title": "Leave Request Form",
        "description": "Please provide accurate leave details below.",
        "submit_label": "Submit Leave Request",
        "success_message": "Tiếng Việt\n\nĐã gửi phiếu nghỉ phép thành công. Bạn cần tôi hỗ trợ gì thêm không?\n\nEnglish\n\nYour leave request has been submitted successfully. How else can I help?",
        "cancel_message": "Tiếng Việt\n\nĐã hủy biểu mẫu nghỉ phép. Bạn cần tôi hỗ trợ gì khác không?\n\nEnglish\n\nThe leave request form was cancelled. How else can I help?",
    },
    FORM_TYPE_MISSING_CHECKIN: {
        "intro_vi": "Vui lòng điền thông tin bổ sung chấm công:",
        "intro_en": "Please complete the attendance correction form below:",
        "confirm_vi": "Bạn có muốn tôi mở phiếu bổ sung chấm công để bạn kiểm tra và xác nhận trước khi gửi không?",
        "confirm_en": "Do you want me to open the attendance correction form so you can review and confirm it before submitting?",
        "title": "Attendance Correction Form",
        "description": "Please provide accurate attendance details below.",
        "submit_label": "Submit Attendance Ticket",
        "success_message": "Tiếng Việt\n\nĐã gửi phiếu bổ sung chấm công thành công. Bạn cần tôi hỗ trợ gì thêm không?\n\nEnglish\n\nYour attendance correction ticket has been submitted successfully. How else can I help?",
        "cancel_message": "Tiếng Việt\n\nĐã hủy biểu mẫu bổ sung chấm công. Bạn cần tôi hỗ trợ gì khác không?\n\nEnglish\n\nThe attendance correction form was cancelled. How else can I help?",
    },
}

FORM_FIELD_DEFINITIONS: dict[str, dict[str, dict[str, Any]]] = {
    FORM_TYPE_LEAVE: {
        "date_from": {"label": "Start Date", "type": "date", "required": True},
        "date_to": {"label": "End Date", "type": "date", "required": True},
        "leave_type": {
            "label": "Leave Type",
            "type": "select",
            "required": True,
            "options": [
                {"value": "paid", "label": "Paid Leave"},
                {"value": "unpaid", "label": "Unpaid Leave"},
            ],
        },
        "reason": {"label": "Reason", "type": "textarea", "required": True},
    },
    FORM_TYPE_MISSING_CHECKIN: {
        "date": {"label": "Date", "type": "date", "required": True},
        "expected_time": {"label": "Expected Time", "type": "time", "required": True},
        "check_type": {
            "label": "Type",
            "type": "select",
            "required": True,
            "options": [
                {"value": "check_in", "label": "Check-in"},
                {"value": "check_out", "label": "Check-out"},
            ],
        },
        "reason": {"label": "Reason", "type": "textarea", "required": True},
    },
}


def get_form_copy(form_type: str) -> dict[str, str]:
    """Return display copy for a supported ticket form type."""
    try:
        return FORM_COPY[form_type]
    except KeyError as exc:
        raise ValueError(f"Unsupported form type: {form_type}") from exc


def build_form_tool_call(
    form_type: str,
    defaults: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Build a GenUI tool payload with shared copy and field definitions."""
    if form_type not in FORM_FIELD_DEFINITIONS:
        raise ValueError(f"Unsupported form type: {form_type}")

    form_copy = get_form_copy(form_type)
    fields = deepcopy(FORM_FIELD_DEFINITIONS[form_type])

    for key, value in (defaults or {}).items():
        if value and key in fields:
            fields[key]["default"] = value

    return {
        "type": "form",
        "form_type": form_type,
        "title": form_copy["title"],
        "description": form_copy["description"],
        "submit_label": form_copy["submit_label"],
        "success_message": form_copy["success_message"],
        "cancel_message": form_copy["cancel_message"],
        "fields": fields,
    }
