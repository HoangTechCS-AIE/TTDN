"use client";

import { TicketResponse } from "@/lib/api";
import {
    formatTicketStatus,
    getTicketReason,
    getTicketStatusClasses,
    getTicketSummary,
    getTicketTypeLabel,
} from "@/lib/tickets";

interface MyTicketsPanelProps {
    open: boolean;
    loading: boolean;
    tickets: TicketResponse[];
    onClose: () => void;
    onRefresh: () => void;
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
                className={`fixed right-0 top-0 z-50 h-full w-full max-w-md transform border-l border-outline/70 bg-[#fbfbf8] shadow-[0_18px_40px_rgba(17,24,39,0.12)] transition-transform duration-300 ${open ? "translate-x-0" : "translate-x-full"
                    }`}
            >
                <div className="flex h-16 items-center justify-between border-b border-outline/60 px-5">
                    <div>
                        <h2 className="text-base font-semibold text-on-surface">My Tickets</h2>
                        <p className="text-xs text-on-surface-variant">Track your requests</p>
                    </div>
                    <div className="flex items-center gap-2">
                        <button
                            onClick={onRefresh}
                            className="rounded-full border border-outline/80 bg-white px-3 py-1.5 text-xs font-medium text-on-surface-variant transition-colors hover:bg-surface"
                        >
                            Refresh
                        </button>
                        <button
                            onClick={onClose}
                            className="flex h-9 w-9 items-center justify-center rounded-full text-on-surface-variant transition-colors hover:bg-surface"
                        >
                            <span className="material-symbols-outlined text-[20px]">close</span>
                        </button>
                    </div>
                </div>

                <div className="h-[calc(100%-4rem)] overflow-y-auto px-4 py-4">
                    {loading ? (
                        <div className="rounded-3xl border border-outline/70 bg-white px-4 py-8 text-center text-sm text-on-surface-variant shadow-sm">
                            Loading tickets...
                        </div>
                    ) : tickets.length === 0 ? (
                        <div className="rounded-3xl border border-outline/70 bg-white px-4 py-8 text-center text-sm text-on-surface-variant shadow-sm">
                            You have no tickets yet.
                        </div>
                    ) : (
                        <div className="space-y-3">
                            {tickets.map((ticket) => (
                                <div
                                    key={ticket.id}
                                    className="rounded-3xl border border-outline/70 bg-white p-4 shadow-sm"
                                >
                                    <div className="mb-3 flex items-start justify-between gap-3">
                                        <div>
                                            <p className="text-sm font-semibold text-on-surface">
                                                #{ticket.id} • {getTicketTypeLabel(ticket)}
                                            </p>
                                            <p className="mt-1 text-xs text-on-surface-variant">
                                                {new Date(ticket.created_at).toLocaleString("en-US", {
                                                    dateStyle: "medium",
                                                    timeStyle: "short",
                                                })}
                                            </p>
                                        </div>
                                        <span
                                            className={`rounded-full px-2.5 py-1 text-[11px] font-semibold uppercase tracking-wide ${getTicketStatusClasses(ticket.status)}`}
                                        >
                                            {formatTicketStatus(ticket.status)}
                                        </span>
                                    </div>

                                    <p className="text-sm text-on-surface-variant">
                                        {getTicketSummary(ticket)}
                                    </p>

                                    {ticket.payload.reason && (
                                        <p className="mt-2 text-sm text-on-surface">
                                            {getTicketReason(ticket)}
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
