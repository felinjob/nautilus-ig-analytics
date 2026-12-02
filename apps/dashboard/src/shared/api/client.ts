import type { OverviewResponse } from "@/entities/account/types";
import type { StoriesCommentsResponse } from "@/entities/comment/types";
import type { ComplianceResponse, EditorialResponse } from "@/entities/media/types";
import type { StrategyResponse } from "@/entities/strategy/types";

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

const REQUEST_TIMEOUT_MS = 30_000;

export interface SyncStatusResponse {
  accepted?: boolean;
  message?: string;
  status: "idle" | "running" | "succeeded" | "failed";
  step: string | null;
  started_at: string | null;
  finished_at: string | null;
  error: string | null;
}

async function extractErrorDetail(response: Response): Promise<string> {
  const raw = await response.text().catch(() => "");
  if (!raw) return "";
  try {
    const parsed = JSON.parse(raw) as { detail?: unknown };
    if (typeof parsed.detail === "string" && parsed.detail.trim()) {
      return parsed.detail.trim();
    }
  } catch {
    // Texto simples
  }
  return raw.slice(0, 300);
}

async function fetchJson<T>(path: string, init?: RequestInit): Promise<T> {
  const timeoutSignal = AbortSignal.timeout(REQUEST_TIMEOUT_MS);
  const signal = init?.signal
    ? AbortSignal.any([init.signal, timeoutSignal])
    : timeoutSignal;

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    signal,
    cache: "no-store",
    headers: {
      Accept: "application/json",
      ...(init?.headers ?? {}),
    },
  });

  if (!response.ok) {
    const detail = await extractErrorDetail(response);
    throw new Error(`API ${path} retornou HTTP ${response.status}${detail ? `: ${detail}` : ""}`);
  }

  return (await response.json()) as T;
}

export const dashboardApi = {
  getOverview: (signal?: AbortSignal) =>
    fetchJson<OverviewResponse>("/api/overview", { signal }),
  getEditorial: (signal?: AbortSignal) =>
    fetchJson<EditorialResponse>("/api/editorial", { signal }),
  getStoriesComments: (signal?: AbortSignal) =>
    fetchJson<StoriesCommentsResponse>("/api/stories-comments", { signal }),
  getStrategy: (signal?: AbortSignal) =>
    fetchJson<StrategyResponse>("/api/strategy", { signal }),
  getCompliance: (signal?: AbortSignal) =>
    fetchJson<ComplianceResponse>("/api/compliance", { signal }),
  triggerDailySync: () =>
    fetchJson<SyncStatusResponse>("/api/sync/daily", {
      method: "POST",
    }),
  getSyncStatus: (signal?: AbortSignal) =>
    fetchJson<SyncStatusResponse>("/api/sync/status", { signal }),
};
