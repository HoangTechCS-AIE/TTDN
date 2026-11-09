import { useEffect, useRef, useState } from 'react';
import { getLlmConfig, updateLlmConfig, LlmConfig } from "@/lib/api";

const inputClassName = "px-3.5 py-2.5 rounded-xl border border-gray-200 bg-white text-[14px] focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 transition-all";

function formatUpdatedAt(value: string | null) {
    if (!value) return null;
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? value : date.toLocaleString("en-US", { dateStyle: "medium", timeStyle: "short" });
}

export default function LlmSettings() {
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
            .catch((err: unknown) => { if (active) setError(err instanceof Error ? err.message : "Error loading LLM configuration"); });
        return () => { active = false; };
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
            setMessage("LLM configuration saved.");
        } catch (err: unknown) {
            setError(err instanceof Error ? err.message : "Error saving LLM configuration");
        } finally {
            setSaving(false);
        }
    };

    const updatedAt = formatUpdatedAt(config?.updated_at ?? null);
    const keyPlaceholder = config?.has_api_key
        ? `Leave blank to keep the current key${config.api_key_hint ? ` (${config.api_key_hint})` : ""}`
        : "No key set. Leave blank if the endpoint needs none";

    return (
        <div className="flex flex-col gap-6 animate-in fade-in slide-in-from-bottom-4 duration-500">
            <div>
                <h2 className="text-2xl font-semibold tracking-tight">LLM Settings</h2>
                <p className="text-sm text-gray-500 mt-1">Configure the language model endpoint that powers the chat assistant.</p>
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
                !error && <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-12 text-center text-sm font-medium text-gray-500">Loading LLM configuration...</div>
            ) : (
                <div className="bg-white rounded-2xl border border-gray-100 shadow-sm overflow-hidden max-w-2xl">
                    <div className="p-5 border-b border-gray-100 flex items-center justify-between gap-4">
                        <h3 className="font-semibold tracking-tight text-gray-900">Chat Model</h3>
                        <span className="inline-flex items-center px-2 py-0.5 rounded text-[10px] font-bold bg-gray-100 text-gray-600 tracking-wider uppercase">
                            {config.source === "env" ? "Environment" : "Database"}
                        </span>
                    </div>
                    <p className="px-6 pt-5 text-sm text-gray-500">
                        {config.source === "env"
                            ? "Currently using the server environment variables. It has not been edited from the admin panel yet."
                            : `Saved in the database${config.updated_by ? ` by ${config.updated_by}` : ""}${updatedAt ? ` on ${updatedAt}` : ""}.`}
                    </p>
                    <form onSubmit={handleSave} className="flex flex-col p-6 gap-5">
                        <label className="flex flex-col gap-1.5">
                            <span className="text-[13px] font-semibold text-gray-900">Endpoint (base URL)</span>
                            <input type="url" required placeholder="https://api.openai.com/v1" value={baseUrl} onChange={e => setBaseUrl(e.target.value)} className={inputClassName} />
                            {endpointChanged && (
                                <span id="llm-endpoint-note" className="text-xs font-medium text-amber-700">
                                    Changing the endpoint requires re-entering the API key.
                                </span>
                            )}
                        </label>
                        <label className="flex flex-col gap-1.5">
                            <span className="text-[13px] font-semibold text-gray-900">Model</span>
                            <input required placeholder="gpt-4o-mini" value={model} onChange={e => setModel(e.target.value)} className={inputClassName} />
                        </label>
                        <label className="flex flex-col gap-1.5">
                            <span className="text-[13px] font-semibold text-gray-900">API Key</span>
                            <input
                                ref={apiKeyRef}
                                type="password"
                                autoComplete="new-password"
                                required={endpointChanged}
                                aria-describedby={endpointChanged ? "llm-endpoint-note" : undefined}
                                placeholder={endpointChanged ? "Enter the API key for the new endpoint" : keyPlaceholder}
                                className={inputClassName}
                            />
                        </label>
                        <div className="pt-2">
                            <button type="submit" disabled={saving} className="bg-gray-900 hover:bg-gray-800 text-white font-medium px-5 py-2.5 rounded-xl text-sm transition-all shadow-sm active:scale-[0.98] disabled:opacity-50 disabled:cursor-not-allowed">
                                {saving ? "Saving..." : "Save Changes"}
                            </button>
                        </div>
                    </form>
                </div>
            )}
        </div>
    );
}
