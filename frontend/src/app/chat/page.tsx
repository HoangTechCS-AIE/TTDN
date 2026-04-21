"use client";

import { useState, useRef, useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth";
import {
    ChatResponse,
    ChatSession,
    FormToolCall,
    TicketResponse,
    ToolCall,
    deleteAllChatSessions,
    deleteChatSession,
    getAllTickets,
    getChatHistory,
    getChatSessions,
    getMyTickets,
    sendMessage,
} from "@/lib/api";
import ChatMessage from "@/components/ChatMessage";
import ChatInput from "@/components/ChatInput";
import TicketForm from "@/components/TicketForm";
import TypingIndicator from "@/components/TypingIndicator";
import MyTicketsPanel from "@/components/MyTicketsPanel";

interface Message {
    id: string;
    role: "user" | "assistant";
    content: string;
    toolCall?: ToolCall | null;
}

export default function ChatPage() {
    const { user, isAdmin, logout } = useAuth();
    const router = useRouter();
    const chatShellWidthClass = "w-full max-w-[1400px]";
    const [messages, setMessages] = useState<Message[]>([]);
    const [sessions, setSessions] = useState<ChatSession[]>([]);
    const [myTickets, setMyTickets] = useState<TicketResponse[]>([]);
    const [conversationId, setConversationId] = useState<string | undefined>(undefined);
    const [sidebarOpen, setSidebarOpen] = useState(false);
    const [desktopSidebarOpen, setDesktopSidebarOpen] = useState(true);
    const [ticketsPanelOpen, setTicketsPanelOpen] = useState(false);
    const [loading, setLoading] = useState(false);
    const [ticketsLoading, setTicketsLoading] = useState(true);
    const [activeForm, setActiveForm] = useState<FormToolCall | null>(null);
    const [pendingAdminTickets, setPendingAdminTickets] = useState(0);
    const messagesEndRef = useRef<HTMLDivElement>(null);
    const messageIdRef = useRef(0);

    const createMessageId = () => {
        messageIdRef.current += 1;
        return `message-${messageIdRef.current}`;
    };

    useEffect(() => {
        if (!user) router.push("/");
    }, [user, router]);

    useEffect(() => {
        messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
    }, [messages, loading, activeForm]);

    const loadSession = async (id: string) => {
        setConversationId(id);
        setSidebarOpen(false);
        setActiveForm(null);
        try {
            const history = await getChatHistory(id);
            setMessages(history.map(msg => ({
                id: msg.id.toString(),
                role: msg.role,
                content: msg.content
            })));
        } catch (e) {
            console.error("Failed to load history", e);
        }
    };

    const handleNewChat = () => {
        setConversationId(undefined);
        setMessages([]);
        setActiveForm(null);
        setSidebarOpen(false);
    };

    const handleDeleteSession = async (sessionId: string) => {
        const confirmed = window.confirm("Delete this conversation?");
        if (!confirmed) {
            return;
        }

        try {
            await deleteChatSession(sessionId);
            setSessions((prev) => prev.filter((session) => session.id !== sessionId));

            if (conversationId === sessionId) {
                handleNewChat();
            }
        } catch (err) {
            console.error("Failed to delete session", err);
            window.alert(err instanceof Error ? err.message : "Cannot delete conversation");
        }
    };

    const handleDeleteAllSessions = async () => {
        if (sessions.length === 0) {
            return;
        }

        const confirmed = window.confirm("Delete all chat history?");
        if (!confirmed) {
            return;
        }

        try {
            await deleteAllChatSessions();
            setSessions([]);
            handleNewChat();
        } catch (err) {
            console.error("Failed to delete all sessions", err);
            window.alert(err instanceof Error ? err.message : "Cannot delete chat history");
        }
    };

    const refreshMyTickets = async () => {
        setTicketsLoading(true);
        try {
            const tickets = await getMyTickets();
            setMyTickets(tickets);
        } catch (err) {
            console.error("Failed to load my tickets", err);
        } finally {
            setTicketsLoading(false);
        }
    };

    useEffect(() => {
        // Fetch chat sessions and ticket state when the user becomes available.
        if (user) {
            let active = true;

            getChatSessions()
                .then((data) => {
                    if (!active) return;
                    setSessions(data);
                })
                .catch(() => { });

            getMyTickets()
                .then((tickets) => {
                    if (!active) return;
                    setMyTickets(tickets);
                    setTicketsLoading(false);
                })
                .catch((err) => {
                    console.error("Failed to load my tickets", err);
                    if (!active) return;
                    setTicketsLoading(false);
                });

            return () => {
                active = false;
            };
        }
    }, [user]);

    useEffect(() => {
        if (!user || !isAdmin) {
            return;
        }

        let active = true;

        const refreshPendingTickets = async () => {
            try {
                const allTickets = await getAllTickets();
                if (!active) return;
                setPendingAdminTickets(
                    allTickets.filter((ticket) => ticket.status === "submitted").length
                );
            } catch (err) {
                console.error("Failed to load admin ticket notifications", err);
            }
        };

        void refreshPendingTickets();
        const intervalId = window.setInterval(() => {
            void refreshPendingTickets();
        }, 15000);

        return () => {
            active = false;
            window.clearInterval(intervalId);
        };
    }, [user, isAdmin]);

    const addMessage = (role: "user" | "assistant", content: string, toolCall?: ToolCall | null) => {
        const id = createMessageId();
        setMessages((prev) => [
            ...prev,
            { id, role, content, toolCall },
        ]);
        return id;
    };

    const updateMessage = (id: string, patch: Partial<Message>) => {
        setMessages((prev) =>
            prev.map((message) => (message.id === id ? { ...message, ...patch } : message))
        );
    };

    const handleSend = async (text: string, file?: File) => {
        const displayMsg = file ? `[Attachment: ${file.name}]\n${text}` : text;
        const initialConversationId = conversationId;
        addMessage("user", displayMsg);
        setLoading(true);
        setActiveForm(null);

        const syncConversationState = (nextConversationId?: string) => {
            if (!initialConversationId && nextConversationId) {
                setConversationId(nextConversationId);
                getChatSessions().then(setSessions).catch(() => { });
            }
        };

        const applyAssistantResponse = (
            res: ChatResponse,
            assistantMessageId?: string | null
        ) => {
            syncConversationState(res.conversation_id);

            if (assistantMessageId) {
                updateMessage(assistantMessageId, {
                    content: res.response,
                    toolCall: res.tool_call ?? null,
                });
            } else {
                addMessage("assistant", res.response, res.tool_call);
            }

            if (res.tool_call && res.tool_call.type === "form") {
                setActiveForm(res.tool_call);
            }
        };

        try {
            const response = await sendMessage(text, initialConversationId, file);
            applyAssistantResponse(response);
        } catch (err: unknown) {
            addMessage(
                "assistant",
                `Error: ${err instanceof Error ? err.message : "Connection failed"}`
            );
        } finally {
            setLoading(false);
        }
    };

    const handleFormComplete = (message: string) => {
        addMessage("assistant", message);
        setActiveForm(null);
        void refreshMyTickets();
    };

    const handleFormCancel = () => {
        addMessage("assistant", "Tiếng Việt\n\nĐã hủy biểu mẫu. Bạn cần tôi giúp gì khác không?\n\nEnglish\n\nForm cancelled. How else can I help?");
        setActiveForm(null);
    };

    if (!user) return null;

    return (
        <div className="flex h-screen bg-surface overflow-hidden">
            {/* Sidebar */}
            <aside className={`fixed inset-y-0 left-0 z-50 bg-[#f9f9f9] border-r border-outline/20 transform transition-all duration-300 ease-in-out flex flex-col ${sidebarOpen ? "translate-x-0 w-[260px]" : "-translate-x-full w-[260px]"} ${desktopSidebarOpen ? "md:relative md:translate-x-0 md:w-[260px]" : "md:relative md:translate-x-0 md:w-[68px]"}`}>
                <div className={`p-3 flex items-center h-14 ${desktopSidebarOpen ? 'justify-between' : 'justify-center'}`}>
                    <div className={`flex items-center gap-2 ${desktopSidebarOpen ? 'px-2' : ''}`}>
                        <div className="w-8 h-8 shrink-0 rounded-full flex items-center justify-center bg-white shadow-sm border border-outline/20">
                            <span className="material-symbols-outlined text-[18px] text-on-surface">workspaces</span>
                        </div>
                        <span className={`font-semibold text-[15px] text-on-surface tracking-tight whitespace-nowrap ${!desktopSidebarOpen ? 'md:hidden' : ''}`}>ChatHRMS</span>
                    </div>
                    <div className={`flex items-center gap-1 ${!desktopSidebarOpen ? 'md:hidden' : ''}`}>
                        <button onClick={() => setSidebarOpen(false)} className="md:hidden w-8 h-8 flex items-center justify-center rounded-lg hover:bg-black/5 transition-colors">
                            <span className="material-symbols-outlined text-[20px] text-on-surface-variant">close</span>
                        </button>
                        <button onClick={() => setDesktopSidebarOpen(false)} className="hidden md:flex w-8 h-8 items-center justify-center rounded-lg hover:bg-black/5 transition-colors" title="Close sidebar">
                            <span className="material-symbols-outlined text-[20px] text-on-surface-variant">side_navigation</span>
                        </button>
                    </div>
                </div>

                <div className={`flex-1 overflow-y-auto pb-4 flex flex-col gap-6 mt-2 ${desktopSidebarOpen ? 'px-3' : 'px-2'}`}>
                    {/* Primary actions */}
                    <div className="space-y-0.5">
                        <button
                            onClick={handleNewChat}
                            className={`w-full flex items-center ${desktopSidebarOpen ? 'justify-between px-3' : 'justify-center'} py-2 rounded-lg hover:bg-black/5 transition-colors group`}
                            title={!desktopSidebarOpen ? "New chat" : undefined}
                        >
                            <div className="flex items-center gap-2">
                                <span className="material-symbols-outlined text-[18px] text-on-surface shrink-0">chat_add_on</span>
                                <span className={`text-[14px] font-medium text-on-surface whitespace-nowrap ${!desktopSidebarOpen ? 'md:hidden' : ''}`}>New chat</span>
                            </div>
                            <span className={`material-symbols-outlined text-[18px] text-on-surface-variant opacity-0 group-hover:opacity-100 transition-opacity shrink-0 ${!desktopSidebarOpen ? 'md:hidden' : ''}`}>edit_square</span>
                        </button>

                        <button
                            className={`w-full flex items-center ${desktopSidebarOpen ? 'gap-2 px-3' : 'justify-center'} py-2 rounded-lg hover:bg-black/5 transition-colors`}
                            title={!desktopSidebarOpen ? "Search" : undefined}
                        >
                            <span className="material-symbols-outlined text-[18px] text-on-surface-variant shrink-0">search</span>
                            <span className={`text-[14px] text-on-surface whitespace-nowrap ${!desktopSidebarOpen ? 'md:hidden' : ''}`}>Search</span>
                        </button>

                        <button
                            onClick={() => setTicketsPanelOpen(true)}
                            className={`w-full flex items-center ${desktopSidebarOpen ? 'gap-2 px-3' : 'justify-center'} py-2 rounded-lg hover:bg-black/5 transition-colors`}
                            title={!desktopSidebarOpen ? "My Tickets" : undefined}
                        >
                            <span className="material-symbols-outlined text-[18px] text-on-surface-variant shrink-0">confirmation_number</span>
                            <span className={`text-[14px] text-on-surface whitespace-nowrap ${!desktopSidebarOpen ? 'md:hidden' : ''}`}>My Tickets</span>
                        </button>

                        {isAdmin && (
                            <button
                                onClick={() => router.push("/admin")}
                                className={`w-full flex items-center ${desktopSidebarOpen ? 'justify-between gap-2 px-3' : 'justify-center'} py-2 rounded-lg hover:bg-black/5 transition-colors relative`}
                                title={!desktopSidebarOpen ? "Admin Panel" : undefined}
                            >
                                <div className={`flex items-center ${desktopSidebarOpen ? 'gap-2' : ''}`}>
                                    <span className="material-symbols-outlined text-[18px] text-primary shrink-0">admin_panel_settings</span>
                                    <span className={`text-[14px] text-on-surface whitespace-nowrap ${!desktopSidebarOpen ? 'md:hidden' : ''}`}>Admin Panel</span>
                                </div>
                                {pendingAdminTickets > 0 && (
                                    <span className={`flex h-[18px] min-w-[18px] items-center justify-center rounded-full bg-primary px-1 text-[10px] text-white font-bold shrink-0 ${!desktopSidebarOpen ? 'absolute top-1 right-1 h-[14px] min-w-[14px] text-[8px]' : ''}`}>
                                        {pendingAdminTickets}
                                    </span>
                                )}
                            </button>
                        )}
                    </div>

                    {/* Recents list */}
                    <div className={`flex-1 flex flex-col ${!desktopSidebarOpen ? 'md:hidden' : ''}`}>
                        <div className="px-3 py-2">
                            <span className="text-xs font-semibold text-on-surface-variant/70">Recent</span>
                        </div>
                        <div className="space-y-0.5 relative">
                            {sessions.map(s => (
                                <div
                                    key={s.id}
                                    className={`group relative flex items-center gap-2 rounded-lg px-3 py-2 transition-colors cursor-pointer ${conversationId === s.id ? 'bg-[#ececec]' : 'hover:bg-[#ececec]'}`}
                                    onClick={() => loadSession(s.id)}
                                >
                                    <span className={`min-w-0 flex-1 truncate text-[14px] ${conversationId === s.id ? 'font-medium text-on-surface' : 'text-on-surface'}`}>
                                        {s.title || "New chat"}
                                    </span>

                                    <div className={`absolute right-1 px-1 bg-gradient-to-l from-[#ececec] via-[#ececec] to-transparent flex items-center justify-end pl-6 ${conversationId === s.id ? 'opacity-100 flex pointer-events-auto' : 'opacity-0 group-hover:opacity-100 group-hover:flex pointer-events-auto'}`}>
                                        <button
                                            onClick={(e) => { e.stopPropagation(); void handleDeleteSession(s.id); }}
                                            className="flex h-7 w-7 items-center justify-center rounded-md text-on-surface-variant hover:text-error hover:bg-white transition-colors shadow-sm opacity-0 group-hover:opacity-100 shrink-0"
                                            title="Delete"
                                        >
                                            <span className="material-symbols-outlined text-[16px]">delete</span>
                                        </button>
                                    </div>
                                </div>
                            ))}
                            {sessions.length === 0 && (
                                <p className="text-xs px-3 text-on-surface-variant/50 mt-2">No conversations yet</p>
                            )}
                        </div>
                    </div>
                </div>

                {/* Bottom Profile Area */}
                <div className={`p-3 border-t border-outline/10 ${desktopSidebarOpen ? '' : 'px-2 flex justify-center'}`}>
                    <button
                        onClick={() => { logout(); router.push("/"); }}
                        className={`w-full flex items-center ${desktopSidebarOpen ? 'gap-3 px-2' : 'justify-center'} py-2 rounded-xl hover:bg-black/5 transition-colors`}
                        title={!desktopSidebarOpen ? "Sign out" : undefined}
                    >
                        <div className="w-8 h-8 shrink-0 rounded-full bg-[#10a37f] flex items-center justify-center text-white font-semibold text-sm shadow-sm">
                            {user.full_name ? user.full_name.charAt(0).toUpperCase() : 'U'}
                        </div>
                        <div className={`flex flex-col items-start flex-1 min-w-0 ${!desktopSidebarOpen ? 'md:hidden' : ''}`}>
                            <span className="text-[14px] font-medium text-on-surface truncate w-full text-left">{user.full_name}</span>
                            <span className="text-[12px] text-on-surface-variant truncate w-full text-left">Sign out</span>
                        </div>
                    </button>
                </div>
            </aside>

            {/* Mobile Overlay */}
            {sidebarOpen && (
                <div className="fixed inset-0 bg-black/20 z-40 md:hidden" onClick={() => setSidebarOpen(false)}></div>
            )}

            {/* Main Content */}
            <div className="flex-1 flex flex-col min-w-0 relative bg-surface">
                {/* Header */}
                <header className="absolute top-0 w-full z-30 bg-surface/90 backdrop-blur-md">
                    <div className={`${chatShellWidthClass} mx-auto flex h-14 items-center justify-between px-4 md:px-6 xl:px-10`}>
                        <div className="flex items-center gap-2">
                            <button onClick={() => setSidebarOpen(true)} className="md:hidden w-10 h-10 rounded-lg hover:bg-surface-container flex items-center justify-center text-on-surface transition-colors">
                                <span className="material-symbols-outlined text-[20px]">menu</span>
                            </button>
                            {!desktopSidebarOpen && (
                                <button onClick={() => setDesktopSidebarOpen(true)} className="hidden md:flex w-10 h-10 rounded-lg hover:bg-surface-container items-center justify-center text-on-surface transition-colors" title="Open sidebar">
                                    <span className="material-symbols-outlined text-[20px]">side_navigation</span>
                                </button>
                            )}
                            <h1 className="hidden md:flex text-[15px] font-semibold tracking-tight text-on-surface items-center gap-1.5 opacity-70">
                                ChatHRMS <span className="material-symbols-outlined text-[16px]">expand_more</span>
                            </h1>
                        </div>
                        <div className="flex items-center gap-2">
                            <button
                                onClick={handleDeleteAllSessions}
                                disabled={sessions.length === 0}
                                title="Clear History"
                                className="w-9 h-9 md:hidden rounded-full flex items-center justify-center text-on-surface-variant hover:bg-surface-container transition-colors disabled:opacity-30"
                            >
                                <span className="material-symbols-outlined text-[18px]">delete_sweep</span>
                            </button>
                        </div>
                    </div>
                </header>

                {/* Messages Area */}
                <main className="flex-1 w-full overflow-y-auto px-4 pt-20 pb-48 md:px-6 xl:px-10 scroll-smooth">
                    <div className={`${chatShellWidthClass} mx-auto flex flex-col gap-6`}>

                        {messages.length === 0 && (
                            <div className="mt-4 flex min-h-[30vh] flex-col items-center justify-center animate-fade-in">
                                <h2 className="text-[28px] md:text-[32px] font-semibold text-on-surface mb-10 font-headline tracking-tight text-center">
                                    Hello {user.full_name}, how can I help today?
                                </h2>

                                <div className="mt-auto grid w-full max-w-5xl grid-cols-1 gap-3 px-2 md:grid-cols-2 xl:grid-cols-4">
                                    {[
                                        { icon: "policy", title: "Policy Search", desc: "What is the holiday bonus policy?" },
                                        { icon: "badge", title: "My Profile", desc: "Show me my contract details" },
                                        { icon: "event_busy", title: "Request Leave", desc: "I want to create a leave request" },
                                        { icon: "schedule", title: "Attendance", desc: "I forgot to check in yesterday" }
                                    ].map((q) => (
                                        <button
                                            key={q.title}
                                            onClick={() => handleSend(q.desc)}
                                            className="bg-surface hover:bg-surface-container-low transition-colors flex flex-col items-start px-5 py-4 rounded-2xl active:scale-[0.98] text-left border border-outline shadow-sm group"
                                        >
                                            <div className="flex items-center gap-2 mb-1.5">
                                                <span className="material-symbols-outlined text-[18px] text-on-surface-variant group-hover:text-primary transition-colors">{q.icon}</span>
                                                <span className="text-[14px] font-semibold text-on-surface">{q.title}</span>
                                            </div>
                                            <span className="text-[13px] text-on-surface-variant leading-relaxed">{q.desc}</span>
                                        </button>
                                    ))}
                                </div>
                            </div>
                        )}

                        {messages.map((msg, index) => (
                            <ChatMessage
                                key={msg.id || index}
                                role={msg.role}
                                content={msg.content}
                                toolCall={msg.toolCall}
                                isLastMessage={index === messages.length - 1}
                                onConfirm={(accept) => handleSend(accept ? "Yes" : "No")}
                            />
                        ))}

                        {activeForm && (
                            <div className="animate-fade-in">
                                <TicketForm
                                    toolCall={activeForm}
                                    onComplete={handleFormComplete}
                                    onCancel={handleFormCancel}
                                />
                            </div>
                        )}

                        {loading && (
                            <TypingIndicator />
                        )}
                        <div ref={messagesEndRef} />
                    </div>
                </main >

                {/* Interactive Footer Section (Input Area) */}
                < section className="pointer-events-none absolute bottom-0 left-0 z-40 flex w-full flex-col items-center bg-gradient-to-t from-surface via-surface to-transparent px-4 pb-6 pt-8 md:px-6 xl:px-10" >
                    <div className={`${chatShellWidthClass} pointer-events-auto flex w-full flex-col items-center`}>
                        <ChatInput
                            onSend={handleSend}
                            disabled={loading}
                            placeholder="Ask ChatHRMS anything..."
                        />
                        <div className="text-center mt-3">
                            <p className="text-[11px] text-on-surface-variant/80">
                                AI can make mistakes. Please verify important information.
                            </p>
                        </div>
                    </div>
                </section >

                <MyTicketsPanel
                    open={ticketsPanelOpen}
                    loading={ticketsLoading}
                    tickets={myTickets}
                    onClose={() => setTicketsPanelOpen(false)}
                    onRefresh={() => {
                        void refreshMyTickets();
                    }}
                />
            </div >
        </div >
    );
}
