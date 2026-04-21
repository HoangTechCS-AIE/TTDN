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
        <div className="w-full flex flex-col gap-2">
            {attachedFile && (
                <div className="flex items-center gap-2 bg-surface-container-low px-3 py-2 rounded-xl self-start max-w-[80%] border border-outline/30 animate-fade-in shadow-sm">
                    <span className="material-symbols-outlined text-[18px] text-primary">description</span>
                    <span className="text-[13px] text-on-surface font-medium truncate">{attachedFile.name}</span>
                    <button
                        onClick={() => setAttachedFile(null)}
                        className="w-5 h-5 flex items-center justify-center rounded-full hover:bg-outline transition-colors ml-1 text-on-surface focus:outline-none"
                    >
                        <span className="material-symbols-outlined text-[14px]">close</span>
                    </button>
                </div>
            )}

            <div className="w-full bg-surface border border-outline shadow-sm rounded-[32px] flex items-end p-2 gap-2 relative transition-all focus-within:border-outline-variant focus-within:shadow-md">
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
                    className="w-10 h-10 mb-[2px] shrink-0 flex items-center justify-center rounded-full text-on-surface-variant hover:bg-surface-container transition-colors disabled:opacity-50"
                    title="Attach .docx file"
                >
                    <span className="material-symbols-outlined text-[24px]">attach_file</span>
                </button>

                <div className="flex-1 min-h-[44px] flex items-center py-2.5">
                    <label className="sr-only" htmlFor="chat-input">Message ChatHRMS</label>
                    <textarea
                        id="chat-input"
                        ref={textareaRef}
                        value={value}
                        onChange={(e) => setValue(e.target.value)}
                        onKeyDown={handleKeyDown}
                        placeholder={placeholder || (attachedFile ? "Add a message about this document..." : "Message ChatHRMS...")}
                        rows={1}
                        className="w-full bg-transparent border-none focus:ring-0 text-on-surface placeholder:text-on-surface-variant px-2 resize-none overflow-hidden outline-none flex items-center text-[15px] leading-relaxed"
                        style={{ minHeight: "24px", maxHeight: "200px" }}
                    />
                </div>

                <button
                    onClick={handleSubmit}
                    disabled={disabled || (!value.trim() && !attachedFile)}
                    className={`w-10 h-10 mb-[2px] shrink-0 flex items-center justify-center rounded-full transition-all duration-200 
                        ${(value.trim() || attachedFile) && !disabled ? 'bg-primary text-on-primary shadow-sm hover:opacity-90 active:scale-95' : 'bg-surface-container text-on-surface-variant/40'}`}
                >
                    <span className="material-symbols-outlined text-[20px]">arrow_upward</span>
                </button>
            </div>
        </div>
    );
}
