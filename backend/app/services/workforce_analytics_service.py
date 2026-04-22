"""Execute structured workforce analytics queries with role-aware access control."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.workforce_analytics import WorkforceAnalyticsQueryPlan
from app.models.schemas import EmployeeORM, RoleEnum, TicketORM, TicketStatusEnum, TicketTypeEnum
from app.services.hr_service import resolve_employee_reference
from app.services.ticket_service import build_leave_date_set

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
class WorkforceSeriesItem:
    """A display-ready workforce analytics bucket."""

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
        "Analytics nhân sự tổng hợp chỉ dành cho Admin. Tài khoản hiện tại chỉ được phép tra cứu dữ liệu của chính mình.",
        "Company-wide workforce analytics are only available to admins. The current account can only access its own data.",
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
    plan: WorkforceAnalyticsQueryPlan,
    *,
    today: date,
) -> tuple[ResolvedTimeWindow, Optional[dict]]:
    if plan.relative_period:
        period_start, period_end, granularity = _resolve_relative_period_range(plan.relative_period, today)
        period_vi_label, period_en_label = _build_period_labels(granularity, period_start, period_end)
        return ResolvedTimeWindow(
            query_date_from=period_start,
            query_date_to=period_end,
            current_date_from=period_start,
            current_date_to=period_end,
            current_vi_label=period_vi_label,
            current_en_label=period_en_label,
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
        current_date_from=date_from,
        current_date_to=date_to,
        current_vi_label=current_vi_label,
        current_en_label=current_en_label,
    ), None


async def _resolve_target_employee(
    db: AsyncSession,
    plan: WorkforceAnalyticsQueryPlan,
) -> tuple[Optional[EmployeeORM], Optional[dict]]:
    employee, vi_error, en_error = await resolve_employee_reference(
        db,
        employee_id=plan.employee_id,
        employee_name=plan.employee_name,
    )
    if vi_error and en_error:
        return None, _build_invalid_filter_response(vi_error, en_error)
    return employee, None


async def _fetch_employees(
    db: AsyncSession,
    *,
    employee_id: Optional[int],
    department: Optional[str],
) -> list[EmployeeORM]:
    statement = select(EmployeeORM).order_by(EmployeeORM.full_name.asc(), EmployeeORM.id.asc())

    if employee_id is not None:
        statement = statement.where(EmployeeORM.id == employee_id)

    if department:
        statement = statement.where(func.lower(EmployeeORM.department) == department.strip().lower())

    return (await db.execute(statement)).scalars().all()


async def _fetch_leave_ticket_rows(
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
        .order_by(TicketORM.created_at.asc(), TicketORM.id.asc())
    )

    if employee_id is not None:
        statement = statement.where(TicketORM.employee_id == employee_id)

    if department:
        statement = statement.where(func.lower(EmployeeORM.department) == department.strip().lower())

    return (await db.execute(statement)).all()


def _resolve_chart_type(plan: WorkforceAnalyticsQueryPlan, items: list[WorkforceSeriesItem]) -> str:
    if plan.group_by == "none" or not items:
        return "none"

    if plan.chart_type != "auto":
        return plan.chart_type

    if plan.group_by in {"employee", "department"}:
        return "bar"

    return "pie"


def _assign_colors(items: list[WorkforceSeriesItem]) -> list[WorkforceSeriesItem]:
    colored_items: list[WorkforceSeriesItem] = []
    for index, item in enumerate(items):
        colored_items.append(
            WorkforceSeriesItem(
                key=item.key,
                chart_label=item.chart_label,
                vi_label=item.vi_label,
                en_label=item.en_label,
                value=item.value,
                color=item.color or DEFAULT_CHART_COLORS[index % len(DEFAULT_CHART_COLORS)],
            )
        )
    return colored_items


def _limit_items(items: list[WorkforceSeriesItem], top_n: Optional[int]) -> list[WorkforceSeriesItem]:
    if top_n is None or len(items) <= top_n:
        return items
    return items[:top_n]


def _build_chart_call(
    *,
    chart_type: str,
    title: str,
    description: str,
    items: list[WorkforceSeriesItem],
) -> Optional[dict]:
    if chart_type == "none" or not items:
        return None

    chart_call: dict[str, object] = {
        "type": "chart",
        "chart_type": chart_type,
        "title": title,
        "description": description,
        "series": [item.to_chart_dict() for item in items],
    }
    if chart_type in {"bar", "line"}:
        chart_call["x_axis_label"] = "Group"
        chart_call["y_axis_label"] = "Value"
    return chart_call


def _build_scope_labels(
    *,
    effective_scope: str,
    target_employee: Optional[EmployeeORM],
    department: Optional[str],
) -> tuple[str, str]:
    if effective_scope == "employee" and target_employee is not None:
        base_vi = f"nhân viên {target_employee.full_name}"
        base_en = f"employee {target_employee.full_name}"
    elif effective_scope == "self":
        base_vi = "bạn"
        base_en = "you"
    else:
        base_vi = "toàn công ty"
        base_en = "the whole company"

    if department:
        return (
            f"{base_vi} (phòng {department})",
            f"{base_en} (department {department})",
        )
    return base_vi, base_en


def _sort_items(items: list[WorkforceSeriesItem]) -> list[WorkforceSeriesItem]:
    return sorted(items, key=lambda item: (-item.value, item.chart_label.lower()))


def _build_top_breakdown_text(
    items: list[WorkforceSeriesItem],
    *,
    language: str,
    limit: int = 3,
    start_index: int = 0,
) -> str:
    entries: list[str] = []
    for item in items[start_index:start_index + limit]:
        label = item.vi_label if language == "vi" else item.en_label
        unit = "ngày" if language == "vi" else "day(s)"
        entries.append(f"{label}: {item.value} {unit}")
    return ", ".join(entries)


def _build_headcount_series(
    employees: list[EmployeeORM],
    group_by: str,
) -> list[WorkforceSeriesItem]:
    if group_by == "none":
        return []

    counts: dict[str, WorkforceSeriesItem] = {}
    for employee in employees:
        if group_by == "employee":
            key = str(employee.id)
            chart_label = employee.full_name
            if employee.employee_code:
                chart_label = f"{employee.full_name} ({employee.employee_code})"
            vi_label = employee.full_name
            en_label = employee.full_name
        else:
            department = (employee.department or "Unknown").strip() or "Unknown"
            key = department.lower()
            chart_label = department
            vi_label = department
            en_label = department

        existing = counts.get(key)
        if existing is None:
            counts[key] = WorkforceSeriesItem(
                key=key,
                chart_label=chart_label,
                vi_label=vi_label,
                en_label=en_label,
                value=1,
            )
        else:
            counts[key] = WorkforceSeriesItem(
                key=existing.key,
                chart_label=existing.chart_label,
                vi_label=existing.vi_label,
                en_label=existing.en_label,
                value=existing.value + 1,
            )

    return _assign_colors(_sort_items(list(counts.values())))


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


def _build_employee_leave_day_sets(
    rows: list[tuple[TicketORM, EmployeeORM]],
    *,
    time_window: ResolvedTimeWindow,
) -> tuple[dict[int, set[date]], dict[int, EmployeeORM]]:
    leave_dates_by_employee: dict[int, set[date]] = {}
    employees_by_id: dict[int, EmployeeORM] = {}

    for ticket, employee in rows:
        leave_dates = build_leave_date_set(
            ticket.payload,
            date_from=time_window.query_date_from,
            date_to=time_window.query_date_to,
        )
        if not leave_dates:
            continue

        employees_by_id[employee.id] = employee
        leave_dates_by_employee.setdefault(employee.id, set()).update(leave_dates)

    return leave_dates_by_employee, employees_by_id


def _build_leave_days_series(
    rows: list[tuple[TicketORM, EmployeeORM]],
    *,
    group_by: str,
    time_window: ResolvedTimeWindow,
) -> list[WorkforceSeriesItem]:
    if group_by == "none":
        return []

    leave_dates_by_employee, employees_by_id = _build_employee_leave_day_sets(
        rows,
        time_window=time_window,
    )
    grouped: dict[str, WorkforceSeriesItem] = {}
    for employee_id, leave_dates in leave_dates_by_employee.items():
        employee = employees_by_id[employee_id]
        leave_days = len(leave_dates)

        if group_by == "employee":
            key = str(employee.id)
            chart_label = employee.full_name
            if employee.employee_code:
                chart_label = f"{employee.full_name} ({employee.employee_code})"
            vi_label = employee.full_name
            en_label = employee.full_name
        else:
            department = (employee.department or "Unknown").strip() or "Unknown"
            key = department.lower()
            chart_label = department
            vi_label = department
            en_label = department

        existing = grouped.get(key)
        if existing is None:
            grouped[key] = WorkforceSeriesItem(
                key=key,
                chart_label=chart_label,
                vi_label=vi_label,
                en_label=en_label,
                value=leave_days,
            )
        else:
            grouped[key] = WorkforceSeriesItem(
                key=existing.key,
                chart_label=existing.chart_label,
                vi_label=existing.vi_label,
                en_label=existing.en_label,
                value=existing.value + leave_days,
            )

    return _assign_colors(_limit_items(_sort_items(list(grouped.values())), None))


def _build_headcount_response(
    plan: WorkforceAnalyticsQueryPlan,
    *,
    employees: list[EmployeeORM],
    scope_vi: str,
    scope_en: str,
) -> dict:
    total_employees = len(employees)
    series = _build_headcount_series(employees, plan.group_by)
    chart_type = _resolve_chart_type(plan, series)

    if plan.group_by == "none":
        return _build_response(
            f"Hiện tại có {total_employees} nhân viên trong phạm vi {scope_vi}.",
            f"There are currently {total_employees} employees in the scope {scope_en}.",
        )

    if not series:
        return _build_response(
            f"Hiện chưa có nhân viên nào trong phạm vi {scope_vi}.",
            f"There are currently no employees in the scope {scope_en}.",
        )

    breakdown_vi = ", ".join(f"{item.vi_label}: {item.value}" for item in series[:3])
    breakdown_en = ", ".join(f"{item.en_label}: {item.value}" for item in series[:3])
    return _build_response(
        f"Hiện tại có {total_employees} nhân viên trong phạm vi {scope_vi}. Phân bổ lớn nhất là {breakdown_vi}.",
        f"There are currently {total_employees} employees in the scope {scope_en}. The largest distribution is {breakdown_en}.",
        tool_call=_build_chart_call(
            chart_type=chart_type,
            title="Employee Count",
            description=f"{scope_vi} / {scope_en}",
            items=series,
        ),
    )


def _build_leave_days_response(
    plan: WorkforceAnalyticsQueryPlan,
    *,
    rows: list[tuple[TicketORM, EmployeeORM]],
    time_window: ResolvedTimeWindow,
    scope_vi: str,
    scope_en: str,
) -> dict:
    group_by = plan.group_by or "employee"
    effective_plan = plan
    if group_by == "none":
        leave_dates_by_employee, _ = _build_employee_leave_day_sets(
            rows,
            time_window=time_window,
        )
        total_leave_days = sum(len(leave_dates) for leave_dates in leave_dates_by_employee.values())
        period_vi = time_window.current_vi_label or "phạm vi hiện tại"
        period_en = time_window.current_en_label or "the current scope"
        return _build_response(
            f"Tổng số ngày nghỉ đã duyệt trong {period_vi} của {scope_vi} là {total_leave_days} ngày.",
            f"The total approved leave days in {period_en} for {scope_en} are {total_leave_days} days.",
        )

    series = _build_leave_days_series(rows, group_by=group_by, time_window=time_window)
    if plan.top_n is not None:
        series = _assign_colors(_limit_items(series, plan.top_n))
    chart_type = _resolve_chart_type(effective_plan, series)

    period_vi = time_window.current_vi_label or "phạm vi hiện tại"
    period_en = time_window.current_en_label or "the current scope"
    if not series:
        return _build_response(
            f"Hiện chưa có dữ liệu nghỉ phép đã duyệt trong {period_vi} cho {scope_vi}.",
            f"There is no approved leave data in {period_en} for {scope_en} yet.",
        )

    top_item = series[0]
    if group_by == "employee":
        vi_text = (
            f"Trong {period_vi}, {top_item.vi_label} đang có số ngày nghỉ đã duyệt cao nhất với {top_item.value} ngày trong phạm vi {scope_vi}."
        )
        en_text = (
            f"In {period_en}, {top_item.en_label} has the highest approved leave total with {top_item.value} days in the scope {scope_en}."
        )
        if len(series) > 1:
            vi_text += " Xếp hạng tiếp theo là " + _build_top_breakdown_text(
                series,
                language="vi",
                start_index=1,
            ) + "."
            en_text += " The next ranking is " + _build_top_breakdown_text(
                series,
                language="en",
                start_index=1,
            ) + "."
        title = "Approved Leave Days by Employee"
    else:
        vi_text = (
            f"Tổng ngày nghỉ đã duyệt trong {period_vi} của {scope_vi} đang phân bổ nhiều nhất ở {top_item.vi_label} với {top_item.value} ngày."
        )
        en_text = (
            f"The approved leave days in {period_en} for {scope_en} are currently concentrated most in {top_item.en_label} with {top_item.value} days."
        )
        if len(series) > 1:
            vi_text += " Phân bổ tiếp theo là " + _build_top_breakdown_text(
                series,
                language="vi",
                start_index=1,
            ) + "."
            en_text += " The next distribution is " + _build_top_breakdown_text(
                series,
                language="en",
                start_index=1,
            ) + "."
        title = "Approved Leave Days by Department"

    return _build_response(
        vi_text,
        en_text,
        tool_call=_build_chart_call(
            chart_type=chart_type,
            title=title,
            description=f"{scope_vi} / {scope_en}",
            items=series,
        ),
    )


async def run_workforce_analytics_query(
    db: AsyncSession,
    *,
    requester_employee_id: int,
    requester_role: str,
    plan: WorkforceAnalyticsQueryPlan,
    today: Optional[date] = None,
) -> dict:
    """Execute a validated workforce analytics plan and return a chat-ready response."""
    resolved_today = today or date.today()
    time_window, time_window_error = _resolve_time_window(plan, today=resolved_today)
    if time_window_error:
        return time_window_error

    target_employee, target_employee_error = await _resolve_target_employee(db, plan)
    if target_employee_error:
        return target_employee_error

    is_admin = requester_role == RoleEnum.admin.value
    if not is_admin:
        if plan.metric == "employee_count":
            return _build_denied_response()
        if plan.group_by in {"employee", "department"}:
            return _build_denied_response()
        if plan.department:
            return _build_denied_response()
        if target_employee is not None and target_employee.id != requester_employee_id:
            return _build_denied_response()

    if is_admin:
        if target_employee is not None:
            effective_scope = "employee"
            effective_employee_id = target_employee.id
        elif plan.employee_scope == "self":
            effective_scope = "self"
            effective_employee_id = requester_employee_id
        elif plan.employee_scope == "employee":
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

    scope_vi, scope_en = _build_scope_labels(
        effective_scope=effective_scope,
        target_employee=target_employee,
        department=plan.department if is_admin else None,
    )

    if plan.metric == "employee_count":
        employees = await _fetch_employees(
            db,
            employee_id=effective_employee_id,
            department=plan.department if is_admin else None,
        )
        return _build_headcount_response(
            plan,
            employees=employees,
            scope_vi=scope_vi,
            scope_en=scope_en,
        )

    effective_status = plan.status or TicketStatusEnum.approved.value
    leave_rows = await _fetch_leave_ticket_rows(
        db,
        employee_id=effective_employee_id,
        department=plan.department if is_admin else None,
        status=effective_status,
    )
    return _build_leave_days_response(
        plan,
        rows=leave_rows,
        time_window=time_window,
        scope_vi=scope_vi,
        scope_en=scope_en,
    )
