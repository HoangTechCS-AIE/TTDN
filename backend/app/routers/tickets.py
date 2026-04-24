"""Ticket router: create and list tickets."""

from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.database import get_db
from app.models.schemas import (
    EmployeeORM,
    TicketCreateRequest,
    TicketStatusUpdateRequest,
    TicketResponse,
)
from app.auth.middleware import get_current_user, require_admin
from app.services.ticket_service import (
    create_ticket,
    get_tickets_by_employee,
    get_all_tickets,
    update_ticket_status,
    validate_ticket_payload,
)

router = APIRouter(prefix="/api/tickets", tags=["tickets"])


@router.post("", response_model=TicketResponse, include_in_schema=False)
@router.post("/", response_model=TicketResponse)
async def submit_ticket(
    request: TicketCreateRequest,
    current_user: EmployeeORM = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Create a new ticket (after user confirms the GenUI form)."""
    try:
        validated_payload = validate_ticket_payload(
            request.ticket_type.value,
            request.payload,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    ticket = await create_ticket(
        db=db,
        employee_id=current_user.id,
        ticket_type=request.ticket_type.value,
        payload=validated_payload,
    )
    return ticket


@router.get("/me", response_model=List[TicketResponse])
async def my_tickets(
    current_user: EmployeeORM = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get tickets submitted by the current user."""
    return await get_tickets_by_employee(db, current_user.id)


@router.get("/all", response_model=List[TicketResponse])
async def all_tickets(
    current_user: EmployeeORM = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Get all tickets (Admin only)."""
    return await get_all_tickets(db)


@router.patch("/{ticket_id}/status", response_model=TicketResponse)
async def change_ticket_status(
    ticket_id: int,
    request: TicketStatusUpdateRequest,
    current_user: EmployeeORM = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Approve or reject a ticket (Admin only)."""
    try:
        ticket = await update_ticket_status(db, ticket_id, request.status.value)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return ticket
