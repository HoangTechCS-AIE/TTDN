import { useEffect, useRef, useState } from 'react';
import { getLlmConfig, updateLlmConfig, LlmConfig } from "@/lib/api";
import { useLang, useT, type Lang } from "@/lib/i18n";

const inputClassName = "px-3.5 py-2.5 rounded-xl border border-gray-200 bg-white text-[14px] focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 transition-all";

function formatUpdatedAt(value: string | null, lang: Lang) {
    if (!value) return null;
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? value : date.toLocaleString(lang === "vi" ? "vi-VN" : "en-US", { dateStyle: "medium", timeStyle: "short" });
}

export default function LlmSettings() {
    const lang = useLang();
    const t = useT();
    const [config, setConfig] = useState<LlmConfig | null>(null);
    const [baseUrl, setBaseUrl] = useState("");
    const [model, setModel] = useState("");
    const [saving, setSaving] = useState(false);
    const [message, setMessage] = useState("");
    const [error, setError] = useState("");
    // The API key stays in the uncontrolled input only, never in React state.
    const apiKeyRef = useRef<HTMLInputElement>(null);

    const applyConfig = (next: LlmConfig) => {
        setConfig(next);
        setBaseUrl(next.base_url);
        setModel(next.model);
    };

    useEffect(() => {
        let active = true;
        getLlmConfig()
            .then((data) => { if (active) applyConfig(data); })
            .catch((err: unknown) => { if (active) setError(err instanceof Error ? err.message : t("Error loading LLM configuration", "Lỗi khi tải cấu hình LLM")); });
        return () => { active = false; };
        // Load once on mount; `t` changes identity every render, so it is left out on purpose.
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, []);

    const endpointChanged = config !== null && baseUrl.trim() !== config.base_url;

    const handleSave = async (e: React.FormEvent<HTMLFormElement>) => {
        e.preventDefault();
        setSaving(true);
        setMessage("");
        setError("");
        try {
            const updated = await updateLlmConfig({
                base_url: baseUrl.trim(),
                model: model.trim(),
                api_key: apiKeyRef.current?.value.trim() || null,
            });
            applyConfig(updated);
            if (apiKeyRef.current) apiKeyRef.current.value = "";
            setMessage(t("LLM configuration saved.", "Đã lưu cấu hình LLM."));
        } catch (err: unknown) {
            setError(err instanceof Error ? err.message : t("Error saving LLM configuration", "Lỗi khi lưu cấu hình LLM"));
        } finally {
            setSaving(false);
        }
    };

    const updatedAt = formatUpdatedAt(config?.updated_at ?? null, lang);
    const keyPlaceholder = config?.has_api_key
        ? t("Leave blank to keep the current key", "Để trống để giữ khoá hiện tại") + (config.api_key_hint ? ` (${config.api_key_hint})` : "")
        : t("No key set. Leave blank if the endpoint needs none", "Chưa có khoá. Để trống nếu endpoint không cần khoá");

    return (
        <div className="flex flex-col gap-6 animate-in fade-in slide-in-from-bottom-4 duration-500">
            <div>
                <h2 className="text-2xl font-semibold tracking-tight">{t("LLM Settings", "Cấu hình LLM")}</h2>
                <p className="text-sm text-gray-500 mt-1">{t("Configure the language model endpoint that powers the chat assistant.", "Cấu hình endpoint mô hình ngôn ngữ dùng cho trợ lý chat.")}</p>
            </div>

            {message && (
                <p role="status" className="text-sm font-medium text-emerald-700 bg-emerald-50 px-4 py-3 rounded-xl border border-emerald-100">
                    {message}
                </p>
            )}
            {error && (
                <p role="alert" className="text-sm font-medium text-red-700 bg-red-50 px-4 py-3 rounded-xl border border-red-100">
                    {error}
                </p>
            )}

            {!config ? (
                !error && <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-12 text-center text-sm font-medium text-gray-500">{t("Loading LLM configuration...", "Đang tải cấu hình LLM...")}</div>
            ) : (
                <div className="bg-white rounded-2xl border border-gray-100 shadow-sm overflow-hidden max-w-2xl">
                    <div className="p-5 border-b border-gray-100 flex items-center justify-between gap-4">
                        <h3 className="font-semibold tracking-tight text-gray-900">{t("Chat Model", "Mô hình chat")}</h3>
                        <span className="inline-flex items-center px-2 py-0.5 rounded text-[10px] font-bold bg-gray-100 text-gray-600 tracking-wider uppercase">
                            {config.source === "env" ? t("Environment", "Biến môi trường") : t("Database", "Cơ sở dữ liệu")}
                        </span>
                    </div>
                    <p className="px-6 pt-5 text-sm text-gray-500">
                        {config.source === "env"
                            ? t("Currently using the server environment variables. It has not been edited from the admin panel yet.", "Đang dùng biến môi trường của máy chủ. Cấu hình chưa được chỉnh sửa từ trang quản trị.")
                            : `${t("Saved in the database", "Đã lưu trong cơ sở dữ liệu")}${config.updated_by ? ` ${t("by", "bởi")} ${config.updated_by}` : ""}${updatedAt ? ` ${t("on", "lúc")} ${updatedAt}` : ""}.`}
                    </p>
                    <form onSubmit={handleSave} className="flex flex-col p-6 gap-5">
                        <label className="flex flex-col gap-1.5">
                            <span className="text-[13px] font-semibold text-gray-900">{t("Endpoint (base URL)", "Endpoint (base URL)")}</span>
                            <input type="url" required placeholder="https://api.openai.com/v1" value={baseUrl} onChange={e => setBaseUrl(e.target.value)} className={inputClassName} />
                            {endpointChanged && (
                                <span id="llm-endpoint-note" className="text-xs font-medium text-amber-700">
                                    {t("Changing the endpoint requires re-entering the API key.", "Khi đổi endpoint, bạn cần nhập lại khoá API.")}
                                </span>
                            )}
                        </label>
                        <label className="flex flex-col gap-1.5">
                            <span className="text-[13px] font-semibold text-gray-900">{t("Model", "Mô hình")}</span>
                            <input required placeholder="gpt-4o-mini" value={model} onChange={e => setModel(e.target.value)} className={inputClassName} />
                        </label>
                        <label className="flex flex-col gap-1.5">
                            <span className="text-[13px] font-semibold text-gray-900">{t("API Key", "Khoá API")}</span>
                            <input
                                ref={apiKeyRef}
                                type="password"
                                autoComplete="new-password"
                                required={endpointChanged}
                                aria-describedby={endpointChanged ? "llm-endpoint-note" : undefined}
                                placeholder={endpointChanged ? t("Enter the API key for the new endpoint", "Nhập khoá API cho endpoint mới") : keyPlaceholder}
                                className={inputClassName}
                            />
                        </label>
                        <div className="pt-2">
                            <button type="submit" disabled={saving} className="bg-gray-900 hover:bg-gray-800 text-white font-medium px-5 py-2.5 rounded-xl text-sm transition-all shadow-sm active:scale-[0.98] disabled:opacity-50 disabled:cursor-not-allowed">
                                {saving ? t("Saving...", "Đang lưu...") : t("Save Changes", "Lưu thay đổi")}
                            </button>
                        </div>
                    </form>
                </div>
            )}
        </div>
    );
}
