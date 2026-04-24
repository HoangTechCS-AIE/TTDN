import { Users, Ticket, CheckCircle, ArrowRight } from 'lucide-react';

interface DashboardProps {
    setActiveTab: (tab: "dashboard" | "employees" | "tickets" | "documents") => void;
    employeeCount: number;
    pendingTicketCount: number;
    userFullName?: string;
}

export default function Dashboard({ setActiveTab, employeeCount, pendingTicketCount, userFullName }: DashboardProps) {
    const firstName = userFullName ? userFullName.split(' ').pop() : "Administrator";
    return (
        <div className="flex flex-col gap-8 animate-in fade-in slide-in-from-bottom-4 duration-500">
            <div>
                <h2 className="text-3xl font-semibold tracking-tight">Good Morning, {firstName}.</h2>
                <p className="text-gray-500 mt-2">Manage your team and institutional knowledge with effortless clarity.</p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                <div className="bg-white p-6 rounded-2xl border border-gray-100 shadow-sm flex flex-col">
                    <div className="flex items-center gap-3 mb-4">
                        <div className="w-10 h-10 rounded-full bg-blue-50 text-blue-600 flex items-center justify-center">
                            <Users size={20} />
                        </div>
                        <h3 className="font-semibold">Team Size</h3>
                    </div>
                    <div className="text-4xl font-light tracking-tight mb-4">{employeeCount}</div>
                    <button
                        onClick={() => setActiveTab('employees')}
                        className="mt-auto flex items-center text-sm font-medium text-blue-600 hover:text-blue-700"
                    >
                        View Directory <ArrowRight size={16} className="ml-1" />
                    </button>
                </div>

                <div className="bg-white p-6 rounded-2xl border border-gray-100 shadow-sm flex flex-col">
                    <div className="flex items-center gap-3 mb-4">
                        <div className="w-10 h-10 rounded-full bg-orange-50 text-orange-600 flex items-center justify-center">
                            <Ticket size={20} />
                        </div>
                        <h3 className="font-semibold">Action Required</h3>
                    </div>
                    <div className="text-4xl font-light tracking-tight mb-1">{pendingTicketCount}</div>
                    <p className="text-sm text-gray-500 mb-4">Tickets waiting for review</p>
                    <button
                        onClick={() => setActiveTab('tickets')}
                        className="mt-auto flex items-center text-sm font-medium text-orange-600 hover:text-orange-700"
                    >
                        Review Tickets <ArrowRight size={16} className="ml-1" />
                    </button>
                </div>

                <div className="bg-white p-6 rounded-2xl border border-gray-100 shadow-sm flex flex-col">
                    <div className="flex items-center gap-3 mb-4">
                        <div className="w-10 h-10 rounded-full bg-emerald-50 text-emerald-600 flex items-center justify-center">
                            <CheckCircle size={20} />
                        </div>
                        <h3 className="font-semibold">System Status</h3>
                    </div>
                    <div className="text-emerald-600 font-medium flex items-center gap-2 mb-4">
                        <div className="w-2.5 h-2.5 rounded-full bg-emerald-500"></div>
                        Everything is optimized
                    </div>
                    <p className="text-sm text-gray-500 mb-4">Knowledge base and chat services are running securely.</p>
                </div>
            </div>
        </div>
    );
}
