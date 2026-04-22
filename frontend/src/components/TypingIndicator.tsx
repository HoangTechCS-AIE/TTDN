"use client";

import React from "react";

export default function TypingIndicator() {
    return (
        <div className="w-full animate-fade-in">
            <div className="max-w-[54rem]">
                <div className="inline-flex items-center gap-1 rounded-2xl border border-outline/70 bg-white px-4 py-3 shadow-[0_10px_24px_rgba(17,24,39,0.04)]">
                    <div className="typing-dot" />
                    <div className="typing-dot" />
                    <div className="typing-dot" />
                </div>
            </div>
        </div>
    );
}
