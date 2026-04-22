"""Registry-driven ticket workflow helpers for ChatHRMS."""

from __future__ import annotations

import base64
import json
import re
from dataclasses import dataclass
from typing import Callable, Mapping, Optional

from app.agent.intents import contains_any_phrase, is_missing_checkin_intent, normalize_confirmation_text
from app.agent.ticket_forms import FORM_TYPE_LEAVE, FORM_TYPE_MISSING_CHECKIN

WORKFLOW_KEY_LEAVE = FORM_TYPE_LEAVE
WORKFLOW_KEY_MISSING_CHECKIN = FORM_TYPE_MISSING_CHECKIN
WORKFLOW_RESULT_SENTINEL = "__TICKET_WORKFLOW__"
PENDING_WORKFLOW_PATTERN = re.compile(r"\[\[PENDING_TICKET:([A-Za-z0-9_\-=]+)\]\]")


@dataclass(frozen=True)
class TicketWorkflowDefinition:
    """Static workflow configuration used by the orchestrator."""

    workflow_key: str
    form_type: str
    intent_detector: Optional[Callable[[str], bool]] = None


@dataclass(frozen=True)
class PendingTicketWorkflow:
    """Structured state stored across the confirmation step."""

    workflow_key: str
    defaults: dict[str, str]


@dataclass(frozen=True)
class LeaveReasonResolution:
    """Inference result for the semantic subtype of a leave request."""

    category: str
    should_reference_balance: bool
    vi_guidance: Optional[str] = None
    en_guidance: Optional[str] = None


WORKFLOW_DEFINITIONS = {
    WORKFLOW_KEY_LEAVE: TicketWorkflowDefinition(
        workflow_key=WORKFLOW_KEY_LEAVE,
        form_type=FORM_TYPE_LEAVE,
    ),
    WORKFLOW_KEY_MISSING_CHECKIN: TicketWorkflowDefinition(
        workflow_key=WORKFLOW_KEY_MISSING_CHECKIN,
        form_type=FORM_TYPE_MISSING_CHECKIN,
        intent_detector=is_missing_checkin_intent,
    ),
}

LEAVE_REASON_CATEGORY_PREGNANCY = "pregnancy_related"
LEAVE_REASON_CATEGORY_MEDICAL = "medical"
LEAVE_REASON_CATEGORY_UNSPECIFIED = "unspecified_absence"
LEAVE_REASON_CATEGORY_ANNUAL = "annual"

LEAVE_REASON_PREGNANCY_PHRASES = {
    "mang thai",
    "co bau",
    "thai ky",
    "thai san",
    "bau",
    "pregnan",
    "maternity",
    "prenatal",
    "postpartum",
}
LEAVE_REASON_MEDICAL_PHRASES = {
    "nghi om",
    "bi om",
    "om roi",
    "om",
    "benh",
    "nhap vien",
    "benh vien",
    "kham benh",
    "sick",
    "ill",
    "unwell",
    "hospital",
    "medical leave",
    "doctor",
}
LEAVE_REASON_UNSPECIFIED_PHRASES = {
    "khong di lam duoc",
    "khong the di lam",
    "cannot work",
    "can t work",
    "unable to work",
}


def get_ticket_workflow_definition(workflow_key: str) -> TicketWorkflowDefinition:
    """Return the registered workflow definition for a workflow key."""
    try:
        return WORKFLOW_DEFINITIONS[workflow_key]
    except KeyError as exc:
        raise ValueError(f"Unsupported ticket workflow: {workflow_key}") from exc


def normalize_workflow_defaults(defaults: Mapping[str, object] | None) -> dict[str, str]:
    """Keep only non-empty string-like default values."""
    if not defaults:
        return {}

    normalized: dict[str, str] = {}
    for key, value in defaults.items():
        if value is None:
            continue
        text = str(value).strip()
        if text:
            normalized[key] = text
    return normalized


def merge_ticket_workflow_defaults(
    pending_workflow: PendingTicketWorkflow,
    extra_defaults: Mapping[str, object] | None = None,
) -> PendingTicketWorkflow:
    """Return a new pending workflow with merged defaults."""
    merged_defaults = {
        **pending_workflow.defaults,
        **normalize_workflow_defaults(extra_defaults),
    }
    return PendingTicketWorkflow(
        workflow_key=pending_workflow.workflow_key,
        defaults=merged_defaults,
    )


def build_ticket_workflow_result(
    workflow_key: str,
    defaults: Mapping[str, object] | None = None,
) -> str:
    """Serialize a workflow handoff from a tool back to the orchestrator."""
    get_ticket_workflow_definition(workflow_key)
    payload = {
        "workflow_key": workflow_key,
        "defaults": normalize_workflow_defaults(defaults),
    }
    return WORKFLOW_RESULT_SENTINEL + json.dumps(
        payload,
        ensure_ascii=False,
        separators=(",", ":"),
    )


def parse_ticket_workflow_result(value: object) -> Optional[PendingTicketWorkflow]:
    """Parse a workflow result returned by a tool."""
    if not isinstance(value, str) or not value.startswith(WORKFLOW_RESULT_SENTINEL):
        return None

    try:
        payload = json.loads(value[len(WORKFLOW_RESULT_SENTINEL):])
        workflow_key = str(payload["workflow_key"])
        defaults = normalize_workflow_defaults(payload.get("defaults"))
        get_ticket_workflow_definition(workflow_key)
    except (KeyError, TypeError, ValueError, json.JSONDecodeError):
        return None

    return PendingTicketWorkflow(
        workflow_key=workflow_key,
        defaults=defaults,
    )


def resolve_leave_reason(message: str, reason: str) -> LeaveReasonResolution:
    """Infer the semantic subtype of a leave request from the message and extracted reason."""
    normalized_text = normalize_confirmation_text(" ".join(part for part in [message, reason] if part).strip())

    if not normalized_text:
        return LeaveReasonResolution(
            category=LEAVE_REASON_CATEGORY_ANNUAL,
            should_reference_balance=True,
        )

    if contains_any_phrase(normalized_text, LEAVE_REASON_PREGNANCY_PHRASES):
        return LeaveReasonResolution(
            category=LEAVE_REASON_CATEGORY_PREGNANCY,
            should_reference_balance=False,
            vi_guidance="Trường hợp này có thể cần loại đơn nghỉ phù hợp cho thai kỳ hoặc thai sản thay vì phép năm thông thường.",
            en_guidance="This case may require a pregnancy- or maternity-related leave type rather than standard annual leave.",
        )

    if contains_any_phrase(normalized_text, LEAVE_REASON_MEDICAL_PHRASES):
        return LeaveReasonResolution(
            category=LEAVE_REASON_CATEGORY_MEDICAL,
            should_reference_balance=False,
            vi_guidance="Trường hợp này có thể không phải là phép năm thông thường. Bạn nên kiểm tra loại nghỉ phù hợp trước khi gửi.",
            en_guidance="This case may not be standard annual leave. You should review the appropriate leave type before submitting.",
        )

    if contains_any_phrase(normalized_text, LEAVE_REASON_UNSPECIFIED_PHRASES):
        return LeaveReasonResolution(
            category=LEAVE_REASON_CATEGORY_UNSPECIFIED,
            should_reference_balance=False,
            vi_guidance="Bạn chưa nêu rõ loại nghỉ, nên tôi sẽ mở phiếu nghỉ chung để bạn kiểm tra và chọn hình thức phù hợp trước khi gửi.",
            en_guidance="You have not specified the leave type yet, so I will prepare a general leave request for you to review and choose the appropriate option before submitting.",
        )

    return LeaveReasonResolution(
        category=LEAVE_REASON_CATEGORY_ANNUAL,
        should_reference_balance=True,
    )


def encode_pending_ticket_workflow(pending_workflow: PendingTicketWorkflow) -> str:
    """Encode a pending workflow marker that can be stored in chat history."""
    payload = {
        "workflow_key": pending_workflow.workflow_key,
        "defaults": normalize_workflow_defaults(pending_workflow.defaults),
    }
    encoded = base64.urlsafe_b64encode(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    ).decode("ascii")
    return f"[[PENDING_TICKET:{encoded}]]"


def decode_pending_ticket_workflow(encoded_payload: str) -> Optional[PendingTicketWorkflow]:
    """Decode a pending workflow marker from chat history."""
    try:
        raw_payload = base64.urlsafe_b64decode(encoded_payload.encode("ascii")).decode("utf-8")
        payload = json.loads(raw_payload)
        workflow_key = str(payload["workflow_key"])
        defaults = normalize_workflow_defaults(payload.get("defaults"))
        get_ticket_workflow_definition(workflow_key)
    except (KeyError, TypeError, ValueError, json.JSONDecodeError):
        return None

    return PendingTicketWorkflow(
        workflow_key=workflow_key,
        defaults=defaults,
    )


def extract_pending_ticket_workflow(chat_history: Optional[list]) -> Optional[PendingTicketWorkflow]:
    """Return the latest pending workflow stored in assistant history."""
    if not chat_history:
        return None

    for msg in reversed(chat_history):
        if msg.get("role") != "assistant":
            continue
        match = PENDING_WORKFLOW_PATTERN.search(msg.get("content", ""))
        if not match:
            return None
        return decode_pending_ticket_workflow(match.group(1))

    return None


def strip_pending_ticket_marker(content: str) -> str:
    """Remove any pending workflow marker from assistant-visible content."""
    return PENDING_WORKFLOW_PATTERN.sub("", content).strip()


def find_rule_based_ticket_workflow(message: str) -> Optional[PendingTicketWorkflow]:
    """Resolve a deterministic ticket workflow before entering LLM tool-calling."""
    for definition in WORKFLOW_DEFINITIONS.values():
        detector = definition.intent_detector
        if detector and detector(message):
            return PendingTicketWorkflow(
                workflow_key=definition.workflow_key,
                defaults={},
            )
    return None
