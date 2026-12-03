"use client";

import { useMemo, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Calendar, CheckCircle2, Compass, ShieldAlert, Target, Trophy } from "lucide-react";

import type { StrategyResponse } from "@/entities/strategy/types";
import { formatInt, formatPct } from "@/shared/lib/format";
import {
  CHART_AXIS_STROKE,
  CHART_BAR_CURSOR,
  CHART_GRID_STROKE,
} from "@/shared/ui/chartTheme";
import { ChartTooltipCard } from "@/shared/ui/ChartTooltipCard";
import { SectionCard } from "@/shared/ui/SectionCard";

interface StrategyBenchmarksViewProps {
  data: StrategyResponse;
}

const STATUS_STYLES = {
  green: {
    badge: "bg-kelp-green/15 text-kelp-green border-kelp-green/40",
    label: "Meta Atingida",
  },
  amber: {
    badge: "bg-brass-gold/15 text-brass-gold border-brass-gold/40",
    label: "Atenção Tática",
  },
  red: {
    badge: "bg-flare-red/15 text-flare-red border-flare-red/40",
    label: "Gargalo Crítico",
  },
} as const;

export function StrategyBenchmarksView({ data }: StrategyBenchmarksViewProps) {
  const {
    decision_matrix,
    account_tier_benchmark,
    frozen_baseline_90d,
    competitor_benchmarks,
    seasonal_radar,
    cadence_summary,
  } = data;
  const [selectedMonth, setSelectedMonth] = useState<number>(seasonal_radar.current_month.month);

  const activeMonthData =
    seasonal_radar.full_calendar.find((m) => m.month === selectedMonth) ??
    seasonal_radar.current_month;

  const benchChartData = useMemo(
    () =>
      competitor_benchmarks
        .filter((b) => b.er_follower_pct !== null)
        .map((b) => ({
          handle: `@${b.username}`,
          username: b.username,
          peer_group: b.peer_group,
          followers_count: b.followers_count,
          er_follower_pct: b.er_follower_pct ?? 0,
          posts_per_week: b.posts_per_week,
        })),
    [competitor_benchmarks]
  );

  return (
    <div className="space-y-6">
      {/* 1. Matriz de Decisão Executiva: 8 KPIs Compostos */}
      <SectionCard
        title="Matriz de Decisão Executiva — 8 KPIs Compostos (Algoritmo & Negócio 2026)"
        subtitle="Calibragem direta entre colunas da Graph API v27.0, benchmarks setoriais 2026 e plano de ação"
        action={
          <span className="tabular-nums rounded-md border border-abyss-800 bg-abyss-950 px-2.5 py-1 text-xs text-salt-400">
            Cadência 90d:{" "}
            <strong className="text-brass-gold">{cadence_summary.posts_per_week}/sem</strong> (meta{" "}
            {cadence_summary.target_min}–{cadence_summary.target_max}/sem)
          </span>
        }
      >
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {decision_matrix.map((item) => {
            const st = STATUS_STYLES[item.status];
            return (
              <div
                key={item.id}
                className="flex flex-col justify-between rounded-xl border border-abyss-800 bg-abyss-950 p-4"
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <h3 className="text-xs font-bold uppercase tracking-wide text-salt-100">
                      {item.objective}
                    </h3>
                    <span
                      className={`shrink-0 rounded border px-2 py-0.5 text-[10px] font-semibold ${st.badge}`}
                    >
                      {st.label}
                    </span>
                  </div>

                  <div className="mt-2 flex flex-wrap items-baseline justify-between gap-2">
                    <span className="tabular-nums text-lg font-bold text-sonar-cyan">
                      {item.current_value}
                    </span>
                    <span className="text-[11px] text-salt-400">{item.benchmark}</span>
                  </div>

                  <p className="mt-2 text-xs leading-relaxed text-salt-400">{item.diagnosis}</p>
                </div>

                <div className="mt-3 rounded-lg border border-abyss-800/80 bg-abyss-900/70 px-3 py-2 text-xs text-salt-100">
                  <Target className="mr-1.5 inline h-3.5 w-3.5 text-brass-gold" />
                  <strong className="text-brass-gold">Ação:</strong> {item.action}
                </div>
              </div>
            );
          })}
        </div>
      </SectionCard>

      {/* 1A. Calibragem por Porte da Conta (Socialinsider 2026 — 9,8M posts) */}
      {account_tier_benchmark ? (
        <SectionCard
          title={`Calibragem por Porte da Conta (${account_tier_benchmark.tier} Seguidores — Socialinsider 2026)`}
          subtitle={account_tier_benchmark.implication}
          action={
            <span className="tabular-nums rounded-md border border-sonar-cyan/30 bg-sonar-cyan/10 px-2.5 py-1 text-[11px] font-semibold text-sonar-cyan">
              Base atual: {formatInt(account_tier_benchmark.followers_count)} seg.
            </span>
          }
        >
          <div className="space-y-3">
            <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
              {account_tier_benchmark.formats.map((item) => {
                const own = item.own_reach_rate_pct;
                const above = own !== null && own >= item.benchmark_reach_rate_pct;
                return (
                  <div
                    key={item.format}
                    className="rounded-lg border border-abyss-800 bg-abyss-950 p-3 text-xs tabular-nums"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-salt-100">
                        {item.format} <span className="text-salt-400">(n={item.n_posts})</span>
                      </span>
                      <span
                        className={`rounded px-1.5 py-0.5 text-[10px] font-semibold ${
                          above
                            ? "bg-kelp-green/15 text-kelp-green"
                            : "bg-brass-gold/15 text-brass-gold"
                        }`}
                      >
                        {above ? "Acima do Porte" : "Abaixo do Porte"}
                      </span>
                    </div>
                    <div className="mt-2 flex items-baseline justify-between">
                      <span className="text-lg font-bold text-sonar-cyan">
                        {formatPct(own, 2)}
                      </span>
                      <span className="text-[11px] text-salt-400">
                        Ref. {account_tier_benchmark.tier}:{" "}
                        <strong className="text-salt-100">
                          {formatPct(item.benchmark_reach_rate_pct, 2)}
                        </strong>
                      </span>
                    </div>
                    <p className="mt-1 text-[10px] text-salt-400">
                      Alcance mediano ÷ base de seguidores
                    </p>
                  </div>
                );
              })}
            </div>
            <p className="rounded-lg border border-abyss-800/80 bg-abyss-950/60 px-3 py-2 text-[11px] text-salt-400">
              <strong className="text-brass-gold">Mix recomendado para o porte:</strong>{" "}
              {account_tier_benchmark.recommended_mix}
            </p>
          </div>
        </SectionCard>
      ) : null}

      {/* 1B. Linha de Base Congelada para Ciclos de Experimentação (4 Semanas) */}
      <SectionCard
        title="Linha de Base Congelada por Formato — Protocolo de Experimentação (Ciclos de 4 Semanas)"
        subtitle="Posts próprios maduros (D+2+): altere apenas 1 variável por ciclo e valide contra estas medianas via Mann-Whitney"
      >
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-abyss-800 text-[11px] uppercase tracking-wider text-salt-400">
                <th className="py-2 pr-2">Formato</th>
                <th className="px-2 py-2">Janela</th>
                <th className="px-2 py-2 text-right">n (Evidência)</th>
                <th className="px-2 py-2 text-right">Reach Med. (IQR)</th>
                <th className="px-2 py-2 text-right">ER/Reach</th>
                <th className="px-2 py-2 text-right">Sends/R</th>
                <th className="px-2 py-2 text-right">Save/R</th>
                <th className="pl-2 py-2 text-right">Skip / Watch</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-abyss-800/60 tabular-nums">
              {frozen_baseline_90d.map((b) => (
                <tr key={b.format_key} className="hover:bg-abyss-950/60">
                  <td className="py-2.5 pr-2 font-semibold text-salt-100">{b.label}</td>
                  <td className="px-2 py-2.5 text-salt-400">{b.window_used}</td>
                  <td className="whitespace-nowrap px-2 py-2.5 text-right text-salt-400">
                    {b.n_posts}{" "}
                    <span className="ml-1 rounded bg-abyss-800 px-1.5 py-0.5 text-[10px] text-salt-100">
                      {b.evidence_tier}
                    </span>
                  </td>
                  <td className="whitespace-nowrap px-2 py-2.5 text-right">
                    <strong className="text-salt-100">{formatInt(b.med_reach)}</strong>{" "}
                    <span className="text-[11px] text-salt-400">
                      ({formatInt(b.iqr_reach[0])}–{formatInt(b.iqr_reach[1])})
                    </span>
                  </td>
                  <td className="px-2 py-2.5 text-right font-semibold text-kelp-green">
                    {formatPct(b.med_er_reach_pct, 2)}
                  </td>
                  <td className="px-2 py-2.5 text-right text-sonar-cyan">
                    {formatPct(b.med_sends_pct, 2)}
                  </td>
                  <td className="px-2 py-2.5 text-right text-brass-gold">
                    {formatPct(b.med_save_pct, 2)}
                  </td>
                  <td className="whitespace-nowrap pl-2 py-2.5 text-right text-salt-400">
                    {b.med_skip_rate !== null
                      ? `${formatPct(b.med_skip_rate, 1)} · ${b.med_watch_sec ?? "—"}s`
                      : "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </SectionCard>

      {/* 2. Benchmarking Competitivo ao Vivo via Business Discovery */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-5">
        <SectionCard
          title="Benchmarking ao Vivo — ER por Seguidor (%)"
          subtitle="Business Discovery v27.0 (sem view_count; comparação justa interações ÷ seguidores)"
          className="lg:col-span-2"
        >
          <div className="h-80 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={benchChartData}
                layout="vertical"
                margin={{ top: 20, right: 16, left: 18, bottom: 4 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke={CHART_GRID_STROKE} />
                <XAxis
                  type="number"
                  unit="%"
                  stroke={CHART_AXIS_STROKE}
                  tick={{ fontSize: 11 }}
                />
                <YAxis
                  type="category"
                  dataKey="handle"
                  width={132}
                  stroke={CHART_AXIS_STROKE}
                  tick={{ fontSize: 10.5 }}
                />
                <ReferenceLine
                  x={1.3}
                  stroke="var(--color-kelp-green)"
                  strokeDasharray="3 3"
                  label={{
                    value: "Esportes 1,3%",
                    position: "top",
                    fill: "var(--color-kelp-green)",
                    fontSize: 9,
                  }}
                />
                <Tooltip
                  cursor={CHART_BAR_CURSOR}
                  content={({ active, payload }) => {
                    const pt = payload?.[0]?.payload as (typeof benchChartData)[number] | undefined;
                    if (!active || !pt) return null;
                    const isSelf = pt.username === "pesca.icrj";
                    return (
                      <ChartTooltipCard
                        title={pt.handle}
                        subtitle={pt.peer_group}
                        badge={isSelf ? "Você" : undefined}
                        badgeClassName="border-brass-gold/40 bg-brass-gold/15 text-brass-gold"
                        rows={[
                          {
                            label: "ER / Seguidor",
                            value: formatPct(pt.er_follower_pct, 2),
                            valueClassName:
                              pt.er_follower_pct >= 1.3 ? "text-kelp-green" : "text-sonar-cyan",
                          },
                          {
                            label: "Seguidores",
                            value: formatInt(pt.followers_count),
                            valueClassName: "text-salt-100",
                          },
                          {
                            label: "Cadência",
                            value:
                              pt.posts_per_week !== null
                                ? `${pt.posts_per_week.toFixed(2)} posts/sem`
                                : "—",
                            valueClassName: "text-salt-400",
                          },
                        ]}
                      />
                    );
                  }}
                />
                <Bar
                  dataKey="er_follower_pct"
                  name="ER / Seguidor (%)"
                  fill="var(--color-sonar-cyan)"
                  radius={[0, 4, 4, 0]}
                >
                  {benchChartData.map((entry) => (
                    <Cell
                      key={entry.username}
                      fill={
                        entry.username === "pesca.icrj"
                          ? "var(--color-brass-gold)"
                          : "var(--color-sonar-cyan)"
                      }
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </SectionCard>

        <SectionCard
          title="Inteligência Competitiva — Clubes, Ciência, Torneios & Criadores"
          subtitle="Amostra ao vivo dos últimos 12 posts públicos de cada conta via Meta Graph API v27.0"
          className="lg:col-span-3"
        >
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-abyss-800 text-[11px] uppercase tracking-wider text-salt-400">
                  <th className="py-2 pr-2">Conta</th>
                  <th className="px-2 py-2">Grupo</th>
                  <th className="px-2 py-2 text-right">Seguidores</th>
                  <th className="px-2 py-2 text-right">Posts/Sem</th>
                  <th className="px-2 py-2 text-right">Eng. Med.</th>
                  <th className="px-2 py-2 text-right">ER/Seg.</th>
                  <th className="pl-2 py-2 text-right">Mix Vídeo/Carr.</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-abyss-800/60 tabular-nums">
                {competitor_benchmarks.map((b) => {
                  const isSelf = b.username === "pesca.icrj";
                  return (
                    <tr
                      key={b.username}
                      className={
                        isSelf ? "bg-brass-gold/10 font-semibold" : "hover:bg-abyss-950/60"
                      }
                    >
                      <td className="whitespace-nowrap py-2.5 pr-2 text-salt-100">
                        @{b.username}
                      </td>
                      <td className="whitespace-nowrap px-2 py-2.5 text-salt-400">{b.peer_group}</td>
                      <td className="px-2 py-2.5 text-right">{formatInt(b.followers_count)}</td>
                      <td className="px-2 py-2.5 text-right text-sonar-cyan">
                        {b.posts_per_week !== null ? b.posts_per_week.toFixed(2) : "—"}
                      </td>
                      <td className="px-2 py-2.5 text-right">{formatInt(b.median_public_eng)}</td>
                      <td className="px-2 py-2.5 text-right">
                        <span
                          className={
                            (b.er_follower_pct ?? 0) >= 1.3
                              ? "font-bold text-kelp-green"
                              : "text-salt-100"
                          }
                        >
                          {formatPct(b.er_follower_pct, 2)}
                        </span>
                      </td>
                      <td className="whitespace-nowrap pl-2 py-2.5 text-right text-[11px] text-salt-400">
                        {formatPct(b.reels_share_pct, 0)} V · {formatPct(b.carousel_share_pct, 0)} C
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </SectionCard>
      </div>

      {/* 3. Radar Sazonal 12 Meses + Playbook de 10 Dias de Torneio */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-5">
        <SectionCard
          title="Calendário Editorial Integrado ICRJ (Torneios, Oceanografia RJ & Defesos)"
          subtitle="Selecione qualquer mês do ciclo anual para consultar eventos-âncora, marinha e restrições FIPERJ/IBAMA"
          className="lg:col-span-3"
        >
          <div className="no-print mb-4 flex flex-wrap gap-1.5">
            {seasonal_radar.full_calendar.map((m) => {
              const active = m.month === selectedMonth;
              const isCurrent = m.month === seasonal_radar.current_month.month;
              return (
                <button
                  key={m.month}
                  type="button"
                  onClick={() => setSelectedMonth(m.month)}
                  className={`rounded-lg border px-2.5 py-1 text-xs font-medium transition-colors ${
                    active
                      ? "border-sonar-cyan bg-sonar-cyan/20 text-sonar-cyan"
                      : isCurrent
                        ? "border-brass-gold/50 bg-brass-gold/10 text-brass-gold"
                        : "border-abyss-800 bg-abyss-950 text-salt-400 hover:text-salt-100"
                  }`}
                >
                  {m.month_name.slice(0, 3)}
                </button>
              );
            })}
          </div>

          <div className="space-y-3 rounded-xl border border-abyss-800 bg-abyss-950 p-4 text-xs">
            <div className="flex items-center justify-between">
              <h3 className="flex items-center gap-2 text-sm font-bold text-brass-gold">
                <Calendar className="h-4 w-4" />
                {activeMonthData.month_name} ({activeMonthData.quarter})
              </h3>
              {activeMonthData.month === seasonal_radar.current_month.month ? (
                <span className="rounded bg-brass-gold/20 px-2 py-0.5 text-[10px] font-semibold text-brass-gold">
                  Mês Vigente
                </span>
              ) : null}
            </div>

            <div>
              <p className="font-semibold text-sonar-cyan">
                <Trophy className="mr-1 inline h-3.5 w-3.5" />
                Torneios & Eventos-Âncora ICRJ:
              </p>
              <ul className="mt-1 ml-4 list-disc space-y-0.5 text-salt-100">
                {activeMonthData.tournaments.map((t) => (
                  <li key={t}>{t}</li>
                ))}
              </ul>
            </div>

            <div>
              <p className="font-semibold text-kelp-green">
                <Compass className="mr-1 inline h-3.5 w-3.5" />
                Sazonalidade Marinha & Oceanografia Fluminense:
              </p>
              <p className="mt-0.5 text-salt-100">{activeMonthData.oceanography}</p>
            </div>

            <div>
              <p className="font-semibold text-flare-red">
                <ShieldAlert className="mr-1 inline h-3.5 w-3.5" />
                Alertas Legais de Defeso & Proibições (RJ):
              </p>
              <ul className="mt-1 ml-4 list-disc space-y-0.5 text-salt-100">
                {activeMonthData.defesos.map((d) => (
                  <li key={d}>{d}</li>
                ))}
              </ul>
            </div>

            <div className="border-t border-abyss-800 pt-2.5">
              <p className="font-semibold text-brass-gold">
                <CheckCircle2 className="mr-1 inline h-3.5 w-3.5" />
                Pautas Recomendadas de Alto Desempenho:
              </p>
              <ul className="mt-1 ml-4 list-disc space-y-0.5 text-salt-100">
                {activeMonthData.priority_pautas.map((p) => (
                  <li key={p}>{p}</li>
                ))}
              </ul>
            </div>
          </div>
        </SectionCard>

        <SectionCard
          title="Playbook de 10 Dias — Cobertura de Torneios ICRJ"
          subtitle="Roteiro operacional padrão D-7 a D+3 (do barco ao feed e Flickr)"
          className="lg:col-span-2"
        >
          <div className="space-y-2.5">
            {seasonal_radar.tournament_10d_playbook.map((step) => (
              <div
                key={step.phase}
                className="rounded-lg border border-abyss-800 bg-abyss-950 p-3 text-xs"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="rounded bg-sonar-cyan/15 px-2 py-0.5 font-mono text-[11px] font-bold text-sonar-cyan">
                    {step.phase}
                  </span>
                  <span className="font-semibold text-brass-gold">{step.title}</span>
                </div>
                <p className="mt-1.5 text-[11px] font-medium text-salt-100">{step.format}</p>
                <p className="mt-0.5 text-[11px] text-salt-400">{step.goal}</p>
              </div>
            ))}
          </div>
        </SectionCard>
      </div>
    </div>
  );
}
