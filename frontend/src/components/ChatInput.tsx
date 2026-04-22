"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";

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
        onSend(trimmed || "Please check the attached document.", attachedFile || undefined);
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
                alert("Only .docx files are supported.");
                return;
            }
            setAttachedFile(file);
        }
        if (fileInputRef.current) fileInputRef.current.value = "";
    };

    return (
        <div className="flex w-full flex-col gap-2">
            {attachedFile && (
                <div className="inline-flex max-w-[80%] items-center gap-2 self-start rounded-2xl border border-outline/70 bg-white px-3 py-2 text-[13px] text-on-surface shadow-sm animate-fade-in">
                    <span className="material-symbols-outlined text-[17px] text-on-surface-variant">description</span>
                    <span className="truncate font-medium">{attachedFile.name}</span>
                    <button
                        onClick={() => setAttachedFile(null)}
                        className="ml-1 flex h-5 w-5 items-center justify-center rounded-full text-on-surface-variant transition-colors hover:bg-surface-container-low focus:outline-none"
                    >
                        <span className="material-symbols-outlined text-[14px]">close</span>
                    </button>
                </div>
            )}

            <div className="flex w-full items-end gap-2 rounded-[24px] border border-outline/80 bg-white px-3 py-2 shadow-[0_12px_30px_rgba(17,24,39,0.06)] transition-all focus-within:border-outline focus-within:shadow-[0_14px_34px_rgba(17,24,39,0.08)]">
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
                    className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl text-on-surface-variant transition-colors hover:bg-surface-container-low disabled:opacity-50"
                    title="Attach .docx file"
                >
                    <span className="material-symbols-outlined text-[20px]">attach_file</span>
                </button>

                <div className="flex min-h-[40px] flex-1 items-center py-1">
                    <label className="sr-only" htmlFor="chat-input">Message ChatHRMS</label>
                    <textarea
                        id="chat-input"
                        ref={textareaRef}
                        value={value}
                        onChange={(e) => setValue(e.target.value)}
                        onKeyDown={handleKeyDown}
                        placeholder={placeholder || (attachedFile ? "Add a message about this document..." : "Message ChatHRMS...")}
                        rows={1}
                        className="flex w-full resize-none items-center overflow-hidden border-none bg-transparent px-1 text-[14px] leading-6 text-on-surface outline-none placeholder:text-on-surface-variant focus:ring-0"
                        style={{ minHeight: "24px", maxHeight: "180px" }}
                    />
                </div>

                <button
                    onClick={handleSubmit}
                    disabled={disabled || (!value.trim() && !attachedFile)}
                    className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-xl transition-all duration-200 ${(value.trim() || attachedFile) && !disabled
                        ? "bg-primary text-on-primary shadow-sm hover:opacity-90 active:scale-95"
                        : "bg-surface-container-low text-on-surface-variant/40"
                        }`}
                >
                    <span className="material-symbols-outlined text-[18px]">arrow_upward</span>
                </button>
            </div>
        </div>
    );
}
