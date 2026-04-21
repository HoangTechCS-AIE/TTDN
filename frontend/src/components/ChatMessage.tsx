"use client";

import React from "react";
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
    const viHeading = /^Tiếng Việt\s*\n/i;

    if (!viHeading.test(trimmed)) {
        return null;
    }

    const withoutViHeading = trimmed.replace(viHeading, "");
    const englishHeading = /\n+English\s*\n/i;
    const englishMatch = englishHeading.exec(withoutViHeading);

    if (!englishMatch || englishMatch.index === undefined) {
        const vietnameseOnly = withoutViHeading.trim();
        if (!vietnameseOnly) {
            return null;
        }

        return {
            vietnamese: vietnameseOnly,
            english: "",
        };
    }

    const vietnamese = withoutViHeading.slice(0, englishMatch.index).trim();
    const english = withoutViHeading
        .slice(englishMatch.index + englishMatch[0].length)
        .trim();

    if (!vietnamese) {
        return null;
    }

    return { vietnamese, english };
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

    if (isUser) {
        return (
            <div className="flex justify-end animate-fade-in w-full mb-6">
                <div className="max-w-[82%] xl:max-w-[56rem] rounded-2xl bg-surface-container px-5 py-3.5 shadow-sm">
                    <p className="text-on-surface text-[15px] leading-relaxed whitespace-pre-wrap">{sanitized}</p>
                </div>
            </div>
        );
    }

    return (
        <div className="mb-8 w-full animate-fade-in flex">
            {/* Optional AI Avatar placeholder if desired in the future */}
            <div className="flex-grow max-w-full">
                {bilingualContent ? (
                    <div className="w-full flex flex-col gap-6">
                        <section>
                            <div className="mb-2 inline-flex items-center gap-1.5 object-contain">
                                <span className="material-symbols-outlined text-[16px] text-primary">psychology</span>
                                <span className="text-[12px] font-bold text-on-surface">Tiếng Việt</span>
                            </div>
                            <MessageBody content={bilingualContent.vietnamese} />
                        </section>

                        {bilingualContent.english && (
                            <>
                                <div className="h-px w-12 bg-outline" />

                                <section>
                                    <div className="mb-2 inline-flex items-center gap-1.5 object-contain">
                                        <span className="material-symbols-outlined text-[16px] text-on-surface-variant">language</span>
                                        <span className="text-[12px] font-bold text-on-surface-variant">English</span>
                                    </div>
                                    <MessageBody content={bilingualContent.english} />
                                </section>
                            </>
                        )}
                    </div>
                ) : (
                    <div className="w-full">
                        <div className="mb-2 inline-flex items-center gap-1.5 object-contain">
                            <span className="material-symbols-outlined text-[16px] text-primary">psychology</span>
                            <span className="text-[12px] font-bold text-on-surface">ChatHRMS</span>
                        </div>
                        <MessageBody content={sanitized} />
                    </div>
                )}

                {!isUser && toolCall?.type === "chart" && (
                    <div className="mt-4">
                        <InlinePieChart toolCall={toolCall} />
                    </div>
                )}

                {isLastMessage && pendingFormType && onConfirm && (
                    <div className="mt-5 flex flex-wrap gap-3 animate-fade-in">
                        <button
                            onClick={() => onConfirm(true)}
                            className="flex items-center gap-2 rounded-xl bg-primary px-5 py-2.5 text-[14px] font-semibold text-on-primary transition-all hover:bg-primary-container active:scale-95 shadow-sm"
                        >
                            <span className="material-symbols-outlined text-[18px]">check_circle</span>
                            Accept
                        </button>
                        <button
                            onClick={() => onConfirm(false)}
                            className="flex items-center gap-2 rounded-xl bg-surface-container px-5 py-2.5 text-[14px] font-semibold text-on-surface transition-all hover:bg-surface-container-high active:scale-95 border border-outline"
                        >
                            <span className="material-symbols-outlined text-[18px]">cancel</span>
                            Reject
                        </button>
                    </div>
                )}
            </div>
        </div>
    );
}
