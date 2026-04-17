"use client";

import { useState, useRef, useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth";
import {
    ChatResponse,
    ChatSession,
    ChatStreamError,
    TicketResponse,
    ToolCall,
    deleteAllChatSessions,
    deleteChatSession,
    getAllTickets,
    getChatHistory,
    getChatSessions,
    getMyTickets,
    sendMessage,
    sendMessageStream,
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
    const [ticketsPanelOpen, setTicketsPanelOpen] = useState(false);
    const [loading, setLoading] = useState(false);
    const [streamHasContent, setStreamHasContent] = useState(false);
    const [ticketsLoading, setTicketsLoading] = useState(true);
    const [activeForm, setActiveForm] = useState<ToolCall | null>(null);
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
        setStreamHasContent(false);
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
        setStreamHasContent(false);
        setSidebarOpen(false);
    };

    const handleDeleteSession = async (sessionId: string) => {
        const confirmed = window.confirm("Xóa cuộc hội thoại này?");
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
            window.alert(err instanceof Error ? err.message : "Không thể xóa hội thoại");
        }
    };

    const handleDeleteAllSessions = async () => {
        if (sessions.length === 0) {
            return;
        }

        const confirmed = window.confirm("Xóa toàn bộ lịch sử hội thoại?");
        if (!confirmed) {
            return;
        }

        try {
            await deleteAllChatSessions();
            setSessions([]);
            handleNewChat();
        } catch (err) {
            console.error("Failed to delete all sessions", err);
            window.alert(err instanceof Error ? err.message : "Không thể xóa lịch sử hội thoại");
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
        const displayMsg = file ? `[Đính kèm: ${file.name}]\n${text}` : text;
        const initialConversationId = conversationId;
        addMessage("user", displayMsg);
        setLoading(true);
        setStreamHasContent(false);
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
            setStreamHasContent(true);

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

        let assistantMessageId: string | null = null;
        let streamedContent = "";
        let streamStarted = false;

        try {
            await sendMessageStream(text, initialConversationId, file, {
                onMeta: ({ conversation_id }) => {
                    streamStarted = true;
                    syncConversationState(conversation_id);
                },
                onChunk: (delta) => {
                    streamStarted = true;
                    streamedContent += delta;

                    if (!assistantMessageId) {
                        setStreamHasContent(true);
                        assistantMessageId = addMessage("assistant", streamedContent);
                        return;
                    }

                    updateMessage(assistantMessageId, { content: streamedContent });
                },
                onToolCall: (toolCall) => {
                    streamStarted = true;
                    if (assistantMessageId) {
                        updateMessage(assistantMessageId, { toolCall });
                    }
                    if (toolCall.type === "form") {
                        setActiveForm(toolCall);
                    }
                },
                onDone: (res) => {
                    streamStarted = true;
                    applyAssistantResponse(res, assistantMessageId);
                },
            });
        } catch (err: unknown) {
            if (
                !streamStarted &&
                err instanceof ChatStreamError &&
                err.fallbackEligible
            ) {
                try {
                    const fallbackResponse = await sendMessage(text, initialConversationId, file);
                    applyAssistantResponse(fallbackResponse, assistantMessageId);
                } catch (fallbackErr: unknown) {
                    setStreamHasContent(true);
                    addMessage(
                        "assistant",
                        `Lỗi: ${fallbackErr instanceof Error ? fallbackErr.message : "Không thể kết nối máy chủ"}`
                    );
                }
            } else {
                const errorText = `Lỗi: ${err instanceof Error ? err.message : "Không thể kết nối máy chủ"}`;

                if (assistantMessageId) {
                    setStreamHasContent(true);
                    updateMessage(assistantMessageId, {
                        content: streamedContent
                            ? `${streamedContent}\n\n${errorText}`
                            : errorText,
                        toolCall: null,
                    });
                } else {
                    setStreamHasContent(true);
                    addMessage("assistant", errorText);
                }
            }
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
        addMessage("assistant", "Đã Hủy. Bạn cần tôi truy xuất thông tin nào khác?");
        setActiveForm(null);
    };

    if (!user) return null;

    return (
        <div className="flex h-screen bg-surface overflow-hidden">
            {/* Sidebar */}
            <aside className={`fixed inset-y-0 left-0 z-50 w-64 bg-surface-container border-r border-outline/30 transform transition-transform duration-300 ease-in-out md:relative md:translate-x-0 ${sidebarOpen ? "translate-x-0" : "-translate-x-full"}`}>
                <div className="p-4 flex justify-between items-center h-14">
                    <span className="font-semibold tracking-[0.18em] uppercase text-on-surface">Savvycom</span>
                    <button onClick={() => setSidebarOpen(false)} className="md:hidden w-8 h-8 flex items-center justify-center rounded hover:bg-surface-container-high transition-colors">
                        <span className="material-symbols-outlined text-[20px] text-on-surface-variant">close</span>
                    </button>
                </div>
                <div className="p-3">
                    <div className="mb-4 grid grid-cols-1 gap-2 md:grid-cols-2">
                        <button
                            onClick={handleNewChat}
                            className="w-full flex items-center justify-center px-4 py-2 bg-surface text-on-surface text-sm border border-outline/50 rounded-xl hover:bg-surface-container-high transition-colors font-medium shadow-sm"
                        >
                            <span>New Chat</span>
                        </button>
                        <button
                            onClick={handleDeleteAllSessions}
                            disabled={sessions.length === 0}
                            className="w-full flex items-center justify-center px-4 py-2 bg-surface text-on-surface text-sm border border-outline/50 rounded-xl hover:bg-surface-container-high transition-colors font-medium shadow-sm disabled:cursor-not-allowed disabled:opacity-50"
                        >
                            <span>Clear History</span>
                        </button>
                    </div>

                    <div className="space-y-1 overflow-y-auto max-h-[calc(100vh-120px)] pb-10">
                        {sessions.map(s => (
                            <div
                                key={s.id}
                                className={`group flex items-center gap-2 rounded-xl px-2 py-1 transition-colors ${conversationId === s.id ? 'bg-surface shadow-sm' : 'hover:bg-surface'}`}
                            >
                                <button
                                    onClick={() => loadSession(s.id)}
                                    className={`min-w-0 flex-1 truncate rounded-lg px-2 py-1.5 text-left text-[13.5px] transition-colors focus:outline-none ${conversationId === s.id ? 'text-on-surface font-medium' : 'text-on-surface-variant group-hover:text-on-surface'}`}
                                    title={s.title}
                                >
                                    {s.title}
                                </button>
                                <button
                                    onClick={() => void handleDeleteSession(s.id)}
                                    className="flex h-8 w-8 items-center justify-center rounded-lg text-on-surface-variant transition-colors hover:bg-surface-container-high hover:text-error"
                                    title="Xóa hội thoại"
                                >
                                    <span className="material-symbols-outlined text-[18px]">delete</span>
                                </button>
                            </div>
                        ))}
                        {sessions.length === 0 && (
                            <p className="text-xs text-center text-on-surface-variant/50 mt-4">Không có trò chuyện nào</p>
                        )}
                    </div>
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
                    <div className={`${chatShellWidthClass} mx-auto grid h-14 grid-cols-[auto_1fr_auto] items-center px-4 md:px-6 xl:px-10`}>
                        <div className="flex items-center gap-2">
                            <button onClick={() => setSidebarOpen(true)} className="md:hidden w-10 h-10 rounded-lg hover:bg-surface-container flex items-center justify-center text-on-surface transition-colors">
                                <span className="material-symbols-outlined text-[20px]">menu</span>
                            </button>
                        </div>
                        <div className="flex justify-center px-3">
                            <h1 className="max-w-full truncate text-base font-semibold tracking-tight text-on-surface">
                                ChatHRMS
                            </h1>
                        </div>
                        <div className="flex items-center justify-end gap-3">
                            <div className="flex items-center gap-1.5 border-r border-outline/30 pr-3">
                                {isAdmin && (
                                    <button
                                        onClick={() => router.push("/admin")}
                                        className="relative px-3 py-1.5 text-sm font-medium text-on-surface-variant hover:bg-surface-container rounded-lg transition-colors border border-outline/20"
                                    >
                                        Admin
                                        {pendingAdminTickets > 0 && (
                                            <span className="ml-2 rounded-full bg-amber-500 px-2 py-0.5 text-[11px] font-semibold text-white">
                                                {pendingAdminTickets}
                                            </span>
                                        )}
                                    </button>
                                )}
                                <button
                                    onClick={() => setTicketsPanelOpen(true)}
                                    className="px-3 py-1.5 text-sm font-medium text-on-surface-variant hover:bg-surface-container rounded-lg transition-colors border border-outline/20"
                                >
                                    My Tickets
                                </button>
                                <button
                                    onClick={() => { logout(); router.push("/"); }}
                                    className="px-3 py-1.5 text-sm font-medium text-error/80 hover:bg-error/10 hover:text-error rounded-lg transition-colors"
                                >
                                    Đăng xuất
                                </button>
                            </div>
                            <div className="flex items-center gap-2">
                                <div className="w-8 h-8 rounded-full bg-primary-container text-on-primary-container flex items-center justify-center font-bold text-xs ring-1 ring-primary/20">
                                    {user.full_name.charAt(0)}
                                </div>
                            </div>
                        </div>
                    </div>
                </header>

                {/* Messages Area */}
                <main className="flex-1 w-full overflow-y-auto px-4 pt-20 pb-48 md:px-6 xl:px-10 scroll-smooth">
                    <div className={`${chatShellWidthClass} mx-auto flex flex-col gap-6`}>

                        {messages.length === 0 && (
                            <div className="mt-10 flex min-h-[42vh] flex-col items-center justify-center animate-fade-in">
                                <h2 className="text-[28px] md:text-[32px] font-semibold text-on-surface mb-12 font-headline tracking-tight text-center">
                                    Ready when you are.
                                </h2>

                                <div className="mt-auto grid w-full max-w-5xl grid-cols-1 gap-3 px-2 md:grid-cols-2 xl:grid-cols-4">
                                    {[
                                        { title: "Tra cứu quy chế", desc: "Quy chế thưởng Tết là gì?" },
                                        { title: "Thông tin cá nhân", desc: "Xem chi tiết hợp đồng của tôi" },
                                        { title: "Xin nghỉ phép", desc: "Khởi tạo đơn xin nghỉ phép" },
                                        { title: "Chấm công", desc: "Check-in hôm qua" }
                                    ].map((q) => (
                                        <button
                                            key={q.title}
                                            onClick={() => handleSend(q.desc)}
                                            className="bg-surface-container-low hover:bg-surface-container transition-colors flex flex-col items-start px-5 py-4 rounded-2xl active:scale-[0.98] text-left border border-outline/20"
                                        >
                                            <span className="text-[14px] font-semibold text-on-surface">{q.title}</span>
                                            <span className="text-[13px] text-on-surface-variant mt-1 leading-relaxed">{q.desc}</span>
                                        </button>
                                    ))}
                                </div>
                            </div>
                        )}

                        {messages.map((msg, index) => (
                            <ChatMessage key={msg.id || index} role={msg.role} content={msg.content} />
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

                        {loading && !streamHasContent && (
                            <TypingIndicator />
                        )}
                        <div ref={messagesEndRef} />
                    </div>
                </main>

                {/* Interactive Footer Section (Input Area) */}
                <section className="pointer-events-none absolute bottom-0 left-0 z-40 flex w-full flex-col items-center bg-gradient-to-t from-surface via-surface to-transparent px-4 pb-6 pt-8 md:px-6 xl:px-10">
                    <div className={`${chatShellWidthClass} pointer-events-auto flex w-full flex-col items-center`}>
                        <ChatInput
                            onSend={handleSend}
                            disabled={loading}
                            placeholder="Nhập câu hỏi tại đây..."
                        />
                        <div className="text-center mt-3">
                            <p className="text-[11px] text-on-surface-variant/80">
                                AI có thể mắc lỗi. Vui lòng kiểm tra lại thông tin quan trọng.
                            </p>
                        </div>
                    </div>
                </section>

                <MyTicketsPanel
                    open={ticketsPanelOpen}
                    loading={ticketsLoading}
                    tickets={myTickets}
                    onClose={() => setTicketsPanelOpen(false)}
                    onRefresh={() => {
                        void refreshMyTickets();
                    }}
                />
            </div>
        </div>
    );
}
