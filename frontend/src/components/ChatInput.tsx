"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { Paperclip, ArrowUp, FileText, X } from "lucide-react";
import { useT } from "@/lib/i18n";

interface ChatInputProps {
    onSend: (message: string, file?: File) => void;
    disabled?: boolean;
    placeholder?: string;
}

export default function ChatInput({ onSend, disabled, placeholder }: ChatInputProps) {
    const [value, setValue] = useState("");
    const [attachedFile, setAttachedFile] = useState<File | null>(null);
    const textareaRef = useRef<HTMLTextAreaElement>(null);
    const fileInputRef = useRef<HTMLInputElement>(null);
    const shouldRestoreFocusRef = useRef(false);
    const t = useT();

    const focusTextarea = useCallback(() => {
        window.requestAnimationFrame(() => {
            if (!textareaRef.current) return;

            textareaRef.current.focus();
            const cursorPosition = textareaRef.current.value.length;
            textareaRef.current.setSelectionRange(cursorPosition, cursorPosition);
        });
    }, []);

    useEffect(() => {
        if (textareaRef.current) {
            textareaRef.current.style.height = "auto";
            textareaRef.current.style.height = Math.min(textareaRef.current.scrollHeight, 160) + "px";
        }
    }, [value]);

    useEffect(() => {
        if (!disabled && shouldRestoreFocusRef.current) {
            shouldRestoreFocusRef.current = false;
            focusTextarea();
        }
    }, [disabled, focusTextarea]);

    const handleSubmit = () => {
        const trimmed = value.trim();
        if (!trimmed && !attachedFile) return;
        if (disabled) return;

        shouldRestoreFocusRef.current = true;
        onSend(trimmed || t("Please check the attached document.", "Vui lòng xem tài liệu đính kèm."), attachedFile || undefined);
        setValue("");
        setAttachedFile(null);
        focusTextarea();
    };

    const handleKeyDown = (e: React.KeyboardEvent) => {
        if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            handleSubmit();
        }
    };

    const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
        const file = e.target.files?.[0];
        if (file) {
            if (!file.name.endsWith(".docx")) {
                alert(t("Only .docx files are supported.", "Chỉ hỗ trợ tệp .docx."));
                return;
            }
            setAttachedFile(file);
        }
        if (fileInputRef.current) fileInputRef.current.value = "";
    };

    return (
        <div className="flex w-full flex-col gap-2">
            {attachedFile && (
                <div className="inline-flex max-w-[80%] items-center gap-2 self-start rounded-2xl border border-gray-200 bg-white px-3 py-2 text-[13px] text-gray-800 shadow-sm animate-fade-in">
                    <FileText size={17} className="text-gray-500" />
                    <span className="truncate font-medium">{attachedFile.name}</span>
                    <button
                        onClick={() => setAttachedFile(null)}
                        className="ml-1 flex h-5 w-5 items-center justify-center rounded-full text-gray-400 transition-colors hover:bg-gray-100 hover:text-gray-600 focus:outline-none"
                    >
                        <X size={14} />
                    </button>
                </div>
            )}

            <div className="relative flex items-center w-full bg-white border border-gray-200 rounded-[28px] shadow-sm hover:shadow-md transition-shadow focus-within:shadow-md focus-within:border-gray-300">
                <input
                    type="file"
                    ref={fileInputRef}
                    onChange={handleFileChange}
                    accept=".docx"
                    className="hidden"
                />

                <button
                    type="button"
                    onClick={() => fileInputRef.current?.click()}
                    disabled={disabled}
                    className="p-3.5 pl-4 px-3 text-gray-400 hover:text-gray-600 rounded-l-full flex-shrink-0 transition-colors disabled:opacity-50"
                    title={t("Attach .docx file", "Đính kèm tệp .docx")}
                >
                    <Paperclip size={18} />
                </button>

                <div className="flex min-h-[40px] flex-1 items-center py-3">
                    <label className="sr-only" htmlFor="chat-input">{t("Message ChatHRMS", "Nhắn tin cho ChatHRMS")}</label>
                    <textarea
                        id="chat-input"
                        ref={textareaRef}
                        value={value}
                        onChange={(e) => setValue(e.target.value)}
                        onKeyDown={handleKeyDown}
                        placeholder={placeholder || (attachedFile ? t("Add a message about this document...", "Thêm lời nhắn về tài liệu này...") : t("Ask ChatHRMS anything...", "Hỏi ChatHRMS bất cứ điều gì..."))}
                        rows={1}
                        className="flex w-full resize-none items-center overflow-hidden border-none bg-transparent px-1 text-[15px] leading-6 text-gray-800 outline-none placeholder:text-gray-400 focus:ring-0"
                        style={{ minHeight: "24px", maxHeight: "180px" }}
                    />
                </div>

                <button
                    onClick={handleSubmit}
                    disabled={disabled || (!value.trim() && !attachedFile)}
                    className={`p-2 mr-2 rounded-full flex-shrink-0 transition-all duration-200 flex items-center justify-center ${(value.trim() || attachedFile) && !disabled
                            ? "bg-black text-white hover:bg-gray-800 shadow-sm active:scale-95"
                            : "bg-gray-100 text-gray-400"
                        }`}
                >
                    <ArrowUp size={18} strokeWidth={2.5} />
                </button>
            </div>
        </div>
    );
}
