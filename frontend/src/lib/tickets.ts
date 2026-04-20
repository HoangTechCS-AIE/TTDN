import { TicketResponse } from "@/lib/api";

type TicketLike = Pick<TicketResponse, "ticket_type" | "payload">;

function normalizeLeaveType(value?: string) {
  return value === "unpaid" ? "unpaid" : "paid";
}

function normalizeCheckType(value?: string) {
  return value === "check_out" ? "check_out" : "check_in";
}

export function getTicketTypeLabel(ticket: TicketLike) {
  if (ticket.ticket_type === "leave") {
    return normalizeLeaveType(ticket.payload.leave_type) === "unpaid"
      ? "Unpaid Leave"
      : "Paid Leave";
  }

  if (ticket.ticket_type === "missing_checkin") {
    return normalizeCheckType(ticket.payload.check_type) === "check_out"
      ? "Miss Check-out"
      : "Miss Check-in";
  }

  return ticket.ticket_type;
}

export function getTicketSummary(ticket: TicketLike) {
  if (ticket.ticket_type === "leave") {
    const start = ticket.payload.date_from || "-";
    const end = ticket.payload.date_to || "-";
    return `${start} -> ${end}`;
  }

  if (ticket.ticket_type === "missing_checkin") {
    const date = ticket.payload.date || "-";
    const expectedTime = ticket.payload.expected_time || "-";
    const checkLabel =
      normalizeCheckType(ticket.payload.check_type) === "check_out"
        ? "Expected check-out"
        : "Expected check-in";

    return `${date} • ${checkLabel}: ${expectedTime}`;
  }

  return "-";
}

export function getTicketReason(ticket: TicketLike) {
  const reason = ticket.payload.reason?.trim();
  return reason || "-";
}
