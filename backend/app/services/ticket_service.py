"""Ticket service: create and query tickets."""

from datetime import date, timedelta
from typing import Any, List, Optional, Sequence
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.schemas import (
    LeavePayload,
    MissingCheckinPayload,
    TicketORM,
    TicketStatusEnum,
    TicketTypeEnum,
)

TICKET_CATEGORY_ORDER = (
    "leave_paid",
    "leave_unpaid",
    "missing_check_in",
    "missing_check_out",
)
TICKET_CATEGORY_METADATA = {
    "leave_paid": {
        "label": "Paid Leave",
        "color": "#1d4ed8",
    },
    "leave_unpaid": {
        "label": "Unpaid Leave",
        "color": "#0f766e",
    },
    "missing_check_in": {
        "label": "Miss check-in",
        "color": "#f59e0b",
    },
    "missing_check_out": {
        "label": "Miss check-out",
        "color": "#e11d48",
    },
}


def parse_leave_interval(payload: Optional[dict]) -> Optional[tuple[date, date]]:
    """Parse a leave payload into a normalized inclusive date interval."""
    safe_payload = payload or {}
    date_from = safe_payload.get("date_from")
    date_to = safe_payload.get("date_to")
    if not isinstance(date_from, str) or not isinstance(date_to, str):
        return None

    try:
        start_date = date.fromisoformat(date_from)
        end_date = date.fromisoformat(date_to)
    except ValueError:
        return None

    if end_date < start_date:
        return None
    return start_date, end_date


def build_leave_date_set(
    payload: Optional[dict],
    *,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
) -> set[date]:
    """Expand a leave interval into covered calendar dates within an optional filter window."""
    interval = parse_leave_interval(payload)
    if interval is None:
        return set()

    start_date, end_date = interval
    if date_from is not None:
        start_date = max(start_date, date_from)
    if date_to is not None:
        end_date = min(end_date, date_to)

    if end_date < start_date:
        return set()

    return {
        start_date + timedelta(days=offset)
        for offset in range((end_date - start_date).days + 1)
    }


def leave_intervals_overlap(first_payload: Optional[dict], second_payload: Optional[dict]) -> bool:
    """Check whether two leave payloads overlap on at least one calendar day."""
    first_interval = parse_leave_interval(first_payload)
    second_interval = parse_leave_interval(second_payload)
    if first_interval is None or second_interval is None:
        return False

    first_start, first_end = first_interval
    second_start, second_end = second_interval
    return max(first_start, second_start) <= min(first_end, second_end)


def validate_ticket_payload(ticket_type: str, payload: dict) -> dict:
    """Validate ticket payloads based on their declared ticket type."""
    try:
        normalized_type = TicketTypeEnum(ticket_type)
    except ValueError as exc:
        raise ValueError("Invalid ticket type.") from exc

    try:
        if normalized_type == TicketTypeEnum.leave:
            return LeavePayload.model_validate(payload).model_dump(mode="json")
        return MissingCheckinPayload.model_validate(payload).model_dump(mode="json")
    except ValidationError as exc:
        details = []
        for error in exc.errors():
            path = ".".join(str(part) for part in error["loc"])
            details.append(f"{path}: {error['msg']}")
        raise ValueError("Invalid ticket data. " + "; ".join(details)) from exc


def normalize_leave_type(value: Optional[str]) -> str:
    """Collapse leave subtype into the supported paid/unpaid categories."""
    return "unpaid" if value == "unpaid" else "paid"


def normalize_check_type(value: Optional[str]) -> str:
    """Collapse attendance subtype into the supported check-in/check-out categories."""
    return "check_out" if value == "check_out" else "check_in"


def get_ticket_category_key(ticket_type: str, payload: Optional[dict]) -> str:
    """Return the normalized ticket category key for analytics/UI summaries."""
    safe_payload = payload or {}

    if ticket_type == TicketTypeEnum.leave.value:
        leave_type = normalize_leave_type(safe_payload.get("leave_type"))
        return "leave_unpaid" if leave_type == "unpaid" else "leave_paid"

    if ticket_type == TicketTypeEnum.missing_checkin.value:
        check_type = normalize_check_type(safe_payload.get("check_type"))
        return "missing_check_out" if check_type == "check_out" else "missing_check_in"

    return ticket_type


def build_ticket_type_chart_data(tickets: Sequence[Any]) -> list[dict[str, Any]]:
    """Build stable chart series for the four supported ticket categories."""
    counts = {key: 0 for key in TICKET_CATEGORY_ORDER}

    for ticket in tickets:
        key = get_ticket_category_key(
            getattr(ticket, "ticket_type", ""),
            getattr(ticket, "payload", None),
        )
        if key in counts:
            counts[key] += 1

    return [
        {
            "key": key,
            "label": TICKET_CATEGORY_METADATA[key]["label"],
            "value": counts[key],
            "color": TICKET_CATEGORY_METADATA[key]["color"],
        }
        for key in TICKET_CATEGORY_ORDER
    ]


async def create_ticket(
    db: AsyncSession,
    employee_id: int,
    ticket_type: str,
    payload: dict,
) -> TicketORM:
    """Create a new ticket and persist to DB."""
    ticket = TicketORM(
        employee_id=employee_id,
        ticket_type=ticket_type,
        status=TicketStatusEnum.submitted.value,
        payload=payload,
    )
    db.add(ticket)
    await db.flush()
    await db.refresh(ticket)
    return ticket


async def get_tickets_by_employee(
    db: AsyncSession, employee_id: int
) -> List[TicketORM]:
    """Get all tickets for a specific employee."""
    result = await db.execute(
        select(TicketORM)
        .where(TicketORM.employee_id == employee_id)
        .order_by(TicketORM.created_at.desc())
    )
    return result.scalars().all()


async def get_all_tickets(db: AsyncSession) -> List[TicketORM]:
    """Get all tickets (Admin)."""
    result = await db.execute(
        select(TicketORM).order_by(TicketORM.created_at.desc())
    )
    return result.scalars().all()


async def get_ticket_by_id(db: AsyncSession, ticket_id: int) -> Optional[TicketORM]:
    """Fetch a ticket by its primary key."""
    result = await db.execute(
        select(TicketORM).where(TicketORM.id == ticket_id)
    )
    return result.scalar_one_or_none()


async def get_overlapping_approved_leave_tickets(
    db: AsyncSession,
    ticket: TicketORM,
) -> list[TicketORM]:
    """Return approved leave tickets for the same employee that overlap the candidate."""
    if ticket.ticket_type != TicketTypeEnum.leave.value:
        return []

    interval = parse_leave_interval(ticket.payload)
    if interval is None:
        return []

    result = await db.execute(
        select(TicketORM)
        .where(TicketORM.employee_id == ticket.employee_id)
        .where(TicketORM.ticket_type == TicketTypeEnum.leave.value)
        .where(TicketORM.status == TicketStatusEnum.approved.value)
        .where(TicketORM.id != ticket.id)
        .order_by(TicketORM.created_at.asc(), TicketORM.id.asc())
    )
    approved_tickets = result.scalars().all()
    return [
        approved_ticket
        for approved_ticket in approved_tickets
        if leave_intervals_overlap(ticket.payload, approved_ticket.payload)
    ]


async def update_ticket_status(
    db: AsyncSession,
    ticket_id: int,
    status: str,
) -> Optional[TicketORM]:
    """Update a ticket status and return the refreshed ORM object."""
    ticket = await get_ticket_by_id(db, ticket_id)
    if not ticket:
        return None

    if (
        status == TicketStatusEnum.approved.value
        and ticket.ticket_type == TicketTypeEnum.leave.value
    ):
        overlapping_tickets = await get_overlapping_approved_leave_tickets(db, ticket)
        if overlapping_tickets:
            overlapping_ids = ", ".join(f"#{item.id}" for item in overlapping_tickets[:3])
            raise ValueError(
                "Cannot approve this leave request because it overlaps with "
                f"existing approved leave ticket(s): {overlapping_ids}."
            )

    ticket.status = status
    await db.flush()
    await db.refresh(ticket)
    return ticket
