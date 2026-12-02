"use client";

import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  AlertOctagon,
  Anchor,
  Compass,
  Layers,
  Loader2,
  Radar,
  ShieldAlert,
  Target,
} from "lucide-react";

import type { OverviewResponse } from "@/entities/account/types";
import type { StoriesCommentsResponse } from "@/entities/comment/types";
import type { ComplianceResponse, EditorialResponse } from "@/entities/media/types";
import type { StrategyResponse } from "@/entities/strategy/types";
import { PdfExportButton } from "@/features/pdf-export/PdfExportButton";
import { SyncTriggerButton } from "@/features/sync-trigger/SyncTriggerButton";
import { API_BASE_URL, dashboardApi } from "@/shared/api/client";
import { formatDateTimeBrt } from "@/shared/lib/format";
import { ComplianceBriefingView } from "@/widgets/compliance-briefing/ComplianceBriefingView";
import { EditorialReelsView } from "@/widgets/editorial-reels/EditorialReelsView";
import { ExecutivePulseView } from "@/widgets/executive-pulse/ExecutivePulseView";
import { StrategyBenchmarksView } from "@/widgets/strategy-benchmarks/StrategyBenchmarksView";
import { WarRoomView } from "@/widgets/war-room/WarRoomView";

type TabId = "pulse" | "editorial" | "war-room" | "strategy" | "compliance";

interface DashboardDataset {
  overview: OverviewResponse;
  editorial: EditorialResponse;
  storiesComments: StoriesCommentsResponse;
  strategy: StrategyResponse;
  compliance: ComplianceResponse;
}

const TABS: { id: TabId; label: string; shortLabel: string; icon: typeof Activity }[] = [
  {
    id: "pulse",
    label: "1. Pulso Executivo & Audiência",
    shortLabel: "Pulso Executivo",
    icon: Activity,
  },
  {
    id: "editorial",
    label: "2. Pilares, Collabs & Retenção Reels",
    shortLabel: "Pilares & Reels",
    icon: Layers,
  },
  {
    id: "war-room",
    label: "3. Mídias, Stories & Voz do Pescador",
    shortLabel: "Sala de Guerra",
    icon: Compass,
  },
  {
    id: "strategy",
    label: "4. Estratégia, Concorrentes & Sazonalidade",
    shortLabel: "Estratégia & Peers",
    icon: Target,
  },
  {
    id: "compliance",
    label: "5. Compliance, SEO Bio & Briefing",
    shortLabel: "Compliance & SEO",
    icon: ShieldAlert,
  },
];

export function DashboardShell() {
  const [activeTab, setActiveTab] = useState<TabId>("pulse");
  const [dataset, setDataset] = useState<DashboardDataset | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const loadAll = useCallback(async (signal?: AbortSignal) => {
    setLoading(true);
    setError(null);
    try {
      const [overview, editorial, storiesComments, strategy, compliance] = await Promise.all([
        dashboardApi.getOverview(signal),
        dashboardApi.getEditorial(signal),
        dashboardApi.getStoriesComments(signal),
        dashboardApi.getStrategy(signal),
        dashboardApi.getCompliance(signal),
      ]);
      if (!signal?.aborted) {
        setDataset({ overview, editorial, storiesComments, strategy, compliance });
      }
    } catch (err) {
      if (signal?.aborted) return;
      setError(
        err instanceof Error ? err.message : "Não foi possível conectar à API local FastAPI."
      );
    } finally {
      if (!signal?.aborted) {
        setLoading(false);
      }
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void loadAll(controller.signal);
    return () => controller.abort();
  }, [loadAll]);

  const activeTabMeta = TABS.find((t) => t.id === activeTab) ?? TABS[0];

  return (
    <div className="min-h-screen bg-abyss-950 text-salt-100">
      {/* Cabeçalho Institucional exclusivo para Impressão / Relatório Diretoria */}
      <div className="print-only-header items-center justify-between px-4 pt-2">
        <div>
          <p className="text-xs font-bold uppercase tracking-widest">
            Iate Clube do Rio de Janeiro — Diretoria de Pesca
          </p>
          <h1 className="text-xl font-bold">
            Relatório Executivo de Inteligência Digital (@pesca.icrj)
          </h1>
          <p className="text-xs">
            Seção: {activeTabMeta?.label ?? "Resumo Executivo"} · Fonte: DuckDB Local (Meta Graph
            API v27.0)
          </p>
        </div>
        <div className="tabular-nums text-right text-xs">
          <p>Emissão: {new Date().toLocaleDateString("pt-BR")}</p>
          <p>Base atualizada: {formatDateTimeBrt(dataset?.overview.account?.updated_at)}</p>
        </div>
      </div>

      {/* Cabeçalho Náutico / Telemetria (Tela) */}
      <header className="no-print sticky top-0 z-30 border-b border-abyss-800 bg-abyss-950/90 backdrop-blur">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 py-3.5 sm:px-6">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-brass-gold/40 bg-abyss-900 text-brass-gold">
              <Anchor className="h-5 w-5" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-base font-bold tracking-tight text-salt-100">
                  Pesca ICRJ Analytics
                </h1>
                <span className="rounded border border-sonar-cyan/30 bg-sonar-cyan/10 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-sonar-cyan">
                  @pesca.icrj · v27.0
                </span>
              </div>
              <p className="tabular-nums text-[11px] text-salt-400">
                Telemetria Editorial & Audiência · Warehouse DuckDB (read_only) · Última coleta:{" "}
                {formatDateTimeBrt(dataset?.overview.account?.updated_at)}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <SyncTriggerButton onSyncComplete={loadAll} />
            <PdfExportButton />
          </div>
        </div>

        {/* Navegação rápida por 5 abas */}
        <nav
          aria-label="Seções do painel"
          className="mx-auto max-w-7xl border-t border-abyss-800/70 px-4 sm:px-6"
        >
          <div role="tablist" className="flex gap-1 overflow-x-auto py-2">
            {TABS.map((tab) => {
              const Icon = tab.icon;
              const isActive = activeTab === tab.id;
              const alertCount =
                tab.id === "compliance"
                  ? (dataset?.compliance.summary.total_alerts ?? 0)
                  : tab.id === "strategy"
                    ? (dataset?.strategy.decision_matrix.filter((d) => d.status === "red").length ??
                        0)
                    : 0;
              return (
                <button
                  key={tab.id}
                  type="button"
                  role="tab"
                  aria-selected={isActive}
                  onClick={() => setActiveTab(tab.id)}
                  className={`inline-flex shrink-0 items-center gap-2 rounded-lg border px-3.5 py-2 text-xs font-semibold transition-colors ${
                    isActive
                      ? "border-sonar-cyan/50 bg-sonar-cyan/15 text-sonar-cyan"
                      : "border-transparent bg-transparent text-salt-400 hover:bg-abyss-900 hover:text-salt-100"
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" />
                  <span className="hidden md:inline">{tab.label}</span>
                  <span className="md:hidden">{tab.shortLabel}</span>
                  {alertCount > 0 ? (
                    <span className="tabular-nums rounded bg-flare-red/20 px-1.5 py-0.5 text-[10px] font-bold text-flare-red">
                      {alertCount}
                    </span>
                  ) : null}
                </button>
              );
            })}
          </div>
        </nav>
      </header>

      {/* Área Principal */}
      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
        {loading && !dataset ? (
          <div className="flex min-h-[380px] flex-col items-center justify-center gap-3 rounded-xl border border-abyss-800 bg-abyss-900">
            <Loader2 className="h-7 w-7 animate-spin text-sonar-cyan" />
            <p className="text-sm font-medium text-salt-100">
              Carregando telemetria do warehouse DuckDB...
            </p>
            <p className="text-xs text-salt-400">Endpoint: {API_BASE_URL}</p>
          </div>
        ) : error && !dataset ? (
          <div className="rounded-xl border border-flare-red/40 bg-abyss-900 p-6">
            <div className="flex items-start gap-3">
              <AlertOctagon className="mt-0.5 h-5 w-5 shrink-0 text-flare-red" />
              <div className="space-y-2">
                <h2 className="text-sm font-bold text-flare-red">
                  API Local Read-Only indisponível
                </h2>
                <p className="text-xs text-salt-100">{error}</p>
                <p className="text-xs text-salt-400">
                  Execute <code>.\start_dashboard.ps1</code> na raiz do repositório ou inicie a API
                  manualmente em <code>packages/etl</code> com{" "}
                  <code>uv run uvicorn src.api.server:app --port 8000</code>.
                </p>
                <button
                  type="button"
                  onClick={() => void loadAll()}
                  className="mt-2 inline-flex items-center gap-2 rounded-lg border border-sonar-cyan/40 bg-sonar-cyan/10 px-3 py-1.5 text-xs font-semibold text-sonar-cyan hover:bg-sonar-cyan/20"
                >
                  <Radar className="h-3.5 w-3.5" />
                  Tentar novamente
                </button>
              </div>
            </div>
          </div>
        ) : dataset ? (
          <>
            {error ? (
              <div className="no-print mb-4 flex items-center justify-between gap-3 rounded-lg border border-flare-red/40 bg-flare-red/10 px-3.5 py-2 text-xs text-flare-red">
                <span>Falha ao atualizar dados: {error}</span>
                <button
                  type="button"
                  onClick={() => void loadAll()}
                  className="shrink-0 rounded border border-flare-red/40 px-2 py-0.5 font-semibold hover:bg-flare-red/20"
                >
                  Recarregar
                </button>
              </div>
            ) : null}
            {activeTab === "pulse" ? <ExecutivePulseView data={dataset.overview} /> : null}
            {activeTab === "editorial" ? <EditorialReelsView data={dataset.editorial} /> : null}
            {activeTab === "war-room" ? (
              <WarRoomView
                mediaCatalog={dataset.editorial.media_catalog}
                storiesComments={dataset.storiesComments}
              />
            ) : null}
            {activeTab === "strategy" ? (
              <StrategyBenchmarksView data={dataset.strategy} />
            ) : null}
            {activeTab === "compliance" ? (
              <ComplianceBriefingView
                data={dataset.compliance}
                profileSeo={dataset.strategy.profile_seo}
                dmTemplates={dataset.strategy.dm_attribution_templates}
              />
            ) : null}
          </>
        ) : null}
      </main>
    </div>
  );
}
