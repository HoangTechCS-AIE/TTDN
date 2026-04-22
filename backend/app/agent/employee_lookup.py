"""Structured employee lookup planning for the ChatHRMS agent."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Optional

EMPLOYEE_LOOKUP_QUERY_SENTINEL = "__EMPLOYEE_LOOKUP_QUERY__"

ALLOWED_EMPLOYEE_LOOKUP_SCOPES = {"self", "employee"}


@dataclass(frozen=True)
class EmployeeLookupPlan:
    """Validated employee lookup plan prepared by the LLM tool."""

    employee_scope: str
    employee_id: Optional[int] = None
    employee_name: Optional[str] = None


def _normalize_optional_text(value: object) -> Optional[str]:
    if value is None:
        return None

    text = str(value).strip()
    return text or None


def _normalize_scope(value: object) -> str:
    scope = (_normalize_optional_text(value) or "self").lower()
    if scope in ALLOWED_EMPLOYEE_LOOKUP_SCOPES:
        return scope
    return "self"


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


def normalize_employee_lookup_payload(payload: dict) -> EmployeeLookupPlan:
    """Normalize a raw payload into a validated employee lookup plan."""
    return EmployeeLookupPlan(
        employee_scope=_normalize_scope(payload.get("employee_scope")),
        employee_id=_normalize_optional_int(payload.get("employee_id")),
        employee_name=_normalize_optional_text(payload.get("employee_name")),
    )


def build_employee_lookup_result(
    employee_scope: object = "self",
    employee_id: object = None,
    employee_name: object = None,
) -> str:
    """Serialize an employee lookup plan for the orchestrator."""
    plan = normalize_employee_lookup_payload(
        {
            "employee_scope": employee_scope,
            "employee_id": employee_id,
            "employee_name": employee_name,
        }
    )
    return EMPLOYEE_LOOKUP_QUERY_SENTINEL + json.dumps(
        plan.__dict__,
        ensure_ascii=False,
        separators=(",", ":"),
    )


def parse_employee_lookup_result(value: object) -> Optional[EmployeeLookupPlan]:
    """Parse a serialized employee lookup plan."""
    if not isinstance(value, str) or not value.startswith(EMPLOYEE_LOOKUP_QUERY_SENTINEL):
        return None

    try:
        raw_payload = json.loads(value[len(EMPLOYEE_LOOKUP_QUERY_SENTINEL):])
    except json.JSONDecodeError:
        return None

    if not isinstance(raw_payload, dict):
        return None
    return normalize_employee_lookup_payload(raw_payload)
