"""Ticket service: create and query tickets."""

from typing import Any, List, Optional, Sequence
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.schemas import (
    LeavePayload,
    MissingCheckinPayload,
    TicketORM,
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
        "label": "Nghi phep co luong",
        "color": "#1d4ed8",
    },
    "leave_unpaid": {
        "label": "Nghi phep khong luong",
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


def validate_ticket_payload(ticket_type: str, payload: dict) -> dict:
    """Validate ticket payloads based on their declared ticket type."""
    try:
        normalized_type = TicketTypeEnum(ticket_type)
    except ValueError as exc:
        raise ValueError("Loại phiếu không hợp lệ.") from exc

    try:
        if normalized_type == TicketTypeEnum.leave:
            return LeavePayload.model_validate(payload).model_dump(mode="json")
        return MissingCheckinPayload.model_validate(payload).model_dump(mode="json")
    except ValidationError as exc:
        details = []
        for error in exc.errors():
            path = ".".join(str(part) for part in error["loc"])
            details.append(f"{path}: {error['msg']}")
        raise ValueError("Dữ liệu phiếu không hợp lệ. " + "; ".join(details)) from exc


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
        status="submitted",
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


async def update_ticket_status(
    db: AsyncSession,
    ticket_id: int,
    status: str,
) -> Optional[TicketORM]:
    """Update a ticket status and return the refreshed ORM object."""
    ticket = await get_ticket_by_id(db, ticket_id)
    if not ticket:
        return None

    ticket.status = status
    await db.flush()
    await db.refresh(ticket)
    return ticket
