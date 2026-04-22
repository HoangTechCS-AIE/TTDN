"""Structured workforce analytics query planning for the ChatHRMS agent."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Optional

WORKFORCE_ANALYTICS_QUERY_SENTINEL = "__WORKFORCE_ANALYTICS_QUERY__"

ALLOWED_WORKFORCE_ANALYTICS_METRICS = {"employee_count", "leave_days"}
ALLOWED_WORKFORCE_ANALYTICS_GROUP_BYS = {
    "none",
    "employee",
    "department",
}
ALLOWED_WORKFORCE_ANALYTICS_CHART_TYPES = {"auto", "none", "pie", "bar", "line"}
ALLOWED_WORKFORCE_ANALYTICS_SCOPES = {"self", "employee", "all"}
ALLOWED_WORKFORCE_ANALYTICS_STATUSES = {"submitted", "approved", "rejected"}
ALLOWED_WORKFORCE_ANALYTICS_RELATIVE_PERIODS = {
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
class WorkforceAnalyticsQueryPlan:
    """Validated workforce analytics query plan prepared by the LLM tool."""

    metric: str
    group_by: str
    chart_type: str
    employee_scope: str
    employee_id: Optional[int] = None
    employee_name: Optional[str] = None
    department: Optional[str] = None
    status: Optional[str] = None
    date_from: Optional[str] = None
    date_to: Optional[str] = None
    relative_period: Optional[str] = None
    compare_previous: bool = False
    top_n: Optional[int] = None


def _normalize_optional_text(value: object) -> Optional[str]:
    if value is None:
        return None

    text = str(value).strip()
    return text or None


def _normalize_metric(value: object) -> str:
    metric = (_normalize_optional_text(value) or "employee_count").lower()
    if metric in ALLOWED_WORKFORCE_ANALYTICS_METRICS:
        return metric
    return "employee_count"


def _normalize_group_by(value: object) -> str:
    group_by = (_normalize_optional_text(value) or "none").lower()
    if group_by in ALLOWED_WORKFORCE_ANALYTICS_GROUP_BYS:
        return group_by
    return "none"


def _normalize_chart_type(value: object) -> str:
    chart_type = (_normalize_optional_text(value) or "auto").lower()
    if chart_type in ALLOWED_WORKFORCE_ANALYTICS_CHART_TYPES:
        return chart_type
    return "auto"


def _normalize_scope(value: object) -> str:
    scope = (_normalize_optional_text(value) or "all").lower()
    if scope in ALLOWED_WORKFORCE_ANALYTICS_SCOPES:
        return scope
    return "all"


def _normalize_status(value: object) -> Optional[str]:
    status = _normalize_optional_text(value)
    if not status:
        return None

    lowered = status.lower()
    if lowered in ALLOWED_WORKFORCE_ANALYTICS_STATUSES:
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


def _normalize_relative_period(value: object) -> Optional[str]:
    relative_period = _normalize_optional_text(value)
    if not relative_period:
        return None

    lowered = relative_period.lower()
    if lowered in ALLOWED_WORKFORCE_ANALYTICS_RELATIVE_PERIODS:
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


def normalize_workforce_analytics_plan_payload(payload: dict) -> WorkforceAnalyticsQueryPlan:
    """Normalize a raw payload into a validated workforce analytics plan."""
    return WorkforceAnalyticsQueryPlan(
        metric=_normalize_metric(payload.get("metric")),
        group_by=_normalize_group_by(payload.get("group_by")),
        chart_type=_normalize_chart_type(payload.get("chart_type")),
        employee_scope=_normalize_scope(payload.get("employee_scope")),
        employee_id=_normalize_optional_int(payload.get("employee_id")),
        employee_name=_normalize_optional_text(payload.get("employee_name")),
        department=_normalize_optional_text(payload.get("department")),
        status=_normalize_status(payload.get("status")),
        date_from=_normalize_optional_text(payload.get("date_from")),
        date_to=_normalize_optional_text(payload.get("date_to")),
        relative_period=_normalize_relative_period(payload.get("relative_period")),
        compare_previous=_normalize_bool(payload.get("compare_previous")),
        top_n=_normalize_top_n(payload.get("top_n")),
    )


def build_workforce_analytics_query_result(
    metric: object = "employee_count",
    group_by: object = "none",
    chart_type: object = "auto",
    employee_scope: object = "all",
    employee_id: object = None,
    employee_name: object = None,
    department: object = None,
    status: object = None,
    date_from: object = None,
    date_to: object = None,
    relative_period: object = None,
    compare_previous: object = False,
    top_n: object = None,
) -> str:
    """Serialize a workforce analytics query plan for the orchestrator."""
    plan = normalize_workforce_analytics_plan_payload(
        {
            "metric": metric,
            "group_by": group_by,
            "chart_type": chart_type,
            "employee_scope": employee_scope,
            "employee_id": employee_id,
            "employee_name": employee_name,
            "department": department,
            "status": status,
            "date_from": date_from,
            "date_to": date_to,
            "relative_period": relative_period,
            "compare_previous": compare_previous,
            "top_n": top_n,
        }
    )
    return WORKFORCE_ANALYTICS_QUERY_SENTINEL + json.dumps(
        plan.__dict__,
        ensure_ascii=False,
        separators=(",", ":"),
    )


def parse_workforce_analytics_query_result(value: object) -> Optional[WorkforceAnalyticsQueryPlan]:
    """Parse a serialized workforce analytics query plan."""
    if not isinstance(value, str) or not value.startswith(WORKFORCE_ANALYTICS_QUERY_SENTINEL):
        return None

    try:
        raw_payload = json.loads(value[len(WORKFORCE_ANALYTICS_QUERY_SENTINEL):])
    except json.JSONDecodeError:
        return None

    if not isinstance(raw_payload, dict):
        return None
    return normalize_workforce_analytics_plan_payload(raw_payload)
