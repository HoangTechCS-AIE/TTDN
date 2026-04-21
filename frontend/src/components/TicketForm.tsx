"use client";

import React, { useState } from "react";
import { FormToolCall, submitTicket } from "@/lib/api";

interface TicketFormProps {
    toolCall: FormToolCall;
    onComplete: (message: string) => void;
    onCancel: () => void;
}

export default function TicketForm({ toolCall, onComplete, onCancel }: TicketFormProps) {
    const [formData, setFormData] = useState<Record<string, string>>({});
    const [submitting, setSubmitting] = useState(false);
    const [error, setError] = useState("");

    const fields = toolCall.fields;

    const handleChange = (key: string, value: string) => {
        setFormData((prev) => ({ ...prev, [key]: value }));
    };

    const handleSubmit = async () => {
        // Validate required fields
        for (const [key, field] of Object.entries(fields)) {
            if (field.required && !formData[key]) {
                setError(`Please check: "${field.label}" is required.`);
                return;
            }
        }

        setSubmitting(true);
        setError("");

        try {
            await submitTicket(toolCall.form_type, formData);
            onComplete("✅ Ticket submitted. Do you need any other assistance?");
        } catch (err: unknown) {
            setError(err instanceof Error ? err.message : "System error while submitting ticket.");
        } finally {
            setSubmitting(false);
        }
    };

    const formTitle =
        toolCall.form_type === "leave"
            ? "Leave Request Form"
            : "Attendance Correction Form";

    return (
        <div className="my-6 w-full max-w-6xl animate-fade-in">
            <div className="w-full overflow-hidden rounded-2xl border border-outline bg-surface font-inter shadow-sm md:ml-12 md:w-[calc(100%-3rem)] xl:max-w-[72rem]">
                {/* Header */}
                <div className="px-6 py-5 border-b border-outline bg-surface">
                    <h3 className="text-base font-semibold font-headline text-on-surface">{formTitle}</h3>
                    <p className="text-sm text-on-surface-variant mt-1">
                        Please provide accurate information below.
                    </p>
                </div>

                {/* Form Fields */}
                <div className="grid grid-cols-1 gap-5 p-6 md:grid-cols-2">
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
                                    className="w-full bg-surface border border-outline rounded-xl px-4 py-3 text-base text-on-surface outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary transition-all shadow-sm appearance-none cursor-pointer"
                                >
                                    <option value="" disabled>Select an option</option>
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
                                    className="min-h-[144px] w-full resize-none rounded-xl border border-outline bg-surface px-4 py-3 text-base text-on-surface shadow-sm outline-none transition-all placeholder:text-on-surface-variant focus:border-primary focus:ring-2 focus:ring-primary/20"
                                    placeholder={`Enter ${field.label.toLowerCase()}...`}
                                />
                            ) : (
                                <input
                                    type={field.type}
                                    value={formData[key] || ""}
                                    onChange={(e) => handleChange(key, e.target.value)}
                                    className="w-full bg-surface border border-outline rounded-xl px-4 py-3 text-base text-on-surface outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary transition-all placeholder:text-on-surface-variant shadow-sm"
                                    placeholder={`Enter ${field.label.toLowerCase()}...`}
                                />
                            )}
                        </div>
                    ))}

                    {error && (
                        <div className="md:col-span-2 bg-error/10 border border-error/20 p-4 rounded-xl text-sm text-error font-medium flex items-center gap-2">
                            <span className="material-symbols-outlined text-[18px]">error</span>
                            {error}
                        </div>
                    )}
                </div>

                {/* Actions */}
                <div className="px-6 py-5 bg-surface-container-low flex justify-end gap-3 rounded-b-2xl">
                    <button
                        onClick={onCancel}
                        disabled={submitting}
                        className="px-6 py-2.5 text-sm font-medium text-on-surface-variant bg-transparent hover:bg-surface-container transition-colors rounded-full disabled:opacity-50"
                    >
                        Cancel
                    </button>
                    <button
                        onClick={handleSubmit}
                        disabled={submitting}
                        className="px-6 py-2.5 text-sm font-medium text-on-primary bg-primary hover:bg-primary-container transition-all rounded-full disabled:opacity-50 flex items-center gap-2"
                    >
                        {submitting ? "Submitting..." : "Submit Ticket"}
                    </button>
                </div>
            </div>
            <div className="clear-both"></div>
        </div>
    );
}
