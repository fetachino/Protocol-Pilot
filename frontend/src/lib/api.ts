// API client for ProtocolPilot.
// It calls the live FastAPI backend. If the backend cannot be reached and a
// bundled synthetic snapshot exists, reads fall back to the snapshot.
// Writes never fall back: they show a clear error so nobody thinks a change was saved.

import snapshot from "./snapshot.json";

import type {
  AgentsPayload,
  AgentRun,
  Amendment,
  AskResponse,
  AuditEvent,
  AuthSession,
  ChecklistItem,
  DashboardData,
  DemoUser,
  EvaluationReport,
  HealthPayload,
  MetricsPayload,
  ProtocolDetail,
  ProtocolSummary,
  ReviewItem,
  ScreenResponse,
} from "./types";

const DEFAULT_API_BASE = "http://localhost:8000";
const TOKEN_KEY = "pp-demo-session";

export const API_BASE = (process.env.NEXT_PUBLIC_API_BASE || DEFAULT_API_BASE).replace(/\/+$/, "");
export const BASE_PATH = (process.env.NEXT_PUBLIC_BASE_PATH || "").replace(/\/+$/, "");

export function getStoredToken(): string | null {
  if (typeof window === "undefined") return null;
  try {
    return window.localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setStoredToken(token: string | null): void {
  if (typeof window === "undefined") return;
  try {
    if (token) window.localStorage.setItem(TOKEN_KEY, token);
    else window.localStorage.removeItem(TOKEN_KEY);
  } catch {
    // Storage can be blocked in strict browsers. The demo still works with a session token in memory.
  }
}

export type ApiSource = "live" | "snapshot";

type SourceListener = (source: ApiSource) => void;
type ReconnectListener = () => void;

let currentSource: ApiSource | null = null;
const sourceListeners = new Set<SourceListener>();
const reconnectListeners = new Set<ReconnectListener>();

export function getApiSource(): ApiSource | null {
  return currentSource;
}

export function subscribeApiSource(listener: SourceListener): () => void {
  sourceListeners.add(listener);
  return () => sourceListeners.delete(listener);
}

// These listeners run only when the app switches from snapshot data back to
// the live API. Pages use them to load live data again.
export function subscribeApiReconnect(listener: ReconnectListener): () => void {
  reconnectListeners.add(listener);
  return () => reconnectListeners.delete(listener);
}

function setApiSource(next: ApiSource): void {
  if (currentSource === next) return;
  const previous = currentSource;
  currentSource = next;
  sourceListeners.forEach((listener) => listener(next));
  if (typeof window !== "undefined") {
    window.dispatchEvent(new CustomEvent("pp-api-source", { detail: next }));
  }
  if (previous === "snapshot" && next === "live") {
    reconnectListeners.forEach((listener) => listener());
  }
}

// Wait a little before each retry while a sleeping API wakes up.
const RETRY_DELAYS_MS = [2000, 5000, 10000, 20000, 30000];

export function retryDelayMs(attempt: number): number {
  return RETRY_DELAYS_MS[Math.min(Math.max(attempt, 0), RETRY_DELAYS_MS.length - 1)];
}

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

/** Build a URL for a file in the frontend public folder. */
export function assetUrl(path: string): string {
  const clean = path.replace(/^\/+/, "");
  return `${BASE_PATH}/${clean}`;
}

interface RequestOptions {
  method?: string;
  body?: unknown;
  formData?: FormData;
  timeoutMs?: number;
}

async function parseError(response: Response): Promise<ApiError> {
  let message = `The API returned status ${response.status}.`;
  try {
    const data = (await response.json()) as { detail?: unknown };
    const detail = data?.detail;
    if (typeof detail === "string") {
      message = detail;
    } else if (Array.isArray(detail)) {
      message = detail
        .map((item) => (typeof item === "object" && item && "msg" in item ? String((item as { msg: unknown }).msg) : String(item)))
        .join(" ");
    }
  } catch {
    // Keep the status message when the body is not JSON.
  }
  return new ApiError(message, response.status);
}

// The free Render API sleeps after idle time. The first request can take
// about 50 seconds to wake it up, so reads wait longer than a local API would.
const READ_TIMEOUT_MS = 75000;

async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), options.timeoutMs ?? READ_TIMEOUT_MS);
  const headers: Record<string, string> = { Accept: "application/json" };
  const token = getStoredToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  let body: BodyInit | undefined;

  if (options.formData) {
    body = options.formData;
  } else if (options.body !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(options.body);
  }

  try {
    const response = await fetch(`${API_BASE}${path}`, {
      method: options.method ?? "GET",
      headers,
      body,
      signal: controller.signal,
    });
    if (!response.ok) throw await parseError(response);
    return (await response.json()) as T;
  } catch (error) {
    if (error instanceof ApiError) throw error;
    throw new ApiError(
      "The live API could not be reached. Check your connection or NEXT_PUBLIC_API_BASE.",
      0,
    );
  } finally {
    window.clearTimeout(timeout);
  }
}

// A sleeping free server can fail before it wakes, or reply with a gateway error.
const UNAVAILABLE_STATUSES = new Set([0, 408, 502, 503, 504]);

function isApiUnavailable(error: unknown): boolean {
  return error instanceof ApiError && UNAVAILABLE_STATUSES.has(error.status);
}

/** Read a live endpoint, or use the bundled snapshot when the API is unavailable. */
async function read<T>(path: string, fallback?: () => T | undefined): Promise<T> {
  try {
    const data = await request<T>(path);
    setApiSource("live");
    return data;
  } catch (error) {
    if (isApiUnavailable(error) && fallback) {
      const value = fallback();
      if (value !== undefined) {
        setApiSource("snapshot");
        return value;
      }
    }
    throw error;
  }
}

/** Write to the live API. No snapshot fallback for changes. */
async function write<T>(path: string, options: RequestOptions): Promise<T> {
  try {
    const data = await request<T>(path, options);
    setApiSource("live");
    return data;
  } catch (error) {
    if (isApiUnavailable(error)) {
      throw new ApiError(
        "The live API is offline, so this change was not saved. The bundled snapshot is read-only. Start the backend or check NEXT_PUBLIC_API_BASE.",
        0,
      );
    }
    throw error;
  }
}

type SnapshotShape = {
  generated_at: string | null;
  dashboard: DashboardData;
  health: HealthPayload;
  agents: AgentsPayload;
  metrics: MetricsPayload;
  evaluation: EvaluationReport;
  protocols: ProtocolSummary[];
  details: Record<string, ProtocolDetail>;
  reviews: Record<string, ReviewItem[]>;
  audit: Record<string, AuditEvent[]>;
};

const fallbackSnapshot = snapshot as unknown as SnapshotShape;

export const snapshotInfo = {
  generatedAt: fallbackSnapshot.generated_at,
  protocolCount: fallbackSnapshot.protocols?.length ?? 0,
};

function snapshotDetail(id: number): ProtocolDetail | undefined {
  return fallbackSnapshot.details?.[String(id)];
}

function snapshotReviews(id: number, status: string): ReviewItem[] | undefined {
  const all = fallbackSnapshot.reviews?.[String(id)];
  if (!all) return undefined;
  if (status === "all") return all;
  return all.filter((review) => review.status === status);
}

// ---------------------------------------------------------------- session

export async function getDemoUsers(): Promise<{ demo_accounts: DemoUser[]; note: string }> {
  return request<{ demo_accounts: DemoUser[]; note: string }>("/api/auth/users");
}

export async function loginDemoUser(userKey: string): Promise<AuthSession> {
  const session = await request<AuthSession>("/api/auth/login", {
    method: "POST",
    body: { user_key: userKey },
  });
  setStoredToken(session.token);
  setApiSource("live");
  return session;
}

export async function getCurrentUser(): Promise<{ user: DemoUser }> {
  return request<{ user: DemoUser }>("/api/auth/me");
}

export function signOutDemoUser(): void {
  setStoredToken(null);
}

// ---------------------------------------------------------------- reads

export function getHealth(): Promise<HealthPayload> {
  return read("/health", () => fallbackSnapshot.health);
}

export function getDashboard(): Promise<DashboardData> {
  return read("/api/dashboard", () => fallbackSnapshot.dashboard);
}

export function getAgents(): Promise<AgentsPayload> {
  return read("/api/agents", () => fallbackSnapshot.agents);
}

export function getMetrics(): Promise<MetricsPayload> {
  return read("/api/metrics", () => fallbackSnapshot.metrics);
}

export function getEvaluation(): Promise<EvaluationReport> {
  return read("/api/evaluation", () => fallbackSnapshot.evaluation);
}

export async function getProtocols(): Promise<{ protocols: ProtocolSummary[] }> {
  return read("/api/protocols", () => ({ protocols: fallbackSnapshot.protocols }));
}

export function getProtocol(id: number): Promise<ProtocolDetail> {
  return read(`/api/protocols/${id}`, () => snapshotDetail(id));
}

export function getChecklist(id: number): Promise<{ items: ChecklistItem[] }> {
  return read(`/api/protocols/${id}/checklist`, () => {
    const detail = snapshotDetail(id);
    return detail ? { items: detail.checklist } : undefined;
  });
}

export function getReviews(id: number, status: "open" | "resolved" | "all" = "open"): Promise<{ reviews: ReviewItem[] }> {
  return read(`/api/protocols/${id}/reviews?status=${status}`, () => {
    const reviews = snapshotReviews(id, status);
    return reviews ? { reviews } : undefined;
  });
}

export function getAmendments(id: number): Promise<{ amendments: Amendment[] }> {
  return read(`/api/protocols/${id}/amendments`, () => {
    const detail = snapshotDetail(id);
    return detail ? { amendments: detail.latest_amendment ? [detail.latest_amendment] : [] } : undefined;
  });
}

export function getAudit(id: number, limit = 100): Promise<{ events: AuditEvent[] }> {
  return read(`/api/protocols/${id}/audit?limit=${limit}`, () => {
    const events = fallbackSnapshot.audit?.[String(id)];
    return events ? { events: events.slice(0, limit) } : undefined;
  });
}

export async function exportAudit(id: number): Promise<{ protocol_id: number; exported_at: string; events: AuditEvent[] }> {
  return read(`/api/protocols/${id}/audit/export`, () => {
    const events = fallbackSnapshot.audit?.[String(id)];
    if (!events) return undefined;
    return { protocol_id: id, exported_at: new Date().toISOString(), events };
  });
}

export async function getProtocolRuns(id: number): Promise<{ runs: AgentRun[] }> {
  return read(`/api/protocols/${id}/agents`, () => {
    const detail = snapshotDetail(id);
    if (!detail) return undefined;
    return { runs: detail.latest_agent_run ? [detail.latest_agent_run] : [] };
  });
}

// ---------------------------------------------------------------- writes

export function uploadProtocol(file: File): Promise<ProtocolDetail> {
  const form = new FormData();
  form.append("file", file, file.name);
  return write<ProtocolDetail>("/api/protocols/upload", { method: "POST", formData: form, timeoutMs: 120000 });
}

export interface AmendmentUploadResponse {
  amendment: Amendment;
  protocol: ProtocolDetail;
}

export function uploadAmendment(protocolId: number, file: File): Promise<AmendmentUploadResponse> {
  const form = new FormData();
  form.append("file", file, file.name);
  return write<AmendmentUploadResponse>(`/api/protocols/${protocolId}/amendments`, {
    method: "POST",
    formData: form,
    timeoutMs: 120000,
  });
}

export function askQuestion(protocolId: number, question: string, topK = 4): Promise<AskResponse> {
  return write<AskResponse>(`/api/protocols/${protocolId}/ask`, {
    method: "POST",
    body: { question, top_k: topK },
  });
}

export function screenPatients(protocolId: number, patientIds?: number[], actor = "Study Coordinator"): Promise<ScreenResponse> {
  return write<ScreenResponse>(`/api/protocols/${protocolId}/screen`, {
    method: "POST",
    body: { patient_ids: patientIds, actor },
    timeoutMs: 90000,
  });
}

export function resolveReview(
  reviewId: number,
  payload: { decision: "accept" | "reject"; reviewer: string; note?: string },
): Promise<ReviewItem> {
  return write<ReviewItem>(`/api/reviews/${reviewId}/resolve`, {
    method: "POST",
    body: { decision: payload.decision, reviewer: payload.reviewer, note: payload.note ?? "" },
  });
}

export function updateChecklistItem(itemId: number, status: "open" | "done", actor = "Site Coordinator"): Promise<ChecklistItem> {
  return write<ChecklistItem>(`/api/checklist/${itemId}`, {
    method: "PATCH",
    body: { status, actor },
  });
}

export function runAgentHuddle(protocolId: number): Promise<AgentRun> {
  return write<AgentRun>(`/api/protocols/${protocolId}/agents/run`, { method: "POST", timeoutMs: 90000 });
}

export function resetDemo(): Promise<{ status: string; protocols: number }> {
  return write<{ status: string; protocols: number }>("/api/demo/reset", { method: "POST", timeoutMs: 120000 });
}

/** Load a bundled sample PDF and return it as a File for upload. */
export async function loadSamplePdf(filename: string): Promise<File> {
  const response = await fetch(assetUrl(`samples/${filename}`));
  if (!response.ok) {
    throw new ApiError(`Could not load the sample file ${filename}.`, response.status);
  }
  const blob = await response.blob();
  return new File([blob], filename, { type: "application/pdf" });
}
