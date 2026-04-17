"""Ticket service: create and query tickets."""

from typing import List, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.schemas import TicketORM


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
