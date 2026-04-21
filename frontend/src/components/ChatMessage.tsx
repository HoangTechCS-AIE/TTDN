"use client";

import React, { useState } from "react";
import { ToolCall } from "@/lib/api";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import InlinePieChart from "@/components/InlinePieChart";

interface ChatMessageProps {
    role: "user" | "assistant";
    content: string;
    toolCall?: ToolCall | null;
    isLastMessage?: boolean;
    onConfirm?: (accept: boolean) => void;
}

function parsePendingForm(content: string) {
    const match = content.match(/\[\[PENDING_FORM:(leave|missing_checkin)\]\]/);
    const sanitized = content.replace(/\[\[PENDING_FORM:(leave|missing_checkin)\]\]/g, "").trim();
    return { sanitized, pendingFormType: match ? match[1] : null };
}

function parseBilingualContent(content: string) {
    const trimmed = content.trim();
    // Bắt "Tiếng Việt", có thể có ** hoặc :, không nhất thiết có xuống dòng
    const viHeading = /^(?:\*\*)?Tiếng\s*Việt(?:\*\*)?(?:\s*:|\n)?\s*/i;

    if (!viHeading.test(trimmed)) {
        return null;
    }

    const withoutViHeading = trimmed.replace(viHeading, "");

    // Bắt "English", có thể đứng ngay sau dấu chấm + khoảng trắng, có thể có ** hoặc :
    // Bắt buộc phải có : hoặc \n ở sau chữ English để tránh vô tình cắt nhầm từ "English" trong câu bình thường.
    const englishHeading = /(?:\n+|^|\s+)(?:\*\*)?English(?:\*\*)?(?:\s*:|\n)\s*/i;
    const englishMatch = englishHeading.exec(withoutViHeading);

    if (!englishMatch || englishMatch.index === undefined) {
        let vietnameseOnly = withoutViHeading.trim();
        if (!vietnameseOnly) {
            return null;
        }

        let source = null;
        const sourceRegex = /(?:\n|^)(?:Source|Nguồn)\s*:\s*([^\n]+)$/i;
        const sourceMatch = vietnameseOnly.match(sourceRegex);
        if (sourceMatch) {
            source = sourceMatch[1].trim();
            vietnameseOnly = vietnameseOnly.replace(sourceRegex, "").trim();
        }

        return {
            vietnamese: vietnameseOnly,
            english: "",
            source
        };
    }

    let vietnamese = withoutViHeading.slice(0, englishMatch.index).trim();
    let english = withoutViHeading
        .slice(englishMatch.index + englishMatch[0].length)
        .trim();

    let source = null;
    const sourceRegex = /(?:\n|^)(?:Source|Nguồn)\s*:\s*([^\n]+)$/i;

    // Extract source from english first
    const sourceMatchEn = english.match(sourceRegex);
    if (sourceMatchEn) {
        source = sourceMatchEn[1].trim();
        english = english.replace(sourceRegex, "").trim();
    } else {
        // Fallback extract from vietnamese
        const sourceMatchVi = vietnamese.match(sourceRegex);
        if (sourceMatchVi) {
            source = sourceMatchVi[1].trim();
            vietnamese = vietnamese.replace(sourceRegex, "").trim();
        }
    }

    if (!vietnamese) {
        return null;
    }

    return { vietnamese, english, source };
}

function MessageBody({ content }: { content: string }) {
    return (
        <div className="prose prose-zinc max-w-none text-[15px] leading-relaxed text-on-surface">
            <ReactMarkdown remarkPlugins={[remarkGfm]}>
                {content}
            </ReactMarkdown>
        </div>
    );
}

export default function ChatMessage({ role, content, toolCall, isLastMessage, onConfirm }: ChatMessageProps) {
    const isUser = role === "user";
    const { sanitized, pendingFormType } = parsePendingForm(content);
    const bilingualContent = !isUser ? parseBilingualContent(sanitized) : null;
    const [copied, setCopied] = useState(false);
    const [feedback, setFeedback] = useState<"up" | "down" | null>(null);

    const handleCopy = async () => {
        try {
            await navigator.clipboard.writeText(sanitized);
            setCopied(true);
            setTimeout(() => setCopied(false), 2000);
        } catch { /* ignore */ }
    };

    if (isUser) {
        return (
            <div className="flex justify-end animate-fade-in w-full mb-6">
                <div className="max-w-[82%] xl:max-w-[56rem] rounded-2xl bg-primary px-5 py-3.5 shadow-sm text-on-primary">
                    <p className="text-[15px] leading-relaxed whitespace-pre-wrap">{sanitized}</p>
                </div>
            </div>
        );
    }

    return (
        <div className="mb-8 w-full animate-fade-in flex px-2 sm:px-0 group">
            <div className="flex w-full gap-3 sm:gap-4 max-w-5xl">
                {/* Assistant Avatar */}
                <div className="flex-shrink-0 mt-1">
                    <div className="w-8 h-8 rounded-full bg-primary/10 flex items-center justify-center border border-primary/20">
                        <span className="material-symbols-outlined text-[18px] text-primary">smart_toy</span>
                    </div>
                </div>

                <div className="flex flex-col gap-1.5 flex-grow min-w-0">
                    <div className="ml-1 inline-flex items-center gap-2">
                        <span className="text-[13px] font-bold text-on-surface capitalize tracking-wide">ChatHRMS</span>
                    </div>

                    {/* Main Bubble */}
                    <div className="rounded-[20px] rounded-tl-sm bg-surface-container-low p-4 sm:p-5 shadow-sm border border-outline-variant/60 flex flex-col gap-4">

                        {bilingualContent ? (
                            <div className="flex flex-col gap-4">
                                {/* Vietnamese Block */}
                                <div className="flex flex-col gap-2.5 p-4 rounded-xl bg-surface border border-outline-variant/50 shadow-sm">
                                    <div className="inline-flex items-center gap-1.5">
                                        <span className="text-[12px] font-semibold tracking-wider uppercase text-on-surface-variant">Vietnamese</span>
                                    </div>
                                    <MessageBody content={bilingualContent.vietnamese} />
                                </div>

                                {/* English Block */}
                                {bilingualContent.english && (
                                    <div className="flex flex-col gap-2.5 p-4 rounded-xl bg-surface border border-outline-variant/50 shadow-sm">
                                        <div className="inline-flex items-center gap-1.5">
                                            <span className="text-[12px] font-semibold tracking-wider uppercase text-on-surface-variant">English</span>
                                        </div>
                                        <MessageBody content={bilingualContent.english} />
                                    </div>
                                )}

                                {/* Source citation if present */}
                                {bilingualContent.source && (
                                    <div className="mt-1 flex items-center gap-2 text-[13px] text-on-surface-variant px-1">
                                        <span className="material-symbols-outlined text-[16px]">menu_book</span>
                                        <span>Source: <span className="font-medium truncate">{bilingualContent.source}</span></span>
                                    </div>
                                )}
                            </div>
                        ) : (
                            <MessageBody content={sanitized} />
                        )}

                        {/* Charts / External Attachments */}
                        {!isUser && toolCall?.type === "chart" && (
                            <div className="mt-2 p-4 rounded-xl bg-surface border border-outline-variant/50 shadow-sm">
                                <InlinePieChart toolCall={toolCall} />
                            </div>
                        )}

                        {/* Interactive Forms / CTA */}
                        {isLastMessage && pendingFormType && onConfirm && (
                            <div className="mt-3 pt-4 border-t border-outline-variant/50 flex flex-wrap gap-2.5">
                                <button
                                    onClick={() => onConfirm(true)}
                                    className="flex items-center justify-center gap-2 rounded-xl bg-primary px-5 py-2 text-[13px] font-semibold text-on-primary transition-all hover:bg-primary/90 active:scale-95 shadow-sm min-w-[120px] h-10"
                                >
                                    <span className="material-symbols-outlined text-[18px]">check</span>
                                    Yes
                                </button>
                                <button
                                    onClick={() => onConfirm(false)}
                                    className="flex items-center justify-center gap-2 rounded-xl bg-surface px-5 py-2 text-[13px] font-semibold text-on-surface transition-all hover:bg-surface-variant active:scale-95 border border-outline-variant min-w-[120px] h-10"
                                >
                                    <span className="material-symbols-outlined text-[18px]">close</span>
                                    No
                                </button>
                            </div>
                        )}
                    </div>

                    {/* Action Toolbar */}
                    <div className="flex items-center gap-0.5 mt-1 ml-1 opacity-0 group-hover:opacity-100 transition-opacity duration-200">
                        <button
                            onClick={handleCopy}
                            className="flex items-center gap-1 px-2 py-1 rounded-lg text-on-surface-variant hover:bg-surface-container transition-colors text-[12px]"
                            title={copied ? "Copied!" : "Copy"}
                        >
                            <span className="material-symbols-outlined text-[16px]">{copied ? "check" : "content_copy"}</span>
                        </button>
                        <button
                            onClick={() => setFeedback(f => f === "up" ? null : "up")}
                            className={`flex items-center px-2 py-1 rounded-lg transition-colors text-[12px] ${feedback === "up" ? "text-primary bg-primary/10" : "text-on-surface-variant hover:bg-surface-container"}`}
                            title="Helpful"
                        >
                            <span className="material-symbols-outlined text-[16px]">thumb_up</span>
                        </button>
                        <button
                            onClick={() => setFeedback(f => f === "down" ? null : "down")}
                            className={`flex items-center px-2 py-1 rounded-lg transition-colors text-[12px] ${feedback === "down" ? "text-error bg-error/10" : "text-on-surface-variant hover:bg-surface-container"}`}
                            title="Not accurate"
                        >
                            <span className="material-symbols-outlined text-[16px]">thumb_down</span>
                        </button>
                    </div>
                </div>
            </div>
        </div>
    );
}
