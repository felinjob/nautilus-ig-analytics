"use client";

import { useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, Loader2, RefreshCw } from "lucide-react";

import { dashboardApi, type SyncStatusResponse } from "@/shared/api/client";

interface SyncTriggerButtonProps {
  onSyncComplete: () => Promise<void> | void;
}

const STEP_LABELS: Record<string, string> = {
  queued: "Na fila...",
  meta_api_daily: "Coletando Meta v27.0 (3d)...",
  notebook_refresh: "Atualizando insights_semana.md...",
  completed: "Sincronizado",
};

const POLL_INTERVAL_MS = 3000;

export function SyncTriggerButton({ onSyncComplete }: SyncTriggerButtonProps) {
  const [syncState, setSyncState] = useState<SyncStatusResponse>({
    status: "idle",
    step: null,
    started_at: null,
    finished_at: null,
    error: null,
  });

  // Sincroniza estado inicial caso um sync já esteja rodando no backend
  useEffect(() => {
    const controller = new AbortController();
    void dashboardApi
      .getSyncStatus(controller.signal)
      .then((initial) => {
        if (!controller.signal.aborted && initial.status === "running") {
          setSyncState(initial);
        }
      })
      .catch(() => {
        // Ignora se API ainda estiver inicializando
      });
    return () => controller.abort();
  }, []);

  // Polling encadeado via setTimeout para evitar sobreposição de requisições e vazamento
  useEffect(() => {
    if (syncState.status !== "running") return;

    let cancelled = false;
    let timerId: number | undefined;

    const poll = async () => {
      try {
        const next = await dashboardApi.getSyncStatus();
        if (cancelled) return;
        setSyncState(next);
        if (next.status === "succeeded") {
          await onSyncComplete();
          return;
        }
        if (next.status === "failed") {
          return;
        }
      } catch {
        // Mantém polling até o servidor responder
      }
      if (!cancelled) {
        timerId = window.setTimeout(() => void poll(), POLL_INTERVAL_MS);
      }
    };

    timerId = window.setTimeout(() => void poll(), POLL_INTERVAL_MS);

    return () => {
      cancelled = true;
      if (timerId !== undefined) {
        window.clearTimeout(timerId);
      }
    };
  }, [syncState.status, onSyncComplete]);

  const handleClick = async () => {
    if (syncState.status === "running") return;
    try {
      const res = await dashboardApi.triggerDailySync();
      setSyncState(res);
    } catch (err) {
      setSyncState({
        status: "failed",
        step: null,
        started_at: null,
        finished_at: new Date().toISOString(),
        error: err instanceof Error ? err.message : "Erro ao disparar sincronização",
      });
    }
  };

  const isRunning = syncState.status === "running";
  const stepText = syncState.step ? (STEP_LABELS[syncState.step] ?? syncState.step) : "";

  return (
    <div className="no-print flex items-center gap-2">
      <button
        type="button"
        onClick={() => void handleClick()}
        disabled={isRunning}
        title={syncState.error ?? "Dispara rollback sync de 3 dias e atualiza o briefing semanal"}
        className={`inline-flex items-center gap-2 rounded-lg border px-3 py-2 text-xs font-semibold transition-colors ${
          isRunning
            ? "cursor-wait border-sonar-cyan/40 bg-sonar-cyan/15 text-sonar-cyan"
            : syncState.status === "succeeded"
              ? "border-kelp-green/40 bg-kelp-green/15 text-kelp-green hover:bg-kelp-green/25"
              : syncState.status === "failed"
                ? "border-flare-red/40 bg-flare-red/15 text-flare-red hover:bg-flare-red/25"
                : "border-sonar-cyan/40 bg-sonar-cyan/10 text-sonar-cyan hover:bg-sonar-cyan/20"
        }`}
      >
        {isRunning ? (
          <Loader2 className="h-3.5 w-3.5 animate-spin" />
        ) : syncState.status === "succeeded" ? (
          <CheckCircle2 className="h-3.5 w-3.5" />
        ) : syncState.status === "failed" ? (
          <AlertTriangle className="h-3.5 w-3.5" />
        ) : (
          <RefreshCw className="h-3.5 w-3.5" />
        )}
        <span>
          {isRunning
            ? stepText || "Sincronizando..."
            : syncState.status === "succeeded"
              ? "Sincronizado (Rollback 3d)"
              : syncState.status === "failed"
                ? "Falha na Sincronização"
                : "Sincronizar API (Rollback 3d)"}
        </span>
      </button>
    </div>
  );
}
