"""Execute structured ticket analytics queries with role-aware access control."""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from datetime import date, datetime, time, timedelta
from typing import Optional

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.ticket_analytics import TicketAnalyticsQueryPlan
from app.agent.intents import normalize_confirmation_text
from app.models.schemas import EmployeeORM, RoleEnum, TicketORM
from app.services.ticket_service import (
    TICKET_CATEGORY_ORDER,
    get_ticket_category_key,
)

DEFAULT_CHART_COLORS = (
    "#2563eb",
    "#0f766e",
    "#f59e0b",
    "#dc2626",
    "#7c3aed",
    "#0891b2",
    "#65a30d",
    "#ea580c",
)
TICKET_TYPE_ORDER = ("leave", "missing_checkin")
STATUS_ORDER = ("submitted", "approved", "rejected")

TICKET_TYPE_METADATA = {
    "leave": {
        "chart_label": "Leave",
        "vi_label": "nghỉ phép",
        "en_label": "leave requests",
        "color": "#2563eb",
    },
    "missing_checkin": {
        "chart_label": "Attendance correction",
        "vi_label": "bổ sung chấm công",
        "en_label": "attendance corrections",
        "color": "#f59e0b",
    },
}
TICKET_CATEGORY_METADATA = {
    "leave_paid": {
        "chart_label": "Paid leave",
        "vi_label": "nghỉ phép có lương",
        "en_label": "paid leave",
        "color": "#1d4ed8",
    },
    "leave_unpaid": {
        "chart_label": "Unpaid leave",
        "vi_label": "nghỉ không lương",
        "en_label": "unpaid leave",
        "color": "#0f766e",
    },
    "missing_check_in": {
        "chart_label": "Miss check-in",
        "vi_label": "miss check-in",
        "en_label": "miss check-in",
        "color": "#f59e0b",
    },
    "missing_check_out": {
        "chart_label": "Miss check-out",
        "vi_label": "miss check-out",
        "en_label": "miss check-out",
        "color": "#e11d48",
    },
}
STATUS_METADATA = {
    "submitted": {
        "chart_label": "Submitted",
        "vi_label": "đã gửi",
        "en_label": "submitted",
        "color": "#0284c7",
    },
    "approved": {
        "chart_label": "Approved",
        "vi_label": "đã duyệt",
        "en_label": "approved",
        "color": "#16a34a",
    },
    "rejected": {
        "chart_label": "Rejected",
        "vi_label": "đã từ chối",
        "en_label": "rejected",
        "color": "#dc2626",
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
RELATIVE_PERIOD_MESSAGE_PATTERNS = {
    "today": ("hom nay", "today"),
    "yesterday": ("hom qua", "yesterday"),
    "this_week": ("tuan nay", "this week", "current week"),
    "last_week": ("tuan truoc", "last week", "previous week"),
    "this_month": ("thang nay", "this month", "current month"),
    "last_month": ("thang truoc", "last month", "previous month"),
    "this_quarter": ("quy nay", "this quarter", "current quarter"),
    "last_quarter": ("quy truoc", "last quarter", "previous quarter"),
    "this_year": ("nam nay", "this year", "current year"),
    "last_year": ("nam truoc", "last year", "previous year"),
}
CURRENT_PREVIOUS_RELATIVE_PERIODS = (
    ("today", "yesterday"),
    ("this_week", "last_week"),
    ("this_month", "last_month"),
    ("this_quarter", "last_quarter"),
    ("this_year", "last_year"),
)
STATUS_GROUP_PATTERNS = (
    "trang thai",
    "status",
    "approved",
    "rejected",
    "submitted",
    "da duyet",
    "da tu choi",
    "da gui",
)
DEPARTMENT_GROUP_PATTERNS = (
    "phong ban",
    "department",
    "team",
)
EMPLOYEE_GROUP_PATTERNS = (
    "nhan vien",
    "employee",
    "per employee",
    "by employee",
    "tung nhan vien",
    "moi nhan vien",
    "tung nguoi",
)
TIME_TREND_GROUP_PATTERNS = (
    "theo thang",
    "by month",
    "monthly",
    "trend",
    "xu huong",
    "over time",
    "timeline",
    "time series",
    "theo thoi gian",
)
TYPE_GROUP_PATTERNS = (
    "ticket type",
    "ticket types",
    "by type",
    "theo loai",
    "loai ticket",
)
CATEGORY_GROUP_PATTERNS = (
    "ticket category",
    "ticket categories",
    "request category",
    "request categories",
    "nhom yeu cau",
    "phan bo",
    "distribution",
    "ty le",
    "percentage",
    "group yeu cau",
)
COUNT_ONLY_PATTERNS = (
    "bao nhieu",
    "how many",
    "tong so",
    "so luong",
    "total number",
    "count",
)
VISUAL_REQUEST_PATTERNS = (
    "bieu do",
    "chart",
    "visualize",
    "ve cho toi",
    "ve bieu do",
    "do thi",
)
PIE_CHART_PATTERNS = (
    "pie chart",
    "bieu do tron",
    "pie",
    "donut",
)
BAR_CHART_PATTERNS = (
    "bar chart",
    "column chart",
    "bieu do cot",
    "bar",
    "column",
)
LINE_CHART_PATTERNS = (
    "line chart",
    "bieu do duong",
    "line",
)
LEAVE_TYPE_PATTERNS = (
    "nghi phep",
    "leave request",
    "leave requests",
    "leave",
)
ATTENDANCE_TYPE_PATTERNS = (
    "bo sung cham cong",
    "attendance correction",
    "attendance corrections",
    "missing checkin",
    "missing checkout",
    "check in",
    "check out",
    "checkin",
    "checkout",
    "cham cong",
)


@dataclass(frozen=True)
class AggregatedSeriesItem:
    """A display-ready analytics bucket."""

    key: str
    chart_label: str
    vi_label: str
    en_label: str
    value: int
    color: Optional[str] = None

    def to_chart_dict(self) -> dict[str, object]:
        return {
            "key": self.key,
            "label": self.chart_label,
            "value": self.value,
            "color": self.color or DEFAULT_CHART_COLORS[0],
        }


@dataclass(frozen=True)
class ResolvedTimeWindow:
    """Normalized analytics time window after deterministic resolution."""

    query_date_from: Optional[date]
    query_date_to: Optional[date]
    current_date_from: Optional[date]
    current_date_to: Optional[date]
    previous_date_from: Optional[date] = None
    previous_date_to: Optional[date] = None
    current_vi_label: Optional[str] = None
    current_en_label: Optional[str] = None
    previous_vi_label: Optional[str] = None
    previous_en_label: Optional[str] = None


@dataclass(frozen=True)
class ParsedMessageTimeHints:
    """Relative-time hints parsed deterministically from the raw user message."""

    relative_period: Optional[str] = None
    compare_previous: bool = False


@dataclass(frozen=True)
class ParsedMessageAnalyticsHints:
    """Deterministic analytics hints parsed from the raw user message."""

    relative_period: Optional[str] = None
    compare_previous: bool = False
    group_by: Optional[str] = None
    chart_type: Optional[str] = None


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
        "Bạn chỉ có thể truy vấn analytics ticket của chính mình. Các thống kê theo nhân viên khác, phòng ban hoặc toàn hệ thống cần quyền Admin.",
        "You can only query ticket analytics for yourself. Employee-wide, department-wide, or company-wide analytics require admin access.",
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


def _format_percentage(value: int, total: int) -> str:
    if total <= 0:
        return "0%"

    percentage = (value / total) * 100
    rounded = round(percentage)
    if abs(percentage - rounded) < 0.05:
        return f"{rounded}%"
    return f"{percentage:.1f}%"


def _format_month_label_vi(month_key: str) -> str:
    year, month = month_key.split("-", 1)
    return f"tháng {month}/{year}"


def _format_month_label_en(month_key: str) -> str:
    year_text, month_text = month_key.split("-", 1)
    return f"{MONTH_NAMES_EN[int(month_text)]} {year_text}"


def _contains_phrase(normalized_text: str, phrase: str) -> bool:
    return re.search(rf"(?<!\w){re.escape(phrase)}(?!\w)", normalized_text) is not None


def _contains_any_phrase(normalized_text: str, phrases: tuple[str, ...]) -> bool:
    return any(_contains_phrase(normalized_text, phrase) for phrase in phrases)


def _parse_message_time_hints(message: Optional[str]) -> ParsedMessageTimeHints:
    if not message:
        return ParsedMessageTimeHints()

    normalized_message = normalize_confirmation_text(message)
    if not normalized_message:
        return ParsedMessageTimeHints()

    detected_periods = {
        period
        for period, phrases in RELATIVE_PERIOD_MESSAGE_PATTERNS.items()
        if _contains_any_phrase(normalized_message, phrases)
    }
    if not detected_periods:
        return ParsedMessageTimeHints()

    for current_period, previous_period in CURRENT_PREVIOUS_RELATIVE_PERIODS:
        if current_period in detected_periods and previous_period in detected_periods:
            return ParsedMessageTimeHints(
                relative_period=current_period,
                compare_previous=True,
            )

    resolution_priority = (
        "today",
        "yesterday",
        "this_week",
        "last_week",
        "this_month",
        "last_month",
        "this_quarter",
        "last_quarter",
        "this_year",
        "last_year",
    )
    for period in resolution_priority:
        if period in detected_periods:
            return ParsedMessageTimeHints(relative_period=period)

    return ParsedMessageTimeHints()


def _parse_message_chart_type_hint(normalized_message: str) -> Optional[str]:
    if _contains_any_phrase(normalized_message, PIE_CHART_PATTERNS):
        return "pie"

    if _contains_any_phrase(normalized_message, BAR_CHART_PATTERNS):
        return "bar"

    if _contains_any_phrase(normalized_message, LINE_CHART_PATTERNS):
        return "line"

    return None


def _parse_message_group_by_hint(normalized_message: str) -> Optional[str]:
    if _contains_any_phrase(normalized_message, STATUS_GROUP_PATTERNS):
        return "status"

    if _contains_any_phrase(normalized_message, DEPARTMENT_GROUP_PATTERNS):
        return "department"

    if _contains_any_phrase(normalized_message, EMPLOYEE_GROUP_PATTERNS):
        return "employee"

    if _contains_any_phrase(normalized_message, TIME_TREND_GROUP_PATTERNS):
        return "created_month"

    has_leave_type_context = _contains_any_phrase(normalized_message, LEAVE_TYPE_PATTERNS)
    has_attendance_type_context = _contains_any_phrase(normalized_message, ATTENDANCE_TYPE_PATTERNS)
    if has_leave_type_context and has_attendance_type_context:
        return "ticket_type"

    if _contains_any_phrase(normalized_message, TYPE_GROUP_PATTERNS):
        return "ticket_type"

    if _contains_any_phrase(normalized_message, CATEGORY_GROUP_PATTERNS):
        return "ticket_category"

    requested_chart_type = _parse_message_chart_type_hint(normalized_message)
    if requested_chart_type is not None:
        return "ticket_category"

    if _contains_any_phrase(normalized_message, VISUAL_REQUEST_PATTERNS) and not _contains_any_phrase(
        normalized_message,
        COUNT_ONLY_PATTERNS,
    ):
        return "ticket_category"

    return None


def _parse_message_analytics_hints(message: Optional[str]) -> ParsedMessageAnalyticsHints:
    time_hints = _parse_message_time_hints(message)
    if not message:
        return ParsedMessageAnalyticsHints(
            relative_period=time_hints.relative_period,
            compare_previous=time_hints.compare_previous,
        )

    normalized_message = normalize_confirmation_text(message)
    if not normalized_message:
        return ParsedMessageAnalyticsHints(
            relative_period=time_hints.relative_period,
            compare_previous=time_hints.compare_previous,
        )

    return ParsedMessageAnalyticsHints(
        relative_period=time_hints.relative_period,
        compare_previous=time_hints.compare_previous,
        group_by=_parse_message_group_by_hint(normalized_message),
        chart_type=_parse_message_chart_type_hint(normalized_message),
    )


def _merge_time_hints_from_message(
    plan: TicketAnalyticsQueryPlan,
    user_message: Optional[str],
) -> TicketAnalyticsQueryPlan:
    if plan.relative_period and plan.compare_previous and plan.group_by != "none":
        return plan

    parsed_hints = _parse_message_analytics_hints(user_message)
    if (
        parsed_hints.relative_period is None
        and not parsed_hints.compare_previous
        and parsed_hints.group_by is None
        and parsed_hints.chart_type is None
    ):
        return plan

    updates: dict[str, object] = {}
    if (
        not plan.relative_period
        and not plan.date_from
        and not plan.date_to
        and parsed_hints.relative_period is not None
    ):
        updates["relative_period"] = parsed_hints.relative_period

    if not plan.compare_previous and parsed_hints.compare_previous:
        updates["compare_previous"] = True

    if plan.group_by == "none" and parsed_hints.group_by is not None:
        updates["group_by"] = parsed_hints.group_by

    if (
        plan.chart_type in {"auto", "none"}
        and parsed_hints.chart_type is not None
        and (updates.get("group_by") is not None or plan.group_by != "none")
    ):
        updates["chart_type"] = parsed_hints.chart_type

    if not updates:
        return plan

    return replace(plan, **updates)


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
) -> tuple[date, date, date, date, str]:
    if relative_period == "today":
        current_start = today
        current_end = today
        previous_start = today - timedelta(days=1)
        previous_end = previous_start
        return current_start, current_end, previous_start, previous_end, "day"

    if relative_period == "yesterday":
        current_start = today - timedelta(days=1)
        current_end = current_start
        previous_start = current_start - timedelta(days=1)
        previous_end = previous_start
        return current_start, current_end, previous_start, previous_end, "day"

    if relative_period in {"this_week", "last_week"}:
        current_week_start = today - timedelta(days=today.weekday())
        offset_weeks = 0 if relative_period == "this_week" else -1
        current_start = current_week_start + timedelta(weeks=offset_weeks)
        current_end = current_start + timedelta(days=6)
        previous_start = current_start - timedelta(days=7)
        previous_end = current_start - timedelta(days=1)
        return current_start, current_end, previous_start, previous_end, "week"

    if relative_period in {"this_month", "last_month"}:
        current_month_start = date(today.year, today.month, 1)
        offset_months = 0 if relative_period == "this_month" else -1
        current_start = _shift_month_start(current_month_start, offset_months)
        current_end = _shift_month_start(current_start, 1) - timedelta(days=1)
        previous_start = _shift_month_start(current_start, -1)
        previous_end = current_start - timedelta(days=1)
        return current_start, current_end, previous_start, previous_end, "month"

    if relative_period in {"this_quarter", "last_quarter"}:
        current_quarter_index = (today.month - 1) // 3
        current_quarter_start = date(today.year, current_quarter_index * 3 + 1, 1)
        offset_quarters = 0 if relative_period == "this_quarter" else -1
        current_start = _shift_quarter_start(current_quarter_start, offset_quarters)
        current_end = _shift_quarter_start(current_start, 1) - timedelta(days=1)
        previous_start = _shift_quarter_start(current_start, -1)
        previous_end = current_start - timedelta(days=1)
        return current_start, current_end, previous_start, previous_end, "quarter"

    current_year = today.year if relative_period == "this_year" else today.year - 1
    current_start = date(current_year, 1, 1)
    current_end = date(current_year, 12, 31)
    previous_start = date(current_year - 1, 1, 1)
    previous_end = date(current_year - 1, 12, 31)
    return current_start, current_end, previous_start, previous_end, "year"


def _resolve_time_window(
    plan: TicketAnalyticsQueryPlan,
    *,
    today: date,
) -> tuple[ResolvedTimeWindow, Optional[dict]]:
    if plan.relative_period:
        (
            current_start,
            current_end,
            previous_start,
            previous_end,
            granularity,
        ) = _resolve_relative_period_range(plan.relative_period, today)
        current_vi_label, current_en_label = _build_period_labels(granularity, current_start, current_end)
        previous_vi_label, previous_en_label = _build_period_labels(granularity, previous_start, previous_end)

        return ResolvedTimeWindow(
            query_date_from=previous_start if plan.compare_previous else current_start,
            query_date_to=current_end,
            current_date_from=current_start,
            current_date_to=current_end,
            previous_date_from=previous_start if plan.compare_previous else None,
            previous_date_to=previous_end if plan.compare_previous else None,
            current_vi_label=current_vi_label,
            current_en_label=current_en_label,
            previous_vi_label=previous_vi_label if plan.compare_previous else None,
            previous_en_label=previous_en_label if plan.compare_previous else None,
        ), None

    date_from, date_from_error = _parse_iso_date(plan.date_from)
    if date_from_error:
        return ResolvedTimeWindow(None, None, None, None), date_from_error

    date_to, date_to_error = _parse_iso_date(plan.date_to)
    if date_to_error:
        return ResolvedTimeWindow(None, None, None, None), date_to_error

    if date_from and date_to and date_from > date_to:
        return ResolvedTimeWindow(None, None, None, None), _build_invalid_filter_response(
            "Khoảng ngày không hợp lệ vì `date_from` đang lớn hơn `date_to`.",
            "The date range is invalid because `date_from` is later than `date_to`.",
        )

    if not plan.compare_previous:
        return ResolvedTimeWindow(
            query_date_from=date_from,
            query_date_to=date_to,
            current_date_from=date_from,
            current_date_to=date_to,
        ), None

    if not date_from or not date_to:
        return ResolvedTimeWindow(None, None, None, None), _build_invalid_filter_response(
            "Khi bật so sánh với kỳ trước, bạn cần chỉ rõ đủ `date_from` và `date_to` hoặc dùng `relative_period`.",
            "When previous-period comparison is enabled, you must provide both `date_from` and `date_to` or use `relative_period`.",
        )

    number_of_days = (date_to - date_from).days + 1
    previous_date_to = date_from - timedelta(days=1)
    previous_date_from = previous_date_to - timedelta(days=number_of_days - 1)
    current_vi_label, current_en_label = _build_range_labels(date_from, date_to)
    previous_vi_label, previous_en_label = _build_range_labels(previous_date_from, previous_date_to)

    return ResolvedTimeWindow(
        query_date_from=previous_date_from,
        query_date_to=date_to,
        current_date_from=date_from,
        current_date_to=date_to,
        previous_date_from=previous_date_from,
        previous_date_to=previous_date_to,
        current_vi_label=current_vi_label,
        current_en_label=current_en_label,
        previous_vi_label=previous_vi_label,
        previous_en_label=previous_en_label,
    ), None


async def _resolve_employee_by_name(
    db: AsyncSession,
    employee_name: str,
) -> tuple[Optional[EmployeeORM], Optional[dict]]:
    normalized = employee_name.strip().lower()
    if not normalized:
        return None, None

    exact_matches = (
        await db.execute(
            select(EmployeeORM)
            .where(
                or_(
                    func.lower(EmployeeORM.full_name) == normalized,
                    func.lower(EmployeeORM.employee_code) == normalized,
                )
            )
            .order_by(EmployeeORM.full_name)
        )
    ).scalars().all()

    if len(exact_matches) == 1:
        return exact_matches[0], None

    if len(exact_matches) > 1:
        candidate_names = ", ".join(emp.full_name for emp in exact_matches[:3])
        return None, _build_invalid_filter_response(
            f"Tên nhân viên `{employee_name}` đang khớp với nhiều người: {candidate_names}. Vui lòng chỉ rõ hơn bằng mã nhân viên hoặc tên đầy đủ.",
            f"The employee name `{employee_name}` matches multiple people: {candidate_names}. Please be more specific with an employee code or full name.",
        )

    partial_matches = (
        await db.execute(
            select(EmployeeORM)
            .where(func.lower(EmployeeORM.full_name).like(f"%{normalized}%"))
            .order_by(EmployeeORM.full_name)
        )
    ).scalars().all()

    if len(partial_matches) == 1:
        return partial_matches[0], None

    if not partial_matches:
        return None, _build_invalid_filter_response(
            f"Tôi chưa tìm thấy nhân viên nào khớp với `{employee_name}`.",
            f"I could not find any employee matching `{employee_name}`.",
        )

    candidate_names = ", ".join(emp.full_name for emp in partial_matches[:3])
    return None, _build_invalid_filter_response(
        f"Tên nhân viên `{employee_name}` đang khớp với nhiều người: {candidate_names}. Vui lòng chỉ rõ hơn bằng mã nhân viên hoặc tên đầy đủ.",
        f"The employee name `{employee_name}` matches multiple people: {candidate_names}. Please be more specific with an employee code or full name.",
    )


async def _resolve_target_employee(
    db: AsyncSession,
    plan: TicketAnalyticsQueryPlan,
) -> tuple[Optional[EmployeeORM], Optional[dict]]:
    if plan.employee_id is not None:
        employee = (
            await db.execute(
                select(EmployeeORM).where(EmployeeORM.id == plan.employee_id)
            )
        ).scalar_one_or_none()
        if not employee:
            return None, _build_invalid_filter_response(
                f"Không tìm thấy nhân viên có ID {plan.employee_id}.",
                f"Could not find an employee with ID {plan.employee_id}.",
            )
        return employee, None

    if plan.employee_name:
        return await _resolve_employee_by_name(db, plan.employee_name)

    return None, None


async def _fetch_ticket_rows(
    db: AsyncSession,
    *,
    employee_id: Optional[int],
    department: Optional[str],
    status: Optional[str],
    date_from: Optional[date],
    date_to: Optional[date],
) -> list[tuple[TicketORM, EmployeeORM]]:
    statement = (
        select(TicketORM, EmployeeORM)
        .join(EmployeeORM, EmployeeORM.id == TicketORM.employee_id)
        .order_by(TicketORM.created_at.asc(), TicketORM.id.asc())
    )

    if employee_id is not None:
        statement = statement.where(TicketORM.employee_id == employee_id)

    if department:
        statement = statement.where(func.lower(EmployeeORM.department) == department.strip().lower())

    if status:
        statement = statement.where(TicketORM.status == status)

    if date_from:
        statement = statement.where(
            TicketORM.created_at >= datetime.combine(date_from, time.min)
        )

    if date_to:
        statement = statement.where(
            TicketORM.created_at < datetime.combine(date_to + timedelta(days=1), time.min)
        )

    return (await db.execute(statement)).all()


def _build_group_item(group_by: str, ticket: TicketORM, employee: EmployeeORM) -> AggregatedSeriesItem:
    if group_by == "ticket_type":
        metadata = TICKET_TYPE_METADATA.get(
            ticket.ticket_type,
            {
                "chart_label": ticket.ticket_type,
                "vi_label": ticket.ticket_type,
                "en_label": ticket.ticket_type,
                "color": None,
            },
        )
        return AggregatedSeriesItem(
            key=ticket.ticket_type,
            chart_label=str(metadata["chart_label"]),
            vi_label=str(metadata["vi_label"]),
            en_label=str(metadata["en_label"]),
            value=0,
            color=metadata.get("color"),
        )

    if group_by == "ticket_category":
        category_key = get_ticket_category_key(ticket.ticket_type, ticket.payload)
        metadata = TICKET_CATEGORY_METADATA.get(
            category_key,
            {
                "chart_label": category_key,
                "vi_label": category_key,
                "en_label": category_key,
                "color": None,
            },
        )
        return AggregatedSeriesItem(
            key=category_key,
            chart_label=str(metadata["chart_label"]),
            vi_label=str(metadata["vi_label"]),
            en_label=str(metadata["en_label"]),
            value=0,
            color=metadata.get("color"),
        )

    if group_by == "status":
        metadata = STATUS_METADATA.get(
            ticket.status,
            {
                "chart_label": ticket.status,
                "vi_label": ticket.status,
                "en_label": ticket.status,
                "color": None,
            },
        )
        return AggregatedSeriesItem(
            key=ticket.status,
            chart_label=str(metadata["chart_label"]),
            vi_label=str(metadata["vi_label"]),
            en_label=str(metadata["en_label"]),
            value=0,
            color=metadata.get("color"),
        )

    if group_by == "employee":
        chart_label = employee.full_name
        if employee.employee_code:
            chart_label = f"{employee.full_name} ({employee.employee_code})"
        return AggregatedSeriesItem(
            key=str(employee.id),
            chart_label=chart_label,
            vi_label=employee.full_name,
            en_label=employee.full_name,
            value=0,
        )

    if group_by == "department":
        department = (employee.department or "Unknown").strip() or "Unknown"
        return AggregatedSeriesItem(
            key=department.lower(),
            chart_label=department,
            vi_label=department,
            en_label=department,
            value=0,
        )

    if group_by == "created_month":
        created_at = ticket.created_at or datetime.utcnow()
        month_key = created_at.strftime("%Y-%m")
        return AggregatedSeriesItem(
            key=month_key,
            chart_label=month_key,
            vi_label=_format_month_label_vi(month_key),
            en_label=_format_month_label_en(month_key),
            value=0,
        )

    return AggregatedSeriesItem(
        key="total",
        chart_label="Total",
        vi_label="ticket",
        en_label="tickets",
        value=0,
    )


def _sort_grouped_items(group_by: str, items: list[AggregatedSeriesItem]) -> list[AggregatedSeriesItem]:
    if group_by == "created_month":
        return sorted(items, key=lambda item: item.key)

    if group_by == "ticket_category":
        order_map = {key: index for index, key in enumerate(TICKET_CATEGORY_ORDER)}
        return sorted(items, key=lambda item: order_map.get(item.key, len(order_map)))

    if group_by == "ticket_type":
        order_map = {key: index for index, key in enumerate(TICKET_TYPE_ORDER)}
        return sorted(items, key=lambda item: order_map.get(item.key, len(order_map)))

    if group_by == "status":
        order_map = {key: index for index, key in enumerate(STATUS_ORDER)}
        return sorted(items, key=lambda item: order_map.get(item.key, len(order_map)))

    return sorted(items, key=lambda item: (-item.value, item.chart_label.lower()))


def _limit_grouped_items(
    items: list[AggregatedSeriesItem],
    group_by: str,
    top_n: Optional[int],
) -> list[AggregatedSeriesItem]:
    if top_n is None or group_by == "created_month" or len(items) <= top_n:
        return items

    visible_items = items[:top_n]
    other_value = sum(item.value for item in items[top_n:])
    if other_value <= 0:
        return visible_items

    return visible_items + [
        AggregatedSeriesItem(
            key="others",
            chart_label="Others",
            vi_label="các nhóm còn lại",
            en_label="the remaining groups",
            value=other_value,
            color="#94a3b8",
        )
    ]


def _assign_colors(items: list[AggregatedSeriesItem]) -> list[AggregatedSeriesItem]:
    colored_items: list[AggregatedSeriesItem] = []
    for index, item in enumerate(items):
        colored_items.append(
            AggregatedSeriesItem(
                key=item.key,
                chart_label=item.chart_label,
                vi_label=item.vi_label,
                en_label=item.en_label,
                value=item.value,
                color=item.color or DEFAULT_CHART_COLORS[index % len(DEFAULT_CHART_COLORS)],
            )
        )
    return colored_items


def _aggregate_ticket_rows(
    plan: TicketAnalyticsQueryPlan,
    rows: list[tuple[TicketORM, EmployeeORM]],
) -> list[AggregatedSeriesItem]:
    if plan.group_by == "none":
        return []

    grouped: dict[str, AggregatedSeriesItem] = {}
    for ticket, employee in rows:
        base_item = _build_group_item(plan.group_by, ticket, employee)
        existing = grouped.get(base_item.key)
        if existing is None:
            grouped[base_item.key] = AggregatedSeriesItem(
                key=base_item.key,
                chart_label=base_item.chart_label,
                vi_label=base_item.vi_label,
                en_label=base_item.en_label,
                value=1,
                color=base_item.color,
            )
            continue

        grouped[base_item.key] = AggregatedSeriesItem(
            key=existing.key,
            chart_label=existing.chart_label,
            vi_label=existing.vi_label,
            en_label=existing.en_label,
            value=existing.value + 1,
            color=existing.color,
        )

    sorted_items = _sort_grouped_items(plan.group_by, list(grouped.values()))
    limited_items = _limit_grouped_items(sorted_items, plan.group_by, plan.top_n)
    return _assign_colors(limited_items)


def _get_ticket_created_date(ticket: TicketORM) -> date:
    return (ticket.created_at or datetime.utcnow()).date()


def _build_comparison_period_items(
    rows: list[tuple[TicketORM, EmployeeORM]],
    time_window: ResolvedTimeWindow,
) -> list[AggregatedSeriesItem]:
    if (
        time_window.previous_date_from is None
        or time_window.previous_date_to is None
        or time_window.current_date_from is None
        or time_window.current_date_to is None
    ):
        return []

    previous_count = 0
    current_count = 0
    for ticket, _ in rows:
        created_date = _get_ticket_created_date(ticket)
        if time_window.previous_date_from <= created_date <= time_window.previous_date_to:
            previous_count += 1
        elif time_window.current_date_from <= created_date <= time_window.current_date_to:
            current_count += 1

    return [
        AggregatedSeriesItem(
            key="previous_period",
            chart_label=time_window.previous_en_label or "Previous period",
            vi_label=time_window.previous_vi_label or "kỳ trước",
            en_label=time_window.previous_en_label or "previous period",
            value=previous_count,
            color="#94a3b8",
        ),
        AggregatedSeriesItem(
            key="current_period",
            chart_label=time_window.current_en_label or "Current period",
            vi_label=time_window.current_vi_label or "kỳ này",
            en_label=time_window.current_en_label or "current period",
            value=current_count,
            color="#2563eb",
        ),
    ]


def _resolve_chart_type(
    plan: TicketAnalyticsQueryPlan,
    grouped_items: list[AggregatedSeriesItem],
    group_by: Optional[str] = None,
) -> str:
    effective_group_by = group_by or plan.group_by

    if effective_group_by == "none" or not grouped_items:
        return "none"

    if plan.chart_type != "auto":
        return plan.chart_type

    if effective_group_by == "created_month":
        return "line"

    if effective_group_by in {"employee", "department", "comparison_period"}:
        return "bar"

    return "pie" if len(grouped_items) <= 6 else "bar"


def _build_scope_description(
    *,
    effective_scope: str,
    target_employee: Optional[EmployeeORM],
    requester_role: str,
    department: Optional[str],
    status: Optional[str],
    date_from: Optional[date],
    date_to: Optional[date],
) -> tuple[str, str]:
    if effective_scope == "employee" and target_employee is not None:
        base_vi = f"nhân viên {target_employee.full_name}"
        base_en = f"employee {target_employee.full_name}"
    elif effective_scope == "self":
        if requester_role == RoleEnum.admin.value:
            base_vi = "dữ liệu ticket của bạn"
            base_en = "your ticket data"
        else:
            base_vi = "ticket của bạn"
            base_en = "your tickets"
    else:
        base_vi = "toàn hệ thống"
        base_en = "the whole company"

    filters_vi: list[str] = []
    filters_en: list[str] = []
    if department:
        filters_vi.append(f"phòng {department}")
        filters_en.append(f"department {department}")
    if status:
        status_meta = STATUS_METADATA.get(status)
        filters_vi.append(f"trạng thái {status_meta['vi_label'] if status_meta else status}")
        filters_en.append(f"status {status_meta['en_label'] if status_meta else status}")
    if date_from and date_to:
        filters_vi.append(f"tạo từ {date_from.isoformat()} đến {date_to.isoformat()}")
        filters_en.append(f"created from {date_from.isoformat()} to {date_to.isoformat()}")
    elif date_from:
        filters_vi.append(f"tạo từ {date_from.isoformat()} trở đi")
        filters_en.append(f"created from {date_from.isoformat()} onward")
    elif date_to:
        filters_vi.append(f"tạo đến {date_to.isoformat()}")
        filters_en.append(f"created until {date_to.isoformat()}")

    if not filters_vi:
        return base_vi, base_en

    return (
        f"{base_vi} ({', '.join(filters_vi)})",
        f"{base_en} ({', '.join(filters_en)})",
    )


def _build_top_breakdown_text(
    items: list[AggregatedSeriesItem],
    total: int,
    *,
    language: str,
    limit: int = 3,
) -> str:
    entries: list[str] = []
    for item in items[:limit]:
        label = item.vi_label if language == "vi" else item.en_label
        entries.append(f"{label}: {item.value} ({_format_percentage(item.value, total)})")
    return ", ".join(entries)


def _build_period_comparison_text(items: list[AggregatedSeriesItem]) -> tuple[str, str]:
    if len(items) < 2:
        only_item = items[0]
        return (
            f"Toàn bộ dữ liệu hiện nằm ở {only_item.vi_label} với {only_item.value} ticket.",
            f"All of the current data falls in {only_item.en_label} with {only_item.value} tickets.",
        )

    previous_item = items[-2]
    latest_item = items[-1]
    delta = latest_item.value - previous_item.value

    if delta > 0:
        return (
            f"{latest_item.vi_label} có {latest_item.value} ticket, tăng {delta} so với {previous_item.vi_label}.",
            f"{latest_item.en_label} has {latest_item.value} tickets, up {delta} from {previous_item.en_label}.",
        )

    if delta < 0:
        return (
            f"{latest_item.vi_label} có {latest_item.value} ticket, giảm {abs(delta)} so với {previous_item.vi_label}.",
            f"{latest_item.en_label} has {latest_item.value} tickets, down {abs(delta)} from {previous_item.en_label}.",
        )

    return (
        f"{latest_item.vi_label} đang giữ nguyên {latest_item.value} ticket so với {previous_item.vi_label}.",
        f"{latest_item.en_label} stays flat at {latest_item.value} tickets compared with {previous_item.en_label}.",
    )


def _build_chart_title(group_by: str) -> str:
    if group_by == "comparison_period":
        return "Ticket Comparison"
    if group_by == "ticket_type":
        return "Ticket by Type"
    if group_by == "ticket_category":
        return "Ticket Distribution"
    if group_by == "status":
        return "Ticket by Status"
    if group_by == "employee":
        return "Ticket by Employee"
    if group_by == "department":
        return "Ticket by Department"
    if group_by == "created_month":
        return "Ticket Trend by Month"
    return "Ticket Analytics"


def _build_chart_description(scope_vi: str, scope_en: str) -> str:
    return f"{scope_vi} / {scope_en}"


def _build_chart_call(
    *,
    chart_type: str,
    group_by: str,
    scope_vi: str,
    scope_en: str,
    items: list[AggregatedSeriesItem],
) -> Optional[dict]:
    if chart_type == "none" or not items:
        return None

    chart_call = {
        "type": "chart",
        "chart_type": chart_type,
        "title": _build_chart_title(group_by),
        "description": _build_chart_description(scope_vi, scope_en),
        "series": [item.to_chart_dict() for item in items],
    }

    if chart_type in {"bar", "line"}:
        chart_call["x_axis_label"] = "Group"
        chart_call["y_axis_label"] = "Tickets"
        if group_by == "created_month":
            chart_call["x_axis_label"] = "Month"

    return chart_call


async def run_ticket_analytics_query(
    db: AsyncSession,
    *,
    requester_employee_id: int,
    requester_role: str,
    plan: TicketAnalyticsQueryPlan,
    user_message: Optional[str] = None,
    today: Optional[date] = None,
) -> dict:
    """Execute a validated analytics plan and return a chat-ready response."""
    resolved_today = today or date.today()
    effective_plan = _merge_time_hints_from_message(plan, user_message)
    time_window, time_window_error = _resolve_time_window(effective_plan, today=resolved_today)
    if time_window_error:
        return time_window_error

    target_employee, target_employee_error = await _resolve_target_employee(db, effective_plan)
    if target_employee_error:
        return target_employee_error

    is_admin = requester_role == RoleEnum.admin.value
    access_note_vi: Optional[str] = None
    access_note_en: Optional[str] = None

    if not is_admin and effective_plan.group_by in {"employee", "department"}:
        return _build_denied_response()

    if not is_admin and effective_plan.department:
        return _build_denied_response()

    if not is_admin and target_employee is not None and target_employee.id != requester_employee_id:
        return _build_denied_response()

    if is_admin:
        if target_employee is not None:
            effective_scope = "employee"
            effective_employee_id = target_employee.id
        elif effective_plan.employee_scope == "self":
            effective_scope = "self"
            effective_employee_id = requester_employee_id
        elif effective_plan.employee_scope == "employee":
            return _build_invalid_filter_response(
                "Bạn đang yêu cầu phạm vi một nhân viên cụ thể nhưng chưa chỉ rõ nhân viên nào.",
                "You requested a single-employee scope, but the target employee is missing.",
            )
        else:
            effective_scope = "all"
            effective_employee_id = None
    else:
        effective_scope = "self"
        effective_employee_id = requester_employee_id
        if (
            effective_plan.employee_scope != "self"
            or effective_plan.employee_id is not None
            or effective_plan.employee_name
        ):
            access_note_vi = "Theo quyền hiện tại, tôi đang giới hạn thống kê vào dữ liệu ticket của riêng bạn."
            access_note_en = "Based on your current access, I am limiting the analytics to your own ticket data."

    rows = await _fetch_ticket_rows(
        db,
        employee_id=effective_employee_id,
        department=effective_plan.department if is_admin else None,
        status=effective_plan.status,
        date_from=time_window.query_date_from,
        date_to=time_window.query_date_to,
    )
    total_tickets = len(rows)
    display_group_by = effective_plan.group_by
    if effective_plan.compare_previous and effective_plan.group_by == "none":
        grouped_items = _build_comparison_period_items(rows, time_window)
        display_group_by = "comparison_period"
    else:
        grouped_items = _aggregate_ticket_rows(effective_plan, rows)

    resolved_chart_type = _resolve_chart_type(effective_plan, grouped_items, display_group_by)
    scope_vi, scope_en = _build_scope_description(
        effective_scope=effective_scope,
        target_employee=target_employee,
        requester_role=requester_role,
        department=effective_plan.department if is_admin else None,
        status=effective_plan.status,
        date_from=time_window.query_date_from,
        date_to=time_window.query_date_to,
    )

    vi_parts: list[str] = []
    en_parts: list[str] = []
    if access_note_vi and access_note_en:
        vi_parts.append(access_note_vi)
        en_parts.append(access_note_en)

    if total_tickets == 0:
        vi_parts.append(f"Hiện chưa có ticket nào khớp với phạm vi {scope_vi}.")
        en_parts.append(f"There are no tickets matching the scope {scope_en} right now.")
        return _build_response(" ".join(vi_parts), " ".join(en_parts))

    vi_parts.append(f"Hiện có {total_tickets} ticket trong phạm vi {scope_vi}.")
    en_parts.append(f"There are currently {total_tickets} tickets in the scope {scope_en}.")

    if display_group_by == "comparison_period":
        comparison_vi, comparison_en = _build_period_comparison_text(grouped_items)
        vi_parts.append(comparison_vi)
        en_parts.append(comparison_en)
        if resolved_chart_type != "none":
            vi_parts.append("Biểu đồ bên dưới thể hiện so sánh giữa hai kỳ liền kề.")
            en_parts.append("The chart below shows the comparison between the two adjacent periods.")
        return _build_response(
            " ".join(vi_parts),
            " ".join(en_parts),
            tool_call=_build_chart_call(
                chart_type=resolved_chart_type,
                group_by=display_group_by,
                scope_vi=scope_vi,
                scope_en=scope_en,
                items=grouped_items,
            ),
        )

    if effective_plan.group_by == "none":
        return _build_response(" ".join(vi_parts), " ".join(en_parts))

    if effective_plan.group_by == "created_month":
        month_vi, month_en = _build_period_comparison_text(grouped_items)
        vi_parts.append(month_vi)
        en_parts.append(month_en)
        if resolved_chart_type != "none":
            vi_parts.append("Biểu đồ bên dưới thể hiện xu hướng ticket theo tháng.")
            en_parts.append("The chart below shows the ticket trend by month.")
    else:
        vi_parts.append(
            "Phân bổ nổi bật nhất hiện tại là "
            + _build_top_breakdown_text(grouped_items, total_tickets, language="vi")
            + "."
        )
        en_parts.append(
            "The largest breakdown right now is "
            + _build_top_breakdown_text(grouped_items, total_tickets, language="en")
            + "."
        )
        if resolved_chart_type != "none":
            vi_parts.append("Biểu đồ bên dưới thể hiện toàn bộ phân bổ hiện tại.")
            en_parts.append("The chart below shows the full current distribution.")

    return _build_response(
        " ".join(vi_parts),
        " ".join(en_parts),
        tool_call=_build_chart_call(
            chart_type=resolved_chart_type,
            group_by=display_group_by,
            scope_vi=scope_vi,
            scope_en=scope_en,
            items=grouped_items,
        ),
    )
