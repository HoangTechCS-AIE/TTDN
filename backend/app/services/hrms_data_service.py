"""Flexible HRMS schema and data query helpers for the chat agent."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Iterable, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.hrms_data_query import HRMSDataQueryPlan
from app.agent.intents import normalize_confirmation_text
from app.models.schemas import (
    AttendanceORM,
    ChatMessageORM,
    ChatSessionORM,
    EmployeeORM,
    LeaveBalanceORM,
    RoleEnum,
    TicketORM,
    TicketStatusEnum,
    TicketTypeEnum,
)
from app.services.hr_service import resolve_employee_reference
from app.services.ticket_service import build_leave_date_set, normalize_leave_type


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
TABLE_MODELS = {
    "employees": EmployeeORM,
    "attendance": AttendanceORM,
    "leave_balance": LeaveBalanceORM,
    "tickets": TicketORM,
    "chat_sessions": ChatSessionORM,
    "chat_messages": ChatMessageORM,
}
TABLE_DESCRIPTIONS = {
    "employees": "Danh mục nhân viên gốc: mã nhân viên, tên, phòng ban, chức vụ, cấp bậc, lương cơ bản và role hệ thống.",
    "attendance": "Dữ liệu chấm công theo ngày, dùng để biết có check-in/check-out hay bị thiếu công.",
    "leave_balance": "Số dư nghỉ phép theo năm của từng nhân viên. `used_days` là số ngày phép đã dùng; `remaining_days` không lưu sẵn mà tính bằng total_days - used_days.",
    "tickets": "Ticket nghiệp vụ. Với nghỉ phép thì `ticket_type='leave'`, trạng thái ở `status`, còn ngày nghỉ/loại nghỉ/lý do nằm trong `payload`.",
    "chat_sessions": "Phiên hội thoại giữa người dùng và chatbot.",
    "chat_messages": "Từng tin nhắn trong một phiên chat.",
}
COLUMN_DESCRIPTIONS = {
    ("employees", "id"): "Khóa chính nội bộ của nhân viên.",
    ("employees", "employee_code"): "Mã nhân viên dùng để đăng nhập và tham chiếu trong hệ thống.",
    ("employees", "full_name"): "Họ tên đầy đủ của nhân viên.",
    ("employees", "department"): "Phòng ban của nhân viên.",
    ("employees", "position"): "Chức vụ công việc.",
    ("employees", "level"): "Cấp bậc/seniority.",
    ("employees", "base_salary"): "Lương cơ bản, dữ liệu nhạy cảm.",
    ("employees", "role"): "Quyền hệ thống, hiện có `employee` hoặc `admin`.",
    ("employees", "created_at"): "Thời điểm tạo bản ghi nhân viên.",
    ("attendance", "id"): "Khóa chính nội bộ của chấm công.",
    ("attendance", "employee_id"): "Khóa ngoại trỏ tới nhân viên.",
    ("attendance", "date"): "Ngày chấm công.",
    ("attendance", "check_in"): "Giờ vào, có thể null nếu bị thiếu check-in.",
    ("attendance", "check_out"): "Giờ ra, có thể null nếu bị thiếu check-out.",
    ("leave_balance", "id"): "Khóa chính nội bộ của số dư phép.",
    ("leave_balance", "employee_id"): "Khóa ngoại trỏ tới nhân viên.",
    ("leave_balance", "year"): "Năm áp dụng của quỹ phép.",
    ("leave_balance", "total_days"): "Tổng số ngày phép được cấp trong năm.",
    ("leave_balance", "used_days"): "Số ngày phép đã dùng trong năm. Nếu `used_days > 0` thì nhân viên đã nghỉ ít nhất một ngày.",
    ("tickets", "id"): "Khóa chính nội bộ của ticket.",
    ("tickets", "employee_id"): "Khóa ngoại trỏ tới nhân viên tạo ticket.",
    ("tickets", "ticket_type"): "Loại ticket. Hiện hỗ trợ `leave` và `missing_checkin`.",
    ("tickets", "status"): "Trạng thái ticket: `submitted`, `approved`, `rejected`.",
    ("tickets", "payload"): "JSON nghiệp vụ. Với nghỉ phép chứa `date_from`, `date_to`, `leave_type`, `reason`.",
    ("tickets", "created_at"): "Thời điểm ticket được tạo.",
    ("chat_sessions", "id"): "Mã phiên chat.",
    ("chat_sessions", "employee_id"): "Người sở hữu phiên chat.",
    ("chat_sessions", "title"): "Tiêu đề ngắn của phiên chat.",
    ("chat_sessions", "created_at"): "Thời điểm tạo phiên chat.",
    ("chat_sessions", "updated_at"): "Thời điểm phiên chat được cập nhật gần nhất.",
    ("chat_messages", "id"): "Khóa chính nội bộ của tin nhắn chat.",
    ("chat_messages", "session_id"): "Phiên chat chứa tin nhắn.",
    ("chat_messages", "role"): "Vai trò người gửi: user hoặc assistant.",
    ("chat_messages", "content"): "Nội dung tin nhắn.",
    ("chat_messages", "created_at"): "Thời điểm tạo tin nhắn.",
}
BUSINESS_MAPPINGS = (
    {
        "keywords": (
            "nghi roi",
            "da nghi",
            "nghi phep roi",
            "taken leave",
            "already on leave",
            "already took leave",
        ),
        "vi": "Nếu muốn biết nhân viên đã nghỉ rồi hay chưa ở mức tổng quan năm hiện tại, ưu tiên xem `leave_balance.used_days`. Khi `used_days > 0`, nhân viên đó đã dùng ít nhất một ngày phép. Nếu cần từng đơn cụ thể thì xem thêm `tickets` với `ticket_type='leave'`.",
        "en": "To know whether an employee has already taken leave at a yearly overview level, prefer `leave_balance.used_days`. When `used_days > 0`, that employee has used at least one leave day. Use `tickets` with `ticket_type='leave'` when you need individual requests.",
    },
    {
        "keywords": (
            "cho duyet",
            "dang cho duyet",
            "pending leave",
            "submitted leave",
            "waiting approval",
        ),
        "vi": "Các đơn nghỉ đang chờ duyệt nằm ở bảng `tickets`, với `ticket_type='leave'` và `status='submitted'`.",
        "en": "Pending leave requests live in the `tickets` table with `ticket_type='leave'` and `status='submitted'`.",
    },
    {
        "keywords": (
            "con phep",
            "remaining leave",
            "phep con lai",
            "leave balance",
        ),
        "vi": "Phép còn lại không lưu trực tiếp thành cột riêng. Hãy tính `leave_balance.total_days - leave_balance.used_days`.",
        "en": "Remaining leave is not stored in a dedicated column. Compute it as `leave_balance.total_days - leave_balance.used_days`.",
    },
)


@dataclass(frozen=True)
class HRMSDataSeriesItem:
    key: str
    chart_label: str
    vi_label: str
    en_label: str
    value: float
    color: Optional[str] = None

    def to_chart_dict(self) -> dict[str, object]:
        rounded_value = int(self.value) if float(self.value).is_integer() else round(self.value, 2)
        return {
            "key": self.key,
            "label": self.chart_label,
            "value": rounded_value,
            "color": self.color or DEFAULT_CHART_COLORS[0],
        }


@dataclass(frozen=True)
class ResolvedTimeWindow:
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


def _build_invalid_filter_response(vietnamese: str, english: str) -> dict:
    return _build_response(vietnamese, english)


def _parse_csv_values(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def _normalize_search_terms(*values: str) -> set[str]:
    terms: set[str] = set()
    for value in values:
        normalized = normalize_confirmation_text(value)
        if not normalized:
            continue
        terms.update(normalized.split())
        terms.add(normalized)
    return terms


def _iter_visible_tables(table_names: Optional[Iterable[str]] = None) -> Iterable[str]:
    if table_names:
        for table_name in table_names:
            if table_name in TABLE_MODELS:
                yield table_name
        return

    yield from TABLE_MODELS.keys()


def describe_hrms_schema(
    *,
    topic: str = "",
    tables: str = "",
    columns: str = "",
) -> str:
    """Return a concise HRMS schema description for the LLM."""
    requested_tables = set(_parse_csv_values(tables))
    requested_columns = set(_parse_csv_values(columns))
    search_terms = _normalize_search_terms(topic, tables, columns)

    total_tables = len(TABLE_MODELS)
    total_columns = sum(len(model.__table__.columns) for model in TABLE_MODELS.values())

    lines = [
        f"HRMS schema overview: {total_tables} tables, {total_columns} columns in total.",
    ]

    matched_mapping_lines: list[str] = []
    for mapping in BUSINESS_MAPPINGS:
        normalized_keywords = {_normalize_search_term(keyword) for keyword in mapping["keywords"]}
        if search_terms and not (search_terms & normalized_keywords):
            continue
        matched_mapping_lines.append(
            f"- Business mapping: {mapping['vi']} {mapping['en']}"
        )

    if matched_mapping_lines:
        lines.append("Relevant business interpretations:")
        lines.extend(matched_mapping_lines)

    matched_any = False
    for table_name in _iter_visible_tables(requested_tables):
        table_description = TABLE_DESCRIPTIONS.get(table_name, "")
        normalized_table_blob = normalize_confirmation_text(f"{table_name} {table_description}")
        if search_terms and table_name not in requested_tables and not any(
            term in normalized_table_blob for term in search_terms
        ):
            table_columns = list(TABLE_MODELS[table_name].__table__.columns.keys())
            column_blobs = [
                normalize_confirmation_text(
                    f"{column_name} {COLUMN_DESCRIPTIONS.get((table_name, column_name), '')}"
                )
                for column_name in table_columns
            ]
            if not any(any(term in blob for term in search_terms) for blob in column_blobs):
                continue

        matched_any = True
        lines.append(
            f"Table `{table_name}` ({len(TABLE_MODELS[table_name].__table__.columns)} columns): {table_description}"
        )

        for column_name in TABLE_MODELS[table_name].__table__.columns.keys():
            if requested_columns and column_name not in requested_columns:
                continue

            description = COLUMN_DESCRIPTIONS.get((table_name, column_name), "No description available.")
            normalized_column_blob = normalize_confirmation_text(f"{column_name} {description}")
            if search_terms and not requested_columns and not any(
                term in normalized_column_blob or term in normalized_table_blob
                for term in search_terms
            ):
                continue

            lines.append(f"  - {table_name}.{column_name}: {description}")

    if not matched_any and search_terms:
        lines.append(
            "No exact schema match was found for the requested keywords. Relevant business tables are usually `employees`, `leave_balance`, `tickets`, and `attendance`."
        )

    return "\n".join(lines)


def _normalize_search_term(value: str) -> str:
    return normalize_confirmation_text(value)


def _assign_colors(items: list[HRMSDataSeriesItem]) -> list[HRMSDataSeriesItem]:
    colored_items: list[HRMSDataSeriesItem] = []
    for index, item in enumerate(items):
        colored_items.append(
            HRMSDataSeriesItem(
                key=item.key,
                chart_label=item.chart_label,
                vi_label=item.vi_label,
                en_label=item.en_label,
                value=item.value,
                color=item.color or DEFAULT_CHART_COLORS[index % len(DEFAULT_CHART_COLORS)],
            )
        )
    return colored_items


def _resolve_chart_type(
    plan: HRMSDataQueryPlan,
    items: list[HRMSDataSeriesItem],
) -> str:
    if plan.group_by == "none" or not items:
        return "none"

    if plan.chart_type != "auto":
        return plan.chart_type

    if plan.group_by in {"employee", "department"}:
        return "bar"

    if plan.group_by == "year":
        return "line"

    return "pie" if len(items) <= 6 else "bar"


def _build_chart_call(
    *,
    chart_type: str,
    title: str,
    description: str,
    items: list[HRMSDataSeriesItem],
    y_axis_label: str,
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
        chart_call["y_axis_label"] = y_axis_label
    return chart_call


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
    year_text, month_text = month_key.split("-", 1)
    return f"tháng {month_text}/{year_text}"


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

    return str(period_start.year), str(period_start.year)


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
    plan: HRMSDataQueryPlan,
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
        current_vi_label = f"{date_from.isoformat()} đến {date_to.isoformat()}"
        current_en_label = f"{date_from.isoformat()} to {date_to.isoformat()}"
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


def _coerce_numeric_value(value: float) -> float:
    return int(value) if float(value).is_integer() else round(value, 2)


def _build_top_breakdown_text(
    items: list[HRMSDataSeriesItem],
    *,
    language: str,
    limit: int = 5,
) -> str:
    entries: list[str] = []
    for item in items[:limit]:
        label = item.vi_label if language == "vi" else item.en_label
        entries.append(f"{label}: {_coerce_numeric_value(item.value)}")
    return ", ".join(entries)


def _resolve_answer_style(plan: HRMSDataQueryPlan) -> str:
    if plan.answer_style != "auto":
        return plan.answer_style
    if plan.group_by == "employee":
        return "list"
    return "summary"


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


async def _resolve_target_employee(
    db: AsyncSession,
    plan: HRMSDataQueryPlan,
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
    role: Optional[str],
) -> list[EmployeeORM]:
    statement = select(EmployeeORM).order_by(EmployeeORM.full_name.asc(), EmployeeORM.id.asc())
    if employee_id is not None:
        statement = statement.where(EmployeeORM.id == employee_id)
    if department:
        statement = statement.where(func.lower(EmployeeORM.department) == department.strip().lower())
    if role:
        statement = statement.where(func.lower(EmployeeORM.role) == role.strip().lower())
    return (await db.execute(statement)).scalars().all()


async def _fetch_leave_balance_rows(
    db: AsyncSession,
    *,
    employee_id: Optional[int],
    department: Optional[str],
    role: Optional[str],
) -> list[tuple[LeaveBalanceORM, EmployeeORM]]:
    statement = (
        select(LeaveBalanceORM, EmployeeORM)
        .join(EmployeeORM, EmployeeORM.id == LeaveBalanceORM.employee_id)
        .order_by(LeaveBalanceORM.year.desc(), EmployeeORM.full_name.asc(), EmployeeORM.id.asc())
    )
    if employee_id is not None:
        statement = statement.where(LeaveBalanceORM.employee_id == employee_id)
    if department:
        statement = statement.where(func.lower(EmployeeORM.department) == department.strip().lower())
    if role:
        statement = statement.where(func.lower(EmployeeORM.role) == role.strip().lower())
    return (await db.execute(statement)).all()


async def _fetch_leave_ticket_rows(
    db: AsyncSession,
    *,
    employee_id: Optional[int],
    department: Optional[str],
    role: Optional[str],
    status: Optional[str],
) -> list[tuple[TicketORM, EmployeeORM]]:
    statement = (
        select(TicketORM, EmployeeORM)
        .join(EmployeeORM, EmployeeORM.id == TicketORM.employee_id)
        .where(TicketORM.ticket_type == TicketTypeEnum.leave.value)
        .order_by(TicketORM.created_at.asc(), TicketORM.id.asc())
    )
    if employee_id is not None:
        statement = statement.where(TicketORM.employee_id == employee_id)
    if department:
        statement = statement.where(func.lower(EmployeeORM.department) == department.strip().lower())
    if role:
        statement = statement.where(func.lower(EmployeeORM.role) == role.strip().lower())
    if status:
        statement = statement.where(TicketORM.status == status)
    return (await db.execute(statement)).all()


def _select_effective_leave_balance_rows(
    rows: list[tuple[LeaveBalanceORM, EmployeeORM]],
    *,
    year: Optional[int],
    today: date,
) -> list[tuple[LeaveBalanceORM, EmployeeORM]]:
    if year is not None:
        return [
            (balance, employee)
            for balance, employee in rows
            if balance.year == year
        ]

    current_year = today.year
    selected: dict[int, tuple[LeaveBalanceORM, EmployeeORM]] = {}
    for balance, employee in rows:
        existing = selected.get(employee.id)
        current_score = (
            1 if balance.year == current_year else 0,
            balance.year,
        )
        if existing is None:
            selected[employee.id] = (balance, employee)
            continue

        existing_balance = existing[0]
        existing_score = (
            1 if existing_balance.year == current_year else 0,
            existing_balance.year,
        )
        if current_score > existing_score:
            selected[employee.id] = (balance, employee)

    return list(selected.values())


def _build_employee_metric_item(
    employee: EmployeeORM,
    value: float,
) -> HRMSDataSeriesItem:
    chart_label = employee.full_name
    if employee.employee_code:
        chart_label = f"{employee.full_name} ({employee.employee_code})"
    return HRMSDataSeriesItem(
        key=str(employee.id),
        chart_label=chart_label,
        vi_label=employee.full_name,
        en_label=employee.full_name,
        value=value,
    )


def _filter_nonzero(items: list[HRMSDataSeriesItem], only_nonzero: bool) -> list[HRMSDataSeriesItem]:
    if not only_nonzero:
        return items
    return [item for item in items if item.value > 0]


def _sort_items(
    items: list[HRMSDataSeriesItem],
    *,
    group_by: str,
) -> list[HRMSDataSeriesItem]:
    if group_by == "year":
        return sorted(items, key=lambda item: int(item.key))
    return sorted(items, key=lambda item: (-item.value, item.chart_label.lower()))


def _limit_items(items: list[HRMSDataSeriesItem], top_n: Optional[int]) -> list[HRMSDataSeriesItem]:
    if top_n is None or len(items) <= top_n:
        return items
    return items[:top_n]


def _metric_label(metric: str) -> tuple[str, str]:
    if metric == "used_days":
        return "ngày phép đã dùng", "used leave days"
    if metric == "remaining_days":
        return "ngày phép còn lại", "remaining leave days"
    if metric == "total_days":
        return "tổng ngày phép", "total leave days"
    if metric == "leave_days":
        return "ngày nghỉ", "leave days"
    return "bản ghi", "records"


def _group_label(group_by: str) -> tuple[str, str]:
    if group_by == "employee":
        return "nhân viên", "employees"
    if group_by == "department":
        return "phòng ban", "departments"
    if group_by == "role":
        return "role", "roles"
    if group_by == "status":
        return "trạng thái", "statuses"
    if group_by == "leave_type":
        return "loại nghỉ", "leave types"
    if group_by == "year":
        return "năm", "years"
    return "nhóm dữ liệu", "groups"


def _build_grouped_response(
    plan: HRMSDataQueryPlan,
    *,
    items: list[HRMSDataSeriesItem],
    total_value: float,
    scope_vi: str,
    scope_en: str,
    metric_vi: str,
    metric_en: str,
    title: str,
    description: str,
) -> dict:
    resolved_style = _resolve_answer_style(plan)
    chart_type = _resolve_chart_type(plan, items)
    chart_items = _assign_colors(_limit_items(items, plan.top_n))
    total_text = _coerce_numeric_value(total_value)

    if plan.group_by == "none":
        return _build_response(
            f"Tổng {metric_vi} trong phạm vi {scope_vi} hiện là {total_text}.",
            f"The total {metric_en} in the scope {scope_en} is currently {total_text}.",
        )

    if not items:
        return _build_response(
            f"Hiện chưa có dữ liệu phù hợp cho {scope_vi}.",
            f"There is no matching data for {scope_en} yet.",
        )

    if resolved_style == "list":
        listed_items = chart_items[:8]
        group_vi, group_en = _group_label(plan.group_by)
        vi_text = (
            f"Hiện có {len(items)} {group_vi} phù hợp trong phạm vi {scope_vi}. {metric_vi.capitalize()} tương ứng là "
            + _build_top_breakdown_text(listed_items, language="vi")
            + "."
        )
        en_text = (
            f"There are currently {len(items)} matching {group_en} in the scope {scope_en}. Their {metric_en} are "
            + _build_top_breakdown_text(listed_items, language="en")
            + "."
        )
        if len(items) > len(listed_items):
            remaining_count = len(items) - len(listed_items)
            vi_text += f" Còn {remaining_count} mục nữa không hiển thị hết trong phần tóm tắt."
            en_text += f" There are {remaining_count} additional groups not shown in this short summary."
    else:
        top_item = chart_items[0]
        vi_text = (
            f"Trong phạm vi {scope_vi}, {top_item.vi_label} đang có {metric_vi} cao nhất với {_coerce_numeric_value(top_item.value)}."
        )
        en_text = (
            f"In the scope {scope_en}, {top_item.en_label} currently has the highest {metric_en} with {_coerce_numeric_value(top_item.value)}."
        )
        if len(chart_items) > 1:
            vi_text += " Các nhóm tiếp theo là " + _build_top_breakdown_text(chart_items[1:], language="vi", limit=4) + "."
            en_text += " The next groups are " + _build_top_breakdown_text(chart_items[1:], language="en", limit=4) + "."

    return _build_response(
        vi_text,
        en_text,
        tool_call=_build_chart_call(
            chart_type=chart_type,
            title=title,
            description=description,
            items=chart_items,
            y_axis_label=metric_en.title(),
        ),
    )


def _build_employee_dataset_response(
    plan: HRMSDataQueryPlan,
    *,
    employees: list[EmployeeORM],
    scope_vi: str,
    scope_en: str,
) -> dict:
    if plan.metric != "row_count":
        return _build_invalid_filter_response(
            "Dataset `employees` hiện chỉ hỗ trợ metric `row_count`.",
            "The `employees` dataset currently supports only the `row_count` metric.",
        )

    if plan.group_by == "none":
        if _resolve_answer_style(plan) == "list":
            if not employees:
                return _build_response(
                    f"Hiện chưa có nhân viên nào trong phạm vi {scope_vi}.",
                    f"There are no employees in the scope {scope_en} yet.",
                )
            labels_vi = ", ".join(employee.full_name for employee in employees[:8])
            labels_en = ", ".join(employee.full_name for employee in employees[:8])
            return _build_response(
                f"Hiện có {len(employees)} nhân viên trong phạm vi {scope_vi}: {labels_vi}.",
                f"There are currently {len(employees)} employees in the scope {scope_en}: {labels_en}.",
            )
        return _build_response(
            f"Hiện có {len(employees)} nhân viên trong phạm vi {scope_vi}.",
            f"There are currently {len(employees)} employees in the scope {scope_en}.",
        )

    grouped: dict[str, HRMSDataSeriesItem] = {}
    for employee in employees:
        if plan.group_by == "employee":
            item = _build_employee_metric_item(employee, 1)
        elif plan.group_by == "department":
            department = (employee.department or "Unknown").strip() or "Unknown"
            existing = grouped.get(department.lower())
            grouped[department.lower()] = HRMSDataSeriesItem(
                key=department.lower(),
                chart_label=department,
                vi_label=department,
                en_label=department,
                value=(existing.value if existing else 0) + 1,
            )
            continue
        elif plan.group_by == "role":
            role = employee.role or "employee"
            existing = grouped.get(role)
            grouped[role] = HRMSDataSeriesItem(
                key=role,
                chart_label=role,
                vi_label=role,
                en_label=role,
                value=(existing.value if existing else 0) + 1,
            )
            continue
        else:
            return _build_invalid_filter_response(
                "Dataset `employees` chỉ hỗ trợ group_by là `none`, `employee`, `department`, hoặc `role`.",
                "The `employees` dataset supports only `none`, `employee`, `department`, or `role` groupings.",
            )
        grouped[item.key] = item

    items = _sort_items(list(grouped.values()), group_by=plan.group_by)
    return _build_grouped_response(
        plan,
        items=items,
        total_value=len(employees),
        scope_vi=scope_vi,
        scope_en=scope_en,
        metric_vi="số lượng nhân viên",
        metric_en="employee count",
        title="Employee Data",
        description=f"{scope_vi} / {scope_en}",
    )


def _build_leave_balance_response(
    plan: HRMSDataQueryPlan,
    *,
    rows: list[tuple[LeaveBalanceORM, EmployeeORM]],
    scope_vi: str,
    scope_en: str,
    effective_year_label_vi: str,
    effective_year_label_en: str,
) -> dict:
    if plan.metric not in {"row_count", "used_days", "remaining_days", "total_days"}:
        return _build_invalid_filter_response(
            "Dataset `leave_balance` chỉ hỗ trợ metric `row_count`, `used_days`, `remaining_days`, hoặc `total_days`.",
            "The `leave_balance` dataset supports only `row_count`, `used_days`, `remaining_days`, or `total_days`.",
        )

    def metric_value(balance: LeaveBalanceORM) -> float:
        if plan.metric == "row_count":
            return 1
        if plan.metric == "used_days":
            return float(balance.used_days or 0)
        if plan.metric == "remaining_days":
            return float((balance.total_days or 0) - (balance.used_days or 0))
        return float(balance.total_days or 0)

    grouped: dict[str, HRMSDataSeriesItem] = {}
    total_value = 0.0

    for balance, employee in rows:
        value = metric_value(balance)

        if plan.group_by == "none":
            if plan.only_nonzero and value <= 0:
                continue
            total_value += value
            continue

        total_value += value

        if plan.group_by == "employee":
            grouped[str(employee.id)] = _build_employee_metric_item(employee, value)
            continue

        if plan.group_by == "department":
            department = (employee.department or "Unknown").strip() or "Unknown"
            existing = grouped.get(department.lower())
            grouped[department.lower()] = HRMSDataSeriesItem(
                key=department.lower(),
                chart_label=department,
                vi_label=department,
                en_label=department,
                value=(existing.value if existing else 0) + value,
            )
            continue

        if plan.group_by == "year":
            existing = grouped.get(str(balance.year))
            grouped[str(balance.year)] = HRMSDataSeriesItem(
                key=str(balance.year),
                chart_label=str(balance.year),
                vi_label=str(balance.year),
                en_label=str(balance.year),
                value=(existing.value if existing else 0) + value,
            )
            continue

        if plan.group_by == "role":
            role = employee.role or RoleEnum.employee.value
            existing = grouped.get(role)
            grouped[role] = HRMSDataSeriesItem(
                key=role,
                chart_label=role,
                vi_label=role,
                en_label=role,
                value=(existing.value if existing else 0) + value,
            )
            continue

        return _build_invalid_filter_response(
            "Dataset `leave_balance` chỉ hỗ trợ group_by là `none`, `employee`, `department`, `role`, hoặc `year`.",
            "The `leave_balance` dataset supports only `none`, `employee`, `department`, `role`, or `year` groupings.",
        )

    items = _sort_items(
        _filter_nonzero(list(grouped.values()), plan.only_nonzero),
        group_by=plan.group_by,
    )

    metric_vi, metric_en = _metric_label(plan.metric)
    return _build_grouped_response(
        plan,
        items=items,
        total_value=total_value,
        scope_vi=f"{scope_vi} ({effective_year_label_vi})",
        scope_en=f"{scope_en} ({effective_year_label_en})",
        metric_vi=metric_vi,
        metric_en=metric_en,
        title="Leave Balance Data",
        description=f"{scope_vi} / {scope_en} / {effective_year_label_en}",
    )


def _extract_leave_type(payload: Optional[dict]) -> str:
    safe_payload = payload or {}
    return normalize_leave_type(safe_payload.get("leave_type"))


def _build_leave_ticket_response(
    plan: HRMSDataQueryPlan,
    *,
    rows: list[tuple[TicketORM, EmployeeORM]],
    time_window: ResolvedTimeWindow,
    scope_vi: str,
    scope_en: str,
    effective_status: Optional[str],
) -> dict:
    if plan.metric not in {"row_count", "leave_days"}:
        return _build_invalid_filter_response(
            "Dataset `leave_tickets` chỉ hỗ trợ metric `row_count` hoặc `leave_days`.",
            "The `leave_tickets` dataset supports only the `row_count` or `leave_days` metrics.",
        )

    grouped: dict[str, HRMSDataSeriesItem] = {}
    total_value = 0.0

    for ticket, employee in rows:
        if plan.leave_type and _extract_leave_type(ticket.payload) != plan.leave_type:
            continue

        leave_dates: set[date] = set()
        if plan.metric == "leave_days":
            leave_dates = build_leave_date_set(
                ticket.payload,
                date_from=time_window.query_date_from,
                date_to=time_window.query_date_to,
            )
            value = float(len(leave_dates))
            if value <= 0:
                continue
        else:
            value = 1.0

        total_value += value

        if plan.group_by == "none":
            continue

        if plan.group_by == "employee":
            key = str(employee.id)
            existing = grouped.get(key)
            next_value = (existing.value if existing else 0) + value
            grouped[key] = _build_employee_metric_item(employee, next_value)
            continue

        if plan.group_by == "department":
            department = (employee.department or "Unknown").strip() or "Unknown"
            existing = grouped.get(department.lower())
            grouped[department.lower()] = HRMSDataSeriesItem(
                key=department.lower(),
                chart_label=department,
                vi_label=department,
                en_label=department,
                value=(existing.value if existing else 0) + value,
            )
            continue

        if plan.group_by == "status":
            status_value = ticket.status
            existing = grouped.get(status_value)
            grouped[status_value] = HRMSDataSeriesItem(
                key=status_value,
                chart_label=status_value,
                vi_label=status_value,
                en_label=status_value,
                value=(existing.value if existing else 0) + value,
            )
            continue

        if plan.group_by == "leave_type":
            leave_type = _extract_leave_type(ticket.payload)
            existing = grouped.get(leave_type)
            grouped[leave_type] = HRMSDataSeriesItem(
                key=leave_type,
                chart_label=leave_type,
                vi_label=leave_type,
                en_label=leave_type,
                value=(existing.value if existing else 0) + value,
            )
            continue

        if plan.group_by == "role":
            role = employee.role or RoleEnum.employee.value
            existing = grouped.get(role)
            grouped[role] = HRMSDataSeriesItem(
                key=role,
                chart_label=role,
                vi_label=role,
                en_label=role,
                value=(existing.value if existing else 0) + value,
            )
            continue

        if plan.group_by == "year":
            if plan.metric == "leave_days" and leave_dates:
                yearly_counts: dict[int, int] = {}
                for leave_date in leave_dates:
                    yearly_counts[leave_date.year] = yearly_counts.get(leave_date.year, 0) + 1

                for leave_year, year_value in yearly_counts.items():
                    year_key = str(leave_year)
                    existing = grouped.get(year_key)
                    grouped[year_key] = HRMSDataSeriesItem(
                        key=year_key,
                        chart_label=year_key,
                        vi_label=year_key,
                        en_label=year_key,
                        value=(existing.value if existing else 0) + year_value,
                    )
                continue

            created_at = ticket.created_at if isinstance(ticket.created_at, datetime) else None
            leave_year = created_at.year if created_at is not None else date.today().year
            year_key = str(leave_year)
            existing = grouped.get(year_key)
            grouped[year_key] = HRMSDataSeriesItem(
                key=year_key,
                chart_label=year_key,
                vi_label=year_key,
                en_label=year_key,
                value=(existing.value if existing else 0) + value,
            )
            continue

        return _build_invalid_filter_response(
            "Dataset `leave_tickets` chỉ hỗ trợ group_by là `none`, `employee`, `department`, `status`, `leave_type`, `role`, hoặc `year`.",
            "The `leave_tickets` dataset supports only `none`, `employee`, `department`, `status`, `leave_type`, `role`, or `year` groupings.",
        )

    items = _sort_items(
        _filter_nonzero(list(grouped.values()), plan.only_nonzero),
        group_by=plan.group_by,
    )
    metric_vi, metric_en = _metric_label(plan.metric)
    period_vi = time_window.current_vi_label or "toàn bộ thời gian"
    period_en = time_window.current_en_label or "the full time range"
    status_vi = effective_status or "all_statuses"
    return _build_grouped_response(
        plan,
        items=items,
        total_value=total_value,
        scope_vi=f"{scope_vi} / {period_vi} / {status_vi}",
        scope_en=f"{scope_en} / {period_en} / {effective_status or 'all statuses'}",
        metric_vi=metric_vi,
        metric_en=metric_en,
        title="Leave Ticket Data",
        description=f"{scope_vi} / {period_vi}",
    )


async def run_hrms_data_query(
    db: AsyncSession,
    *,
    requester_employee_id: int,
    requester_role: str,
    plan: HRMSDataQueryPlan,
    today: Optional[date] = None,
) -> dict:
    """Execute a validated flexible HRMS data query."""
    resolved_today = today or date.today()
    target_employee, target_employee_error = await _resolve_target_employee(db, plan)
    if target_employee_error:
        return target_employee_error

    is_admin = requester_role == RoleEnum.admin.value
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
        if target_employee is not None and target_employee.id != requester_employee_id:
            return _build_invalid_filter_response(
                "Bạn không có quyền tra cứu dữ liệu của nhân viên khác.",
                "You are not allowed to query another employee's data.",
            )
        effective_scope = "self"
        effective_employee_id = requester_employee_id

    scope_vi, scope_en = _build_scope_labels(
        effective_scope=effective_scope,
        target_employee=target_employee,
        department=plan.department if is_admin else None,
    )
    effective_department = plan.department if is_admin else None
    effective_role = plan.role if is_admin else None

    if plan.dataset == "employees":
        employees = await _fetch_employees(
            db,
            employee_id=effective_employee_id,
            department=effective_department,
            role=effective_role,
        )
        return _build_employee_dataset_response(
            plan,
            employees=employees,
            scope_vi=scope_vi,
            scope_en=scope_en,
        )

    if plan.dataset == "leave_balance":
        rows = await _fetch_leave_balance_rows(
            db,
            employee_id=effective_employee_id,
            department=effective_department,
            role=effective_role,
        )
        effective_rows = rows if plan.group_by == "year" and plan.year is None else _select_effective_leave_balance_rows(
            rows,
            year=plan.year,
            today=resolved_today,
        )
        if plan.year is not None:
            effective_year_label_vi = f"năm {plan.year}"
            effective_year_label_en = str(plan.year)
        elif plan.group_by == "year":
            effective_year_label_vi = "nhiều năm"
            effective_year_label_en = "multiple years"
        else:
            effective_year_label_vi = "năm hiện tại hoặc bản ghi mới nhất"
            effective_year_label_en = "current year or latest available record"
        return _build_leave_balance_response(
            plan,
            rows=effective_rows,
            scope_vi=scope_vi,
            scope_en=scope_en,
            effective_year_label_vi=effective_year_label_vi,
            effective_year_label_en=effective_year_label_en,
        )

    if plan.dataset == "leave_tickets":
        time_window, time_window_error = _resolve_time_window(plan, today=resolved_today)
        if time_window_error:
            return time_window_error

        effective_status = plan.status or (
            TicketStatusEnum.approved.value if plan.metric == "leave_days" else None
        )
        rows = await _fetch_leave_ticket_rows(
            db,
            employee_id=effective_employee_id,
            department=effective_department,
            role=effective_role,
            status=effective_status,
        )
        return _build_leave_ticket_response(
            plan,
            rows=rows,
            time_window=time_window,
            scope_vi=scope_vi,
            scope_en=scope_en,
            effective_status=effective_status,
        )

    return _build_invalid_filter_response(
        f"Dataset `{plan.dataset}` hiện chưa được hỗ trợ.",
        f"The dataset `{plan.dataset}` is not supported yet.",
    )
