import { TicketResponse } from "@/lib/api";
import type { Lang } from "@/lib/i18n";
import { TICKET_STATUSES, TICKET_TYPES, type TicketStatus } from "@/lib/hrms-domain";

type TicketLike = Pick<TicketResponse, "ticket_type" | "payload">;

const TICKET_CATEGORY_METADATA = {
  leave_paid: {
    label: "Paid Leave",
    labelVi: "Nghỉ có lương",
  },
  leave_unpaid: {
    label: "Unpaid Leave",
    labelVi: "Nghỉ không lương",
  },
  missing_check_in: {
    label: "Miss Check-in",
    labelVi: "Quên chấm công vào",
  },
  missing_check_out: {
    label: "Miss Check-out",
    labelVi: "Quên chấm công ra",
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

export function getTicketTypeLabel(ticket: TicketLike, lang: Lang = "en") {
  const categoryKey = getTicketCategoryKey(ticket);
  if (!hasTicketCategoryKey(categoryKey)) return ticket.ticket_type;
  const metadata = TICKET_CATEGORY_METADATA[categoryKey];
  return lang === "vi" ? metadata.labelVi : metadata.label;
}

export function getTicketSummary(ticket: TicketLike, lang: Lang = "en") {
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
        ? (lang === "vi" ? "Giờ ra dự kiến" : "Expected check-out")
        : (lang === "vi" ? "Giờ vào dự kiến" : "Expected check-in");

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

const TICKET_STATUS_VI: Record<string, string> = {
  [TICKET_STATUSES.submitted]: "Đã gửi",
  [TICKET_STATUSES.approved]: "Đã duyệt",
  [TICKET_STATUSES.rejected]: "Từ chối",
};

export function formatTicketStatus(status: TicketStatus | string, lang: Lang = "en") {
  if (lang === "vi" && TICKET_STATUS_VI[status]) return TICKET_STATUS_VI[status];
  return status
    .split("_")
    .map((segment) => segment.charAt(0).toUpperCase() + segment.slice(1))
    .join(" ");
}
