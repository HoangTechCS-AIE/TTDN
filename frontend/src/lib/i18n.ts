"use client";

import { useCallback, useSyncExternalStore } from "react";

export type Lang = "en" | "vi";

const STORAGE_KEY = "chathrms_lang";
const listeners = new Set<() => void>();

function readLang(): Lang {
  try {
    return localStorage.getItem(STORAGE_KEY) === "vi" ? "vi" : "en";
  } catch {
    return "en";
  }
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

export function setLang(lang: Lang) {
  try {
    localStorage.setItem(STORAGE_KEY, lang);
  } catch {
    // Private mode or blocked storage: the choice lasts until reload.
  }
  listeners.forEach((listener) => listener());
}

/** The UI language. The server render and hydration use "en", then the saved choice applies. */
export function useLang(): Lang {
  return useSyncExternalStore(subscribe, readLang, () => "en");
}

/** `t("Save", "Lưu")` picks the text for the current language; `t` changes only when the language does. */
export function useT() {
  const lang = useLang();
  return useCallback((en: string, vi: string) => (lang === "vi" ? vi : en), [lang]);
}
