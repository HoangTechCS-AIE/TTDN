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
import { APP_NAME, SUPPORT_HREF, SUPPORT_LABEL } from "@/lib/app-config";
import { TICKET_STATUSES } from "@/lib/hrms-domain";
import { FileCheck, User, CalendarX, History, Bot, Sidebar, X, SquarePen, Search, Ticket, Shield, MoreHorizontal, PinOff, Pin, Trash2, Menu } from "lucide-react";

interface Message {
    id: string;
    role: "user" | "assistant";
    content: string;
    toolCall?: ToolCall | null;
}

const QUICK_PROMPTS = [
    {
        icon: <FileCheck size={18} className="text-gray-600" />,
        title: "Policy lookup",
        description: "What is the holiday bonus policy?",
    },
    {
        icon: <User size={18} className="text-gray-600" />,
        title: "Employee profile",
        description: "Show me my contract details",
    },
    {
        icon: <CalendarX size={18} className="text-gray-600" />,
        title: "Leave request",
        description: "I want to create a leave request",
    },
    {
        icon: <History size={18} className="text-gray-600" />,
        title: "Attendance support",
        description: "I forgot to check in yesterday",
    },
];

const PINNED_SESSIONS_STORAGE_KEY_PREFIX = "chathrms_pinned_sessions";

export default function ChatPage() {
    const { user, isAdmin, logout } = useAuth();
    const router = useRouter();
    const chatShellWidthClass = "w-full max-w-[1180px]";
    const messageColumnWidthClass = "w-full max-w-[920px]";
    const collapsedSidebarWidthClass = "md:w-[72px]";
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
    const [pinnedSessionIds, setPinnedSessionIds] = useState<string[]>([]);
    const [openSessionMenuId, setOpenSessionMenuId] = useState<string | null>(null);
    const messagesEndRef = useRef<HTMLDivElement>(null);
    const messageIdRef = useRef(0);
    const pinnedSessionsStorageKey = user
        ? `${PINNED_SESSIONS_STORAGE_KEY_PREFIX}_${user.employee_code}`
        : null;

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

    useEffect(() => {
        /* eslint-disable react-hooks/set-state-in-effect */
        if (!pinnedSessionsStorageKey) {
            setPinnedSessionIds([]);
            return;
        }

        try {
            const storedValue = window.localStorage.getItem(pinnedSessionsStorageKey);
            if (!storedValue) {
                setPinnedSessionIds([]);
                return;
            }

            const parsedValue = JSON.parse(storedValue);
            setPinnedSessionIds(Array.isArray(parsedValue) ? parsedValue.filter((id) => typeof id === "string") : []);
        } catch {
            setPinnedSessionIds([]);
        }
        /* eslint-enable react-hooks/set-state-in-effect */
    }, [pinnedSessionsStorageKey]);

    useEffect(() => {
        if (!pinnedSessionsStorageKey) {
            return;
        }

        window.localStorage.setItem(pinnedSessionsStorageKey, JSON.stringify(pinnedSessionIds));
    }, [pinnedSessionIds, pinnedSessionsStorageKey]);

    useEffect(() => {
        /* eslint-disable react-hooks/set-state-in-effect */
        setPinnedSessionIds((currentPinnedIds) =>
            currentPinnedIds.filter((id) => sessions.some((session) => session.id === id))
        );
        /* eslint-enable react-hooks/set-state-in-effect */
    }, [sessions]);

    useEffect(() => {
        if (!openSessionMenuId) {
            return;
        }

        const handlePointerDown = (event: MouseEvent) => {
            const target = event.target as HTMLElement | null;
            if (target?.closest("[data-session-menu-root='true']")) {
                return;
            }
            setOpenSessionMenuId(null);
        };

        document.addEventListener("mousedown", handlePointerDown);
        return () => {
            document.removeEventListener("mousedown", handlePointerDown);
        };
    }, [openSessionMenuId]);

    const loadSession = async (id: string) => {
        setConversationId(id);
        setSidebarOpen(false);
        setActiveForm(null);
        setOpenSessionMenuId(null);
        try {
            const history = await getChatHistory(id);
            setMessages(
                history.map((msg) => ({
                    id: msg.id.toString(),
                    role: msg.role,
                    content: msg.content,
                }))
            );
        } catch (e) {
            console.error("Failed to load history", e);
        }
    };

    const handleNewChat = () => {
        setConversationId(undefined);
        setMessages([]);
        setActiveForm(null);
        setSidebarOpen(false);
        setOpenSessionMenuId(null);
    };

    const handleDeleteSession = async (sessionId: string) => {
        const confirmed = window.confirm("Delete this conversation?");
        if (!confirmed) {
            return;
        }

        try {
            await deleteChatSession(sessionId);
            setSessions((prev) => prev.filter((session) => session.id !== sessionId));
            setPinnedSessionIds((prev) => prev.filter((id) => id !== sessionId));
            setOpenSessionMenuId((prev) => (prev === sessionId ? null : prev));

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
            setPinnedSessionIds([]);
            setOpenSessionMenuId(null);
            handleNewChat();
        } catch (err) {
            console.error("Failed to delete all sessions", err);
            window.alert(err instanceof Error ? err.message : "Cannot delete chat history");
        }
    };

    const handleTogglePinnedSession = (sessionId: string) => {
        setPinnedSessionIds((currentPinnedIds) =>
            currentPinnedIds.includes(sessionId)
                ? currentPinnedIds.filter((id) => id !== sessionId)
                : [sessionId, ...currentPinnedIds]
        );
        setOpenSessionMenuId(null);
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
                    allTickets.filter((ticket) => ticket.status === TICKET_STATUSES.submitted).length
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
        setMessages((prev) => [...prev, { id, role, content, toolCall }]);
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

        const applyAssistantResponse = (res: ChatResponse, assistantMessageId?: string | null) => {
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
        addMessage(
            "assistant",
            activeForm?.cancel_message ||
            "Tiếng Việt\n\nĐã hủy biểu mẫu. Bạn cần tôi giúp gì khác không?\n\nEnglish\n\nForm cancelled. How else can I help?"
        );
        setActiveForm(null);
    };

    if (!user) return null;

    const activeSession = sessions.find((session) => session.id === conversationId);
    const currentConversationTitle =
        activeSession?.title || (messages.length > 0 ? "Conversation" : "New chat");
    const pinnedSessions = pinnedSessionIds
        .map((sessionId) => sessions.find((session) => session.id === sessionId))
        .filter((session): session is ChatSession => Boolean(session));
    const orderedSessions = [
        ...pinnedSessions,
        ...sessions.filter((session) => !pinnedSessionIds.includes(session.id)),
    ];

    return (
        <div className="flex h-screen overflow-hidden bg-[#f5f5f2]">
            <aside
                className={`fixed inset-y-0 left-0 z-50 flex flex-col border-r border-outline/70 bg-[#fbfbf8] transition-all duration-300 ease-out ${sidebarOpen ? "translate-x-0 w-[280px]" : "-translate-x-full w-[280px]"
                    } ${desktopSidebarOpen ? "md:relative md:translate-x-0 md:w-[280px]" : `md:relative md:translate-x-0 ${collapsedSidebarWidthClass}`}`}
            >
                <div
                    className={`flex h-16 items-center border-b border-outline/60 ${desktopSidebarOpen ? "justify-between px-4" : "justify-center px-2"
                        }`}
                >
                    {desktopSidebarOpen ? (
                        <div className="min-w-0">
                            <div className="flex items-center gap-3">
                                <div className="flex h-9 w-9 items-center justify-center rounded-2xl border border-outline/70 bg-white text-on-surface shadow-sm">
                                    <Bot size={18} strokeWidth={1.5} />
                                </div>
                                <div className="min-w-0">
                                    <p className="truncate text-[15px] font-semibold tracking-tight text-on-surface">
                                        {APP_NAME}
                                    </p>
                                    <p className="text-[12px] text-on-surface-variant">HR copilot</p>
                                </div>
                            </div>
                        </div>
                    ) : (
                        <button
                            onClick={() => setDesktopSidebarOpen(true)}
                            className="hidden h-10 w-10 items-center justify-center rounded-2xl border border-outline/70 bg-white text-on-surface shadow-sm transition hover:bg-surface md:flex"
                            title="Expand sidebar"
                            aria-label="Expand sidebar"
                        >
                            <Sidebar size={15} strokeWidth={1.5} />
                        </button>
                    )}

                    <div className={`flex items-center gap-1 ${!desktopSidebarOpen ? "md:hidden" : ""}`}>
                        <button
                            onClick={() => setSidebarOpen(false)}
                            className="flex h-9 w-9 items-center justify-center rounded-xl text-on-surface-variant transition hover:bg-black/[0.04] md:hidden"
                            aria-label="Close sidebar"
                        >
                            <X size={19} strokeWidth={1.5} />
                        </button>
                        <button
                            onClick={() => setDesktopSidebarOpen(false)}
                            className="hidden h-9 w-9 items-center justify-center rounded-xl text-on-surface-variant transition hover:bg-black/[0.04] md:flex"
                            title="Collapse sidebar"
                        >
                            <Sidebar size={15} strokeWidth={1.5} />
                        </button>
                    </div>
                </div>

                <div
                    className={`flex flex-1 flex-col gap-6 overflow-y-auto pb-4 pt-4 ${desktopSidebarOpen ? "px-4" : "px-2"
                        }`}
                >
                    <div className={`space-y-2 ${!desktopSidebarOpen ? "items-center" : ""}`}>
                        <button
                            onClick={handleNewChat}
                            className={`flex items-center rounded-2xl bg-[#EBEBEB] text-gray-900 transition hover:bg-gray-300 ${desktopSidebarOpen ? "w-full px-4 py-3" : "mx-auto h-11 w-11 justify-center rounded-2xl"
                                }`}
                            title={!desktopSidebarOpen ? "New chat" : undefined}
                        >
                            <div className={`flex items-center ${desktopSidebarOpen ? "gap-2.5" : ""}`}>
                                <SquarePen size={18} strokeWidth={1.5} />
                                <span className={`text-[14px] font-medium ${!desktopSidebarOpen ? "md:hidden" : ""}`}>
                                    New chat
                                </span>
                            </div>
                        </button>
                    </div>

                    <div className="space-y-2">                        <button
                        className={`flex items-center rounded-2xl border border-transparent text-on-surface transition hover:bg-black/[0.04] ${desktopSidebarOpen ? "w-full gap-3 px-3 py-2.5" : "mx-auto h-11 w-11 justify-center"
                            }`}
                        title={!desktopSidebarOpen ? "Search" : undefined}
                    >
                        <Search size={18} strokeWidth={1.5} className="text-on-surface-variant" />
                        <span className={`text-[14px] ${!desktopSidebarOpen ? "md:hidden" : ""}`}>Search</span>
                    </button>

                        <button
                            onClick={() => setTicketsPanelOpen(true)}
                            className={`flex items-center rounded-2xl border transition ${ticketsPanelOpen
                                ? "border-outline/80 bg-white text-on-surface shadow-sm"
                                : "border-transparent text-on-surface hover:bg-black/[0.04]"
                                } ${desktopSidebarOpen ? "w-full gap-3 px-3 py-2.5" : "mx-auto h-11 w-11 justify-center"}`}
                            title={!desktopSidebarOpen ? "My Tickets" : undefined}
                        >
                            <Ticket size={18} strokeWidth={1.5} className="text-on-surface-variant" />
                            <span className={`text-[14px] ${!desktopSidebarOpen ? "md:hidden" : ""}`}>
                                My Tickets
                            </span>
                        </button>

                        {isAdmin && (
                            <button
                                onClick={() => router.push("/admin")}
                                className={`relative flex items-center rounded-2xl border border-transparent text-on-surface transition hover:bg-black/[0.04] ${desktopSidebarOpen ? "w-full gap-3 px-3 py-2.5" : "mx-auto h-11 w-11 justify-center"
                                    }`}
                                title={!desktopSidebarOpen ? "Admin Panel" : undefined}
                            >
                                <Shield size={18} strokeWidth={1.5} className="text-primary" />
                                <span className={`text-[14px] ${!desktopSidebarOpen ? "md:hidden" : ""}`}>
                                    Admin Panel
                                </span>
                                {pendingAdminTickets > 0 && (
                                    <span
                                        className={`ml-auto inline-flex min-w-[20px] items-center justify-center rounded-full bg-primary px-1.5 py-0.5 text-[10px] font-semibold text-white ${!desktopSidebarOpen ? "absolute -right-1 top-0" : ""
                                            }`}
                                    >
                                        {pendingAdminTickets}
                                    </span>
                                )}
                            </button>
                        )}
                    </div>

                    <div className={`flex min-h-0 flex-1 flex-col ${!desktopSidebarOpen ? "md:hidden" : ""}`}>
                        <div className="mb-2 flex items-center justify-between px-1">
                            <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-on-surface-variant">
                                Recent chats
                            </p>
                            <button
                                onClick={handleDeleteAllSessions}
                                disabled={sessions.length === 0}
                                className="text-[11px] font-medium text-on-surface-variant transition hover:text-on-surface disabled:cursor-not-allowed disabled:opacity-40"
                            >
                                Clear
                            </button>
                        </div>

                        <div className="space-y-1">
                            {orderedSessions.map((session) => {
                                const isActive = conversationId === session.id;
                                const isPinned = pinnedSessionIds.includes(session.id);
                                const isMenuOpen = openSessionMenuId === session.id;

                                return (
                                    <div
                                        key={session.id}
                                        onClick={() => loadSession(session.id)}
                                        className={`group relative cursor-pointer rounded-2xl px-3 py-2.5 transition ${isActive
                                            ? "border border-outline/80 bg-white shadow-sm"
                                            : "border border-transparent hover:bg-black/[0.04]"
                                            }`}
                                    >
                                        <div
                                            className="flex items-center gap-2"
                                            data-session-menu-root="true"
                                        >
                                            <div className="min-w-0 flex-1">
                                                <p
                                                    className={`truncate text-[13px] ${isActive ? "font-medium text-on-surface" : "text-on-surface"
                                                        }`}
                                                >
                                                    {session.title || "New chat"}
                                                </p>
                                            </div>

                                            <div className="relative shrink-0" data-session-menu-root="true">
                                                <button
                                                    onClick={(event) => {
                                                        event.stopPropagation();
                                                        setOpenSessionMenuId((currentMenuId) =>
                                                            currentMenuId === session.id ? null : session.id
                                                        );
                                                    }}
                                                    className={`flex h-7 w-7 items-center justify-center rounded-lg text-on-surface-variant transition hover:bg-surface-container-low hover:text-on-surface ${isMenuOpen || isActive ? "opacity-100" : "opacity-0 group-hover:opacity-100"
                                                        }`}
                                                    title="More"
                                                    aria-haspopup="menu"
                                                    aria-expanded={isMenuOpen}
                                                >
                                                    <MoreHorizontal size={16} strokeWidth={1.5} />
                                                </button>

                                                {isMenuOpen && (
                                                    <div className="absolute right-0 top-9 z-20 w-40 rounded-2xl border border-outline/70 bg-white p-1.5 shadow-[0_18px_36px_rgba(17,24,39,0.14)]">
                                                        <button
                                                            onClick={(event) => {
                                                                event.stopPropagation();
                                                                handleTogglePinnedSession(session.id);
                                                            }}
                                                            className="flex w-full items-center gap-2 rounded-xl px-3 py-2 text-left text-[13px] text-on-surface transition hover:bg-surface-container-low"
                                                        >
                                                            {isPinned ? <PinOff size={16} strokeWidth={1.5} className="text-on-surface-variant" /> : <Pin size={16} strokeWidth={1.5} className="text-on-surface-variant" />}
                                                            <span>{isPinned ? "Unpin" : "Pin"}</span>
                                                        </button>
                                                        <button
                                                            onClick={(event) => {
                                                                event.stopPropagation();
                                                                void handleDeleteSession(session.id);
                                                            }}
                                                            className="flex w-full items-center gap-2 rounded-xl px-3 py-2 text-left text-[13px] text-[#c13d62] transition hover:bg-[#fff1f5]"
                                                        >
                                                            <Trash2 size={16} strokeWidth={1.5} className="text-[#c13d62]" />
                                                            <span>Delete</span>
                                                        </button>
                                                    </div>
                                                )}
                                            </div>
                                        </div>
                                    </div>
                                );
                            })}

                            {sessions.length === 0 && (
                                <div className="rounded-2xl border border-dashed border-outline/80 px-3 py-4 text-[13px] text-on-surface-variant">
                                    No conversations yet.
                                </div>
                            )}
                        </div>
                    </div>
                </div>

                <div className={`border-t border-outline/60 p-3 ${desktopSidebarOpen ? "" : "px-2"}`}>
                    <button
                        onClick={() => {
                            logout();
                            router.push("/");
                        }}
                        className={`flex items-center rounded-2xl transition hover:bg-black/[0.04] ${desktopSidebarOpen ? "w-full gap-3 px-2 py-2" : "mx-auto h-11 w-11 justify-center rounded-full"
                            }`}
                        title={!desktopSidebarOpen ? "Sign out" : undefined}
                    >
                        <div className="flex h-9 w-9 items-center justify-center rounded-full bg-[#0f766e] text-sm font-semibold text-white shadow-sm">
                            {user.full_name ? user.full_name.charAt(0).toUpperCase() : "U"}
                        </div>
                        <div className={`min-w-0 flex-1 ${!desktopSidebarOpen ? "md:hidden" : ""}`}>
                            <p className="truncate text-left text-[14px] font-medium text-on-surface">
                                {user.full_name}
                            </p>
                            <p className="truncate text-left text-[12px] text-on-surface-variant">Sign out</p>
                        </div>
                    </button>
                </div>
            </aside>

            {sidebarOpen && (
                <div
                    className="fixed inset-0 z-40 bg-black/20 md:hidden"
                    onClick={() => setSidebarOpen(false)}
                />
            )}

            <div
                className={`relative flex min-w-0 flex-1 flex-col bg-[#f5f5f2] transition-[padding] duration-300 ${ticketsPanelOpen ? "xl:pr-[26rem]" : ""
                    }`}
            >
                <header className="border-b border-outline/60 bg-[#f5f5f2]/95 backdrop-blur">
                    <div className={`${chatShellWidthClass} mx-auto px-4 sm:px-6 lg:px-8`}>
                        <div className="relative flex h-14 items-center">
                            <button
                                onClick={() => setSidebarOpen(true)}
                                className="absolute left-0 flex h-9 w-9 items-center justify-center rounded-xl text-on-surface transition hover:bg-black/[0.04] md:hidden"
                                aria-label="Open sidebar"
                            >
                                <Menu size={20} strokeWidth={1.5} />
                            </button>

                            <div className="flex-1 flex items-center justify-center text-center">
                                <h1 className="text-lg font-semibold tracking-wide text-gray-800">
                                    {currentConversationTitle}
                                </h1>
                            </div>

                            <button
                                onClick={handleNewChat}
                                className="absolute right-0 inline-flex h-9 items-center rounded-full border border-outline/80 bg-white px-3 text-[12px] font-medium text-on-surface shadow-sm transition hover:bg-surface md:hidden"
                            >
                                New chat
                            </button>
                        </div>
                    </div>
                </header>

                <main className="flex-1 overflow-y-auto px-4 pb-40 pt-6 sm:px-6 lg:px-8">
                    <div className={`${chatShellWidthClass} mx-auto`}>
                        <div className={`${messageColumnWidthClass} mx-auto flex flex-col gap-4`}>
                            {messages.length === 0 && (
                                <div className="w-full max-w-3xl flex flex-col mt-12 md:mt-24 mx-auto animate-fade-in">
                                    <div className="mb-8">
                                        <h2 className="text-[11px] font-bold text-gray-500 tracking-widest uppercase mb-3 px-1">HR Copilot</h2>
                                        <h3 className="text-3xl md:text-4xl font-semibold text-gray-900 leading-tight mb-4">
                                            Hello {user.full_name}, <br /> how can I help today?
                                        </h3>
                                        <p className="text-gray-600 text-[15px]">
                                            Ask about policy, employee information, analytics, attendance, or start a ticket from one place.
                                        </p>
                                    </div>

                                    <div className="grid grid-cols-1 md:grid-cols-2 gap-3 w-full">
                                        {QUICK_PROMPTS.map((prompt, idx) => (
                                            <button
                                                key={idx}
                                                onClick={() => handleSend(prompt.description)}
                                                className="flex flex-col text-left p-4 bg-white rounded-2xl border border-gray-200 hover:border-gray-300 hover:shadow-sm transition-all group"
                                            >
                                                <div className="flex items-center gap-3 mb-2">
                                                    <div className="p-1.5 bg-gray-50 rounded-lg text-gray-700 group-hover:bg-gray-100 transition-colors flex items-center justify-center">
                                                        {prompt.icon}
                                                    </div>
                                                    <span className="font-medium text-gray-900 text-[14px]">
                                                        {prompt.title}
                                                    </span>
                                                </div>
                                                <p className="text-gray-500 text-[13px] pl-1">
                                                    {prompt.description}
                                                </p>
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

                            {loading && <TypingIndicator />}
                            <div ref={messagesEndRef} />
                        </div>
                    </div>
                </main>

                <section className="pointer-events-none absolute inset-x-0 bottom-0 z-20 border-t border-outline/50 bg-gradient-to-t from-[#f5f5f2] via-[#f5f5f2] to-transparent px-4 pb-4 pt-6 sm:px-6 lg:px-8">
                    <div className={`${chatShellWidthClass} pointer-events-auto mx-auto`}>
                        <div className={`${messageColumnWidthClass} mx-auto`}>
                            <ChatInput
                                onSend={handleSend}
                                disabled={loading}
                                placeholder={`Ask ${APP_NAME} anything...`}
                            />
                            <p className="mt-2 px-1 text-[11px] leading-relaxed text-on-surface-variant">
                                {APP_NAME} là trợ lý AI — thông tin có thể chưa chính xác, vui lòng
                                đối chiếu với quy định chính thức trước khi sử dụng.{" "}
                                {SUPPORT_HREF ? (
                                    <a
                                        href={SUPPORT_HREF}
                                        className="underline underline-offset-2 hover:text-primary"
                                    >
                                        Cần hỗ trợ? Liên hệ {SUPPORT_LABEL}
                                    </a>
                                ) : (
                                    <span>Cần hỗ trợ? Liên hệ {SUPPORT_LABEL}.</span>
                                )}
                                <br />
                                {APP_NAME} is an AI assistant — responses may be inaccurate, so please
                                verify against official policy before acting on them.{" "}
                                {SUPPORT_HREF ? (
                                    <a
                                        href={SUPPORT_HREF}
                                        className="underline underline-offset-2 hover:text-primary"
                                    >
                                        Need help? Contact {SUPPORT_LABEL}
                                    </a>
                                ) : (
                                    <span>Need help? Contact {SUPPORT_LABEL}.</span>
                                )}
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
