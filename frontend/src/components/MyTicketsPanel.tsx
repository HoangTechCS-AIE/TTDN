"use client";

import { TicketResponse } from "@/lib/api";

interface MyTicketsPanelProps {
    open: boolean;
    loading: boolean;
    tickets: TicketResponse[];
    onClose: () => void;
    onRefresh: () => void;
}

function getTicketTypeLabel(ticketType: string) {
    if (ticketType === "leave") {
        return "Nghi phep";
    }
    if (ticketType === "missing_checkin") {
        return "Bo sung cham cong";
    }
    return ticketType;
}

function getStatusClasses(status: string) {
    if (status === "approved") {
        return "bg-emerald-100 text-emerald-800";
    }
    if (status === "rejected") {
        return "bg-rose-100 text-rose-700";
    }
    return "bg-amber-100 text-amber-800";
}

function getPayloadSummary(ticket: TicketResponse) {
    if (ticket.ticket_type === "leave") {
        const start = ticket.payload.date_from || "-";
        const end = ticket.payload.date_to || "-";
        return `${start} -> ${end}`;
    }
    if (ticket.ticket_type === "missing_checkin") {
        const date = ticket.payload.date || "-";
        const type = ticket.payload.check_type || "-";
        return `${date} • ${type}`;
    }
    return "";
}

export default function MyTicketsPanel({
    open,
    loading,
    tickets,
    onClose,
    onRefresh,
}: MyTicketsPanelProps) {
    return (
        <>
            {open && (
                <div
                    className="fixed inset-0 z-40 bg-black/20"
                    onClick={onClose}
                />
            )}

            <aside
                className={`fixed right-0 top-0 z-50 h-full w-full max-w-md transform border-l border-outline/20 bg-surface shadow-2xl transition-transform duration-300 ${open ? "translate-x-0" : "translate-x-full"
                    }`}
            >
                <div className="flex h-16 items-center justify-between border-b border-outline/20 px-5">
                    <div>
                        <h2 className="text-base font-semibold text-on-surface">My Tickets</h2>
                        <p className="text-xs text-on-surface-variant">Theo doi cac yeu cau cua ban</p>
                    </div>
                    <div className="flex items-center gap-2">
                        <button
                            onClick={onRefresh}
                            className="rounded-full border border-outline/20 px-3 py-1.5 text-xs font-medium text-on-surface-variant transition-colors hover:bg-surface-container"
                        >
                            Refresh
                        </button>
                        <button
                            onClick={onClose}
                            className="flex h-9 w-9 items-center justify-center rounded-full text-on-surface-variant transition-colors hover:bg-surface-container"
                        >
                            <span className="material-symbols-outlined text-[20px]">close</span>
                        </button>
                    </div>
                </div>

                <div className="h-[calc(100%-4rem)] overflow-y-auto px-4 py-4">
                    {loading ? (
                        <div className="rounded-2xl border border-outline/20 bg-surface-container-low px-4 py-8 text-center text-sm text-on-surface-variant">
                            Dang tai danh sach phieu...
                        </div>
                    ) : tickets.length === 0 ? (
                        <div className="rounded-2xl border border-outline/20 bg-surface-container-low px-4 py-8 text-center text-sm text-on-surface-variant">
                            Ban chua co phieu yeu cau nao.
                        </div>
                    ) : (
                        <div className="space-y-3">
                            {tickets.map((ticket) => (
                                <div
                                    key={ticket.id}
                                    className="rounded-2xl border border-outline/20 bg-surface-container-lowest p-4 shadow-sm"
                                >
                                    <div className="mb-3 flex items-start justify-between gap-3">
                                        <div>
                                            <p className="text-sm font-semibold text-on-surface">
                                                #{ticket.id} • {getTicketTypeLabel(ticket.ticket_type)}
                                            </p>
                                            <p className="mt-1 text-xs text-on-surface-variant">
                                                {new Date(ticket.created_at).toLocaleString("vi-VN")}
                                            </p>
                                        </div>
                                        <span
                                            className={`rounded-full px-2.5 py-1 text-[11px] font-semibold uppercase tracking-wide ${getStatusClasses(ticket.status)}`}
                                        >
                                            {ticket.status}
                                        </span>
                                    </div>

                                    <p className="text-sm text-on-surface-variant">
                                        {getPayloadSummary(ticket)}
                                    </p>

                                    {ticket.payload.reason && (
                                        <p className="mt-2 text-sm text-on-surface">
                                            {ticket.payload.reason}
                                        </p>
                                    )}
                                </div>
                            ))}
                        </div>
                    )}
                </div>
            </aside>
        </>
    );
}
