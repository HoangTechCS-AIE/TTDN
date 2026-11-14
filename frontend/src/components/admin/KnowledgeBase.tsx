import { UploadCloud, FileText, Trash2 } from 'lucide-react';
import { DocumentLibraryItem } from "@/lib/api";
import { useLang, useT } from "@/lib/i18n";

interface KnowledgeBaseProps {
    documents: DocumentLibraryItem[];
    loading: boolean;
    uploading: boolean;
    uploadMsg: string;
    error: string;
    handleUpload: (e: React.ChangeEvent<HTMLInputElement>) => void;
    handleDeleteDocument: (filename: string) => void;
    getDocumentSourceLabel: (source: string) => string;
    formatBytes: (size: number) => string;
}

export default function KnowledgeBase({ documents, loading, uploading, uploadMsg, error, handleUpload, handleDeleteDocument, getDocumentSourceLabel, formatBytes }: KnowledgeBaseProps) {
    const lang = useLang();
    const t = useT();
    return (
        <div className="flex h-full min-h-0 w-full flex-col gap-6 animate-in fade-in slide-in-from-bottom-4 duration-500">
            <div className="flex items-center justify-between">
                <div>
                    <h2 className="text-2xl font-semibold tracking-tight">{t("Knowledge Base", "Kho tài liệu")}</h2>
                    <p className="text-sm text-gray-500 mt-1">{t("Upload and manage documents that ChatHRMS learns from.", "Tải lên và quản lý các tài liệu mà ChatHRMS dùng để trả lời.")}</p>
                </div>
            </div>

            {/* Upload Widget */}
            <label className="bg-white p-8 rounded-2xl border border-gray-100 shadow-sm flex flex-col items-center justify-center text-center border-dashed border-2 hover:border-gray-300 transition-colors cursor-pointer group">
                <div className="w-12 h-12 bg-blue-50 text-blue-600 rounded-full flex items-center justify-center mb-4 group-hover:scale-110 transition-transform">
                    <UploadCloud size={24} />
                </div>
                <h3 className="text-sm font-semibold text-gray-900 mb-1">
                    {uploading ? t("Processing knowledge base...", "Đang xử lý kho tài liệu...") : t("Upload new document", "Tải lên tài liệu mới")}
                </h3>
                <p className="text-sm text-gray-500 mb-4 max-w-sm">
                    {t("Drag and drop your employee handbooks, policy documents, or contract templates (.docx)", "Kéo thả sổ tay nhân viên, văn bản chính sách hoặc mẫu hợp đồng (.docx)")}
                </p>
                <div className="px-4 py-2 border border-gray-200 rounded-lg text-sm font-medium hover:bg-gray-50 transition-colors text-gray-700">
                    {t("Browse Files", "Chọn tệp")}
                </div>
                <input
                    type="file"
                    accept=".docx"
                    onChange={handleUpload}
                    disabled={uploading}
                    className="hidden"
                />
            </label>

            {uploadMsg && (
                <p className="text-sm font-medium text-emerald-700 bg-emerald-50 px-4 py-3 rounded-xl border border-emerald-100">
                    {uploadMsg}
                </p>
            )}
            {error && (
                <p className="text-sm font-medium text-red-700 bg-red-50 px-4 py-3 rounded-xl border border-red-100">
                    {error}
                </p>
            )}

            <div className="mt-2 flex min-h-0 flex-1 flex-col overflow-hidden rounded-2xl border border-gray-100 bg-white shadow-sm">
                <div className="p-5 border-b border-gray-100">
                    <h3 className="font-semibold tracking-tight text-gray-900">{t("Document Library", "Thư viện tài liệu")}</h3>
                </div>

                {loading ? (
                    <div className="flex flex-1 items-center justify-center p-12 text-center text-sm font-medium text-gray-500">{t("Loading documents...", "Đang tải tài liệu...")}</div>
                ) : (
                    <div className="min-h-0 flex-1 overflow-auto">
                        <table className="w-full min-w-[1180px] text-left text-sm whitespace-nowrap">
                            <thead>
                                <tr className="sticky top-0 z-10 border-b border-gray-100 bg-gray-50 text-gray-500">
                                    <th className="px-6 py-4 font-semibold text-xs uppercase tracking-wider">{t("Document Name", "Tên tài liệu")}</th>
                                    <th className="px-6 py-4 font-semibold text-xs uppercase tracking-wider">{t("Source", "Nguồn")}</th>
                                    <th className="px-6 py-4 font-semibold text-xs uppercase tracking-wider">{t("Storage", "Lưu trữ")}</th>
                                    <th className="px-6 py-4 font-semibold text-xs uppercase tracking-wider">{t("Size", "Dung lượng")}</th>
                                    <th className="px-6 py-4 font-semibold text-xs uppercase tracking-wider">{t("Last Updated", "Cập nhật lần cuối")}</th>
                                    <th className="px-6 py-4 font-semibold text-xs uppercase tracking-wider">{t("Status", "Trạng thái")}</th>
                                    <th className="px-6 py-4 font-semibold text-xs uppercase tracking-wider text-right">{t("Actions", "Thao tác")}</th>
                                </tr>
                            </thead>
                            <tbody className="divide-y divide-gray-100">
                                {documents.map((doc) => (
                                    <tr key={`${doc.source}-${doc.name}`} className="hover:bg-gray-50/50 transition-colors">
                                        <td className="px-6 py-4 min-w-[520px]">
                                            <div className="flex items-center gap-3">
                                                <FileText size={16} className="text-gray-400" />
                                                <span className="font-medium text-gray-900">{doc.name}</span>
                                            </div>
                                        </td>
                                        <td className="px-6 py-4 min-w-[110px]">
                                            <span className="inline-flex items-center px-2 py-0.5 rounded text-[10px] font-bold bg-gray-100 text-gray-600 tracking-wider uppercase">
                                                {getDocumentSourceLabel(doc.source)}
                                            </span>
                                        </td>
                                        <td className="px-6 py-4 min-w-[120px]">
                                            <span className="inline-flex flex-wrap gap-1">
                                                {doc.storage_targets.map((target) => (
                                                    <span key={target} className="inline-flex items-center px-2 py-0.5 rounded text-[10px] font-bold bg-gray-100 text-gray-600 tracking-wider uppercase">
                                                        {target}
                                                    </span>
                                                ))}
                                            </span>
                                        </td>
                                        <td className="px-6 py-4 min-w-[90px] text-gray-500 text-xs font-mono">{formatBytes(doc.size_bytes)}</td>
                                        <td className="px-6 py-4 min-w-[180px] text-gray-500 text-xs">{new Date(doc.modified_at).toLocaleString(lang === "vi" ? "vi-VN" : "en-US", { dateStyle: "medium", timeStyle: "short" })}</td>
                                        <td className="px-6 py-4 min-w-[110px]">
                                            <span className={`inline-flex items-center px-2.5 py-1 rounded-full text-[10px] font-bold uppercase tracking-wider ${doc.searchable ? 'bg-emerald-100 text-emerald-700' : 'bg-gray-100 text-gray-600'}`}>
                                                {doc.searchable ? t("READY", "SẴN SÀNG") : t("PENDING", "ĐANG CHỜ")}
                                            </span>
                                        </td>
                                        <td className="px-6 py-4 min-w-[96px] text-right">
                                            {doc.source === "uploaded" && (
                                                <button
                                                    onClick={() => handleDeleteDocument(doc.name)}
                                                    className="p-1.5 text-gray-400 hover:text-red-600 transition-colors ml-1" aria-label={t("Delete", "Xoá")}>
                                                    <Trash2 size={16} />
                                                </button>
                                            )}
                                        </td>
                                    </tr>
                                ))}
                                {documents.length === 0 && (
                                    <tr><td colSpan={7} className="p-8 text-center text-gray-500 text-sm">{t("No documents in the library.", "Thư viện chưa có tài liệu nào.")}</td></tr>
                                )}
                            </tbody>
                        </table>
                    </div>
                )}
            </div>
        </div>
    );
}
