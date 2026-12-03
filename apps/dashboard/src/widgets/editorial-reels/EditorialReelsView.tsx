"use client";

import { useMemo } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  ReferenceLine,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
  ZAxis,
} from "recharts";
import { Award, Clock, ExternalLink, Flame, FlaskConical, Scissors, Sparkles } from "lucide-react";

import type { EditorialResponse, MediaItem } from "@/entities/media/types";
import {
  formatDateShort,
  formatInt,
  formatModality,
  formatMultiplier,
  formatPct,
  formatPillar,
  formatSecondsFromMs,
} from "@/shared/lib/format";
import {
  CHART_AXIS_STROKE,
  CHART_BAR_CURSOR,
  CHART_GRID_STROKE,
  CHART_LEGEND_STYLE,
  CHART_LINE_CURSOR,
  CHART_TOOLTIP_ITEM_STYLE,
  CHART_TOOLTIP_LABEL_STYLE,
  CHART_TOOLTIP_STYLE,
} from "@/shared/ui/chartTheme";
import { ChartTooltipCard } from "@/shared/ui/ChartTooltipCard";
import { KpiCard } from "@/shared/ui/KpiCard";
import { SectionCard } from "@/shared/ui/SectionCard";

interface EditorialReelsViewProps {
  data: EditorialResponse;
}

function ReelsRankingList({
  items,
  variant,
}: {
  items: MediaItem[];
  variant: "best" | "worst";
}) {
  const skipClass =
    variant === "best"
      ? "bg-kelp-green/15 text-kelp-green"
      : "bg-flare-red/15 text-flare-red";
  const watchClass =
    variant === "best"
      ? "bg-sonar-cyan/15 text-sonar-cyan"
      : "bg-abyss-800 text-salt-400";

  return (
    <div className="space-y-2">
      {items.map((r) => (
        <div
          key={r.ig_media_id}
          className="flex items-center justify-between gap-3 rounded-lg border border-abyss-800 bg-abyss-950 px-3 py-2 text-xs"
        >
          <div className="min-w-0 flex-1">
            <p className="truncate font-medium text-salt-100">
              {r.caption_preview || r.ig_media_id}
            </p>
            <p className="text-[11px] text-salt-400">
              {formatDateShort(r.published_at_brt)} · {formatModality(r.fishing_modality)} ·{" "}
              {formatInt(r.views)} views
            </p>
          </div>
          <div className="tabular-nums flex shrink-0 items-center gap-2">
            <span className={`rounded px-2 py-0.5 font-semibold ${skipClass}`}>
              Skip {formatPct(r.reels_skip_rate, 1)}
            </span>
            <span className={`rounded px-2 py-0.5 ${watchClass}`}>
              {formatSecondsFromMs(r.reels_avg_watch_time_ms)}
            </span>
          </div>
        </div>
      ))}
    </div>
  );
}

export function EditorialReelsView({ data }: EditorialReelsViewProps) {
  const {
    maturity_summary,
    pillars_vs_target,
    modalities,
    formats,
    format_breakout_analysis,
    carousel_depth_analysis,
    caption_engagement_signals,
    collab_comparison,
    statistical_validation,
    reels_summary,
    reel_quadrants_summary,
    q2_reedit_queue,
    reels,
  } = data;

  const mw = statistical_validation.collab_mann_whitney;
  const reg = statistical_validation.confounder_regression;

  const skipTone =
    (reels_summary.median_skip_rate ?? 100) < 50
      ? "green"
      : (reels_summary.median_skip_rate ?? 100) < 60
        ? "cyan"
        : "red";

  const watchTone = (reels_summary.median_watch_sec ?? 0) > 8.5 ? "green" : "red";

  const pillarChartData = useMemo(
    () =>
      pillars_vs_target.map((p) => ({
        label: formatPillar(p.pillar),
        real_share_pct: p.real_share_pct,
        target_share_pct: p.target_share_pct,
        delta_share_pct: p.delta_share_pct,
      })),
    [pillars_vs_target]
  );

  const reelsScatterData = useMemo(
    () =>
      reels.map((r) => ({
        id: r.ig_media_id,
        caption: r.caption_preview || r.ig_media_id,
        published: formatDateShort(r.published_at_brt),
        skip_rate: r.reels_skip_rate ?? 0,
        watch_sec: r.avg_watch_sec ?? 0,
        views: r.views ?? 0,
        replay: r.replay_ratio ?? 1,
        modality: formatModality(r.fishing_modality),
        quadrantCode: r.quadrant?.code ?? "",
        quadrantLabel: r.quadrant?.label ?? "—",
      })),
    [reels]
  );

  const maxSkipDomain = useMemo(() => {
    const maxSkip = reelsScatterData.reduce((acc, r) => Math.max(acc, r.skip_rate), 75);
    return Math.ceil(Math.max(82, maxSkip + 5) / 5) * 5;
  }, [reelsScatterData]);

  const topReels = useMemo(
    () =>
      [...reels]
        .sort((a, b) => (a.reels_skip_rate ?? 100) - (b.reels_skip_rate ?? 100))
        .slice(0, 5),
    [reels]
  );

  const worstReels = useMemo(
    () =>
      [...reels]
        .sort((a, b) => (b.reels_skip_rate ?? 0) - (a.reels_skip_rate ?? 0))
        .slice(0, 5),
    [reels]
  );

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard
          label="Skip Rate Mediano (Reels)"
          value={formatPct(reels_summary.median_skip_rate, 2)}
          badge={`Últ. 10: ${formatPct(reels_summary.last10_median_skip_rate, 1)}`}
          subtitle={`Mercado 1K–5K: 65,5% · Elite (<50%): ${formatPct(reels_summary.pct_elite_50, 1)}`}
          tone={skipTone}
          icon={<Flame className="h-4 w-4" />}
        />
        <KpiCard
          label="Watch Time & Replay"
          value={formatSecondsFromMs(reels_summary.median_watch_time_ms)}
          badge={`Replay ${formatMultiplier(reels_summary.median_replay_ratio)}`}
          subtitle={`${formatPct(reels_summary.pct_watch_above_8_5s, 1)} acima da meta de 8,5s`}
          tone={watchTone}
          icon={<Clock className="h-4 w-4" />}
        />
        <KpiCard
          label="Views Extras (Boost + Crosspost FB)"
          value={`+${formatInt(reels_summary.paid_or_cross_views_total)}`}
          badge={`${reels_summary.posts_with_extra_views} Reels`}
          subtitle="Delta total_views − views (agrega impulsionamento e Facebook crosspost)"
          tone="cyan"
          icon={<Sparkles className="h-4 w-4" />}
        />
        <KpiCard
          label="Multiplicador Collab vs. Solo"
          value={formatMultiplier(collab_comparison.multiplier_public_eng)}
          badge={`${collab_comparison.collab.posts} collabs`}
          subtitle={`Mediana ${formatInt(collab_comparison.collab.med_public_eng)} vs. ${formatInt(collab_comparison.solo.med_public_eng)} interações`}
          tone="gold"
          icon={<Award className="h-4 w-4" />}
        />
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <SectionCard
          title="Mix Real vs. Meta Estratégica dos 5 Pilares"
          subtitle="Benchmark editorial @pesca.icrj: 30% / 25% / 20% / 15% / 10%"
        >
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={pillarChartData}
                layout="vertical"
                margin={{ top: 6, right: 16, left: 10, bottom: 0 }}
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
                  dataKey="label"
                  width={145}
                  stroke={CHART_AXIS_STROKE}
                  tick={{ fontSize: 11 }}
                />
                <Tooltip
                  cursor={CHART_BAR_CURSOR}
                  contentStyle={CHART_TOOLTIP_STYLE}
                  labelStyle={CHART_TOOLTIP_LABEL_STYLE}
                  itemStyle={CHART_TOOLTIP_ITEM_STYLE}
                />
                <Legend wrapperStyle={CHART_LEGEND_STYLE} />
                <Bar
                  dataKey="real_share_pct"
                  name="Real (%)"
                  fill="var(--color-sonar-cyan)"
                  radius={[0, 4, 4, 0]}
                />
                <Bar
                  dataKey="target_share_pct"
                  name="Meta (%)"
                  fill="var(--color-brass-gold)"
                  radius={[0, 4, 4, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </SectionCard>

        <SectionCard
          title="Dispersão de Reels: Skip Rate (%) × Watch Time (s)"
          subtitle="Cortes 2026: Elite 50% (verde), Meta 60% (vermelho), 1K–5K 65,5% e Watch Time 8,5s"
        >
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <ScatterChart margin={{ top: 22, right: 20, left: 0, bottom: 8 }}>
                <CartesianGrid strokeDasharray="3 3" stroke={CHART_GRID_STROKE} />
                <XAxis
                  type="number"
                  dataKey="skip_rate"
                  name="Skip Rate"
                  unit="%"
                  domain={[0, maxSkipDomain]}
                  stroke={CHART_AXIS_STROKE}
                  tick={{ fontSize: 11 }}
                />
                <YAxis
                  type="number"
                  dataKey="watch_sec"
                  name="Watch Time"
                  unit="s"
                  stroke={CHART_AXIS_STROKE}
                  tick={{ fontSize: 11 }}
                />
                <ZAxis type="number" dataKey="views" range={[50, 360]} name="Views" />
                <ReferenceLine
                  x={50}
                  stroke="var(--color-kelp-green)"
                  strokeDasharray="3 3"
                  label={{
                    value: "Elite 50%",
                    position: "top",
                    fill: "var(--color-kelp-green)",
                    fontSize: 10,
                  }}
                />
                <ReferenceLine
                  x={60}
                  stroke="var(--color-flare-red)"
                  strokeDasharray="4 4"
                  label={{
                    value: "Meta 60%",
                    position: "top",
                    fill: "var(--color-flare-red)",
                    fontSize: 10,
                  }}
                />
                <ReferenceLine
                  x={65.5}
                  stroke={CHART_AXIS_STROKE}
                  strokeDasharray="2 2"
                  label={{
                    value: "1K–5K",
                    position: "insideBottomRight",
                    fill: CHART_AXIS_STROKE,
                    fontSize: 9,
                  }}
                />
                <ReferenceLine
                  y={8.5}
                  stroke="var(--color-brass-gold)"
                  strokeDasharray="4 4"
                  label={{
                    value: "Meta 8,5s",
                    position: "insideTopLeft",
                    fill: "var(--color-brass-gold)",
                    fontSize: 10,
                  }}
                />
                <Tooltip
                  cursor={CHART_LINE_CURSOR}
                  content={({ active, payload }) => {
                    const pt = payload?.[0]?.payload as (typeof reelsScatterData)[number] | undefined;
                    if (!active || !pt) return null;
                    const badgeClass =
                      pt.quadrantCode === "Q1_VENCEDOR"
                        ? "border-kelp-green/40 bg-kelp-green/15 text-kelp-green"
                        : pt.quadrantCode === "Q2_MIOLO_FORTE_GANCHO_FRACO"
                          ? "border-sonar-cyan/40 bg-sonar-cyan/15 text-sonar-cyan"
                          : pt.quadrantCode === "Q3_ISCO_SEM_ENTREGA"
                            ? "border-brass-gold/40 bg-brass-gold/15 text-brass-gold"
                            : "border-flare-red/40 bg-flare-red/15 text-flare-red";
                    return (
                      <ChartTooltipCard
                        title={pt.caption.length > 52 ? `${pt.caption.slice(0, 52)}…` : pt.caption}
                        subtitle={`${pt.published} · ${pt.modality}`}
                        badge={pt.quadrantLabel.split("·")[0]?.trim()}
                        badgeClassName={badgeClass}
                        rows={[
                          {
                            label: "Skip Rate (0–3s)",
                            value: formatPct(pt.skip_rate, 1),
                            valueClassName:
                              pt.skip_rate < 50
                                ? "text-kelp-green"
                                : pt.skip_rate < 60
                                  ? "text-sonar-cyan"
                                  : "text-flare-red",
                          },
                          {
                            label: "Watch Time",
                            value: `${pt.watch_sec.toFixed(2)}s`,
                            valueClassName:
                              pt.watch_sec >= 8.5 ? "text-kelp-green" : "text-brass-gold",
                          },
                          {
                            label: "Views",
                            value: formatInt(pt.views),
                            valueClassName: "text-salt-100",
                          },
                          {
                            label: "Replay Ratio",
                            value: formatMultiplier(pt.replay),
                            valueClassName: "text-sonar-cyan",
                          },
                        ]}
                      />
                    );
                  }}
                />
                <Scatter name="Reels" data={reelsScatterData} fill="var(--color-sonar-cyan)">
                  {reelsScatterData.map((entry) => {
                    const color =
                      entry.quadrantCode === "Q1_VENCEDOR"
                        ? "var(--color-kelp-green)"
                        : entry.quadrantCode === "Q2_MIOLO_FORTE_GANCHO_FRACO"
                          ? "var(--color-sonar-cyan)"
                          : entry.quadrantCode === "Q3_ISCO_SEM_ENTREGA"
                            ? "var(--color-brass-gold)"
                            : "var(--color-flare-red)";
                    return <Cell key={entry.id} fill={color} fillOpacity={0.85} />;
                  })}
                </Scatter>
              </ScatterChart>
            </ResponsiveContainer>
          </div>
        </SectionCard>
      </div>

      {/* Matriz de 4 Quadrantes de Reels + Validação Estatística (Mann-Whitney & Confounders) */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <SectionCard
          title="Matriz de 4 Quadrantes — Ação Cirúrgica em Reels"
          subtitle={`Reels maduros D+2+ (n=${reels_summary.count}; IQR Skip ${formatPct(reels_summary.q1_skip_rate, 1)}–${formatPct(reels_summary.q3_skip_rate, 1)})`}
        >
          <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
            {reel_quadrants_summary.map((q) => {
              const toneClass =
                q.code === "Q1_VENCEDOR"
                  ? "border-kelp-green/40 bg-kelp-green/10 text-kelp-green"
                  : q.code === "Q2_MIOLO_FORTE_GANCHO_FRACO"
                    ? "border-sonar-cyan/40 bg-sonar-cyan/10 text-sonar-cyan"
                    : q.code === "Q3_ISCO_SEM_ENTREGA"
                      ? "border-brass-gold/40 bg-brass-gold/10 text-brass-gold"
                      : "border-flare-red/40 bg-flare-red/10 text-flare-red";
              return (
                <div
                  key={q.code}
                  className="rounded-lg border border-abyss-800 bg-abyss-950 p-3 text-xs"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className={`rounded border px-1.5 py-0.5 text-[10px] font-bold ${toneClass}`}>
                      {q.label}
                    </span>
                    <span className="tabular-nums font-bold text-salt-100">
                      {q.count} ({formatPct(q.share_pct, 1)})
                    </span>
                  </div>
                  <p className="mt-1.5 text-[11px] leading-relaxed text-salt-400">{q.action}</p>
                </div>
              );
            })}
          </div>
        </SectionCard>

        <SectionCard
          title="Validação Estatística & Controle de Confounders"
          subtitle={`Filtro de maturação D+2+ (${maturity_summary.mature_posts}/${maturity_summary.total_posts} maduros) · Mann-Whitney + Regressão Quantílica`}
          action={
            <span className="tabular-nums inline-flex items-center gap-1 rounded border border-sonar-cyan/30 bg-sonar-cyan/10 px-2 py-0.5 text-[11px] text-sonar-cyan">
              <FlaskConical className="h-3 w-3" />
              MW p={mw.p_value !== null ? mw.p_value.toFixed(3) : "—"}
            </span>
          }
        >
          <div className="space-y-3 text-xs">
            <div className="rounded-lg border border-abyss-800 bg-abyss-950 p-2.5 text-[11px] text-salt-400 tabular-nums">
              <strong className="text-salt-100">Mann-Whitney Collab vs. Solo:</strong> razão{" "}
              <strong className="text-brass-gold">{mw.ratio ?? "—"}x</strong> (IC 95% Bootstrap:{" "}
              {mw.ci95_ratio_low ?? "—"}x–{mw.ci95_ratio_high ?? "—"}x ·{" "}
              <code className="text-sonar-cyan">p={mw.p_value ?? "—"}</code>). Controlando por
              formato e pilar na regressão quantílica (mediana):
            </div>
            {reg.valid ? (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-abyss-800 text-[10px] uppercase tracking-wider text-salt-400">
                      <th className="py-1.5 pr-2">Fator Controlado</th>
                      <th className="px-2 py-1.5 text-right">Lift Mediana (q50)</th>
                      <th className="px-2 py-1.5 text-right">p-valor (q50)</th>
                      <th className="pl-2 py-1.5 text-right">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-abyss-800/60 tabular-nums">
                    {reg.factors.map((f) => (
                      <tr key={f.key}>
                        <td className="py-2 pr-2 font-medium text-salt-100">{f.label}</td>
                        <td className="px-2 py-2 text-right font-semibold text-sonar-cyan">
                          {f.q50_net_lift_pct >= 0 ? "+" : ""}
                          {f.q50_net_lift_pct}% ({f.q50_multiplier}x)
                        </td>
                        <td className="px-2 py-2 text-right text-salt-400">
                          {f.q50_p_value.toFixed(4)}
                        </td>
                        <td className="pl-2 py-2 text-right">
                          {f.q50_p_value < 0.05 ? (
                            <span className="rounded bg-kelp-green/15 px-1.5 py-0.5 text-[10px] font-semibold text-kelp-green">
                              Significativo
                            </span>
                          ) : (
                            <span className="rounded bg-abyss-800 px-1.5 py-0.5 text-[10px] text-salt-400">
                              Não signif.
                            </span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : null}
          </div>
        </SectionCard>
      </div>

      {/* Tabelas com Duplo Denominador + Empirical Bayes + Evidência Amostral */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <SectionCard
          title="Matriz de Medianas por Pilar (Empirical Bayes + IQR)"
          subtitle="Posts maduros D+2+; categorias com n < 5 marcadas como sinal exploratório"
        >
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-abyss-800 text-[11px] uppercase tracking-wider text-salt-400">
                  <th className="py-2 pr-2">Pilar</th>
                  <th className="px-2 py-2 text-right">n (D+2+)</th>
                  <th className="px-2 py-2 text-right">ER/Reach</th>
                  <th className="px-2 py-2 text-right">ER EB</th>
                  <th className="px-2 py-2 text-right">IQR</th>
                  <th className="pl-2 py-2 text-right">ER/Seg.</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-abyss-800/60 tabular-nums">
                {pillars_vs_target.map((p) => (
                  <tr key={p.pillar} className="hover:bg-abyss-950/60">
                    <td className="py-2.5 pr-2 font-medium text-salt-100">
                      <span>{formatPillar(p.pillar)}</span>
                      {p.own_posts < 5 ? (
                        <span className="ml-1.5 rounded bg-brass-gold/15 px-1.5 py-0.5 text-[9px] font-semibold text-brass-gold">
                          Exploratório
                        </span>
                      ) : null}
                    </td>
                    <td className="px-2 py-2.5 text-right text-salt-400">{p.own_posts}</td>
                    <td className="px-2 py-2.5 text-right font-semibold text-kelp-green">
                      {formatPct(p.med_er_reach_pct, 2)}
                    </td>
                    <td className="px-2 py-2.5 text-right font-semibold text-sonar-cyan">
                      {formatPct(p.eb_er_reach_pct, 2)}
                    </td>
                    <td className="whitespace-nowrap px-2 py-2.5 text-right text-[11px] text-salt-400">
                      {p.q1_er_reach_pct !== null && p.q3_er_reach_pct !== null
                        ? `${p.q1_er_reach_pct}–${p.q3_er_reach_pct}%`
                        : "—"}
                    </td>
                    <td className="pl-2 py-2.5 text-right font-semibold text-salt-100">
                      {formatPct(p.med_er_follower_pct, 2)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </SectionCard>

        <SectionCard
          title="Modalidades ICRJ (Empirical Bayes) & Formatos"
          subtitle="Ranking regularizado por Empirical Bayes Shrinkage para proteger contra subamostragem"
        >
          <div className="space-y-4">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-abyss-800 text-[11px] uppercase tracking-wider text-salt-400">
                    <th className="py-2 pr-2">Modalidade</th>
                    <th className="px-2 py-2 text-right">n</th>
                    <th className="px-2 py-2 text-right">Reach Med.</th>
                    <th className="px-2 py-2 text-right">ER/Reach</th>
                    <th className="pl-2 py-2 text-right">ER EB</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-abyss-800/60 tabular-nums">
                  {modalities.map((m) => (
                    <tr key={m.fishing_modality} className="hover:bg-abyss-950/60">
                      <td className="py-2 pr-2 font-medium text-salt-100">
                        {formatModality(m.fishing_modality)}
                        {m.own_posts < 5 ? (
                          <span className="ml-1.5 rounded bg-brass-gold/15 px-1.5 py-0.5 text-[9px] font-semibold text-brass-gold">
                            n&lt;5
                          </span>
                        ) : null}
                      </td>
                      <td className="px-2 py-2 text-right text-salt-400">{m.own_posts}</td>
                      <td className="px-2 py-2 text-right">{formatInt(m.med_reach)}</td>
                      <td className="px-2 py-2 text-right font-semibold text-kelp-green">
                        {formatPct(m.med_er_reach_pct, 2)}
                      </td>
                      <td className="pl-2 py-2 text-right font-semibold text-sonar-cyan">
                        {formatPct(m.eb_er_reach_pct, 2)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="grid grid-cols-1 gap-2 border-t border-abyss-800 pt-3 sm:grid-cols-3">
              {formats.slice(0, 3).map((fmt) => (
                <div
                  key={fmt.format_key}
                  className="rounded-lg border border-abyss-800 bg-abyss-950 p-2.5 text-xs"
                >
                  <p className="truncate font-semibold text-salt-100">{fmt.format_key}</p>
                  <p className="tabular-nums mt-1 text-[11px] text-salt-400">
                    {fmt.own_posts} maduros · Save{" "}
                    <strong className="text-brass-gold">
                      {formatPct(fmt.med_save_rate_pct, 2)}
                    </strong>{" "}
                    · ER{" "}
                    <strong className="text-sonar-cyan">
                      {formatPct(fmt.med_er_reach_pct, 2)}
                    </strong>
                  </p>
                </div>
              ))}
            </div>
          </div>
        </SectionCard>
      </div>

      {/* Fila Cirúrgica Q2 — Reeditar apenas os 3s iniciais + Trial Reel */}
      {q2_reedit_queue.length > 0 ? (
        <SectionCard
          title={`Fila Cirúrgica Q2 — Reeditar 3s Iniciais & Testar em Trial Reel (${q2_reedit_queue.length} Reels)`}
          subtitle="Reels com miolo forte (Watch Time >= 8,5s) mas gancho fraco (Skip >= 60%): maior ROI de reedição sem novas filmagens"
          action={
            <span className="inline-flex items-center gap-1 rounded border border-sonar-cyan/40 bg-sonar-cyan/10 px-2 py-0.5 text-[11px] font-semibold text-sonar-cyan">
              <Scissors className="h-3 w-3" /> Mover payoff p/ frame 0
            </span>
          }
        >
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-abyss-800 text-[11px] uppercase tracking-wider text-salt-400">
                  <th className="py-2 pr-2">Data</th>
                  <th className="px-2 py-2">Modalidade</th>
                  <th className="px-2 py-2">Legenda</th>
                  <th className="px-2 py-2 text-right">Skip 3s</th>
                  <th className="px-2 py-2 text-right">Watch Time</th>
                  <th className="px-2 py-2 text-right">Replay</th>
                  <th className="pl-2 py-2 text-right">Post</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-abyss-800/60 tabular-nums">
                {q2_reedit_queue.slice(0, 8).map((r) => (
                  <tr key={r.ig_media_id} className="hover:bg-abyss-950/60">
                    <td className="whitespace-nowrap py-2 pr-2 text-salt-400">
                      {formatDateShort(r.published_at_brt)}
                    </td>
                    <td className="whitespace-nowrap px-2 py-2 text-salt-100">
                      {formatModality(r.fishing_modality)}
                    </td>
                    <td className="max-w-[260px] truncate px-2 py-2 text-salt-100">
                      {r.caption_preview || r.ig_media_id}
                    </td>
                    <td className="px-2 py-2 text-right font-semibold text-flare-red">
                      {formatPct(r.reels_skip_rate, 1)}
                    </td>
                    <td className="px-2 py-2 text-right font-semibold text-kelp-green">
                      {formatSecondsFromMs(r.reels_avg_watch_time_ms)}
                    </td>
                    <td className="px-2 py-2 text-right text-sonar-cyan">
                      {formatMultiplier(r.replay_ratio)}
                    </td>
                    <td className="pl-2 py-2 text-right">
                      {r.permalink ? (
                        <a
                          href={r.permalink}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex text-sonar-cyan hover:underline"
                        >
                          <ExternalLink className="h-3.5 w-3.5" />
                        </a>
                      ) : (
                        "—"
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </SectionCard>
      ) : null}

      {/* Breakout 2026 (2× Mediana), Profundidade de Carrosséis (até 20 slides) & Sinais de Legenda */}
      {format_breakout_analysis && carousel_depth_analysis && caption_engagement_signals ? (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          <SectionCard
            title="Breakout por Formato (≥ 2× Mediana)"
            subtitle={`Piso breakout: ${formatInt(format_breakout_analysis.breakout_threshold_reach)} reach · Porte ${format_breakout_analysis.account_tier}`}
          >
            <div className="space-y-2.5 tabular-nums text-xs">
              {format_breakout_analysis.formats.map((f) => (
                <div
                  key={f.format_key}
                  className="rounded-lg border border-abyss-800 bg-abyss-950 p-3"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-salt-100">
                      {f.label} <span className="text-salt-400">({f.n_posts})</span>
                    </span>
                    <span className="rounded bg-sonar-cyan/15 px-1.5 py-0.5 text-[11px] font-bold text-sonar-cyan">
                      Breakout {formatPct(f.breakout_rate_pct, 1)}
                    </span>
                  </div>
                  <div className="mt-1.5 flex items-center justify-between text-[11px] text-salt-400">
                    <span>
                      Alcance/Base:{" "}
                      <strong className="text-kelp-green">
                        {formatPct(f.reach_rate_of_followers_pct, 1)}
                      </strong>{" "}
                      (ref. {formatPct(f.benchmark_reach_rate_pct, 1)})
                    </span>
                    <span>Save {formatPct(f.med_save_rate_pct, 2)}</span>
                  </div>
                </div>
              ))}
            </div>
          </SectionCard>

          <SectionCard
            title="Profundidade de Carrosséis (Limite 20 Slides)"
            subtitle="Estudo Eden (655k carrosséis 2026): 11–20 slides elevam breakout a 32,2% (só 16,7% usam)"
          >
            <div className="space-y-2.5 tabular-nums text-xs">
              {carousel_depth_analysis.map((band) => (
                <div
                  key={band.band}
                  className="rounded-lg border border-abyss-800 bg-abyss-950 p-3"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-salt-100">{band.band}</span>
                    <span className="text-[11px] text-salt-400">{band.n_posts} posts</span>
                  </div>
                  {band.n_posts > 0 ? (
                    <div className="mt-1.5 flex items-center justify-between text-[11px] text-salt-400">
                      <span>Reach {formatInt(band.med_reach)}</span>
                      <span>
                        Save{" "}
                        <strong className="text-brass-gold">
                          {formatPct(band.med_save_rate_pct, 2)}
                        </strong>
                      </span>
                      <span>
                        Breakout{" "}
                        <strong className="text-sonar-cyan">
                          {formatPct(band.breakout_rate_pct, 1)}
                        </strong>
                      </span>
                    </div>
                  ) : (
                    <p className="mt-1 text-[11px] text-brass-gold">
                      Oportunidade inexplorada — testar guias de 11–20 slides!
                    </p>
                  )}
                </div>
              ))}
            </div>
          </SectionCard>

          <SectionCard
            title="Sinais de Legenda 2026 (Conversa & SEO)"
            subtitle="Metricool 2026: perguntas +37% comentários · Legendas ≥400 chars ampliam indexação Google"
          >
            <div className="space-y-2.5 tabular-nums text-xs">
              <div className="rounded-lg border border-abyss-800 bg-abyss-950 p-3">
                <p className="text-[11px] text-salt-400">Pergunta / Convite à Conversa</p>
                <div className="mt-1 flex items-baseline justify-between">
                  <span className="font-semibold text-salt-100">
                    {formatInt(caption_engagement_signals.med_comments_with_prompt)} vs.{" "}
                    {formatInt(caption_engagement_signals.med_comments_without_prompt)} coment.
                  </span>
                  <span className="rounded bg-kelp-green/15 px-1.5 py-0.5 text-[11px] font-bold text-kelp-green">
                    {formatMultiplier(caption_engagement_signals.prompt_comment_multiplier)}
                  </span>
                </div>
                <p className="mt-1 text-[10px] text-salt-400">
                  {caption_engagement_signals.with_prompt_count} posts c/ pergunta vs.{" "}
                  {caption_engagement_signals.without_prompt_count} sem pergunta
                </p>
              </div>

              <div className="rounded-lg border border-abyss-800 bg-abyss-950 p-3">
                <p className="text-[11px] text-salt-400">Legendas Profundas (≥ 400 chars)</p>
                <div className="mt-1 flex items-baseline justify-between">
                  <span className="font-semibold text-sonar-cyan">
                    {caption_engagement_signals.deep_caption_400_plus_count} posts
                  </span>
                  <span className="text-[11px] text-salt-400">
                    Reach {formatInt(caption_engagement_signals.deep_caption_med_reach)} vs.{" "}
                    {formatInt(caption_engagement_signals.short_caption_med_reach)} (curtas)
                  </span>
                </div>
              </div>

              <div className="rounded-lg border border-abyss-800 bg-abyss-950 p-3">
                <div className="flex items-center justify-between">
                  <span className="text-[11px] text-salt-400">
                    Posts c/ Hashtags Genéricas (#reels/#explore)
                  </span>
                  <span
                    className={`font-bold ${
                      caption_engagement_signals.generic_hashtags_posts_count > 0
                        ? "text-brass-gold"
                        : "text-kelp-green"
                    }`}
                  >
                    {caption_engagement_signals.generic_hashtags_posts_count}
                  </span>
                </div>
              </div>
            </div>
          </SectionCard>
        </div>
      ) : null}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <SectionCard
          title="Top 5 Reels de Maior Retenção (Menor Skip Rate)"
          subtitle="Referências comprovadas de abertura nos 3 primeiros segundos"
        >
          <ReelsRankingList items={topReels} variant="best" />
        </SectionCard>

        <SectionCard
          title="5 Piores Ganchos (Maior Skip Rate)"
          subtitle="Reels com abandono > 60% que devem ser retestados via Trial Reels"
        >
          <ReelsRankingList items={worstReels} variant="worst" />
        </SectionCard>
      </div>
    </div>
  );
}
