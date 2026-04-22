import { TicketResponse } from "@/lib/api";
import { TICKET_STATUSES, TICKET_TYPES, type TicketStatus } from "@/lib/hrms-domain";

type TicketLike = Pick<TicketResponse, "ticket_type" | "payload">;

const TICKET_CATEGORY_METADATA = {
  leave_paid: {
    label: "Paid Leave",
  },
  leave_unpaid: {
    label: "Unpaid Leave",
  },
  missing_check_in: {
    label: "Miss Check-in",
  },
  missing_check_out: {
    label: "Miss Check-out",
  },
} as const;

type TicketCategoryKey = keyof typeof TICKET_CATEGORY_METADATA;

function normalizeLeaveType(value?: string) {
  return value === "unpaid" ? "unpaid" : "paid";
}

function normalizeCheckType(value?: string) {
  return value === "check_out" ? "check_out" : "check_in";
}

function hasTicketCategoryKey(value: string): value is TicketCategoryKey {
  return value in TICKET_CATEGORY_METADATA;
}

function getTicketCategoryKey(ticket: TicketLike): TicketCategoryKey | string {
  if (ticket.ticket_type === TICKET_TYPES.leave) {
    return normalizeLeaveType(ticket.payload.leave_type) === "unpaid"
      ? "leave_unpaid"
      : "leave_paid";
  }

  if (ticket.ticket_type === TICKET_TYPES.missingCheckin) {
    return normalizeCheckType(ticket.payload.check_type) === "check_out"
      ? "missing_check_out"
      : "missing_check_in";
  }

  return ticket.ticket_type;
}

export function getTicketTypeLabel(ticket: TicketLike) {
  const categoryKey = getTicketCategoryKey(ticket);
  return hasTicketCategoryKey(categoryKey)
    ? TICKET_CATEGORY_METADATA[categoryKey].label
    : ticket.ticket_type;
}

export function getTicketSummary(ticket: TicketLike) {
  if (ticket.ticket_type === TICKET_TYPES.leave) {
    const start = ticket.payload.date_from || "-";
    const end = ticket.payload.date_to || "-";
    return `${start} -> ${end}`;
  }

  if (ticket.ticket_type === TICKET_TYPES.missingCheckin) {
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

export function getTicketStatusClasses(status: TicketStatus | string) {
  if (status === TICKET_STATUSES.approved) {
    return "bg-emerald-100 text-emerald-800";
  }
  if (status === TICKET_STATUSES.rejected) {
    return "bg-rose-100 text-rose-700";
  }
  return "bg-amber-100 text-amber-800";
}

export function formatTicketStatus(status: TicketStatus | string) {
  return status
    .split("_")
    .map((segment) => segment.charAt(0).toUpperCase() + segment.slice(1))
    .join(" ");
}
