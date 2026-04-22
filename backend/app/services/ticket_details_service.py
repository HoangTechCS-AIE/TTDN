"""Execute structured ticket-detail queries with role-aware access control."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.ticket_details import TicketDetailQueryPlan
from app.models.schemas import (
    EmployeeORM,
    RoleEnum,
    TicketORM,
    TicketTypeEnum,
)
from app.models.schemas import serialize_utc_datetime
from app.services.ticket_analytics_service import (
    STATUS_METADATA,
    _resolve_target_employee,
    _resolve_time_window,
)

LEAVE_TYPE_METADATA = {
    "paid": {
        "vi": "đơn nghỉ phép có lương",
        "en": "a paid leave request",
    },
    "unpaid": {
        "vi": "đơn nghỉ không lương",
        "en": "an unpaid leave request",
    },
}
MISSING_CHECKIN_METADATA = {
    "check_in": {
        "vi": "phiếu bổ sung check-in",
        "en": "an attendance correction for check-in",
    },
    "check_out": {
        "vi": "phiếu bổ sung check-out",
        "en": "an attendance correction for check-out",
    },
}


def _render_bilingual_message(vietnamese: str, english: str) -> str:
    return f"Tiếng Việt\n{vietnamese}\n\nEnglish\n{english}"


def _build_response(vietnamese: str, english: str) -> dict:
    return {
        "response": _render_bilingual_message(vietnamese, english),
        "tool_call": None,
    }


def _build_invalid_filter_response(vietnamese: str, english: str) -> dict:
    return _build_response(vietnamese, english)


def _build_denied_response() -> dict:
    return _build_response(
        "Bạn không có quyền xem chi tiết ticket của nhân viên khác hoặc toàn hệ thống.",
        "You do not have permission to view ticket details for other employees or the whole company.",
    )


def _format_created_label(value: Optional[datetime]) -> Optional[str]:
    serialized = serialize_utc_datetime(value)
    return serialized or None


def _extract_payload_text(payload: Optional[dict], key: str) -> Optional[str]:
    safe_payload = payload or {}
    value = safe_payload.get(key)
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _extract_payload_time(payload: Optional[dict], key: str) -> Optional[str]:
    safe_payload = payload or {}
    value = safe_payload.get(key)
    if value is None:
        return None
    if isinstance(value, time):
        return value.isoformat(timespec="minutes")
    text = str(value).strip()
    return text or None


def _describe_leave_ticket(ticket: TicketORM) -> tuple[str, str]:
    leave_type = _extract_payload_text(ticket.payload, "leave_type") or "paid"
    reason = _extract_payload_text(ticket.payload, "reason")
    date_from = _extract_payload_text(ticket.payload, "date_from")
    date_to = _extract_payload_text(ticket.payload, "date_to")
    type_meta = LEAVE_TYPE_METADATA["unpaid" if leave_type == "unpaid" else "paid"]

    if date_from and date_to:
        if date_from == date_to:
            period_vi = f"ngày {date_from}"
            period_en = f"on {date_from}"
        else:
            period_vi = f"từ {date_from} đến {date_to}"
            period_en = f"from {date_from} to {date_to}"
    elif date_from:
        period_vi = f"từ {date_from}"
        period_en = f"from {date_from}"
    elif date_to:
        period_vi = f"đến {date_to}"
        period_en = f"until {date_to}"
    else:
        period_vi = ""
        period_en = ""

    vi = type_meta["vi"]
    en = type_meta["en"]
    if period_vi:
        vi = f"{vi} {period_vi}"
        en = f"{en} {period_en}"
    if reason:
        vi = f'{vi} với lý do "{reason}"'
        en = f'{en} with the reason "{reason}"'
    return vi, en


def _describe_missing_checkin_ticket(ticket: TicketORM) -> tuple[str, str]:
    check_type = _extract_payload_text(ticket.payload, "check_type") or "check_in"
    reason = _extract_payload_text(ticket.payload, "reason")
    ticket_date = _extract_payload_text(ticket.payload, "date")
    expected_time = _extract_payload_time(ticket.payload, "expected_time")
    type_meta = MISSING_CHECKIN_METADATA["check_out" if check_type == "check_out" else "check_in"]

    vi = type_meta["vi"]
    en = type_meta["en"]
    if ticket_date:
        vi = f"{vi} ngày {ticket_date}"
        en = f"{en} on {ticket_date}"
    if expected_time:
        vi = f"{vi} lúc {expected_time}"
        en = f"{en} around {expected_time}"
    if reason:
        vi = f'{vi} với lý do "{reason}"'
        en = f'{en} with the reason "{reason}"'
    return vi, en


def _describe_ticket_content(ticket: TicketORM) -> tuple[str, str]:
    if ticket.ticket_type == TicketTypeEnum.leave.value:
        return _describe_leave_ticket(ticket)
    if ticket.ticket_type == TicketTypeEnum.missing_checkin.value:
        return _describe_missing_checkin_ticket(ticket)

    fallback = ticket.ticket_type.replace("_", " ").strip() or "ticket"
    return fallback, fallback


def _build_ticket_line(ticket: TicketORM, employee: EmployeeORM) -> tuple[str, str]:
    status_meta = STATUS_METADATA.get(ticket.status, {})
    status_vi = str(status_meta.get("vi_label") or ticket.status)
    status_en = str(status_meta.get("en_label") or ticket.status)
    content_vi, content_en = _describe_ticket_content(ticket)
    employee_label = employee.full_name
    if employee.employee_code:
        employee_label = f"{employee.full_name} ({employee.employee_code})"

    created_label = _format_created_label(ticket.created_at)
    created_vi = f", gửi lúc {created_label}" if created_label else ""
    created_en = f", submitted at {created_label}" if created_label else ""
    return (
        f"Ticket #{ticket.id} do {employee_label} gửi, hiện ở trạng thái {status_vi}{created_vi}. Nội dung là {content_vi}.",
        f"Ticket #{ticket.id} was submitted by {employee_label} and is currently {status_en}{created_en}. It is {content_en}.",
    )


async def _fetch_ticket_detail_rows(
    db: AsyncSession,
    *,
    ticket_id: Optional[int],
    employee_id: Optional[int],
    department: Optional[str],
    ticket_type: Optional[str],
    status: Optional[str],
    date_from: Optional[date],
    date_to: Optional[date],
) -> list[tuple[TicketORM, EmployeeORM]]:
    statement = (
        select(TicketORM, EmployeeORM)
        .join(EmployeeORM, EmployeeORM.id == TicketORM.employee_id)
        .order_by(TicketORM.created_at.desc(), TicketORM.id.desc())
    )

    if ticket_id is not None:
        statement = statement.where(TicketORM.id == ticket_id)

    if employee_id is not None:
        statement = statement.where(TicketORM.employee_id == employee_id)

    if department:
        statement = statement.where(func.lower(EmployeeORM.department) == department.strip().lower())

    if ticket_type:
        statement = statement.where(TicketORM.ticket_type == ticket_type)

    if status:
        statement = statement.where(TicketORM.status == status)

    if date_from:
        statement = statement.where(TicketORM.created_at >= datetime.combine(date_from, time.min))

    if date_to:
        statement = statement.where(
            TicketORM.created_at < datetime.combine(date_to + timedelta(days=1), time.min)
        )

    return (await db.execute(statement)).all()


async def run_ticket_detail_query(
    db: AsyncSession,
    *,
    requester_employee_id: int,
    requester_role: str,
    plan: TicketDetailQueryPlan,
    today: Optional[date] = None,
) -> dict:
    """Execute a validated ticket-detail plan and return a chat-ready response."""
    resolved_today = today or date.today()
    time_window, time_window_error = _resolve_time_window(plan, today=resolved_today)
    if time_window_error:
        return time_window_error

    target_employee, target_employee_error = await _resolve_target_employee(db, plan)
    if target_employee_error:
        return target_employee_error

    is_admin = requester_role == RoleEnum.admin.value
    access_note_vi: Optional[str] = None
    access_note_en: Optional[str] = None

    if not is_admin and plan.department:
        return _build_denied_response()

    if not is_admin and target_employee is not None and target_employee.id != requester_employee_id:
        return _build_denied_response()

    if is_admin:
        if target_employee is not None:
            effective_employee_id = target_employee.id
        elif plan.employee_scope == "self":
            effective_employee_id = requester_employee_id
        elif plan.employee_scope == "employee":
            return _build_invalid_filter_response(
                "Bạn đang yêu cầu chi tiết ticket của một nhân viên cụ thể nhưng chưa chỉ rõ nhân viên nào.",
                "You requested ticket details for a single employee, but the target employee is missing.",
            )
        else:
            effective_employee_id = None
    else:
        effective_employee_id = requester_employee_id
        if (
            plan.employee_scope != "self"
            or plan.employee_id is not None
            or plan.employee_name
            or plan.department
        ):
            access_note_vi = "Theo quyền hiện tại, tôi đang giới hạn chi tiết ticket vào dữ liệu của riêng bạn."
            access_note_en = "Based on your current access, I am limiting the ticket details to your own records."

    rows = await _fetch_ticket_detail_rows(
        db,
        ticket_id=plan.ticket_id,
        employee_id=effective_employee_id,
        department=plan.department if is_admin else None,
        ticket_type=plan.ticket_type,
        status=plan.status,
        date_from=time_window.query_date_from,
        date_to=time_window.query_date_to,
    )

    if not rows:
        if plan.ticket_id is not None:
            return _build_response(
                f"Tôi chưa tìm thấy ticket #{plan.ticket_id} khớp với điều kiện hiện tại.",
                f"I could not find ticket #{plan.ticket_id} matching the current filters.",
            )
        return _build_response(
            "Hiện chưa có ticket nào khớp với điều kiện bạn vừa hỏi.",
            "There are no tickets matching your current request.",
        )

    display_limit = plan.top_n or 5
    visible_rows = rows[:display_limit]

    vi_parts: list[str] = []
    en_parts: list[str] = []
    if access_note_vi and access_note_en:
        vi_parts.append(access_note_vi)
        en_parts.append(access_note_en)

    if len(rows) == 1:
        vi_parts.append("Hiện có 1 ticket khớp điều kiện.")
        en_parts.append("There is 1 matching ticket.")
        single_vi, single_en = _build_ticket_line(*rows[0])
        vi_parts.append(single_vi)
        en_parts.append(single_en)
        return _build_response(" ".join(vi_parts), " ".join(en_parts))

    vi_parts.append(
        f"Hiện có {len(rows)} ticket khớp điều kiện. Tôi đang liệt kê {len(visible_rows)} ticket gần nhất:"
    )
    en_parts.append(
        f"There are {len(rows)} matching tickets. Here are the latest {len(visible_rows)} ticket(s):"
    )

    vi_lines = [f"- {_build_ticket_line(ticket, employee)[0]}" for ticket, employee in visible_rows]
    en_lines = [f"- {_build_ticket_line(ticket, employee)[1]}" for ticket, employee in visible_rows]

    if len(rows) > len(visible_rows):
        remaining = len(rows) - len(visible_rows)
        vi_lines.append(f"- Còn {remaining} ticket khác chưa liệt kê trong câu trả lời này.")
        en_lines.append(f"- There are {remaining} more matching ticket(s) not shown in this reply.")

    return _build_response(
        "\n".join([" ".join(vi_parts), *vi_lines]),
        "\n".join([" ".join(en_parts), *en_lines]),
    )
