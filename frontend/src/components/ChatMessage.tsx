"use client";

import React, { useState } from "react";
import { ToolCall } from "@/lib/api";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import InlinePieChart from "@/components/InlinePieChart";
import { Check, Copy, ThumbsUp, ThumbsDown } from "lucide-react";
import { useLang, useT } from "@/lib/i18n";

interface ChatMessageProps {
    role: "user" | "assistant";
    content: string;
    toolCall?: ToolCall | null;
    isLastMessage?: boolean;
    onConfirm?: (accept: boolean) => void;
}

function parsePendingForm(content: string) {
    const pattern = /\[\[PENDING_TICKET:[A-Za-z0-9_\-=]+\]\]/g;
    const match = content.match(pattern);
    const sanitized = content.replace(pattern, "").trim();
    return { sanitized, pendingFormType: match ? "pending" : null };
}

function extractSource(content: string) {
    const sourceRegex = /(?:\n|^)(?:Source|Nguồn)\s*:\s*([^\n]+)$/i;
    const sourceMatch = content.match(sourceRegex);

    return {
        source: sourceMatch ? sourceMatch[1].trim() : null,
        content: content.replace(sourceRegex, "").trim(),
    };
}

// The bot cites as `[Nguồn: ...]`, sometimes after the English part; lift it out so the
// hidden supplement can't swallow it and the source chip always shows it.
const CITATION_REGEX = /\[(?:Nguồn|Source)\s*:\s*([^\]]+)\]/gi;

function parseBilingualContent(content: string) {
    const cited = Array.from(new Set(Array.from(content.matchAll(CITATION_REGEX), (m) => m[1].trim())));
    const trimmed = content.replace(CITATION_REGEX, "").trim();
    const headingRegex =
        /(?:^|\n+)\s*(?:#{1,6}\s*)?(?:\*\*)?\s*(Tiếng\s*Việt|Vietnamese|English)(?:\*\*)?\s*(?::)?\s*\n*/gi;
    const matches = Array.from(trimmed.matchAll(headingRegex));

    if (matches.length === 0) {
        return null;
    }

    let vietnamese = "";
    let english = "";

    matches.forEach((match, index) => {
        const label = match[1].toLowerCase();
        const sectionStart = (match.index ?? 0) + match[0].length;
        const sectionEnd =
            index + 1 < matches.length ? matches[index + 1].index ?? trimmed.length : trimmed.length;
        const sectionContent = trimmed.slice(sectionStart, sectionEnd).trim();

        if (!sectionContent) {
            return;
        }

        if (label.includes("english")) {
            english = sectionContent;
            return;
        }

        vietnamese = sectionContent;
    });

    if (!english && !vietnamese) {
        return null;
    }

    const englishSection = extractSource(english);
    const vietnameseSection = extractSource(vietnamese);

    return {
        english: englishSection.content,
        vietnamese: vietnameseSection.content,
        source: cited.join(", ") || englishSection.source || vietnameseSection.source,
    };
}

function MessageBody({ content, secondary = false }: { content: string; secondary?: boolean }) {
    return (
        <div
            className={`prose prose-zinc max-w-none text-[15px] leading-7 prose-headings:text-on-surface prose-p:my-3 prose-li:my-1 prose-strong:text-on-surface prose-code:text-[0.9em] ${secondary
                ? "prose-p:text-on-surface-variant prose-li:text-on-surface-variant text-on-surface-variant"
                : "prose-p:text-on-surface prose-li:text-on-surface text-on-surface"
                }`}
        >
            <ReactMarkdown remarkPlugins={[remarkGfm]}>
                {content}
            </ReactMarkdown>
        </div>
    );
}

export default function ChatMessage({
    role,
    content,
    toolCall,
    isLastMessage,
    onConfirm,
}: ChatMessageProps) {
    const isUser = role === "user";
    const { sanitized, pendingFormType } = parsePendingForm(content);
    const bilingualContent = !isUser ? parseBilingualContent(sanitized) : null;
    const lang = useLang();
    const t = useT();
    // The UI language's part is primary; the other language is the reveal-on-demand supplement.
    const [firstPart, secondPart] = lang === "vi"
        ? [bilingualContent?.vietnamese, bilingualContent?.english]
        : [bilingualContent?.english, bilingualContent?.vietnamese];
    const hasSupplement = Boolean(firstPart && secondPart);
    const primaryContent = bilingualContent ? firstPart || secondPart || "" : sanitized;
    const [showSupplement, setShowSupplement] = useState(false);
    const [copied, setCopied] = useState(false);
    const [feedback, setFeedback] = useState<"up" | "down" | null>(null);

    const handleCopy = async () => {
        try {
            await navigator.clipboard.writeText(sanitized);
            setCopied(true);
            setTimeout(() => setCopied(false), 2000);
        } catch {
            // Ignore clipboard failures in unsupported contexts.
        }
    };

    if (isUser) {
        return (
            <div className="flex w-full justify-end animate-fade-in">
                <div className="max-w-[82%] rounded-2xl bg-primary px-4 py-3 text-on-primary shadow-sm sm:max-w-[40rem]">
                    <p className="whitespace-pre-wrap text-[14px] leading-7 sm:text-[15px]">{sanitized}</p>
                </div>
            </div>
        );
    }

    return (
        <div className="group w-full animate-fade-in">
            <div className="max-w-[54rem]">
                <div className="rounded-3xl border border-outline/70 bg-white px-5 py-4 shadow-[0_10px_28px_rgba(17,24,39,0.04)] sm:px-6 sm:py-5">
                    <MessageBody content={primaryContent} />

                    {hasSupplement && showSupplement && (
                        <div className="mt-5 border-t border-outline/60 pt-4">
                            <div className="mb-2 text-[11px] font-semibold uppercase tracking-[0.18em] text-on-surface-variant">
                                {t("Vietnamese", "English")}
                            </div>
                            <MessageBody content={secondPart!} secondary />
                        </div>
                    )}

                    {toolCall?.type === "chart" && (
                        <div className="mt-5 border-t border-outline/60 pt-4">
                            <InlinePieChart toolCall={toolCall} />
                        </div>
                    )}

                    {isLastMessage && pendingFormType && onConfirm && (
                        <div className="mt-5 flex flex-wrap gap-2 border-t border-outline/60 pt-4">
                            <button
                                onClick={() => onConfirm(true)}
                                className="inline-flex h-10 min-w-[112px] items-center justify-center rounded-xl bg-primary px-4 text-[13px] font-medium text-on-primary transition hover:opacity-90"
                            >
                                {t("Yes", "Có")}
                            </button>
                            <button
                                onClick={() => onConfirm(false)}
                                className="inline-flex h-10 min-w-[112px] items-center justify-center rounded-xl border border-outline bg-surface px-4 text-[13px] font-medium text-on-surface transition hover:bg-surface-container-low"
                            >
                                {t("No", "Không")}
                            </button>
                        </div>
                    )}

                    {(hasSupplement || bilingualContent?.source) && (
                        <div className="mt-4 flex flex-wrap items-center gap-2 text-[12px] text-on-surface-variant">
                            {hasSupplement && (
                                <button
                                    type="button"
                                    onClick={() => setShowSupplement((value) => !value)}
                                    className="inline-flex items-center rounded-full border border-outline/80 px-2.5 py-1 font-medium transition hover:bg-surface-container-low"
                                    aria-expanded={showSupplement}
                                >
                                    {showSupplement ? t("Hide VIE", "Ẩn EN") : t("Show VIE", "Hiện EN")}
                                </button>
                            )}

                            {bilingualContent?.source && (
                                <span className="break-words rounded-2xl bg-surface-container-low px-2.5 py-1">
                                    {t("Source:", "Nguồn:")} {bilingualContent.source}
                                </span>
                            )}
                        </div>
                    )}
                </div>

                <div className="mt-1.5 flex items-center gap-1 pl-1 opacity-100 transition-opacity duration-200 sm:opacity-0 sm:group-hover:opacity-100">
                    <button
                        onClick={handleCopy}
                        className="flex h-8 w-8 items-center justify-center rounded-lg text-on-surface-variant transition-colors hover:bg-surface-container-low"
                        title={copied ? t("Copied", "Đã sao chép") : t("Copy", "Sao chép")}
                    >
                        {copied ? <Check size={15} strokeWidth={1.5} /> : <Copy size={15} strokeWidth={1.5} />}
                    </button>
                    <button
                        onClick={() => setFeedback((value) => (value === "up" ? null : "up"))}
                        className={`flex h-8 w-8 items-center justify-center rounded-lg transition-colors ${feedback === "up"
                            ? "bg-primary/10 text-primary"
                            : "text-on-surface-variant hover:bg-surface-container-low"
                            }`}
                        title={t("Helpful", "Hữu ích")}
                    >
                        <ThumbsUp size={15} strokeWidth={1.5} />
                    </button>
                    <button
                        onClick={() => setFeedback((value) => (value === "down" ? null : "down"))}
                        className={`flex h-8 w-8 items-center justify-center rounded-lg transition-colors ${feedback === "down"
                            ? "bg-error/10 text-error"
                            : "text-on-surface-variant hover:bg-surface-container-low"
                            }`}
                        title={t("Not accurate", "Chưa chính xác")}
                    >
                        <ThumbsDown size={15} strokeWidth={1.5} />
                    </button>
                </div>
            </div>
        </div>
    );
}
