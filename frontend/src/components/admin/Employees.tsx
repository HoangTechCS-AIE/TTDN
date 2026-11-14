import { useState } from 'react';
import { Search, Plus, Edit2, Trash2 } from 'lucide-react';
import { Employee } from "@/lib/api";
import { getUserRoleBadgeClasses, getUserRoleLabel } from "@/lib/hrms-domain";
import { useLang, useT } from "@/lib/i18n";

interface EmployeesProps {
    employees: Employee[];
    openAddModal: () => void;
    openEditModal: (emp: Employee) => void;
    handleDelete: (emp: Employee) => void;
    getDeleteBlockReason: (emp: Employee) => string | null;
    loading: boolean;
}

export default function Employees({ employees, openAddModal, openEditModal, handleDelete, getDeleteBlockReason, loading }: EmployeesProps) {
    const [search, setSearch] = useState("");
    const lang = useLang();
    const t = useT();

    const filtered = employees.filter(emp =>
        emp.full_name.toLowerCase().includes(search.toLowerCase()) ||
        emp.employee_code.toLowerCase().includes(search.toLowerCase())
    );

    return (
        <div className="flex flex-col gap-6 animate-in fade-in slide-in-from-bottom-4 duration-500">
            <div className="flex items-center justify-between">
                <div>
                    <h2 className="text-2xl font-semibold tracking-tight">{t("Employee Directory", "Danh bạ nhân viên")}</h2>
                    <p className="text-sm text-gray-500 mt-1">{t("Manage personnel, roles, and organizational access.", "Quản lý nhân sự, vai trò và quyền truy cập trong tổ chức.")}</p>
                </div>
                <button onClick={openAddModal} className="bg-gray-900 text-white hover:bg-gray-800 px-4 py-2.5 rounded-lg text-sm font-medium flex items-center gap-2 transition-colors shadow-sm">
                    <Plus size={16} /> <span>{t("Add Employee", "Thêm nhân viên")}</span>
                </button>
            </div>

            <div className="bg-white rounded-2xl border border-gray-100 shadow-sm overflow-hidden">
                <div className="p-4 border-b border-gray-100 flex items-center gap-4">
                    <div className="relative flex-1 max-w-md">
                        <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" size={18} />
                        <input
                            type="text"
                            value={search}
                            onChange={(e) => setSearch(e.target.value)}
                            placeholder={t("Search employees...", "Tìm nhân viên...")}
                            className="w-full pl-10 pr-4 py-2 bg-gray-50 border border-gray-200 rounded-lg text-sm focus:bg-white focus:border-gray-300 focus:ring-2 focus:ring-gray-200 outline-none transition-all"
                        />
                    </div>
                </div>

                {loading ? (
                    <div className="p-12 text-center text-sm font-medium text-gray-500">{t("Loading directory...", "Đang tải danh bạ...")}</div>
                ) : (
                    <div className="overflow-x-auto">
                        <table className="w-full text-left text-sm whitespace-nowrap">
                            <thead>
                                <tr className="bg-gray-50 border-b border-gray-100 text-gray-500">
                                    <th className="px-6 py-4 font-semibold text-xs uppercase tracking-wider">{t("Emp Code", "Mã NV")}</th>
                                    <th className="px-6 py-4 font-semibold text-xs uppercase tracking-wider">{t("Full Name", "Họ và tên")}</th>
                                    <th className="px-6 py-4 font-semibold text-xs uppercase tracking-wider">{t("Department", "Phòng ban")}</th>
                                    <th className="px-6 py-4 font-semibold text-xs uppercase tracking-wider">{t("Position", "Chức danh")}</th>
                                    <th className="px-6 py-4 font-semibold text-xs uppercase tracking-wider">{t("Role", "Vai trò")}</th>
                                    <th className="px-6 py-4 font-semibold text-xs uppercase tracking-wider text-right">{t("Actions", "Thao tác")}</th>
                                </tr>
                            </thead>
                            <tbody className="divide-y divide-gray-100">
                                {filtered.map((emp) => (
                                    <tr key={emp.id} className="hover:bg-gray-50/50 transition-colors">
                                        <td className="px-6 py-4 font-mono text-gray-500">{emp.employee_code}</td>
                                        <td className="px-6 py-4 font-medium text-gray-900">{emp.full_name}</td>
                                        <td className="px-6 py-4 text-gray-600">{emp.department || "-"}</td>
                                        <td className="px-6 py-4 text-gray-600">{emp.position || "-"}</td>
                                        <td className="px-6 py-4">
                                            <span className={`inline-flex items-center px-2.5 py-1 rounded-full text-[10px] font-bold tracking-wider uppercase ${getUserRoleBadgeClasses(emp.role)}`}>
                                                {getUserRoleLabel(emp.role, lang)}
                                            </span>
                                        </td>
                                        <td className="px-6 py-4 text-right">
                                            <button onClick={() => openEditModal(emp)} className="p-1.5 text-gray-400 hover:text-gray-900 transition-colors" aria-label={t("Edit", "Sửa")} title={t("Edit", "Sửa")}>
                                                <Edit2 size={16} />
                                            </button>
                                            <button
                                                onClick={() => handleDelete(emp)}
                                                disabled={Boolean(getDeleteBlockReason(emp))}
                                                title={getDeleteBlockReason(emp) ?? t("Delete", "Xóa")}
                                                className={`p-1.5 ml-1 transition-colors ${getDeleteBlockReason(emp) ? "cursor-not-allowed text-gray-300" : "text-gray-400 hover:text-red-600"}`} aria-label={t("Delete", "Xóa")}>
                                                <Trash2 size={16} />
                                            </button>
                                        </td>
                                    </tr>
                                ))}
                                {filtered.length === 0 && (
                                    <tr><td colSpan={6} className="p-8 text-center text-gray-500 text-sm">{t("No employees found.", "Không tìm thấy nhân viên.")}</td></tr>
                                )}
                            </tbody>
                        </table>
                    </div>
                )}
            </div>
        </div>
    );
}
