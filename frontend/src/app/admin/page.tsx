"use client";

import { useState, useEffect, useRef } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth";
import { getEmployees, getDocuments, uploadDocument, getAllTickets, createEmployee, updateEmployee, deleteEmployee, updateTicketStatus, deleteDocument, Employee, TicketResponse, EmployeeCreateRequest, DocumentLibraryItem } from "@/lib/api";
import { DEFAULT_EMPLOYEE_ROLE, EMPLOYEE_ROLE_OPTIONS, getUserRoleBadgeClasses, getUserRoleLabel, isAdminRole, TICKET_STATUSES, type ReviewableTicketStatus } from "@/lib/hrms-domain";
import { formatTicketStatus, getTicketReason, getTicketStatusClasses, getTicketSummary, getTicketTypeLabel } from "@/lib/tickets";
import { APP_NAME } from "@/lib/app-config";

function getEmployeeLabel(employeeId: number, employees: Employee[]) {
    const employee = employees.find((item) => item.id === employeeId);
    if (!employee) {
        return `Employee #${employeeId}`;
    }
    return `${employee.employee_code} • ${employee.full_name}`;
}

function formatTicketCreatedAt(createdAt?: string | null) {
    if (!createdAt) {
        return "-";
    }

    const parsedDate = new Date(createdAt);
    if (Number.isNaN(parsedDate.getTime())) {
        return createdAt;
    }

    return parsedDate.toLocaleString("en-US", {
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
    };
}

export default function AdminPage() {
    const { user, isAdmin, logout } = useAuth();
    const router = useRouter();
    const [employees, setEmployees] = useState<Employee[]>([]);
    const [tickets, setTickets] = useState<TicketResponse[]>([]);
    const [documents, setDocuments] = useState<DocumentLibraryItem[]>([]);
    const [loadingEmps, setLoadingEmps] = useState(true);
    const [loadingTickets, setLoadingTickets] = useState(true);
    const [loadingDocuments, setLoadingDocuments] = useState(true);
    const [activeTab, setActiveTab] = useState<"employees" | "tickets" | "documents">("employees");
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
                setError(err instanceof Error ? err.message : "Error loading data");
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
                    const latestTicket = newTickets[0];
                    const employeeLabel = getEmployeeLabel(latestTicket.employee_id, employees);
                    const typeLabel = getTicketTypeLabel(latestTicket);
                    setTicketNotice(
                        newTickets.length === 1
                            ? `New ticket from ${employeeLabel}: ${typeLabel}.`
                            : `${newTickets.length} new tickets just submitted and waiting for review.`
                    );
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
    }, [user, isAdmin, employees]);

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
            setError(err instanceof Error ? err.message : "Error loading documents");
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
            setUploadMsg(`${result.message} (${result.chunks_created} chunks processed)`);
            await refreshDocuments();
            setActiveTab("documents");
        } catch (err: unknown) {
            setError(err instanceof Error ? err.message : "Upload failed");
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
        });
        setIsModalOpen(true);
    };

    const getDeleteBlockReason = (employee: Employee): string | null => {
        if (employee.employee_code === user?.employee_code) {
            return "You cannot delete your own account.";
        }
        if (isAdminRole(employee.role) && adminCount <= 1) {
            return "At least one admin account must remain.";
        }
        return null;
    };

    const handleDelete = async (employee: Employee) => {
        const blockedReason = getDeleteBlockReason(employee);
        if (blockedReason) {
            alert(blockedReason);
            return;
        }
        if (!confirm("Are you sure you want to delete this employee?")) return;
        try {
            await deleteEmployee(employee.id);
            setEmployees(prev => prev.filter(e => e.id !== employee.id));
        } catch (err: unknown) {
            alert(err instanceof Error ? err.message : "Error deleting");
        }
    };

    const handleDeleteDocument = async (filename: string) => {
        if (!confirm(`Are you sure you want to delete the document '${filename}' and its AI knowledge base embeddings?`)) return;
        try {
            await deleteDocument(filename);
            setDocuments(prev => prev.filter(d => d.name !== filename));
        } catch (err: unknown) {
            alert(err instanceof Error ? err.message : "Error deleting document");
        }
    };

    const handleSaveEmp = async (e: React.FormEvent) => {
        e.preventDefault();
        try {
            if (editingEmpId) {
                const updated = await updateEmployee(editingEmpId, empForm);
                setEmployees(prev => prev.map(emp => emp.id === editingEmpId ? updated : emp));
            } else {
                const created = await createEmployee(empForm);
                setEmployees(prev => [...prev, created]);
            }
            setIsModalOpen(false);
        } catch (err: unknown) {
            alert(err instanceof Error ? err.message : "Error saving info");
        }
    };

    const getDocumentSourceLabel = (source: string) => {
        if (source === "bundled") {
            return "Bundled";
        }
        if (source === "uploaded") {
            return "Uploaded";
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
            alert(err instanceof Error ? err.message : "Error updating ticket status");
        } finally {
            setUpdatingTicketId(null);
        }
    };

    const pendingTicketCount = tickets.filter((ticket) => ticket.status === TICKET_STATUSES.submitted).length;

    if (!user || !isAdmin) return null;

    return (
        <div className="min-h-screen bg-surface text-on-surface font-inter flex flex-col">
            {ticketNotice && (
                <div className="fixed right-6 top-20 z-50 w-full max-w-md rounded-2xl border border-amber-200 bg-amber-50 px-5 py-4 text-sm shadow-lg">
                    <div className="flex items-start justify-between gap-4">
                        <div>
                            <p className="font-semibold text-amber-900">New Ticket</p>
                            <p className="mt-1 text-amber-800">{ticketNotice}</p>
                        </div>
                        <button
                            type="button"
                            onClick={() => setTicketNotice("")}
                            className="rounded-full p-1 text-amber-700 transition-colors hover:bg-amber-100"
                        >
                            <span className="material-symbols-outlined text-[18px]">close</span>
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
                        Open Ticket Management
                    </button>
                </div>
            )}

            {/* Header */}
            <header className="fixed top-0 w-full z-40 bg-surface/90 backdrop-blur-md border-b border-outline h-16">
                <div className="flex justify-between items-center px-6 h-full max-w-6xl mx-auto">
                    <div className="flex items-center gap-6">
                        <span className="text-lg font-semibold tracking-tight text-on-surface">{APP_NAME}</span>
                        <nav className="hidden md:flex gap-6 items-center">
                            <span className="text-on-surface border-b-2 border-primary pb-1 font-medium text-sm mt-1">Dashboard</span>
                        </nav>
                    </div>
                    <div className="flex items-center gap-4">
                        <span className="text-sm font-medium mr-2">{user.full_name}</span>
                        <button
                            onClick={() => router.push("/chat")}
                            className="bg-surface-container hover:bg-surface-container-high transition-colors text-on-surface text-sm font-medium px-4 py-2 rounded-lg"
                        >
                            Chat
                        </button>
                        <button
                            onClick={() => { logout(); router.push("/"); }}
                            className="text-on-surface-variant hover:text-on-surface transition-colors text-sm font-medium px-2"
                        >
                            Sign Out
                        </button>
                    </div>
                </div>
            </header>

            <main className="flex-1 w-full max-w-6xl mx-auto p-8 pt-28 space-y-12">
                {/* Welcome Section */}
                <section className="space-y-3 animate-fade-in">
                    <h1 className="text-[2rem] font-bold tracking-tight text-on-surface">
                        Good Morning, {user.full_name.split(' ').pop()}.
                    </h1>
                    <p className="text-on-surface-variant text-base">
                        Manage your team and institutional knowledge with effortless clarity.
                    </p>
                </section>

                <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                    {/* Knowledge Base Upload */}
                    <div className="lg:col-span-2 bg-surface rounded-[24px] p-8 border border-outline shadow-sm flex flex-col items-center justify-center text-center space-y-6 animate-fade-in group">
                        <div className="w-14 h-14 rounded-full bg-surface-container flex items-center justify-center">
                            <span className="material-symbols-outlined text-[28px] text-on-surface">folder_open</span>
                        </div>
                        <div className="space-y-2">
                            <h2 className="text-[1.125rem] font-semibold text-on-surface">Knowledge Base</h2>
                            <p className="text-on-surface-variant md:px-12 text-[15px]">
                                Upload employee handbooks, policy documents, or contract templates.
                            </p>
                        </div>

                        <label className="w-full max-w-md p-6 border border-dashed border-outline-variant rounded-2xl bg-surface-container-low flex flex-col items-center gap-2 cursor-pointer hover:bg-surface-container transition-colors group/drop">
                            <span className="material-symbols-outlined text-on-surface-variant group-hover/drop:text-on-surface transition-colors">upload</span>
                            <span className="text-[15px] font-medium text-on-surface-variant mt-1">
                                {uploading ? "Processing knowledge base..." : "Choose a .docx file to upload"}
                            </span>
                            <input
                                type="file"
                                accept=".docx"
                                onChange={handleUpload}
                                disabled={uploading}
                                className="hidden"
                            />
                        </label>
                        {uploadMsg && (
                            <p className="text-sm font-medium text-emerald-700 bg-emerald-50 px-4 py-2 rounded-xl">
                                {uploadMsg}
                            </p>
                        )}
                        {error && (
                            <p className="text-sm font-medium text-error bg-error/10 px-4 py-2 rounded-xl">
                                {error}
                            </p>
                        )}
                    </div>

                    {/* Insight Chips & Quick Stats */}
                    <div className="flex flex-col gap-4 animate-fade-in" style={{ animationDelay: '0.1s' }}>
                        <div className="bg-surface border border-outline shadow-sm rounded-[24px] p-8 flex flex-col justify-between h-full">
                            <span className="text-xs font-semibold text-on-surface-variant">System Status</span>
                            <h3 className="text-xl font-medium mt-6 text-on-surface leading-tight">Everything is optimized and secure.</h3>
                            <div className="mt-8">
                                <div className="rounded-xl bg-surface-container-low text-on-surface px-4 py-3 text-[15px] font-medium flex items-center gap-2">
                                    <div className="w-2 h-2 rounded-full bg-emerald-500"></div> System Healthy
                                </div>
                                <div className="mt-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-[15px] font-medium text-amber-900">
                                    {pendingTicketCount > 0
                                        ? `${pendingTicketCount} ticket(s) waiting for review`
                                        : "No pending tickets"}
                                </div>
                            </div>
                        </div>
                    </div>
                </div>

                {/* Directory & Tickets */}
                <section className="space-y-4 animate-fade-in" style={{ animationDelay: '0.2s' }}>
                    <div className="px-1 border-b border-outline flex justify-between items-center pb-2">
                        <div className="flex gap-6">
                            <button
                                onClick={() => setActiveTab('employees')}
                                className={`pb-2 text-lg font-semibold transition-colors focus:outline-none ${activeTab === 'employees' ? 'border-b-2 border-primary text-primary' : 'text-on-surface-variant hover:text-on-surface'}`}
                            >
                                Employee Directory
                            </button>
                            <button
                                onClick={() => setActiveTab('tickets')}
                                className={`pb-2 text-lg font-semibold transition-colors focus:outline-none ${activeTab === 'tickets' ? 'border-b-2 border-primary text-primary' : 'text-on-surface-variant hover:text-on-surface'}`}
                            >
                                <span className="inline-flex items-center gap-2">
                                    Ticket Management
                                    {pendingTicketCount > 0 && (
                                        <span className="rounded-full bg-amber-500 px-2 py-0.5 text-xs font-semibold text-white">
                                            {pendingTicketCount}
                                        </span>
                                    )}
                                </span>
                            </button>
                            <button
                                onClick={() => setActiveTab('documents')}
                                className={`pb-2 text-lg font-semibold transition-colors focus:outline-none ${activeTab === 'documents' ? 'border-b-2 border-primary text-primary' : 'text-on-surface-variant hover:text-on-surface'}`}
                            >
                                Document Library
                            </button>
                        </div>
                        {activeTab === 'employees' && (
                            <button onClick={openAddModal} className="text-sm font-medium bg-primary text-on-primary px-4 py-1.5 rounded-lg mb-1 flex items-center gap-1 hover:bg-primary/90 transition-colors shadow-sm">
                                <span className="material-symbols-outlined text-[16px]">person_add</span> Add Employee
                            </button>
                        )}
                    </div>

                    <div className="bg-surface rounded-2xl border border-outline shadow-sm overflow-hidden">
                        {activeTab === 'employees' && (
                            loadingEmps ? (
                                <div className="p-12 text-center text-sm font-medium text-on-surface-variant">Loading directory...</div>
                            ) : (
                                <div className="overflow-x-auto">
                                    <table className="w-full text-left border-collapse">
                                        <thead>
                                            <tr className="bg-surface-container-low text-on-surface-variant text-[13px] uppercase tracking-wide font-semibold border-b border-outline">
                                                {["Emp Code", "Full Name", "Department", "Position", "Role", ""].map((h) => (
                                                    <th key={h} className="px-6 py-4 whitespace-nowrap">{h}</th>
                                                ))}
                                            </tr>
                                        </thead>
                                        <tbody className="divide-y divide-outline">
                                            {employees.map((emp) => (
                                                <tr key={emp.id} className="hover:bg-surface-container-low/50 transition-colors cursor-default">
                                                    <td className="px-6 py-4 font-mono text-[13.5px] text-on-surface-variant">{emp.employee_code}</td>
                                                    <td className="px-6 py-4 font-medium text-on-surface text-[15px]">{emp.full_name}</td>
                                                    <td className="px-6 py-4 text-on-surface-variant text-[14.5px]">{emp.department || "-"}</td>
                                                    <td className="px-6 py-4 text-on-surface-variant text-[14.5px]">{emp.position || "-"}</td>
                                                    <td className="px-6 py-4">
                                                        <span className={`px-2.5 py-1 text-[11px] uppercase tracking-wider font-semibold rounded-md whitespace-nowrap ${getUserRoleBadgeClasses(emp.role)}`}>{getUserRoleLabel(emp.role)}</span>
                                                    </td>
                                                    <td className="px-6 py-4 text-right whitespace-nowrap space-x-2 flex justify-end">
                                                        <button onClick={() => openEditModal(emp)} className="text-on-surface-variant hover:text-primary transition-colors p-1" title="Edit">
                                                            <span className="material-symbols-outlined text-[18px]">edit</span>
                                                        </button>
                                                        <button
                                                            onClick={() => handleDelete(emp)}
                                                            disabled={Boolean(getDeleteBlockReason(emp))}
                                                            className={`p-1 transition-colors ${getDeleteBlockReason(emp) ? "cursor-not-allowed text-on-surface-variant/40" : "text-on-surface-variant hover:text-error"}`}
                                                            title={getDeleteBlockReason(emp) ?? "Delete"}
                                                        >
                                                            <span className="material-symbols-outlined text-[18px]">delete</span>
                                                        </button>
                                                    </td>
                                                </tr>
                                            ))}
                                            {employees.length === 0 && (
                                                <tr><td colSpan={6} className="p-8 text-center text-on-surface-variant text-sm">No employees found</td></tr>
                                            )}
                                        </tbody>
                                    </table>
                                </div>
                            )
                        )}

                        {activeTab === 'tickets' && (
                            loadingTickets ? (
                                <div className="p-12 text-center text-sm font-medium text-on-surface-variant">Loading tickets...</div>
                            ) : (
                                <div className="overflow-x-auto">
                                    <table className="w-full text-left border-collapse">
                                        <thead>
                                            <tr className="bg-surface-container-low text-on-surface-variant text-[13px] uppercase tracking-wide font-semibold border-b border-outline">
                                                {["ID", "Employee", "Type", "Details", "Reason", "Status", "Created At", "Actions"].map((h) => (
                                                    <th key={h} className={`py-4 whitespace-nowrap ${h === "ID" ? "pl-4 pr-2 w-12" : "px-6"}`}>{h}</th>
                                                ))}
                                            </tr>
                                        </thead>
                                        <tbody className="divide-y divide-outline">
                                            {tickets.map((tk) => (
                                                <tr key={tk.id} className="hover:bg-surface-container-low/50 transition-colors cursor-default">
                                                    <td className="pl-4 pr-2 py-4 font-mono text-[13px] text-on-surface-variant w-12">#{tk.id}</td>
                                                    <td className="px-6 py-4 text-on-surface text-[15px]">{getEmployeeLabel(tk.employee_id, employees)}</td>
                                                    <td className="px-6 py-4 font-medium text-on-surface text-[15px] whitespace-nowrap">{getTicketTypeLabel(tk)}</td>
                                                    <td className="px-6 py-4 text-on-surface-variant text-[14.5px]">{getTicketSummary(tk)}</td>
                                                    <td className="px-6 py-4 text-on-surface-variant text-[14.5px] min-w-[220px]">{getTicketReason(tk)}</td>
                                                    <td className="px-6 py-4">
                                                        <span className={`px-2.5 py-1 text-[11px] uppercase tracking-wider font-semibold rounded-md whitespace-nowrap ${getTicketStatusClasses(tk.status)}`}>
                                                            {formatTicketStatus(tk.status)}
                                                        </span>
                                                    </td>
                                                    <td className="px-6 py-4 text-on-surface-variant text-[14.5px] whitespace-nowrap">{formatTicketCreatedAt(tk.created_at)}</td>
                                                    <td className="px-6 py-4">
                                                        {tk.status === TICKET_STATUSES.submitted ? (
                                                            <div className="flex items-center gap-2">
                                                                <button
                                                                    onClick={() => handleTicketStatusChange(tk.id, TICKET_STATUSES.approved)}
                                                                    disabled={updatingTicketId === tk.id}
                                                                    className="rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-medium text-white transition-colors hover:bg-emerald-700 disabled:opacity-50"
                                                                >
                                                                    Approve
                                                                </button>
                                                                <button
                                                                    onClick={() => handleTicketStatusChange(tk.id, TICKET_STATUSES.rejected)}
                                                                    disabled={updatingTicketId === tk.id}
                                                                    className="rounded-lg bg-rose-600 px-3 py-1.5 text-xs font-medium text-white transition-colors hover:bg-rose-700 disabled:opacity-50"
                                                                >
                                                                    Reject
                                                                </button>
                                                            </div>
                                                        ) : (
                                                            <span className="text-xs text-on-surface-variant">Locked</span>
                                                        )}
                                                    </td>
                                                </tr>
                                            ))}
                                            {tickets.length === 0 && (
                                                <tr><td colSpan={8} className="p-8 text-center text-on-surface-variant text-sm">No tickets found.</td></tr>
                                            )}
                                        </tbody>
                                    </table>
                                </div>
                            )
                        )}

                        {activeTab === 'documents' && (
                            loadingDocuments ? (
                                <div className="p-12 text-center text-sm font-medium text-on-surface-variant">Loading documents...</div>
                            ) : (
                                <div className="overflow-x-auto">
                                    <table className="w-full text-left border-collapse">
                                        <thead>
                                            <tr className="bg-surface-container-low text-on-surface-variant text-[13px] uppercase tracking-wide font-semibold border-b border-outline">
                                                {["Document Name", "Source", "Storage", "Size", "Last Updated", "Status", "Actions"].map((h) => (
                                                    <th key={h} className="px-6 py-4 whitespace-nowrap">{h}</th>
                                                ))}
                                            </tr>
                                        </thead>
                                        <tbody className="divide-y divide-outline">
                                            {documents.map((doc) => (
                                                <tr key={`${doc.source}-${doc.name}`} className="hover:bg-surface-container-low/50 transition-colors cursor-default">
                                                    <td className="px-6 py-4 font-medium text-on-surface text-[15px]">{doc.name}</td>
                                                    <td className="px-6 py-4">
                                                        <span className={`px-2.5 py-1 text-[11px] uppercase tracking-wider font-semibold rounded-md whitespace-nowrap ${doc.source === "uploaded" ? "bg-primary/10 text-primary" : "bg-surface-container text-on-surface-variant"}`}>
                                                            {getDocumentSourceLabel(doc.source)}
                                                        </span>
                                                    </td>
                                                    <td className="px-6 py-4 text-on-surface-variant text-[14.5px]">
                                                        <div className="flex flex-wrap gap-2">
                                                            {doc.storage_targets.map((target) => (
                                                                <span key={target} className="rounded-full bg-surface-container px-2.5 py-1 text-[11px] font-semibold uppercase tracking-wide text-on-surface-variant">
                                                                    {target}
                                                                </span>
                                                            ))}
                                                        </div>
                                                    </td>
                                                    <td className="px-6 py-4 text-on-surface-variant text-[14.5px] whitespace-nowrap">{formatBytes(doc.size_bytes)}</td>
                                                    <td className="px-6 py-4 text-on-surface-variant text-[14.5px] whitespace-nowrap">{new Date(doc.modified_at).toLocaleString("en-US", {
                                                        dateStyle: "medium",
                                                        timeStyle: "short",
                                                    })}</td>
                                                    <td className="px-6 py-4">
                                                        <span className={`px-2.5 py-1 text-[11px] uppercase tracking-wider font-semibold rounded-md whitespace-nowrap ${doc.searchable ? "bg-emerald-100 text-emerald-800" : "bg-surface-container text-on-surface-variant"}`}>
                                                            {doc.searchable ? "Ready" : "Pending"}
                                                        </span>
                                                    </td>
                                                    <td className="px-6 py-4 text-right whitespace-nowrap">
                                                        {doc.source === "uploaded" && (
                                                            <button
                                                                onClick={() => handleDeleteDocument(doc.name)}
                                                                className="text-on-surface-variant hover:text-error transition-colors p-1 flex items-center justify-center rounded-lg hover:bg-error/10"
                                                                title="Delete Document"
                                                            >
                                                                <span className="material-symbols-outlined text-[18px]">delete</span>
                                                            </button>
                                                        )}
                                                    </td>
                                                </tr>
                                            ))}
                                            {documents.length === 0 && (
                                                <tr><td colSpan={7} className="p-8 text-center text-on-surface-variant text-sm">No documents in the knowledge base.</td></tr>
                                            )}
                                        </tbody>
                                    </table>
                                </div>
                            )
                        )}
                    </div>
                </section>
            </main>

            {/* Employee Modal */}
            {isModalOpen && (
                <div className="fixed inset-0 z-50 flex items-center justify-center bg-surface-container-highest/60 backdrop-blur-sm p-4">
                    <div className="bg-surface rounded-[24px] w-full max-w-lg shadow-sm border border-outline overflow-hidden animate-fade-in flex flex-col max-h-[90vh]">
                        <div className="px-6 py-4 border-b border-outline flex justify-between items-center bg-surface-container-lowest">
                            <h3 className="text-lg font-semibold text-on-surface">{editingEmpId ? "Edit Employee" : "Add Employee"}</h3>
                            <button type="button" onClick={() => setIsModalOpen(false)} className="w-8 h-8 flex items-center justify-center rounded-lg text-on-surface-variant hover:bg-surface-container transition-colors">
                                <span className="material-symbols-outlined text-[20px]">close</span>
                            </button>
                        </div>
                        <form onSubmit={handleSaveEmp} className="flex flex-col overflow-y-auto p-6 gap-5 bg-surface-container-lowest">
                            <div className="grid grid-cols-2 gap-5">
                                <label className="flex flex-col gap-1.5">
                                    <span className="text-[13px] font-semibold text-on-surface">Employee Code</span>
                                    <input required value={empForm.employee_code} onChange={e => setEmpForm(p => ({ ...p, employee_code: e.target.value }))} disabled={!!editingEmpId} className="px-3.5 py-2.5 rounded-xl border border-outline bg-surface text-[14px] focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary transition-all disabled:opacity-50 disabled:bg-surface-container" />
                                </label>
                                <label className="flex flex-col gap-1.5">
                                    <span className="text-[13px] font-semibold text-on-surface">Full Name</span>
                                    <input required value={empForm.full_name} onChange={e => setEmpForm(p => ({ ...p, full_name: e.target.value }))} className="px-3.5 py-2.5 rounded-xl border border-outline bg-surface text-[14px] focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary transition-all" />
                                </label>
                                <label className="flex flex-col gap-1.5">
                                    <span className="text-[13px] font-semibold text-on-surface">Department</span>
                                    <input value={empForm.department} onChange={e => setEmpForm(p => ({ ...p, department: e.target.value }))} className="px-3.5 py-2.5 rounded-xl border border-outline bg-surface text-[14px] focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary transition-all" />
                                </label>
                                <label className="flex flex-col gap-1.5">
                                    <span className="text-[13px] font-semibold text-on-surface">Position</span>
                                    <input value={empForm.position} onChange={e => setEmpForm(p => ({ ...p, position: e.target.value }))} className="px-3.5 py-2.5 rounded-xl border border-outline bg-surface text-[14px] focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary transition-all" />
                                </label>
                                <label className="flex flex-col gap-1.5">
                                    <span className="text-[13px] font-semibold text-on-surface">System Role</span>
                                    <select value={empForm.role} onChange={e => setEmpForm(p => ({ ...p, role: e.target.value as EmployeeCreateRequest["role"] }))} className="px-3.5 py-2.5 rounded-xl border border-outline bg-surface text-[14px] focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary transition-all">
                                        {EMPLOYEE_ROLE_OPTIONS.map((option) => (
                                            <option key={option.value} value={option.value}>{option.label}</option>
                                        ))}
                                    </select>
                                </label>
                            </div>
                            <div className="pt-2">
                                <button type="submit" className="w-full bg-primary hover:bg-primary/90 text-on-primary font-medium py-2.5 rounded-xl transition-all shadow-sm active:scale-[0.98]">
                                    {editingEmpId ? "Update" : "Create Employee"}
                                </button>
                            </div>
                        </form>
                    </div>
                </div>
            )}
        </div>
    );
}
