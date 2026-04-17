"use client";

import React from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

interface ChatMessageProps {
    role: "user" | "assistant";
    content: string;
}

function sanitizeChatContent(content: string) {
    return content.replace(/\[\[PENDING_FORM:(leave|missing_checkin)\]\]/g, "").trim();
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

export default function ChatMessage({ role, content }: ChatMessageProps) {
    const isUser = role === "user";
    const sanitizedContent = sanitizeChatContent(content);
    const bilingualContent = !isUser ? parseBilingualContent(sanitizedContent) : null;

    if (isUser) {
        return (
            <div className="flex justify-end animate-fade-in w-full mb-6">
                <div className="max-w-[82%] xl:max-w-[56rem] rounded-[24px] border border-outline/30 bg-surface-container-low px-5 py-3">
                    <p className="text-on-surface text-[15px] leading-relaxed whitespace-pre-wrap">{sanitizedContent}</p>
                </div>
            </div>
        );
    }

    return (
        <div className="mb-8 w-full animate-fade-in">
            <div className="w-full rounded-[28px] border border-outline/30 bg-surface-container-low/70 px-5 py-5 shadow-sm">
                {bilingualContent ? (
                    <div className="rounded-2xl bg-surface/85 px-4 py-4 md:px-5">
                        <section>
                            <div className="mb-3 inline-flex items-center rounded-full border border-outline/20 bg-on-surface px-2.5 py-1 text-[11px] font-semibold uppercase tracking-[0.16em] text-surface">
                                VI
                            </div>
                            <MessageBody content={bilingualContent.vietnamese} />
                        </section>

                        {bilingualContent.english && (
                            <>
                                <div className="my-5 h-px w-full bg-outline/15" />

                                <section>
                                    <div className="mb-3 inline-flex items-center rounded-full border border-outline/20 bg-surface-container-high px-2.5 py-1 text-[11px] font-semibold uppercase tracking-[0.16em] text-on-surface-variant">
                                        EN
                                    </div>
                                    <MessageBody content={bilingualContent.english} />
                                </section>
                            </>
                        )}
                    </div>
                ) : (
                    <div className="rounded-2xl bg-surface/80 p-4">
                        <MessageBody content={sanitizedContent} />
                    </div>
                )}
            </div>
        </div>
    );
}
