import { Check, X } from 'lucide-react';
import { TicketResponse } from "@/lib/api";
import { formatTicketStatus, getTicketReason, getTicketSummary, getTicketTypeLabel } from "@/lib/tickets";
import { TICKET_STATUSES, type ReviewableTicketStatus } from "@/lib/hrms-domain";
import { useLang, useT } from "@/lib/i18n";

interface TicketsProps {
    tickets: TicketResponse[];
    getEmployeeLabel: (id: number) => string;
    handleTicketStatusChange: (id: number, status: ReviewableTicketStatus) => void;
    updatingTicketId: number | null;
    loading: boolean;
    formatTicketCreatedAt: (date?: string | null) => string;
}

export default function Tickets({ tickets, getEmployeeLabel, handleTicketStatusChange, updatingTicketId, loading, formatTicketCreatedAt }: TicketsProps) {
    const lang = useLang();
    const t = useT();
    return (
        <div className="flex h-full min-h-0 w-full flex-col gap-6 animate-in fade-in slide-in-from-bottom-4 duration-500">
            <div className="flex items-center justify-between">
                <div>
                    <h2 className="text-2xl font-semibold tracking-tight">{t("Ticket Management", "Quản lý đơn từ")}</h2>
                    <p className="text-sm text-gray-500 mt-1">{t("Review and process employee requests.", "Xem xét và xử lý các đơn từ của nhân viên.")}</p>
                </div>
            </div>

            <div className="flex min-h-0 flex-1 flex-col overflow-hidden rounded-2xl border border-gray-100 bg-white shadow-sm">
                {loading ? (
                    <div className="flex flex-1 items-center justify-center p-12 text-center text-sm font-medium text-gray-500">{t("Loading tickets...", "Đang tải đơn từ...")}</div>
                ) : (
                    <div className="min-h-0 flex-1 overflow-auto">
                        <table className="w-full min-w-[1320px] text-left text-sm whitespace-nowrap">
                            <thead>
                                <tr className="sticky top-0 z-10 border-b border-gray-100 bg-gray-50 text-gray-500">
                                    <th className="px-6 py-4 font-semibold text-xs uppercase tracking-wider">ID</th>
                                    <th className="px-6 py-4 font-semibold text-xs uppercase tracking-wider">{t("Employee", "Nhân viên")}</th>
                                    <th className="px-6 py-4 font-semibold text-xs uppercase tracking-wider">{t("Type", "Loại đơn")}</th>
                                    <th className="px-6 py-4 font-semibold text-xs uppercase tracking-wider">{t("Details", "Chi tiết")}</th>
                                    <th className="px-6 py-4 font-semibold text-xs uppercase tracking-wider">{t("Reason", "Lý do")}</th>
                                    <th className="px-6 py-4 font-semibold text-xs uppercase tracking-wider">{t("Status", "Trạng thái")}</th>
                                    <th className="px-6 py-4 font-semibold text-xs uppercase tracking-wider">{t("Created At", "Ngày tạo")}</th>
                                    <th className="px-6 py-4 font-semibold text-xs uppercase tracking-wider text-right">{t("Actions", "Thao tác")}</th>
                                </tr>
                            </thead>
                            <tbody className="divide-y divide-gray-100">
                                {tickets.map((tk) => {
                                    const employeeLabel = getEmployeeLabel(tk.employee_id);
                                    const empCode = employeeLabel.split(' • ')[0];
                                    const empName = employeeLabel.split(' • ')[1] || employeeLabel;
                                    const typeLabel = getTicketTypeLabel(tk, lang);
                                    const summary = getTicketSummary(tk, lang);
                                    const reason = getTicketReason(tk);
                                    const createdAt = formatTicketCreatedAt(tk.created_at);

                                    return (
                                        <tr key={tk.id} className="hover:bg-gray-50/50 transition-colors">
                                            <td className="px-6 py-4 font-mono text-gray-500">#{tk.id}</td>
                                            <td className="px-6 py-4 min-w-[220px]">
                                                <div className="font-medium text-gray-900">{empName}</div>
                                                <div className="text-[11px] font-semibold tracking-wide text-gray-400 mt-0.5">{empCode}</div>
                                            </td>
                                            <td className="px-6 py-4 min-w-[160px] font-medium">{typeLabel}</td>
                                            <td className="px-6 py-4 text-gray-600 whitespace-normal min-w-[180px]">
                                                {summary.split(' • ').map((line, i) => (
                                                    <div key={i}>{line}</div>
                                                ))}
                                            </td>
                                            <td className="px-6 py-4 text-gray-600 whitespace-normal break-words min-w-[250px]">
                                                {reason || "-"}
                                            </td>
                                            <td className="px-6 py-4">
                                                <span className={`inline-flex items-center px-2.5 py-1 rounded-full text-[10px] font-bold uppercase tracking-wider ${tk.status === TICKET_STATUSES.submitted ? 'bg-amber-100 text-amber-700' :
                                                    tk.status === TICKET_STATUSES.approved ? 'bg-emerald-100 text-emerald-700' :
                                                        'bg-gray-100 text-gray-700'
                                                    }`}>
                                                    {formatTicketStatus(tk.status, lang)}
                                                </span>
                                            </td>
                                            <td className="px-6 py-4 min-w-[150px] text-gray-500 text-xs">{createdAt}</td>
                                            <td className="px-6 py-4 min-w-[190px] text-right">
                                                {tk.status === TICKET_STATUSES.submitted ? (
                                                    <div className="flex justify-end gap-2">
                                                        <button
                                                            onClick={() => handleTicketStatusChange(tk.id, TICKET_STATUSES.approved)}
                                                            disabled={updatingTicketId === tk.id}
                                                            className="flex items-center gap-1 px-3 py-1.5 bg-emerald-50 text-emerald-700 hover:bg-emerald-100 rounded-lg text-xs font-semibold transition-colors disabled:opacity-50"
                                                        >
                                                            <Check size={14} /> {t("Approve", "Duyệt")}
                                                        </button>
                                                        <button
                                                            onClick={() => handleTicketStatusChange(tk.id, TICKET_STATUSES.rejected)}
                                                            disabled={updatingTicketId === tk.id}
                                                            className="flex items-center gap-1 px-3 py-1.5 bg-red-50 text-red-700 hover:bg-red-100 rounded-lg text-xs font-semibold transition-colors disabled:opacity-50"
                                                        >
                                                            <X size={14} /> {t("Reject", "Từ chối")}
                                                        </button>
                                                    </div>
                                                ) : (
                                                    <span className="text-gray-400 text-[10px] font-bold uppercase tracking-wider">{t("Locked", "Đã khoá")}</span>
                                                )}
                                            </td>
                                        </tr>
                                    );
                                })}
                                {tickets.length === 0 && (
                                    <tr><td colSpan={8} className="p-8 text-center text-gray-500 text-sm">{t("No tickets found.", "Không có đơn từ nào.")}</td></tr>
                                )}
                            </tbody>
                        </table>
                    </div>
                )}
            </div>
        </div>
    );
}
