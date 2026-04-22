"""Structured HRMS data-query planning for flexible database-backed answers."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Optional


HRMS_DATA_QUERY_SENTINEL = "__HRMS_DATA_QUERY__"

ALLOWED_HRMS_DATASETS = {"employees", "leave_balance", "leave_tickets"}
ALLOWED_HRMS_DATA_METRICS = {
    "row_count",
    "used_days",
    "remaining_days",
    "total_days",
    "leave_days",
}
ALLOWED_HRMS_DATA_GROUP_BYS = {
    "none",
    "employee",
    "department",
    "role",
    "status",
    "leave_type",
    "year",
}
ALLOWED_HRMS_DATA_CHART_TYPES = {"auto", "none", "pie", "bar", "line"}
ALLOWED_HRMS_DATA_SCOPES = {"self", "employee", "all"}
ALLOWED_HRMS_DATA_STATUSES = {"submitted", "approved", "rejected"}
ALLOWED_HRMS_DATA_LEAVE_TYPES = {"paid", "unpaid"}
ALLOWED_HRMS_DATA_ANSWER_STYLES = {"auto", "summary", "list"}
ALLOWED_HRMS_DATA_RELATIVE_PERIODS = {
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
}


@dataclass(frozen=True)
class HRMSDataQueryPlan:
    """Validated HRMS data query plan prepared by the LLM tool."""

    dataset: str
    metric: str
    group_by: str
    answer_style: str
    chart_type: str
    employee_scope: str
    employee_id: Optional[int] = None
    employee_name: Optional[str] = None
    department: Optional[str] = None
    role: Optional[str] = None
    status: Optional[str] = None
    leave_type: Optional[str] = None
    year: Optional[int] = None
    date_from: Optional[str] = None
    date_to: Optional[str] = None
    relative_period: Optional[str] = None
    only_nonzero: bool = False
    top_n: Optional[int] = None


def _normalize_optional_text(value: object) -> Optional[str]:
    if value is None:
        return None

    text = str(value).strip()
    return text or None


def _normalize_dataset(value: object) -> str:
    dataset = (_normalize_optional_text(value) or "leave_balance").lower()
    if dataset in ALLOWED_HRMS_DATASETS:
        return dataset
    return "leave_balance"


def _normalize_metric(value: object) -> str:
    metric = (_normalize_optional_text(value) or "row_count").lower()
    if metric in ALLOWED_HRMS_DATA_METRICS:
        return metric
    return "row_count"


def _normalize_group_by(value: object) -> str:
    group_by = (_normalize_optional_text(value) or "none").lower()
    if group_by in ALLOWED_HRMS_DATA_GROUP_BYS:
        return group_by
    return "none"


def _normalize_answer_style(value: object) -> str:
    answer_style = (_normalize_optional_text(value) or "auto").lower()
    if answer_style in ALLOWED_HRMS_DATA_ANSWER_STYLES:
        return answer_style
    return "auto"


def _normalize_chart_type(value: object) -> str:
    chart_type = (_normalize_optional_text(value) or "auto").lower()
    if chart_type in ALLOWED_HRMS_DATA_CHART_TYPES:
        return chart_type
    return "auto"


def _normalize_scope(value: object) -> str:
    scope = (_normalize_optional_text(value) or "all").lower()
    if scope in ALLOWED_HRMS_DATA_SCOPES:
        return scope
    return "all"


def _normalize_status(value: object) -> Optional[str]:
    status = _normalize_optional_text(value)
    if not status:
        return None

    lowered = status.lower()
    if lowered in ALLOWED_HRMS_DATA_STATUSES:
        return lowered
    return None


def _normalize_leave_type(value: object) -> Optional[str]:
    leave_type = _normalize_optional_text(value)
    if not leave_type:
        return None

    lowered = leave_type.lower()
    if lowered in ALLOWED_HRMS_DATA_LEAVE_TYPES:
        return lowered
    return None


def _normalize_optional_int(value: object) -> Optional[int]:
    if value in (None, "", 0, "0"):
        return None

    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return None

    if parsed > 0:
        return parsed
    return None


def _normalize_year(value: object) -> Optional[int]:
    parsed = _normalize_optional_int(value)
    if parsed is None:
        return None
    return max(2000, min(parsed, 2100))


def _normalize_relative_period(value: object) -> Optional[str]:
    relative_period = _normalize_optional_text(value)
    if not relative_period:
        return None

    lowered = relative_period.lower()
    if lowered in ALLOWED_HRMS_DATA_RELATIVE_PERIODS:
        return lowered
    return None


def _normalize_bool(value: object) -> bool:
    if isinstance(value, bool):
        return value

    normalized = (_normalize_optional_text(value) or "").lower()
    return normalized in {"true", "1", "yes", "y"}


def _normalize_top_n(value: object) -> Optional[int]:
    parsed = _normalize_optional_int(value)
    if parsed is None:
        return None
    return max(1, min(parsed, 20))


def normalize_hrms_data_query_payload(payload: dict) -> HRMSDataQueryPlan:
    """Normalize a raw payload into a validated HRMS data query plan."""
    return HRMSDataQueryPlan(
        dataset=_normalize_dataset(payload.get("dataset")),
        metric=_normalize_metric(payload.get("metric")),
        group_by=_normalize_group_by(payload.get("group_by")),
        answer_style=_normalize_answer_style(payload.get("answer_style")),
        chart_type=_normalize_chart_type(payload.get("chart_type")),
        employee_scope=_normalize_scope(payload.get("employee_scope")),
        employee_id=_normalize_optional_int(payload.get("employee_id")),
        employee_name=_normalize_optional_text(payload.get("employee_name")),
        department=_normalize_optional_text(payload.get("department")),
        role=_normalize_optional_text(payload.get("role")),
        status=_normalize_status(payload.get("status")),
        leave_type=_normalize_leave_type(payload.get("leave_type")),
        year=_normalize_year(payload.get("year")),
        date_from=_normalize_optional_text(payload.get("date_from")),
        date_to=_normalize_optional_text(payload.get("date_to")),
        relative_period=_normalize_relative_period(payload.get("relative_period")),
        only_nonzero=_normalize_bool(payload.get("only_nonzero")),
        top_n=_normalize_top_n(payload.get("top_n")),
    )


def build_hrms_data_query_result(
    dataset: object = "leave_balance",
    metric: object = "row_count",
    group_by: object = "none",
    answer_style: object = "auto",
    chart_type: object = "auto",
    employee_scope: object = "all",
    employee_id: object = None,
    employee_name: object = None,
    department: object = None,
    role: object = None,
    status: object = None,
    leave_type: object = None,
    year: object = None,
    date_from: object = None,
    date_to: object = None,
    relative_period: object = None,
    only_nonzero: object = False,
    top_n: object = None,
) -> str:
    """Serialize a flexible HRMS data query plan for the orchestrator."""
    plan = normalize_hrms_data_query_payload(
        {
            "dataset": dataset,
            "metric": metric,
            "group_by": group_by,
            "answer_style": answer_style,
            "chart_type": chart_type,
            "employee_scope": employee_scope,
            "employee_id": employee_id,
            "employee_name": employee_name,
            "department": department,
            "role": role,
            "status": status,
            "leave_type": leave_type,
            "year": year,
            "date_from": date_from,
            "date_to": date_to,
            "relative_period": relative_period,
            "only_nonzero": only_nonzero,
            "top_n": top_n,
        }
    )
    return HRMS_DATA_QUERY_SENTINEL + json.dumps(
        plan.__dict__,
        ensure_ascii=False,
        separators=(",", ":"),
    )


def parse_hrms_data_query_result(value: object) -> Optional[HRMSDataQueryPlan]:
    """Parse a serialized HRMS data query plan."""
    if not isinstance(value, str) or not value.startswith(HRMS_DATA_QUERY_SENTINEL):
        return None

    try:
        raw_payload = json.loads(value[len(HRMS_DATA_QUERY_SENTINEL):])
    except json.JSONDecodeError:
        return None

    if not isinstance(raw_payload, dict):
        return None
    return normalize_hrms_data_query_payload(raw_payload)
