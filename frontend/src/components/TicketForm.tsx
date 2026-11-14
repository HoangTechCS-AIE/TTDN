"use client";

import React, { useState } from "react";
import { FormToolCall, submitTicket } from "@/lib/api";
import { TICKET_TYPES } from "@/lib/hrms-domain";
import { AlertCircle } from "lucide-react";
import { useT } from "@/lib/i18n";

interface TicketFormProps {
    toolCall: FormToolCall;
    onComplete: (message: string) => void;
    onCancel: () => void;
}

export default function TicketForm({ toolCall, onComplete, onCancel }: TicketFormProps) {
    const t = useT();
    const fields = toolCall.fields;
    const fallbackCopy =
        toolCall.form_type === TICKET_TYPES.leave
            ? {
                title: t("Leave Request Form", "Đơn xin nghỉ phép"),
                description: t("Please provide accurate leave details below.", "Vui lòng cung cấp chính xác thông tin nghỉ phép bên dưới."),
                submitLabel: t("Submit Leave Request", "Gửi đơn nghỉ phép"),
                successMessage: "Tiếng Việt\n\nĐã gửi phiếu nghỉ phép thành công. Bạn cần tôi hỗ trợ gì thêm không?\n\nEnglish\n\nYour leave request has been submitted successfully. How else can I help?",
            }
            : {
                title: t("Attendance Correction Form", "Đơn bổ sung chấm công"),
                description: t("Please provide accurate attendance details below.", "Vui lòng cung cấp chính xác thông tin chấm công bên dưới."),
                submitLabel: t("Submit Attendance Ticket", "Gửi đơn chấm công"),
                successMessage: "Tiếng Việt\n\nĐã gửi phiếu bổ sung chấm công thành công. Bạn cần tôi hỗ trợ gì thêm không?\n\nEnglish\n\nYour attendance correction ticket has been submitted successfully. How else can I help?",
            };

    // Initialize form with default values from the backend (pre-filled by LLM extraction)
    const [formData, setFormData] = useState<Record<string, string>>(() => {
        const defaults: Record<string, string> = {};
        for (const [key, field] of Object.entries(fields)) {
            if (field.default) {
                defaults[key] = field.default;
            }
        }
        return defaults;
    });
    const [submitting, setSubmitting] = useState(false);
    const [error, setError] = useState("");


    const handleChange = (key: string, value: string) => {
        setFormData((prev) => ({ ...prev, [key]: value }));
    };

    const handleSubmit = async () => {
        // Validate required fields
        for (const [key, field] of Object.entries(fields)) {
            if (field.required && !formData[key]) {
                setError(t(`Please check: "${field.label}" is required.`, `Vui lòng kiểm tra: "${field.label}" là bắt buộc.`));
                return;
            }
        }

        setSubmitting(true);
        setError("");

        try {
            await submitTicket(toolCall.form_type, formData);
            onComplete(toolCall.success_message || fallbackCopy.successMessage);
        } catch (err: unknown) {
            setError(err instanceof Error ? err.message : t("System error while submitting ticket.", "Lỗi hệ thống khi gửi đơn."));
        } finally {
            setSubmitting(false);
        }
    };

    const formTitle = toolCall.title || fallbackCopy.title;
    const formDescription = toolCall.description || fallbackCopy.description;
    const submitLabel = toolCall.submit_label || fallbackCopy.submitLabel;

    return (
        <div className="my-2 w-full max-w-[54rem] animate-fade-in">
            <div className="w-full overflow-hidden rounded-[28px] border border-outline/70 bg-white font-inter shadow-[0_14px_36px_rgba(17,24,39,0.06)]">
                <div className="border-b border-outline/60 px-5 py-5 sm:px-6">
                    <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-on-surface-variant">
                        {t("Action required", "Cần thực hiện")}
                    </p>
                    <h3 className="mt-2 text-base font-semibold font-headline text-on-surface">{formTitle}</h3>
                    <p className="mt-1 text-sm leading-6 text-on-surface-variant">
                        {formDescription}
                    </p>
                </div>

                <div className="grid grid-cols-1 gap-4 px-5 py-5 sm:px-6 md:grid-cols-2">
                    {Object.entries(fields).map(([key, field]) => (
                        <div
                            key={key}
                            className={field.type === "textarea" ? "md:col-span-2" : ""}
                        >
                            <label className="block text-sm font-medium text-on-surface mb-2">
                                {field.label}
                                {field.required && <span className="text-error ml-1">*</span>}
                            </label>

                            {field.type === "select" && field.options ? (
                                <select
                                    value={formData[key] || ""}
                                    onChange={(e) => handleChange(key, e.target.value)}
                                    className="w-full cursor-pointer appearance-none rounded-2xl border border-outline/80 bg-surface px-4 py-3 text-[15px] text-on-surface outline-none transition-all focus:border-primary focus:ring-2 focus:ring-primary/15"
                                >
                                    <option value="" disabled>{t("Select an option", "Chọn một tùy chọn")}</option>
                                    {field.options.map((opt) => (
                                        <option key={opt.value} value={opt.value}>
                                            {opt.label}
                                        </option>
                                    ))}
                                </select>
                            ) : field.type === "textarea" ? (
                                <textarea
                                    value={formData[key] || ""}
                                    onChange={(e) => handleChange(key, e.target.value)}
                                    rows={4}
                                    className="min-h-[136px] w-full resize-none rounded-2xl border border-outline/80 bg-surface px-4 py-3 text-[15px] text-on-surface outline-none transition-all placeholder:text-on-surface-variant focus:border-primary focus:ring-2 focus:ring-primary/15"
                                    placeholder={t(`Enter ${field.label.toLowerCase()}...`, `Nhập ${field.label.toLowerCase()}...`)}
                                />
                            ) : (
                                <input
                                    type={field.type}
                                    value={formData[key] || ""}
                                    onChange={(e) => handleChange(key, e.target.value)}
                                    className="w-full rounded-2xl border border-outline/80 bg-surface px-4 py-3 text-[15px] text-on-surface outline-none transition-all placeholder:text-on-surface-variant focus:border-primary focus:ring-2 focus:ring-primary/15"
                                    placeholder={t(`Enter ${field.label.toLowerCase()}...`, `Nhập ${field.label.toLowerCase()}...`)}
                                />
                            )}
                        </div>
                    ))}

                    {error && (
                        <div className="md:col-span-2 flex items-center gap-2 rounded-2xl border border-error/20 bg-error/10 p-4 text-sm font-medium text-error">
                            <AlertCircle size={18} strokeWidth={1.5} />
                            {error}
                        </div>
                    )}
                </div>

                <div className="flex justify-end gap-3 border-t border-outline/60 bg-surface-container-low/70 px-5 py-4 sm:px-6">
                    <button
                        onClick={onCancel}
                        disabled={submitting}
                        className="rounded-full px-5 py-2.5 text-sm font-medium text-on-surface-variant transition-colors hover:bg-surface-container disabled:opacity-50"
                    >
                        {t("Cancel", "Hủy")}
                    </button>
                    <button
                        onClick={handleSubmit}
                        disabled={submitting}
                        className="flex items-center gap-2 rounded-full bg-primary px-5 py-2.5 text-sm font-medium text-on-primary transition-all hover:opacity-90 disabled:opacity-50"
                    >
                        {submitting ? t("Submitting...", "Đang gửi...") : submitLabel}
                    </button>
                </div>
            </div>
            <div className="clear-both"></div>
        </div>
    );
}
