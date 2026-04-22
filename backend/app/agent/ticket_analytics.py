"""Structured ticket analytics query planning for the ChatHRMS agent."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Optional

ANALYTICS_QUERY_SENTINEL = "__TICKET_ANALYTICS_QUERY__"

ALLOWED_ANALYTICS_METRICS = {"count"}
ALLOWED_ANALYTICS_GROUP_BYS = {
    "none",
    "ticket_type",
    "ticket_category",
    "status",
    "employee",
    "department",
    "created_month",
}
ALLOWED_ANALYTICS_CHART_TYPES = {"auto", "none", "pie", "bar", "line"}
ALLOWED_ANALYTICS_SCOPES = {"self", "employee", "all"}
ALLOWED_ANALYTICS_STATUSES = {"submitted", "approved", "rejected"}
ALLOWED_ANALYTICS_RELATIVE_PERIODS = {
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
class TicketAnalyticsQueryPlan:
    """Validated analytics query plan prepared by the LLM tool."""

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
    metric = (_normalize_optional_text(value) or "count").lower()
    return metric if metric in ALLOWED_ANALYTICS_METRICS else "count"


def _normalize_group_by(value: object) -> str:
    group_by = (_normalize_optional_text(value) or "none").lower()
    return group_by if group_by in ALLOWED_ANALYTICS_GROUP_BYS else "none"


def _normalize_chart_type(value: object) -> str:
    chart_type = (_normalize_optional_text(value) or "auto").lower()
    return chart_type if chart_type in ALLOWED_ANALYTICS_CHART_TYPES else "auto"


def _normalize_scope(value: object) -> str:
    scope = (_normalize_optional_text(value) or "all").lower()
    return scope if scope in ALLOWED_ANALYTICS_SCOPES else "all"


def _normalize_status(value: object) -> Optional[str]:
    status = _normalize_optional_text(value)
    if not status:
        return None
    lowered = status.lower()
    return lowered if lowered in ALLOWED_ANALYTICS_STATUSES else None


def _normalize_optional_int(value: object) -> Optional[int]:
    if value in (None, "", 0, "0"):
        return None
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return None
    return parsed if parsed > 0 else None


def _normalize_relative_period(value: object) -> Optional[str]:
    relative_period = _normalize_optional_text(value)
    if not relative_period:
        return None
    lowered = relative_period.lower()
    return lowered if lowered in ALLOWED_ANALYTICS_RELATIVE_PERIODS else None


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


def normalize_ticket_analytics_plan_payload(payload: dict) -> TicketAnalyticsQueryPlan:
    """Normalize a raw payload into a validated analytics plan."""
    return TicketAnalyticsQueryPlan(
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


def build_ticket_analytics_query_result(
    metric: object = "count",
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
    """Serialize a ticket analytics query plan for the orchestrator."""
    plan = normalize_ticket_analytics_plan_payload(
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
    return ANALYTICS_QUERY_SENTINEL + json.dumps(plan.__dict__, ensure_ascii=False, separators=(",", ":"))


def parse_ticket_analytics_query_result(value: object) -> Optional[TicketAnalyticsQueryPlan]:
    """Parse a serialized ticket analytics query plan."""
    if not isinstance(value, str) or not value.startswith(ANALYTICS_QUERY_SENTINEL):
        return None

    try:
        raw_payload = json.loads(value[len(ANALYTICS_QUERY_SENTINEL):])
    except json.JSONDecodeError:
        return None

    if not isinstance(raw_payload, dict):
        return None
    return normalize_ticket_analytics_plan_payload(raw_payload)
