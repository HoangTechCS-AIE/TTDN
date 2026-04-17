"use client";

import React from "react";

export default function TypingIndicator() {
    return (
        <div className="mb-8 w-full animate-fade-in">
            <div className="inline-flex items-center gap-1 rounded-[24px] border border-outline/30 bg-surface-container-low/70 px-4 py-3 shadow-sm">
                <div className="typing-dot" />
                <div className="typing-dot" />
                <div className="typing-dot" />
            </div>
        </div>
    );
}
