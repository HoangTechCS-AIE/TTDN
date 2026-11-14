"use client";

import { useEffect } from "react";
import { setLang, useLang, type Lang } from "@/lib/i18n";

const OPTIONS: ReadonlyArray<{ value: Lang; label: string }> = [
  { value: "en", label: "EN" },
  { value: "vi", label: "VI" },
];

export default function LangToggle({ className = "" }: { className?: string }) {
  const lang = useLang();

  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);

  return (
    <div
      role="group"
      aria-label={lang === "vi" ? "Ngôn ngữ" : "Language"}
      className={`inline-flex shrink-0 rounded-lg border border-outline/80 p-0.5 text-[12px] font-semibold ${className}`}
    >
      {OPTIONS.map((option) => (
        <button
          key={option.value}
          type="button"
          onClick={() => setLang(option.value)}
          aria-pressed={lang === option.value}
          className={`rounded-md px-2 py-1 transition-colors ${lang === option.value
            ? "bg-primary text-on-primary"
            : "text-on-surface-variant hover:bg-surface-container-low"
            }`}
        >
          {option.label}
        </button>
      ))}
    </div>
  );
}
