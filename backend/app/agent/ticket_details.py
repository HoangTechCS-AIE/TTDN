"""Structured ticket-detail query planning for record-level ticket answers."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Optional


TICKET_DETAIL_QUERY_SENTINEL = "__TICKET_DETAIL_QUERY__"

ALLOWED_TICKET_DETAIL_SCOPES = {"self", "employee", "all"}
ALLOWED_TICKET_DETAIL_TYPES = {"leave", "missing_checkin"}
ALLOWED_TICKET_DETAIL_STATUSES = {"submitted", "approved", "rejected"}
ALLOWED_TICKET_DETAIL_RELATIVE_PERIODS = {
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
class TicketDetailQueryPlan:
    """Validated ticket-detail plan prepared by the LLM tool."""

    employee_scope: str
    employee_id: Optional[int] = None
    employee_name: Optional[str] = None
    department: Optional[str] = None
    ticket_id: Optional[int] = None
    ticket_type: Optional[str] = None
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


def _normalize_scope(value: object) -> str:
    scope = (_normalize_optional_text(value) or "all").lower()
    if scope in ALLOWED_TICKET_DETAIL_SCOPES:
        return scope
    return "all"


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


def _normalize_ticket_type(value: object) -> Optional[str]:
    ticket_type = _normalize_optional_text(value)
    if not ticket_type:
        return None

    lowered = ticket_type.lower()
    if lowered in ALLOWED_TICKET_DETAIL_TYPES:
        return lowered
    return None


def _normalize_status(value: object) -> Optional[str]:
    status = _normalize_optional_text(value)
    if not status:
        return None

    lowered = status.lower()
    if lowered in ALLOWED_TICKET_DETAIL_STATUSES:
        return lowered
    return None


def _normalize_relative_period(value: object) -> Optional[str]:
    relative_period = _normalize_optional_text(value)
    if not relative_period:
        return None

    lowered = relative_period.lower()
    if lowered in ALLOWED_TICKET_DETAIL_RELATIVE_PERIODS:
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
    return max(1, min(parsed, 10))


def normalize_ticket_detail_payload(payload: dict) -> TicketDetailQueryPlan:
    """Normalize a raw payload into a validated ticket-detail plan."""
    return TicketDetailQueryPlan(
        employee_scope=_normalize_scope(payload.get("employee_scope")),
        employee_id=_normalize_optional_int(payload.get("employee_id")),
        employee_name=_normalize_optional_text(payload.get("employee_name")),
        department=_normalize_optional_text(payload.get("department")),
        ticket_id=_normalize_optional_int(payload.get("ticket_id")),
        ticket_type=_normalize_ticket_type(payload.get("ticket_type")),
        status=_normalize_status(payload.get("status")),
        date_from=_normalize_optional_text(payload.get("date_from")),
        date_to=_normalize_optional_text(payload.get("date_to")),
        relative_period=_normalize_relative_period(payload.get("relative_period")),
        compare_previous=_normalize_bool(payload.get("compare_previous")),
        top_n=_normalize_top_n(payload.get("top_n")),
    )


def build_ticket_detail_query_result(
    employee_scope: object = "all",
    employee_id: object = None,
    employee_name: object = None,
    department: object = None,
    ticket_id: object = None,
    ticket_type: object = None,
    status: object = None,
    date_from: object = None,
    date_to: object = None,
    relative_period: object = None,
    top_n: object = None,
) -> str:
    """Serialize a ticket-detail query plan for the orchestrator."""
    plan = normalize_ticket_detail_payload(
        {
            "employee_scope": employee_scope,
            "employee_id": employee_id,
            "employee_name": employee_name,
            "department": department,
            "ticket_id": ticket_id,
            "ticket_type": ticket_type,
            "status": status,
            "date_from": date_from,
            "date_to": date_to,
            "relative_period": relative_period,
            "top_n": top_n,
        }
    )
    return TICKET_DETAIL_QUERY_SENTINEL + json.dumps(
        plan.__dict__,
        ensure_ascii=False,
        separators=(",", ":"),
    )


def parse_ticket_detail_query_result(value: object) -> Optional[TicketDetailQueryPlan]:
    """Parse a serialized ticket-detail query plan."""
    if not isinstance(value, str) or not value.startswith(TICKET_DETAIL_QUERY_SENTINEL):
        return None

    try:
        raw_payload = json.loads(value[len(TICKET_DETAIL_QUERY_SENTINEL):])
    except json.JSONDecodeError:
        return None

    if not isinstance(raw_payload, dict):
        return None
    return normalize_ticket_detail_payload(raw_payload)
