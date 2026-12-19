"use client";

import { useState, useEffect, useEffectEvent, useRef } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth";
import { getEmployees, getDocuments, uploadDocument, getAllTickets, createEmployee, updateEmployee, deleteEmployee, updateTicketStatus, deleteDocument, Employee, TicketResponse, EmployeeCreateRequest, DocumentLibraryItem } from "@/lib/api";
import { DEFAULT_EMPLOYEE_ROLE, EMPLOYEE_ROLE_OPTIONS, isAdminRole, TICKET_STATUSES, type ReviewableTicketStatus } from "@/lib/hrms-domain";
import { getTicketTypeLabel } from "@/lib/tickets";
import { APP_NAME } from "@/lib/app-config";
import { useLang, useT, type Lang } from "@/lib/i18n";
import LangToggle from "@/components/LangToggle";
import { X, LayoutDashboard, Users, Ticket, BookOpen, LogOut, MessageSquare, Bot } from 'lucide-react';
import Dashboard from "@/components/admin/Dashboard";
import Employees from "@/components/admin/Employees";
import Tickets from "@/components/admin/Tickets";
import KnowledgeBase from "@/components/admin/KnowledgeBase";
import LlmSettings from "@/components/admin/LlmSettings";

interface NavItemProps {
    active: boolean;
    onClick: () => void;
    icon: React.ReactNode;
    label: string;
    badge?: number;
}

function NavItem({ active, onClick, icon, label, badge }: NavItemProps) {
    return (
        <button
            onClick={onClick}
            className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${active
                ? 'bg-gray-100 text-gray-900'
                : 'text-gray-600 hover:bg-gray-50 hover:text-gray-900'
                }`}
        >
            <span className={active ? 'text-gray-900' : 'text-gray-400'}>{icon}</span>
            <span className="flex-1 text-left">{label}</span>
            {badge ? (
                <span className="bg-red-100 text-red-600 text-xs font-semibold px-2 py-0.5 rounded-full">
                    {badge}
                </span>
            ) : null}
        </button>
    );
}

function getEmployeeLabel(employeeId: number, employees: Employee[], lang: Lang) {
    const employee = employees.find((item) => item.id === employeeId);
    if (!employee) {
        return `${lang === "vi" ? "Nhân viên" : "Employee"} #${employeeId}`;
    }
    return `${employee.employee_code} • ${employee.full_name}`;
}

function formatTicketCreatedAt(createdAt: string | null | undefined, lang: Lang) {
    if (!createdAt) {
        return "-";
    }

    const parsedDate = new Date(createdAt);
    if (Number.isNaN(parsedDate.getTime())) {
        return createdAt;
    }

    return parsedDate.toLocaleString(lang === "vi" ? "vi-VN" : "en-US", {
        day: "2-digit",
        month: "2-digit",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
        hour12: false,
    });
}

function createEmptyEmployeeForm(): EmployeeCreateRequest {
    return {
        employee_code: "",
        full_name: "",
        department: "",
        position: "",
        level: "",
        role: DEFAULT_EMPLOYEE_ROLE,
        password: "",
    };
}

export default function AdminPage() {
    const { user, isAdmin, logout } = useAuth();
    const router = useRouter();
    const lang = useLang();
    const t = useT();
    const [employees, setEmployees] = useState<Employee[]>([]);
    const [tickets, setTickets] = useState<TicketResponse[]>([]);
    const [documents, setDocuments] = useState<DocumentLibraryItem[]>([]);
    const [loadingEmps, setLoadingEmps] = useState(true);
    const [loadingTickets, setLoadingTickets] = useState(true);
    const [loadingDocuments, setLoadingDocuments] = useState(true);
    const [activeTab, setActiveTab] = useState<"dashboard" | "employees" | "tickets" | "documents" | "llm">("dashboard");
    const [uploading, setUploading] = useState(false);
    const [updatingTicketId, setUpdatingTicketId] = useState<number | null>(null);
    const [uploadMsg, setUploadMsg] = useState("");
    const [error, setError] = useState("");
    const [ticketNotice, setTicketNotice] = useState<string>("");
    const seenSubmittedTicketIdsRef = useRef<Set<number>>(new Set());
    const didPrimeTicketSnapshotRef = useRef(false);

    // Modal State
    const [isModalOpen, setIsModalOpen] = useState(false);
    const [editingEmpId, setEditingEmpId] = useState<number | null>(null);
    const [empForm, setEmpForm] = useState<EmployeeCreateRequest>(createEmptyEmployeeForm());
    const adminCount = employees.filter((employee) => isAdminRole(employee.role)).length;
    // Effect events read the current language without re-running the effects.
    const loadErrorText = useEffectEvent(() => t("Error loading data", "Lỗi tải dữ liệu"));
    const newTicketsNotice = useEffectEvent((newTickets: TicketResponse[]) => {
        if (newTickets.length === 1) {
            const employeeLabel = getEmployeeLabel(newTickets[0].employee_id, employees, lang);
            const typeLabel = getTicketTypeLabel(newTickets[0], lang);
            return t(`New ticket from ${employeeLabel}: ${typeLabel}.`, `Đơn mới từ ${employeeLabel}: ${typeLabel}.`);
        }
        return t(
            `${newTickets.length} new tickets just submitted and waiting for review.`,
            `${newTickets.length} đơn mới vừa được gửi và đang chờ duyệt.`
        );
    });

    useEffect(() => {
        if (!user) { router.push("/"); return; }
        if (!isAdmin) { router.push("/chat"); return; }
        let active = true;

        Promise.all([getEmployees(), getAllTickets(), getDocuments()])
            .then(([empData, tkData, docData]) => {
                if (!active) return;
                setEmployees(empData);
                setTickets(tkData);
                setDocuments(docData);
                seenSubmittedTicketIdsRef.current = new Set(
                    tkData
                        .filter((ticket) => ticket.status === TICKET_STATUSES.submitted)
                        .map((ticket) => ticket.id)
                );
                didPrimeTicketSnapshotRef.current = true;
                setError("");
                setLoadingEmps(false);
                setLoadingTickets(false);
                setLoadingDocuments(false);
            })
            .catch((err: unknown) => {
                if (!active) return;
                setError(err instanceof Error ? err.message : loadErrorText());
                setLoadingEmps(false);
                setLoadingTickets(false);
                setLoadingDocuments(false);
            });

        return () => {
            active = false;
        };
    }, [user, isAdmin, router]);

    useEffect(() => {
        if (!user || !isAdmin) {
            return;
        }

        let active = true;

        const pollTickets = async () => {
            try {
                const nextTickets = await getAllTickets();
                if (!active) return;

                const nextSubmittedTickets = nextTickets.filter((ticket) => ticket.status === TICKET_STATUSES.submitted);
                const newTickets = nextSubmittedTickets.filter(
                    (ticket) => !seenSubmittedTicketIdsRef.current.has(ticket.id)
                );

                if (didPrimeTicketSnapshotRef.current && newTickets.length > 0) {
                    setTicketNotice(newTicketsNotice(newTickets));
                }

                seenSubmittedTicketIdsRef.current = new Set(
                    nextSubmittedTickets.map((ticket) => ticket.id)
                );
                didPrimeTicketSnapshotRef.current = true;
                setTickets(nextTickets);
            } catch (err) {
                console.error("Failed to refresh admin tickets", err);
            }
        };

        const intervalId = window.setInterval(() => {
            void pollTickets();
        }, 15000);

        return () => {
            active = false;
            window.clearInterval(intervalId);
        };
    }, [user, isAdmin]);

    useEffect(() => {
        if (!ticketNotice) {
            return;
        }

        const timeoutId = window.setTimeout(() => {
            setTicketNotice("");
        }, 8000);

        return () => {
            window.clearTimeout(timeoutId);
        };
    }, [ticketNotice]);

    const refreshDocuments = async () => {
        try {
            const docData = await getDocuments();
            setDocuments(docData);
        } catch (err: unknown) {
            setError(err instanceof Error ? err.message : t("Error loading documents", "Lỗi tải tài liệu"));
        }
    };

    const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
        const file = e.target.files?.[0];
        if (!file) return;

        setUploading(true);
        setUploadMsg("");
        setError("");

        try {
            const result = await uploadDocument(file);
            setUploadMsg(`${result.message} (${t(`${result.chunks_created} chunks processed`, `đã xử lý ${result.chunks_created} đoạn`)})`);
            await refreshDocuments();
            setActiveTab("documents");
        } catch (err: unknown) {
            setError(err instanceof Error ? err.message : t("Upload failed", "Tải lên thất bại"));
        } finally {
            setUploading(false);
            e.target.value = "";
        }
    };

    const openAddModal = () => {
        setEditingEmpId(null);
        setEmpForm(createEmptyEmployeeForm());
        setIsModalOpen(true);
    };

    const openEditModal = (emp: Employee) => {
        setEditingEmpId(emp.id);
        setEmpForm({
            employee_code: emp.employee_code,
            full_name: emp.full_name,
            department: emp.department || "",
            position: emp.position || "",
            level: emp.level || "",
            role: emp.role,
            password: "",
        });
        setIsModalOpen(true);
    };

    const getDeleteBlockReason = (employee: Employee): string | null => {
        if (employee.employee_code === user?.employee_code) {
            return t("You cannot delete your own account.", "Bạn không thể xóa tài khoản của chính mình.");
        }
        if (isAdminRole(employee.role) && adminCount <= 1) {
            return t("At least one admin account must remain.", "Phải còn lại ít nhất một tài khoản quản trị.");
        }
        return null;
    };

    const handleDelete = async (employee: Employee) => {
        const blockedReason = getDeleteBlockReason(employee);
        if (blockedReason) {
            alert(blockedReason);
            return;
        }
        if (!confirm(t("Are you sure you want to delete this employee?", "Bạn có chắc muốn xóa nhân viên này?"))) return;
        try {
            await deleteEmployee(employee.id);
            setEmployees(prev => prev.filter(e => e.id !== employee.id));
        } catch (err: unknown) {
            alert(err instanceof Error ? err.message : t("Error deleting", "Lỗi khi xóa"));
        }
    };

    const handleDeleteDocument = async (filename: string) => {
        if (!confirm(t(
            `Are you sure you want to delete the document '${filename}' and its AI knowledge base embeddings?`,
            `Bạn có chắc muốn xóa tài liệu '${filename}' cùng dữ liệu nhúng trong kho tri thức AI?`
        ))) return;
        try {
            await deleteDocument(filename);
            setDocuments(prev => prev.filter(d => d.name !== filename));
        } catch (err: unknown) {
            alert(err instanceof Error ? err.message : t("Error deleting document", "Lỗi khi xóa tài liệu"));
        }
    };

    const handleSaveEmp = async (e: React.FormEvent) => {
        e.preventDefault();
        try {
            if (editingEmpId) {
                const { password, ...profile } = empForm;
                const updated = await updateEmployee(editingEmpId, password ? empForm : profile);
                setEmployees(prev => prev.map(emp => emp.id === editingEmpId ? updated : emp));
            } else {
                const created = await createEmployee(empForm);
                setEmployees(prev => [...prev, created]);
            }
            setIsModalOpen(false);
        } catch (err: unknown) {
            alert(err instanceof Error ? err.message : t("Error saving info", "Lỗi khi lưu thông tin"));
        }
    };

    const getDocumentSourceLabel = (source: string) => {
        if (source === "bundled") {
            return t("Bundled", "Có sẵn");
        }
        if (source === "uploaded") {
            return t("Uploaded", "Đã tải lên");
        }
        return source;
    };

    const formatBytes = (size: number) => {
        if (size < 1024) {
            return `${size} B`;
        }
        if (size < 1024 * 1024) {
            return `${(size / 1024).toFixed(1)} KB`;
        }
        return `${(size / (1024 * 1024)).toFixed(1)} MB`;
    };

    const handleTicketStatusChange = async (ticketId: number, status: ReviewableTicketStatus) => {
        setUpdatingTicketId(ticketId);
        try {
            const updatedTicket = await updateTicketStatus(ticketId, status);
            setTickets((prev) => prev.map((ticket) => (
                ticket.id === ticketId ? updatedTicket : ticket
            )));
            seenSubmittedTicketIdsRef.current.delete(ticketId);
        } catch (err: unknown) {
            alert(err instanceof Error ? err.message : t("Error updating ticket status", "Lỗi khi cập nhật trạng thái đơn"));
        } finally {
            setUpdatingTicketId(null);
        }
    };

    const pendingTicketCount = tickets.filter((ticket) => ticket.status === TICKET_STATUSES.submitted).length;

    const pageTitles = {
        dashboard: t("Dashboard", "Tổng quan"),
        employees: t("Employees", "Nhân viên"),
        tickets: t("Tickets", "Đơn từ"),
        documents: t("Knowledge Base", "Kho tài liệu"),
        llm: t("LLM Settings", "Cấu hình LLM"),
    };

    if (!user || !isAdmin) return null;

    return (
        <div className="flex h-screen bg-[#f5f5f5] font-sans antialiased text-gray-900 relative">
            {ticketNotice && (
                <div className="absolute right-6 top-20 z-50 w-full max-w-md rounded-2xl border border-amber-200 bg-amber-50 px-5 py-4 text-sm shadow-lg">
                    <div className="flex items-start justify-between gap-4">
                        <div>
                            <p className="font-semibold text-amber-900">{t("New Ticket", "Đơn mới")}</p>
                            <p className="mt-1 text-amber-800">{ticketNotice}</p>
                        </div>
                        <button
                            type="button"
                            onClick={() => setTicketNotice("")}
                            className="rounded-full p-1 text-amber-700 transition-colors hover:bg-amber-100"
                        >
                            <X size={18} strokeWidth={1.5} />
                        </button>
                    </div>
                    <button
                        type="button"
                        onClick={() => {
                            setActiveTab("tickets");
                            setTicketNotice("");
                        }}
                        className="mt-3 rounded-lg bg-amber-500 px-3 py-1.5 text-xs font-semibold text-white transition-colors hover:bg-amber-600"
                    >
                        {t("Open Ticket Management", "Mở quản lý đơn từ")}
                    </button>
                </div>
            )}

            {/* Sidebar */}
            <aside className="w-64 bg-white border-r border-gray-200 flex flex-col shrink-0">
                <div className="h-16 flex items-center px-6 border-b border-gray-100">
                    <div className="flex items-center gap-2">
                        <div className="w-8 h-8 bg-gray-900 text-white rounded-lg flex items-center justify-center font-bold text-lg">
                            C
                        </div>
                        <span className="text-lg font-semibold tracking-tight">{APP_NAME}</span>
                    </div>
                </div>

                <div className="flex-1 py-6 flex flex-col gap-1 px-3 overflow-y-auto">
                    <div className="text-xs font-semibold text-gray-400 uppercase tracking-wider mb-2 px-3">
                        {t("Admin Panel", "Bảng quản trị")}
                    </div>
                    <NavItem
                        active={activeTab === 'dashboard'}
                        onClick={() => setActiveTab('dashboard')}
                        icon={<LayoutDashboard size={18} />}
                        label={t("Dashboard Overview", "Tổng quan")}
                    />
                    <NavItem
                        active={activeTab === 'employees'}
                        onClick={() => setActiveTab('employees')}
                        icon={<Users size={18} />}
                        label={t("Employee Directory", "Danh bạ nhân viên")}
                    />
                    <NavItem
                        active={activeTab === 'tickets'}
                        onClick={() => setActiveTab('tickets')}
                        icon={<Ticket size={18} />}
                        label={t("Ticket Management", "Quản lý đơn từ")}
                        badge={pendingTicketCount > 0 ? pendingTicketCount : undefined}
                    />
                    <NavItem
                        active={activeTab === 'documents'}
                        onClick={() => setActiveTab('documents')}
                        icon={<BookOpen size={18} />}
                        label={t("Knowledge Base", "Kho tài liệu")}
                    />
                    <NavItem
                        active={activeTab === 'llm'}
                        onClick={() => setActiveTab('llm')}
                        icon={<Bot size={18} />}
                        label={t("LLM Settings", "Cấu hình LLM")}
                    />
                </div>

                <div className="p-4 border-t border-gray-100 flex flex-col gap-1">
                    <NavItem
                        active={false}
                        onClick={() => router.push("/chat")}
                        icon={<MessageSquare size={18} />}
                        label={t("Back to Chat", "Quay lại trò chuyện")}
                    />
                    <NavItem
                        active={false}
                        onClick={() => {
                            if (!window.confirm(t("Sign out of ChatHRMS?", "Bạn có chắc muốn đăng xuất?"))) return;
                            logout();
                            router.push("/");
                        }}
                        icon={<LogOut size={18} />}
                        label={t("Sign Out", "Đăng xuất")}
                    />
                </div>
            </aside>

            {/* Main Content */}
            <main className="flex-1 overflow-auto bg-[#fafafa]">
                {/* Top Header */}
                <header className="h-16 px-8 flex items-center justify-between border-b border-gray-200 bg-white sticky top-0 z-10">
                    <h1 className="text-xl font-semibold tracking-tight">
                        {pageTitles[activeTab]}
                    </h1>
                    <div className="flex items-center gap-4">
                        <LangToggle />
                        <div className="flex items-center gap-3">
                            <div className="w-8 h-8 rounded-full bg-emerald-100 text-emerald-700 flex items-center justify-center font-bold text-sm uppercase">
                                {user.full_name.substring(0, 2)}
                            </div>
                            <div className="text-sm font-medium">{user.full_name}</div>
                        </div>
                    </div>
                </header>

                <div className={activeTab === "tickets" || activeTab === "documents" ? "h-[calc(100vh-4rem)] overflow-hidden p-8" : "p-8 max-w-6xl mx-auto"}>
                    {activeTab === 'dashboard' && <Dashboard setActiveTab={setActiveTab} employeeCount={employees.length} pendingTicketCount={pendingTicketCount} userFullName={user.full_name} />}
                    {activeTab === 'employees' && <Employees employees={employees} openAddModal={openAddModal} openEditModal={openEditModal} handleDelete={handleDelete} getDeleteBlockReason={getDeleteBlockReason} loading={loadingEmps} />}
                    {activeTab === 'tickets' && <Tickets tickets={tickets} getEmployeeLabel={(id) => getEmployeeLabel(id, employees, lang)} handleTicketStatusChange={handleTicketStatusChange} updatingTicketId={updatingTicketId} loading={loadingTickets} formatTicketCreatedAt={(createdAt) => formatTicketCreatedAt(createdAt, lang)} />}
                    {activeTab === 'documents' && <KnowledgeBase documents={documents} loading={loadingDocuments} uploading={uploading} uploadMsg={uploadMsg} error={error} handleUpload={handleUpload} handleDeleteDocument={handleDeleteDocument} getDocumentSourceLabel={getDocumentSourceLabel} formatBytes={formatBytes} />}
                    {activeTab === 'llm' && <LlmSettings />}
                </div>
            </main>

            {/* Employee Modal */}
            {isModalOpen && (
                <div className="fixed inset-0 z-50 flex items-center justify-center bg-gray-900/60 backdrop-blur-sm p-4">
                    <div className="bg-white rounded-[24px] w-full max-w-lg shadow-sm border border-gray-200 overflow-hidden animate-in fade-in flex flex-col max-h-[90vh]">
                        <div className="px-6 py-4 border-b border-gray-100 flex justify-between items-center bg-white">
                            <h3 className="text-lg font-semibold text-gray-900">{editingEmpId ? t("Edit Employee", "Sửa nhân viên") : t("Add Employee", "Thêm nhân viên")}</h3>
                            <button type="button" onClick={() => setIsModalOpen(false)} className="w-8 h-8 flex items-center justify-center rounded-lg text-gray-500 hover:bg-gray-100 transition-colors">
                                <X size={20} strokeWidth={1.5} />
                            </button>
                        </div>
                        <form onSubmit={handleSaveEmp} className="flex flex-col overflow-y-auto p-6 gap-5 bg-white">
                            <div className="grid grid-cols-2 gap-5">
                                <label className="flex flex-col gap-1.5">
                                    <span className="text-[13px] font-semibold text-gray-900">{t("Employee Code", "Mã nhân viên")}</span>
                                    <input required value={empForm.employee_code} onChange={e => setEmpForm(p => ({ ...p, employee_code: e.target.value }))} disabled={!!editingEmpId} className="px-3.5 py-2.5 rounded-xl border border-gray-200 bg-white text-[14px] focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 transition-all disabled:opacity-50 disabled:bg-gray-50" />
                                </label>
                                <label className="flex flex-col gap-1.5">
                                    <span className="text-[13px] font-semibold text-gray-900">{t("Full Name", "Họ và tên")}</span>
                                    <input required value={empForm.full_name} onChange={e => setEmpForm(p => ({ ...p, full_name: e.target.value }))} className="px-3.5 py-2.5 rounded-xl border border-gray-200 bg-white text-[14px] focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 transition-all" />
                                </label>
                                <label className="flex flex-col gap-1.5">
                                    <span className="text-[13px] font-semibold text-gray-900">{t("Department", "Phòng ban")}</span>
                                    <input value={empForm.department} onChange={e => setEmpForm(p => ({ ...p, department: e.target.value }))} className="px-3.5 py-2.5 rounded-xl border border-gray-200 bg-white text-[14px] focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 transition-all" />
                                </label>
                                <label className="flex flex-col gap-1.5">
                                    <span className="text-[13px] font-semibold text-gray-900">{t("Position", "Chức danh")}</span>
                                    <input value={empForm.position} onChange={e => setEmpForm(p => ({ ...p, position: e.target.value }))} className="px-3.5 py-2.5 rounded-xl border border-gray-200 bg-white text-[14px] focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 transition-all" />
                                </label>
                                <label className="flex flex-col gap-1.5">
                                    <span className="text-[13px] font-semibold text-gray-900">{t("System Role", "Vai trò hệ thống")}</span>
                                    <select value={empForm.role} onChange={e => setEmpForm(p => ({ ...p, role: e.target.value as EmployeeCreateRequest["role"] }))} className="px-3.5 py-2.5 rounded-xl border border-gray-200 bg-white text-[14px] focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 transition-all">
                                        {EMPLOYEE_ROLE_OPTIONS.map((option) => (
                                            <option key={option.value} value={option.value}>{lang === "vi" ? option.labelVi : option.label}</option>
                                        ))}
                                    </select>
                                </label>
                                <label className="flex flex-col gap-1.5">
                                    <span className="text-[13px] font-semibold text-gray-900">{editingEmpId ? t("New Password", "Mật khẩu mới") : t("Password", "Mật khẩu")}</span>
                                    <input type="password" required={!editingEmpId} minLength={8} autoComplete="new-password" placeholder={editingEmpId ? t("Leave blank to keep the current password", "Để trống để giữ mật khẩu hiện tại") : t("At least 8 characters", "Tối thiểu 8 ký tự")} value={empForm.password ?? ""} onChange={e => setEmpForm(p => ({ ...p, password: e.target.value }))} className="px-3.5 py-2.5 rounded-xl border border-gray-200 bg-white text-[14px] focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 transition-all" />
                                </label>
                            </div>
                            <div className="pt-2">
                                <button type="submit" className="w-full bg-gray-900 hover:bg-gray-800 text-white font-medium py-2.5 rounded-xl transition-all shadow-sm active:scale-[0.98]">
                                    {editingEmpId ? t("Update", "Cập nhật") : t("Create Employee", "Tạo nhân viên")}
                                </button>
                            </div>
                        </form>
                    </div>
                </div>
            )}
        </div>
    );
}
