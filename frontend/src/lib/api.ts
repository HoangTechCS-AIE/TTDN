/**
 * API client for ChatHRMS backend.
 */

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("chathrms_token");
}

async function request<T>(
  endpoint: string,
  options: RequestInit = {}
): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string>),
  };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${endpoint}`, {
    ...options,
    headers,
  });

  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: "Network error" }));
    throw new Error(error.detail || `HTTP ${res.status}`);
  }

  return res.json();
}

// ── Auth ──────────────────────────────────────────────
export interface LoginResponse {
  access_token: string;
  token_type: string;
  employee_code: string;
  full_name: string;
  role: string;
}

export async function login(employee_code: string): Promise<LoginResponse> {
  const data = await request<LoginResponse>("/api/auth/login", {
    method: "POST",
    body: JSON.stringify({ employee_code }),
  });
  localStorage.setItem("chathrms_token", data.access_token);
  localStorage.setItem("chathrms_user", JSON.stringify(data));
  return data;
}

export function logout() {
  localStorage.removeItem("chathrms_token");
  localStorage.removeItem("chathrms_user");
}

export function getCurrentUser(): LoginResponse | null {
  if (typeof window === "undefined") return null;
  const raw = localStorage.getItem("chathrms_user");
  return raw ? JSON.parse(raw) : null;
}

// ── Chat ──────────────────────────────────────────────
export interface ChatResponse {
  response: string;
  tool_call?: ToolCall | null;
  conversation_id?: string;
}

export class ChatStreamError extends Error {
  fallbackEligible: boolean;

  constructor(message: string, fallbackEligible = false) {
    super(message);
    this.name = "ChatStreamError";
    this.fallbackEligible = fallbackEligible;
  }
}

export interface ToolCall {
  type: string;
  form_type: string;
  fields: Record<string, FormField>;
}

export interface FormField {
  label: string;
  type: string;
  required: boolean;
  options?: { value: string; label: string }[];
}

export interface ChatStreamHandlers {
  onMeta?: (payload: { conversation_id?: string }) => void;
  onChunk?: (delta: string) => void;
  onToolCall?: (toolCall: ToolCall) => void;
  onDone?: (payload: ChatResponse) => void;
}

function parseEventBlock(rawBlock: string): { event: string; data: string } | null {
  const normalized = rawBlock.replace(/\r\n/g, "\n").trim();
  if (!normalized) return null;

  let event = "message";
  const dataLines: string[] = [];

  for (const line of normalized.split("\n")) {
    if (line.startsWith("event:")) {
      event = line.slice("event:".length).trim();
      continue;
    }
    if (line.startsWith("data:")) {
      dataLines.push(line.slice("data:".length).trimStart());
    }
  }

  return {
    event,
    data: dataLines.join("\n"),
  };
}

async function consumeEventStream(
  response: Response,
  handlers: ChatStreamHandlers
): Promise<ChatResponse> {
  if (!response.body) {
    throw new ChatStreamError("Trình duyệt không hỗ trợ stream phản hồi.", true);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let finalPayload: ChatResponse | null = null;

  const handleBlock = (rawBlock: string) => {
    const parsed = parseEventBlock(rawBlock);
    if (!parsed) return;

    let payload: unknown = {};
    if (parsed.data) {
      try {
        payload = JSON.parse(parsed.data);
      } catch {
        payload = {};
      }
    }

    if (parsed.event === "meta") {
      handlers.onMeta?.(payload as { conversation_id?: string });
      return;
    }

    if (parsed.event === "chunk") {
      handlers.onChunk?.((payload as { delta?: string }).delta ?? "");
      return;
    }

    if (parsed.event === "tool_call") {
      const toolCall = (payload as { tool_call?: ToolCall }).tool_call;
      if (toolCall) {
        handlers.onToolCall?.(toolCall);
      }
      return;
    }

    if (parsed.event === "done") {
      finalPayload = payload as ChatResponse;
      handlers.onDone?.(finalPayload);
      return;
    }

    if (parsed.event === "error") {
      const message =
        (payload as { detail?: string }).detail ||
        "Stream phản hồi bị gián đoạn.";
      throw new ChatStreamError(message, false);
    }
  };

  while (true) {
    const { value, done } = await reader.read();
    buffer += decoder.decode(value || new Uint8Array(), { stream: !done });
    buffer = buffer.replace(/\r\n/g, "\n");

    let delimiterIndex = buffer.indexOf("\n\n");
    while (delimiterIndex !== -1) {
      const rawBlock = buffer.slice(0, delimiterIndex);
      buffer = buffer.slice(delimiterIndex + 2);
      handleBlock(rawBlock);
      delimiterIndex = buffer.indexOf("\n\n");
    }

    if (done) {
      break;
    }
  }

  const tail = buffer.trim();
  if (tail) {
    handleBlock(tail);
  }

  if (!finalPayload) {
    throw new ChatStreamError("Luồng phản hồi kết thúc bất thường.", true);
  }

  return finalPayload;
}

export async function sendMessage(message: string, conversation_id?: string, file?: File): Promise<ChatResponse> {
  const token = getToken();
  const formData = new FormData();
  formData.append("message", message);
  if (conversation_id) {
    formData.append("conversation_id", conversation_id);
  }
  if (file) {
    formData.append("file", file);
  }

  const res = await fetch(`${API_BASE}/api/chat`, {
    method: "POST",
    headers: token ? { Authorization: `Bearer ${token}` } : {},
    body: formData,
  });

  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: "Network error" }));
    throw new Error(error.detail || `HTTP ${res.status}`);
  }

  return res.json();
}

export async function sendMessageStream(
  message: string,
  conversation_id?: string,
  file?: File,
  handlers: ChatStreamHandlers = {}
): Promise<ChatResponse> {
  const token = getToken();
  const formData = new FormData();
  formData.append("message", message);
  if (conversation_id) {
    formData.append("conversation_id", conversation_id);
  }
  if (file) {
    formData.append("file", file);
  }

  let response: Response;
  try {
    response = await fetch(`${API_BASE}/api/chat/stream`, {
      method: "POST",
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      body: formData,
    });
  } catch (error) {
    throw new ChatStreamError(
      error instanceof Error ? error.message : "Không thể kết nối máy chủ",
      true
    );
  }

  if (!response.ok) {
    const error = await response
      .json()
      .catch(() => ({ detail: `HTTP ${response.status}` }));
    throw new ChatStreamError(error.detail || `HTTP ${response.status}`, false);
  }

  const contentType = response.headers.get("content-type") || "";
  if (!contentType.includes("text/event-stream")) {
    throw new ChatStreamError("Máy chủ không trả về SSE.", true);
  }

  return consumeEventStream(response, handlers);
}

export interface ChatSession {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface ChatMessageHistory {
  id: number;
  role: "user" | "assistant";
  content: string;
  created_at: string;
}

export async function getChatSessions(): Promise<ChatSession[]> {
  return request<ChatSession[]>("/api/chat/sessions");
}

export async function deleteChatSession(sessionId: string): Promise<{ message: string }> {
  return request<{ message: string }>(`/api/chat/sessions/${sessionId}`, {
    method: "DELETE",
  });
}

export async function deleteAllChatSessions(): Promise<{ message: string }> {
  return request<{ message: string }>("/api/chat/sessions", {
    method: "DELETE",
  });
}

export async function getChatHistory(sessionId: string): Promise<ChatMessageHistory[]> {
  return request<ChatMessageHistory[]>(`/api/chat/history/${sessionId}`);
}

// ── Tickets ───────────────────────────────────────────
export type TicketStatus = "submitted" | "approved" | "rejected";

export interface TicketResponse {
  id: number;
  employee_id: number;
  ticket_type: string;
  status: TicketStatus;
  payload: Record<string, string>;
  created_at: string;
}

export async function submitTicket(
  ticket_type: string,
  payload: Record<string, string>
): Promise<TicketResponse> {
  return request<TicketResponse>("/api/tickets/", {
    method: "POST",
    body: JSON.stringify({ ticket_type, payload }),
  });
}

export async function getMyTickets(): Promise<TicketResponse[]> {
  return request<TicketResponse[]>("/api/tickets/me");
}

export async function getAllTickets(): Promise<TicketResponse[]> {
  return request<TicketResponse[]>("/api/tickets/all");
}

export async function updateTicketStatus(
  ticketId: number,
  status: Exclude<TicketStatus, "submitted">
): Promise<TicketResponse> {
  return request<TicketResponse>(`/api/tickets/${ticketId}/status`, {
    method: "PATCH",
    body: JSON.stringify({ status }),
  });
}

// ── Admin ─────────────────────────────────────────────
export interface Employee {
  id: number;
  employee_code: string;
  full_name: string;
  department: string;
  position: string;
  level: string;
  base_salary: number;
  role: string;
}

export async function getEmployees(): Promise<Employee[]> {
  return request<Employee[]>("/api/admin/employees");
}

export interface DocumentLibraryItem {
  name: string;
  source: "bundled" | "uploaded" | string;
  size_bytes: number;
  modified_at: string;
  storage_targets: string[];
  searchable: boolean;
}

export async function getDocuments(): Promise<DocumentLibraryItem[]> {
  return request<DocumentLibraryItem[]>("/api/admin/documents");
}

export interface EmployeeCreateRequest {
  employee_code: string;
  full_name: string;
  department?: string;
  position?: string;
  level?: string;
  base_salary?: number;
  role?: string;
}

export async function createEmployee(data: EmployeeCreateRequest): Promise<Employee> {
  return request<Employee>("/api/admin/employees", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

export async function updateEmployee(id: number, data: Partial<EmployeeCreateRequest>): Promise<Employee> {
  return request<Employee>(`/api/admin/employees/${id}`, {
    method: "PUT",
    body: JSON.stringify(data),
  });
}

export async function deleteEmployee(id: number): Promise<{ message: string }> {
  return request<{ message: string }>(`/api/admin/employees/${id}`, {
    method: "DELETE",
  });
}

export async function uploadDocument(file: File): Promise<{ message: string; chunks_created: number; storage_targets?: string[]; warnings?: string[] }> {
  const token = getToken();
  const formData = new FormData();
  formData.append("file", file);

  const res = await fetch(`${API_BASE}/api/admin/upload`, {
    method: "POST",
    headers: token ? { Authorization: `Bearer ${token}` } : {},
    body: formData,
  });

  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: "Upload failed" }));
    throw new Error(error.detail || `HTTP ${res.status}`);
  }
  return res.json();
}
