/**
 * API client for ChatHRMS backend.
 */

import type {
  ReviewableTicketStatus,
  TicketStatus,
  TicketType,
  UserRole,
} from "./hrms-domain";

const DEFAULT_API_PORT = "8000";
const DEFAULT_API_PROTOCOL = "http";
const DEFAULT_REQUEST_TIMEOUT_MS = 10000;
const CHAT_REQUEST_TIMEOUT_MS = 45000;
const DOCUMENT_UPLOAD_TIMEOUT_MS = 120000;

function trimTrailingSlash(value: string): string {
  return value.replace(/\/+$/, "");
}

function getApiBase(): string {
  const explicitBase = process.env.NEXT_PUBLIC_API_URL?.trim();
  if (explicitBase) {
    return trimTrailingSlash(explicitBase);
  }

  const configuredPort =
    process.env.NEXT_PUBLIC_API_PORT?.trim() || DEFAULT_API_PORT;

  if (typeof window !== "undefined") {
    const configuredProtocol =
      process.env.NEXT_PUBLIC_API_PROTOCOL?.trim() ||
      window.location.protocol.replace(":", "") ||
      DEFAULT_API_PROTOCOL;
    return `${configuredProtocol}://${window.location.hostname}:${configuredPort}`;
  }

  return `${DEFAULT_API_PROTOCOL}://127.0.0.1:${configuredPort}`;
}

function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("chathrms_token");
}

function createTimeoutSignal(
  existingSignal?: AbortSignal | null,
  timeoutMs: number = DEFAULT_REQUEST_TIMEOUT_MS
): { signal: AbortSignal; cleanup: () => void } {
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), timeoutMs);

  const abortFromExistingSignal = () => controller.abort(existingSignal?.reason);

  if (existingSignal) {
    if (existingSignal.aborted) {
      controller.abort(existingSignal.reason);
    } else {
      existingSignal.addEventListener("abort", abortFromExistingSignal, {
        once: true,
      });
    }
  }

  return {
    signal: controller.signal,
    cleanup: () => {
      clearTimeout(timeoutId);
      existingSignal?.removeEventListener("abort", abortFromExistingSignal);
    },
  };
}

function normalizeNetworkError(error: unknown): Error {
  if (error instanceof Error && error.name === "AbortError") {
    return new Error(
      "Backend request timed out. Check that the API server is running and reachable."
    );
  }

  if (error instanceof TypeError) {
    return new Error(
      "Cannot reach the backend. Check that the API server is running and that the API URL is correct."
    );
  }

  return error instanceof Error ? error : new Error("Network error");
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

  const { signal, cleanup } = createTimeoutSignal(options.signal);

  let res: Response;
  try {
    res = await fetch(`${getApiBase()}${endpoint}`, {
      ...options,
      headers,
      signal,
    });
  } catch (error) {
    throw normalizeNetworkError(error);
  } finally {
    cleanup();
  }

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
  role: UserRole;
}

export async function login(employee_code: string, password: string): Promise<LoginResponse> {
  const data = await request<LoginResponse>("/api/auth/login", {
    method: "POST",
    body: JSON.stringify({ employee_code, password }),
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

export interface FormToolCall {
  type: "form";
  form_type: TicketType;
  title?: string;
  description?: string;
  submit_label?: string;
  success_message?: string;
  cancel_message?: string;
  fields: Record<string, FormField>;
}

export interface FormField {
  label: string;
  type: string;
  required: boolean;
  options?: { value: string; label: string }[];
  default?: string;
}

export interface ChartSeriesItem {
  key: string;
  label: string;
  value: number;
  color: string;
}

export interface ChartToolCall {
  type: "chart";
  chart_type: "pie" | "bar" | "line";
  title: string;
  description?: string;
  x_axis_label?: string;
  y_axis_label?: string;
  series: ChartSeriesItem[];
}

export type ToolCall = FormToolCall | ChartToolCall;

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

  const { signal, cleanup } = createTimeoutSignal(
    undefined,
    CHAT_REQUEST_TIMEOUT_MS
  );

  let res: Response;
  try {
    res = await fetch(`${getApiBase()}/api/chat`, {
      method: "POST",
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      body: formData,
      signal,
    });
  } catch (error) {
    throw normalizeNetworkError(error);
  } finally {
    cleanup();
  }

  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: "Network error" }));
    throw new Error(error.detail || `HTTP ${res.status}`);
  }

  return res.json();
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

export interface TicketResponse {
  id: number;
  employee_id: number;
  ticket_type: TicketType;
  status: TicketStatus;
  payload: Record<string, string>;
  created_at: string;
}

export async function submitTicket(
  ticket_type: TicketType,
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
  status: ReviewableTicketStatus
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
  role: UserRole;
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

export async function deleteDocument(filename: string): Promise<{ message: string }> {
  return request<{ message: string }>(`/api/admin/documents/${encodeURIComponent(filename)}`, {
    method: "DELETE",
  });
}

export interface EmployeeCreateRequest {
  employee_code: string;
  full_name: string;
  department?: string;
  position?: string;
  level?: string;
  base_salary?: number;
  role?: UserRole;
  password?: string; // required on create; on update, omit to keep the current one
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

export interface LlmConfig {
  base_url: string;
  model: string;
  has_api_key: boolean;
  api_key_hint: string | null; // e.g. "…a1b2"; the key itself is never returned
  source: "database" | "env";
  updated_at: string | null;
  updated_by: string | null;
}

export interface LlmConfigUpdateRequest {
  base_url: string;
  model: string;
  api_key: string | null; // null keeps the current key
}

export async function getLlmConfig(): Promise<LlmConfig> {
  return request<LlmConfig>("/api/admin/llm-config");
}

export async function updateLlmConfig(data: LlmConfigUpdateRequest): Promise<LlmConfig> {
  return request<LlmConfig>("/api/admin/llm-config", {
    method: "PUT",
    body: JSON.stringify(data),
  });
}

export async function uploadDocument(file: File): Promise<{ message: string; chunks_created: number; storage_targets?: string[]; warnings?: string[] }> {
  const token = getToken();
  const formData = new FormData();
  formData.append("file", file);

  const { signal, cleanup } = createTimeoutSignal(
    undefined,
    DOCUMENT_UPLOAD_TIMEOUT_MS
  );

  let res: Response;
  try {
    res = await fetch(`${getApiBase()}/api/admin/upload`, {
      method: "POST",
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      body: formData,
      signal,
    });
  } catch (error) {
    throw normalizeNetworkError(error);
  } finally {
    cleanup();
  }

  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: "Upload failed" }));
    throw new Error(error.detail || `HTTP ${res.status}`);
  }
  return res.json();
}
