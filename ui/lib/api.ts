import type {
  Action,
  ActionStatus,
  AuditEvent,
  ChatResponse,
  Dashboard,
  DemoStatus,
  Insights,
  LoginResponse,
  RootCauseDetail,
  SmokeResult,
  UploadListItem,
  UploadResult,
  UploadStatus,
  User,
} from "@/types";

const BASE = `${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"}/api/v1`;

export const TOKEN_KEY = "returniq_token";
export const USER_KEY = "returniq_user";
export const ACCEPTED_FILE_TYPES = [".csv", ".xlsx"];

export function isAcceptedFileType(filename: string): boolean {
  const lower = filename.toLowerCase();
  return ACCEPTED_FILE_TYPES.some((ext) => lower.endsWith(ext));
}

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(TOKEN_KEY);
}

let unauthorizedHandler: (() => void) | null = null;
export function setUnauthorizedHandler(fn: (() => void) | null) {
  unauthorizedHandler = fn;
}

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

async function errorFrom(res: Response): Promise<ApiError> {
  let msg = `Request failed (HTTP ${res.status})`;
  try {
    const body = await res.json();
    if (typeof body?.detail === "string") msg = body.detail;
    else if (body?.detail) msg = JSON.stringify(body.detail);
  } catch {
    /* non-JSON body */
  }
  return new ApiError(msg, res.status);
}

async function raw(path: string, init: RequestInit = {}, auth = true): Promise<Response> {
  const headers = new Headers(init.headers);
  const token = getToken();
  if (auth && token) headers.set("Authorization", `Bearer ${token}`);
  let res: Response;
  try {
    res = await fetch(`${BASE}${path}`, { ...init, headers });
  } catch {
    throw new ApiError("Cannot reach the ReturnIQ backend. Is it running?", 0);
  }
  if (!res.ok) {
    if (res.status === 401 && auth && unauthorizedHandler) unauthorizedHandler();
    throw await errorFrom(res);
  }
  return res;
}

async function request<T>(path: string, init: RequestInit = {}, auth = true): Promise<T> {
  const res = await raw(path, init, auth);
  return (await res.json()) as T;
}

function post<T>(path: string, body?: unknown): Promise<T> {
  return request<T>(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
}

export async function downloadBlob(path: string, filename: string): Promise<void> {
  const res = await raw(path);
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export const api = {
  login: (username: string, password: string) =>
    request<LoginResponse>(
      "/auth/login",
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username, password }),
      },
      false,
    ),
  me: () => request<User>("/auth/me"),
  listUploads: () => request<UploadListItem[]>("/uploads"),
  uploadFile: (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return request<UploadResult>("/uploads", { method: "POST", body: fd });
  },
  loadSample: (name: "T01" | "T02" | "messy") => post<UploadResult>("/demo/load-sample", { name }),
  analyze: (id: number) => post<{ status: string }>(`/uploads/${id}/analyze`),
  status: (id: number) => request<UploadStatus>(`/uploads/${id}/status`),
  dashboard: (id: number, f: { product?: string; from?: string; to?: string } = {}) => {
    const q = new URLSearchParams();
    if (f.product) q.set("product", f.product);
    if (f.from) q.set("from", f.from);
    if (f.to) q.set("to", f.to);
    const qs = q.toString();
    return request<Dashboard>(`/dashboard/${id}${qs ? `?${qs}` : ""}`);
  },
  insights: (id: number) => request<Insights>(`/insights/${id}`),
  rootCause: (id: number, rc: string) =>
    request<RootCauseDetail>(`/root-cause/${id}?root_cause=${encodeURIComponent(rc)}`),
  chat: (question: string, upload_id: number) => post<ChatResponse>("/chat", { question, upload_id }),
  actions: (status?: ActionStatus) =>
    request<Action[]>(`/actions${status ? `?status=${status}` : ""}`),
  approve: (id: number) => post<Action>(`/actions/${id}/approve`),
  reject: (id: number) => post<Action>(`/actions/${id}/reject`),
  audit: (securityOnly: boolean, limit = 20) =>
    request<AuditEvent[]>(`/audit/recent?limit=${limit}&security_only=${securityOnly}`),
  demoStatus: () => request<DemoStatus>("/demo/status"),
  simulateOutage: (enabled: boolean) => post<DemoStatus>("/demo/simulate-outage", { enabled }),
  demoReset: () => post<DemoStatus>("/demo/reset"),
  smokeTest: () => post<SmokeResult>("/smoke-test"),
  exportPdf: (id: number) => downloadBlob(`/export/${id}.pdf`, `returniq-${id}.pdf`),
  exportCsv: (id: number) => downloadBlob(`/export/${id}.csv`, `returniq-${id}.csv`),
};
