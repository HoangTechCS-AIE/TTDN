"""Execute leave-insight queries such as leave comparison and reason summaries."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.intents import normalize_confirmation_text
from app.agent.leave_insights import LeaveInsightsQueryPlan
from app.agent.ticket_workflows import (
    LEAVE_REASON_CATEGORY_ANNUAL,
    LEAVE_REASON_CATEGORY_MEDICAL,
    LEAVE_REASON_CATEGORY_PREGNANCY,
    LEAVE_REASON_CATEGORY_UNSPECIFIED,
    resolve_leave_reason,
)
from app.agent.workforce_analytics import WorkforceAnalyticsQueryPlan
from app.models.schemas import EmployeeORM, RoleEnum, TicketORM, TicketStatusEnum, TicketTypeEnum
from app.services.hr_service import resolve_employee_reference
from app.services.ticket_service import build_leave_date_set, parse_leave_interval
from app.services.workforce_analytics_service import run_workforce_analytics_query

STATUS_LABELS = {
    TicketStatusEnum.submitted.value: {
        "vi": "đã gửi",
        "en": "submitted",
    },
    TicketStatusEnum.approved.value: {
        "vi": "đã duyệt",
        "en": "approved",
    },
    TicketStatusEnum.rejected.value: {
        "vi": "bị từ chối",
        "en": "rejected",
    },
}
LEAVE_REASON_CATEGORY_LABELS = {
    LEAVE_REASON_CATEGORY_ANNUAL: {
        "vi": "nghỉ cá nhân hoặc phép năm thông thường",
        "en": "personal or standard annual leave",
    },
    LEAVE_REASON_CATEGORY_MEDICAL: {
        "vi": "lý do sức khỏe hoặc khám chữa bệnh",
        "en": "medical or health-related reasons",
    },
    LEAVE_REASON_CATEGORY_PREGNANCY: {
        "vi": "lý do thai kỳ hoặc thai sản",
        "en": "pregnancy- or maternity-related reasons",
    },
    LEAVE_REASON_CATEGORY_UNSPECIFIED: {
        "vi": "lý do vắng mặt chưa mô tả rõ",
        "en": "absence reasons that were not described clearly",
    },
}
MONTH_NAMES_EN = (
    "",
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)


@dataclass(frozen=True)
class ResolvedTimeWindow:
    """Normalized leave-insight time window after deterministic resolution."""

    query_date_from: Optional[date]
    query_date_to: Optional[date]
    current_vi_label: Optional[str] = None
    current_en_label: Optional[str] = None


def _render_bilingual_message(vietnamese: str, english: str) -> str:
    return f"Tiếng Việt\n{vietnamese}\n\nEnglish\n{english}"


def _build_response(
    vietnamese: str,
    english: str,
    tool_call: Optional[dict] = None,
) -> dict:
    return {
        "response": _render_bilingual_message(vietnamese, english),
        "tool_call": tool_call,
    }


def _build_denied_response() -> dict:
    return _build_response(
        "Phân tích chuyên sâu về nghỉ phép chỉ dành cho Admin. Tài khoản hiện tại không được phép xem dữ liệu này.",
        "Deep leave insights are only available to admins. The current account is not allowed to access this data.",
    )


def _build_invalid_filter_response(vietnamese: str, english: str) -> dict:
    return _build_response(vietnamese, english)


def _parse_iso_date(value: Optional[str]) -> tuple[Optional[date], Optional[dict]]:
    if not value:
        return None, None

    try:
        return date.fromisoformat(value), None
    except ValueError:
        return None, _build_invalid_filter_response(
            f"Giá trị ngày `{value}` không hợp lệ. Vui lòng dùng định dạng YYYY-MM-DD.",
            f"The date value `{value}` is invalid. Please use the YYYY-MM-DD format.",
        )


def _format_month_label_vi(month_key: str) -> str:
    year, month = month_key.split("-", 1)
    return f"tháng {month}/{year}"


def _format_month_label_en(month_key: str) -> str:
    year_text, month_text = month_key.split("-", 1)
    return f"{MONTH_NAMES_EN[int(month_text)]} {year_text}"


def _shift_month_start(month_start: date, delta_months: int) -> date:
    absolute_month = month_start.year * 12 + (month_start.month - 1) + delta_months
    target_year = absolute_month // 12
    target_month = absolute_month % 12 + 1
    return date(target_year, target_month, 1)


def _shift_quarter_start(quarter_start: date, delta_quarters: int) -> date:
    return _shift_month_start(quarter_start, delta_quarters * 3)


def _build_range_labels(date_from: date, date_to: date) -> tuple[str, str]:
    if date_from == date_to:
        iso_date = date_from.isoformat()
        return iso_date, iso_date

    return (
        f"{date_from.isoformat()} đến {date_to.isoformat()}",
        f"{date_from.isoformat()} to {date_to.isoformat()}",
    )


def _build_period_labels(granularity: str, period_start: date, period_end: date) -> tuple[str, str]:
    if granularity == "day":
        return period_start.isoformat(), period_start.isoformat()

    if granularity == "week":
        return (
            f"tuần {period_start.isoformat()} đến {period_end.isoformat()}",
            f"week {period_start.isoformat()} to {period_end.isoformat()}",
        )

    if granularity == "month":
        month_key = period_start.strftime("%Y-%m")
        return _format_month_label_vi(month_key), _format_month_label_en(month_key)

    if granularity == "quarter":
        quarter = ((period_start.month - 1) // 3) + 1
        return f"quý {quarter}/{period_start.year}", f"Q{quarter} {period_start.year}"

    if granularity == "year":
        year_text = str(period_start.year)
        return f"năm {year_text}", year_text

    return _build_range_labels(period_start, period_end)


def _resolve_relative_period_range(
    relative_period: str,
    today: date,
) -> tuple[date, date, str]:
    if relative_period == "today":
        return today, today, "day"

    if relative_period == "yesterday":
        yesterday = today - timedelta(days=1)
        return yesterday, yesterday, "day"

    if relative_period in {"this_week", "last_week"}:
        current_week_start = today - timedelta(days=today.weekday())
        offset_weeks = 0 if relative_period == "this_week" else -1
        period_start = current_week_start + timedelta(weeks=offset_weeks)
        return period_start, period_start + timedelta(days=6), "week"

    if relative_period in {"this_month", "last_month"}:
        current_month_start = date(today.year, today.month, 1)
        offset_months = 0 if relative_period == "this_month" else -1
        period_start = _shift_month_start(current_month_start, offset_months)
        return period_start, _shift_month_start(period_start, 1) - timedelta(days=1), "month"

    if relative_period in {"this_quarter", "last_quarter"}:
        current_quarter_index = (today.month - 1) // 3
        current_quarter_start = date(today.year, current_quarter_index * 3 + 1, 1)
        offset_quarters = 0 if relative_period == "this_quarter" else -1
        period_start = _shift_quarter_start(current_quarter_start, offset_quarters)
        return period_start, _shift_quarter_start(period_start, 1) - timedelta(days=1), "quarter"

    current_year = today.year if relative_period == "this_year" else today.year - 1
    return date(current_year, 1, 1), date(current_year, 12, 31), "year"


def _resolve_time_window(
    plan: LeaveInsightsQueryPlan,
    *,
    today: date,
) -> tuple[ResolvedTimeWindow, Optional[dict]]:
    if plan.relative_period:
        period_start, period_end, granularity = _resolve_relative_period_range(plan.relative_period, today)
        period_vi_label, period_en_label = _build_period_labels(granularity, period_start, period_end)
        return ResolvedTimeWindow(
            query_date_from=period_start,
            query_date_to=period_end,
            current_vi_label=period_vi_label,
            current_en_label=period_en_label,
        ), None

    date_from, date_from_error = _parse_iso_date(plan.date_from)
    if date_from_error:
        return ResolvedTimeWindow(None, None), date_from_error

    date_to, date_to_error = _parse_iso_date(plan.date_to)
    if date_to_error:
        return ResolvedTimeWindow(None, None), date_to_error

    if date_from and date_to and date_from > date_to:
        return ResolvedTimeWindow(None, None), _build_invalid_filter_response(
            "Khoảng ngày không hợp lệ vì `date_from` đang lớn hơn `date_to`.",
            "The date range is invalid because `date_from` is later than `date_to`.",
        )

    current_vi_label: Optional[str] = None
    current_en_label: Optional[str] = None
    if date_from and date_to:
        current_vi_label, current_en_label = _build_range_labels(date_from, date_to)
    elif date_from:
        current_vi_label = f"từ {date_from.isoformat()}"
        current_en_label = f"from {date_from.isoformat()}"
    elif date_to:
        current_vi_label = f"đến {date_to.isoformat()}"
        current_en_label = f"until {date_to.isoformat()}"

    return ResolvedTimeWindow(
        query_date_from=date_from,
        query_date_to=date_to,
        current_vi_label=current_vi_label,
        current_en_label=current_en_label,
    ), None


async def _resolve_target_employee(
    db: AsyncSession,
    plan: LeaveInsightsQueryPlan,
) -> tuple[Optional[EmployeeORM], Optional[dict]]:
    employee, vi_error, en_error = await resolve_employee_reference(
        db,
        employee_id=plan.employee_id,
        employee_name=plan.employee_name,
    )
    if vi_error and en_error:
        return None, _build_invalid_filter_response(vi_error, en_error)
    return employee, None


async def _fetch_leave_rows(
    db: AsyncSession,
    *,
    employee_id: Optional[int],
    department: Optional[str],
    status: str,
) -> list[tuple[TicketORM, EmployeeORM]]:
    statement = (
        select(TicketORM, EmployeeORM)
        .join(EmployeeORM, EmployeeORM.id == TicketORM.employee_id)
        .where(TicketORM.ticket_type == TicketTypeEnum.leave.value)
        .where(TicketORM.status == status)
        .order_by(TicketORM.created_at.desc(), TicketORM.id.desc())
    )

    if employee_id is not None:
        statement = statement.where(TicketORM.employee_id == employee_id)

    if department:
        statement = statement.where(func.lower(EmployeeORM.department) == department.strip().lower())

    return (await db.execute(statement)).all()


def _parse_leave_interval(ticket: TicketORM) -> Optional[tuple[date, date]]:
    return parse_leave_interval(ticket.payload)


def _calculate_leave_days_within_window(
    ticket: TicketORM,
    time_window: ResolvedTimeWindow,
) -> int:
    return len(
        build_leave_date_set(
            ticket.payload,
            date_from=time_window.query_date_from,
            date_to=time_window.query_date_to,
        )
    )


def _extract_reason(ticket: TicketORM) -> str:
    payload = ticket.payload or {}
    reason = payload.get("reason")
    if isinstance(reason, str):
        normalized_reason = reason.strip()
        if normalized_reason:
            return normalized_reason
    return "Không nêu rõ lý do"


def _extract_reason_key(reason: str) -> str:
    normalized = normalize_confirmation_text(reason)
    if normalized:
        return normalized
    return reason.strip().lower()


def _format_interval(interval: Optional[tuple[date, date]]) -> str:
    if interval is None:
        return "không rõ khoảng ngày"

    start_date, end_date = interval
    if start_date == end_date:
        return start_date.isoformat()
    return f"{start_date.isoformat()} đến {end_date.isoformat()}"


def _format_interval_en(interval: Optional[tuple[date, date]]) -> str:
    if interval is None:
        return "an unknown date range"

    start_date, end_date = interval
    if start_date == end_date:
        return start_date.isoformat()
    return f"{start_date.isoformat()} to {end_date.isoformat()}"


def _merge_leave_dates_into_intervals(leave_dates: set[date]) -> list[tuple[date, date]]:
    if not leave_dates:
        return []

    sorted_dates = sorted(leave_dates)
    intervals: list[tuple[date, date]] = []
    interval_start = sorted_dates[0]
    interval_end = sorted_dates[0]

    for current_date in sorted_dates[1:]:
        if current_date == interval_end + timedelta(days=1):
            interval_end = current_date
            continue

        intervals.append((interval_start, interval_end))
        interval_start = current_date
        interval_end = current_date

    intervals.append((interval_start, interval_end))
    return intervals


def _format_interval_list(intervals: list[tuple[date, date]], *, language: str, limit: int = 3) -> str:
    formatter = _format_interval if language == "vi" else _format_interval_en
    return "; ".join(formatter(interval) for interval in intervals[:limit])


def _descending_datetime_sort_key(value: object) -> tuple[int, int, int, int, int, int, int]:
    normalized = value if isinstance(value, datetime) else datetime.min
    return (
        -normalized.year,
        -normalized.month,
        -normalized.day,
        -normalized.hour,
        -normalized.minute,
        -normalized.second,
        -normalized.microsecond,
    )


def _build_reason_summary_response(
    *,
    target_employee: EmployeeORM,
    rows: list[tuple[TicketORM, EmployeeORM]],
    time_window: ResolvedTimeWindow,
    status: str,
) -> dict:
    relevant_entries: list[dict[str, object]] = []
    reason_groups: dict[str, dict[str, object]] = {}
    category_date_sets: dict[str, set[date]] = {}
    total_unique_leave_dates: set[date] = set()

    for ticket, _employee in rows:
        leave_dates = build_leave_date_set(
            ticket.payload,
            date_from=time_window.query_date_from,
            date_to=time_window.query_date_to,
        )
        if not leave_dates:
            continue

        leave_days = len(leave_dates)
        reason = _extract_reason(ticket)
        interval = _parse_leave_interval(ticket)
        created_at = ticket.created_at or datetime.min
        category = resolve_leave_reason("", reason).category
        relevant_entries.append(
            {
                "reason": reason,
                "interval": interval,
                "leave_days": leave_days,
                "created_at": created_at,
                "category": category,
            }
        )

        total_unique_leave_dates.update(leave_dates)
        category_date_sets.setdefault(category, set()).update(leave_dates)

        reason_key = _extract_reason_key(reason)
        existing = reason_groups.get(reason_key)
        if existing is None:
            reason_groups[reason_key] = {
                "label": reason,
                "ticket_count": 1,
                "leave_dates": set(leave_dates),
                "latest_created_at": created_at,
                "latest_interval": interval,
            }
            continue

        existing["ticket_count"] = int(existing["ticket_count"]) + 1
        existing["leave_dates"].update(leave_dates)
        if created_at >= existing["latest_created_at"]:
            existing["latest_created_at"] = created_at
            existing["latest_interval"] = interval

    period_vi = time_window.current_vi_label or "toàn bộ thời gian đã có dữ liệu"
    period_en = time_window.current_en_label or "the full available time range"
    status_meta = STATUS_LABELS.get(
        status,
        {
            "vi": status,
            "en": status,
        },
    )

    if not relevant_entries:
        return _build_response(
            f"Hiện chưa có dữ liệu lý do nghỉ {status_meta['vi']} nào khớp với phạm vi {period_vi} của {target_employee.full_name}.",
            f"There is no {status_meta['en']} leave-reason data matching {period_en} for {target_employee.full_name} yet.",
        )

    total_tickets = len(relevant_entries)
    total_request_days = sum(int(entry["leave_days"]) for entry in relevant_entries)
    total_leave_days = len(total_unique_leave_dates)
    merged_intervals = _merge_leave_dates_into_intervals(total_unique_leave_dates)
    merged_intervals_vi = _format_interval_list(merged_intervals, language="vi")
    merged_intervals_en = _format_interval_list(merged_intervals, language="en")

    reason_groups_with_days = [
        {
            **group,
            "leave_days": len(group["leave_dates"]),
        }
        for group in reason_groups.values()
    ]
    sorted_reason_groups = sorted(
        reason_groups_with_days,
        key=lambda item: (
            -int(item["leave_days"]),
            -int(item["ticket_count"]),
            _descending_datetime_sort_key(item["latest_created_at"]),
            str(item["label"]).lower(),
        ),
    )
    sorted_reason_groups_by_count = sorted(
        reason_groups_with_days,
        key=lambda item: (
            -int(item["ticket_count"]),
            -int(item["leave_days"]),
            _descending_datetime_sort_key(item["latest_created_at"]),
            str(item["label"]).lower(),
        ),
    )
    sorted_entries = sorted(
        relevant_entries,
        key=lambda item: (
            item["created_at"] if isinstance(item["created_at"], datetime) else datetime.min,
            str(item["reason"]).lower(),
        ),
        reverse=True,
    )
    sorted_categories = sorted(
        (
            (category_key, len(leave_dates))
            for category_key, leave_dates in category_date_sets.items()
        ),
        key=lambda item: (-item[1], item[0]),
    )

    top_reason_by_days = sorted_reason_groups[0]
    top_reason_by_count = sorted_reason_groups_by_count[0]

    vi_parts = [
        (
            f"Trong {period_vi}, {target_employee.full_name} có {total_tickets} đơn nghỉ {status_meta['vi']}, "
            f"tương ứng {total_leave_days} ngày nghỉ thực tế sau khi gộp các ngày trùng nhau."
        )
    ]
    en_parts = [
        (
            f"In {period_en}, {target_employee.full_name} has {total_tickets} {status_meta['en']} leave request(s), "
            f"covering {total_leave_days} actual leave day(s) after merging overlapping dates."
        )
    ]

    if total_request_days > total_leave_days:
        vi_parts.append(
            f"Các đơn nghỉ bị chồng lấn khá nhiều, nên nếu cộng riêng từng đơn thì là {total_request_days} ngày, "
            f"nhưng số ngày nghỉ thực tế chỉ là {total_leave_days} ngày."
        )
        en_parts.append(
            f"These leave requests overlap heavily, so counting each request separately gives {total_request_days} days, "
            f"while the actual leave coverage is only {total_leave_days} days."
        )

    if merged_intervals_vi and merged_intervals_en:
        vi_parts.append(f"Các ngày nghỉ thực tế rơi vào: {merged_intervals_vi}.")
        en_parts.append(f"The actual leave dates fall within: {merged_intervals_en}.")

    mentioned_reason_labels: set[str] = set()
    if int(top_reason_by_count["ticket_count"]) > 1:
        vi_parts.append(
            f"Lý do lặp lại nhiều nhất theo số đơn là \"{top_reason_by_count['label']}\" "
            f"({top_reason_by_count['ticket_count']} đơn, {top_reason_by_count['leave_days']} ngày sau khi gộp)."
        )
        en_parts.append(
            f"The most frequent reason by request count is \"{top_reason_by_count['label']}\" "
            f"({top_reason_by_count['ticket_count']} request(s), {top_reason_by_count['leave_days']} merged day(s))."
        )
        mentioned_reason_labels.add(str(top_reason_by_count["label"]))
    else:
        vi_parts.append(
            "Các lý do nghỉ khá phân tán, chưa có lý do nào lặp lại vượt trội theo số đơn."
        )
        en_parts.append(
            "The leave reasons are fairly spread out, with no single reason repeating significantly by request count."
        )

    if str(top_reason_by_days["label"]) not in mentioned_reason_labels:
        vi_parts.append(
            f"Lý do chiếm nhiều ngày nghỉ nhất là \"{top_reason_by_days['label']}\" "
            f"({top_reason_by_days['ticket_count']} đơn, {top_reason_by_days['leave_days']} ngày)."
        )
        en_parts.append(
            f"The reason covering the most leave days is \"{top_reason_by_days['label']}\" "
            f"({top_reason_by_days['ticket_count']} request(s), {top_reason_by_days['leave_days']} day(s))."
        )
        mentioned_reason_labels.add(str(top_reason_by_days["label"]))

    other_reason_groups = [
        group
        for group in sorted_reason_groups
        if str(group["label"]) not in mentioned_reason_labels
    ]
    if other_reason_groups:
        other_reason_breakdown_vi = ", ".join(
            f"\"{group['label']}\" ({group['ticket_count']} đơn, {group['leave_days']} ngày)"
            for group in other_reason_groups[:2]
        )
        other_reason_breakdown_en = ", ".join(
            f"\"{group['label']}\" ({group['ticket_count']} request(s), {group['leave_days']} day(s))"
            for group in other_reason_groups[:2]
        )
        vi_parts.append(f"Các lý do nổi bật khác gồm {other_reason_breakdown_vi}.")
        en_parts.append(f"Other notable reasons include {other_reason_breakdown_en}.")

    if sorted_categories:
        top_category_key, top_category_days = sorted_categories[0]
        top_category_meta = LEAVE_REASON_CATEGORY_LABELS.get(
            top_category_key,
            {
                "vi": top_category_key,
                "en": top_category_key,
            },
        )
        if top_category_days > 0 and top_category_key != LEAVE_REASON_CATEGORY_ANNUAL:
            vi_parts.append(
                f"Nhìn ở mức độ khái quát, nhóm lý do chiếm nhiều ngày nghỉ nhất là {top_category_meta['vi']}."
            )
            en_parts.append(
                f"At a higher level, the category taking the most leave days is {top_category_meta['en']}."
            )

    return _build_response(" ".join(vi_parts), " ".join(en_parts))


async def run_leave_insights_query(
    db: AsyncSession,
    *,
    requester_employee_id: int,
    requester_role: str,
    plan: LeaveInsightsQueryPlan,
    today: Optional[date] = None,
) -> dict:
    """Execute a validated leave-insights plan and return a chat-ready response."""
    if requester_role != RoleEnum.admin.value:
        return _build_denied_response()

    if plan.analysis_type == "comparison_chart":
        workforce_plan = WorkforceAnalyticsQueryPlan(
            metric="leave_days",
            group_by="employee",
            chart_type=plan.chart_type,
            employee_scope=plan.employee_scope,
            employee_id=plan.employee_id,
            employee_name=plan.employee_name,
            department=plan.department,
            status=plan.status,
            date_from=plan.date_from,
            date_to=plan.date_to,
            relative_period=plan.relative_period,
            compare_previous=False,
            top_n=plan.top_n,
        )
        return await run_workforce_analytics_query(
            db,
            requester_employee_id=requester_employee_id,
            requester_role=requester_role,
            plan=workforce_plan,
            today=today,
        )

    resolved_today = today or date.today()
    time_window, time_window_error = _resolve_time_window(plan, today=resolved_today)
    if time_window_error:
        return time_window_error

    target_employee, target_employee_error = await _resolve_target_employee(db, plan)
    if target_employee_error:
        return target_employee_error

    if target_employee is None:
        return _build_invalid_filter_response(
            "Bạn đang yêu cầu phân tích lý do nghỉ của một nhân viên cụ thể nhưng chưa nêu rõ người cần xem.",
            "You requested a leave-reason summary for a specific employee, but the target employee is missing.",
        )

    effective_status = plan.status or TicketStatusEnum.approved.value
    rows = await _fetch_leave_rows(
        db,
        employee_id=target_employee.id,
        department=plan.department,
        status=effective_status,
    )
    return _build_reason_summary_response(
        target_employee=target_employee,
        rows=rows,
        time_window=time_window,
        status=effective_status,
    )
