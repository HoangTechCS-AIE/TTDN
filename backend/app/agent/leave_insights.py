"""Structured leave insights query planning for the ChatHRMS agent."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Optional

LEAVE_INSIGHTS_QUERY_SENTINEL = "__LEAVE_INSIGHTS_QUERY__"

ALLOWED_LEAVE_INSIGHT_TYPES = {"comparison_chart", "reason_summary"}
ALLOWED_LEAVE_INSIGHT_CHART_TYPES = {"auto", "none", "pie", "bar", "line"}
ALLOWED_LEAVE_INSIGHT_SCOPES = {"employee", "all"}
ALLOWED_LEAVE_INSIGHT_STATUSES = {"submitted", "approved", "rejected"}
ALLOWED_LEAVE_INSIGHT_RELATIVE_PERIODS = {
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
class LeaveInsightsQueryPlan:
    """Validated leave-insights query plan prepared by the LLM tool."""

    analysis_type: str
    chart_type: str
    employee_scope: str
    employee_id: Optional[int] = None
    employee_name: Optional[str] = None
    department: Optional[str] = None
    status: Optional[str] = None
    date_from: Optional[str] = None
    date_to: Optional[str] = None
    relative_period: Optional[str] = None
    top_n: Optional[int] = None


def _normalize_optional_text(value: object) -> Optional[str]:
    if value is None:
        return None

    text = str(value).strip()
    return text or None


def _normalize_analysis_type(value: object) -> str:
    analysis_type = (_normalize_optional_text(value) or "comparison_chart").lower()
    if analysis_type in ALLOWED_LEAVE_INSIGHT_TYPES:
        return analysis_type
    return "comparison_chart"


def _normalize_chart_type(value: object) -> str:
    chart_type = (_normalize_optional_text(value) or "auto").lower()
    if chart_type in ALLOWED_LEAVE_INSIGHT_CHART_TYPES:
        return chart_type
    return "auto"


def _normalize_scope(value: object) -> str:
    scope = (_normalize_optional_text(value) or "all").lower()
    if scope in ALLOWED_LEAVE_INSIGHT_SCOPES:
        return scope
    return "all"


def _normalize_status(value: object) -> Optional[str]:
    status = _normalize_optional_text(value)
    if not status:
        return None

    lowered = status.lower()
    if lowered in ALLOWED_LEAVE_INSIGHT_STATUSES:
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
    if lowered in ALLOWED_LEAVE_INSIGHT_RELATIVE_PERIODS:
        return lowered
    return None


def _normalize_top_n(value: object) -> Optional[int]:
    parsed = _normalize_optional_int(value)
    if parsed is None:
        return None
    return max(1, min(parsed, 20))


def normalize_leave_insights_plan_payload(payload: dict) -> LeaveInsightsQueryPlan:
    """Normalize a raw payload into a validated leave-insights plan."""
    return LeaveInsightsQueryPlan(
        analysis_type=_normalize_analysis_type(payload.get("analysis_type")),
        chart_type=_normalize_chart_type(payload.get("chart_type")),
        employee_scope=_normalize_scope(payload.get("employee_scope")),
        employee_id=_normalize_optional_int(payload.get("employee_id")),
        employee_name=_normalize_optional_text(payload.get("employee_name")),
        department=_normalize_optional_text(payload.get("department")),
        status=_normalize_status(payload.get("status")),
        date_from=_normalize_optional_text(payload.get("date_from")),
        date_to=_normalize_optional_text(payload.get("date_to")),
        relative_period=_normalize_relative_period(payload.get("relative_period")),
        top_n=_normalize_top_n(payload.get("top_n")),
    )


def build_leave_insights_query_result(
    analysis_type: object = "comparison_chart",
    chart_type: object = "auto",
    employee_scope: object = "all",
    employee_id: object = None,
    employee_name: object = None,
    department: object = None,
    status: object = None,
    date_from: object = None,
    date_to: object = None,
    relative_period: object = None,
    top_n: object = None,
) -> str:
    """Serialize a leave-insights query plan for the orchestrator."""
    plan = normalize_leave_insights_plan_payload(
        {
            "analysis_type": analysis_type,
            "chart_type": chart_type,
            "employee_scope": employee_scope,
            "employee_id": employee_id,
            "employee_name": employee_name,
            "department": department,
            "status": status,
            "date_from": date_from,
            "date_to": date_to,
            "relative_period": relative_period,
            "top_n": top_n,
        }
    )
    return LEAVE_INSIGHTS_QUERY_SENTINEL + json.dumps(
        plan.__dict__,
        ensure_ascii=False,
        separators=(",", ":"),
    )


def parse_leave_insights_query_result(value: object) -> Optional[LeaveInsightsQueryPlan]:
    """Parse a serialized leave-insights query plan."""
    if not isinstance(value, str) or not value.startswith(LEAVE_INSIGHTS_QUERY_SENTINEL):
        return None

    try:
        raw_payload = json.loads(value[len(LEAVE_INSIGHTS_QUERY_SENTINEL):])
    except json.JSONDecodeError:
        return None

    if not isinstance(raw_payload, dict):
        return None
    return normalize_leave_insights_plan_payload(raw_payload)
