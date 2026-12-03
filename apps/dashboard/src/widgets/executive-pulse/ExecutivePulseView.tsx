"use client";

import { useMemo, useState } from "react";
import {
  Area,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ComposedChart,
  Legend,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  Activity,
  Clock,
  Compass,
  ExternalLink,
  Radar,
  TrendingUp,
  Users,
} from "lucide-react";

import type { OverviewResponse } from "@/entities/account/types";
import {
  formatDateShort,
  formatInt,
  formatPct,
  formatSignedInt,
  formatSignedPct,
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

interface ExecutivePulseViewProps {
  data: OverviewResponse;
}

const GENDER_LABELS: Record<string, string> = {
  M: "Masculino",
  F: "Feminino",
  U: "Não informado",
};

export function ExecutivePulseView({ data }: ExecutivePulseViewProps) {
  const {
    account,
    summary_90d: s90,
    surface_breakdown: sb,
    snapshots,
    daily_series,
    anomalies,
    online_hours,
    demographics,
    engaged_demographics,
  } = data;

  const [demoMode, setDemoMode] = useState<"followers" | "engaged">("followers");
  const hasEngagedDemo =
    engaged_demographics.age.length > 0 || engaged_demographics.top_cities.length > 0;
  const activeDemo =
    demoMode === "engaged" && hasEngagedDemo ? engaged_demographics : demographics;

  const dailyChartData = useMemo(
    () =>
      daily_series.map((d, idx, arr) => {
        const slice = arr.slice(Math.max(0, idx - 6), idx + 1);
        const ma7 = Math.round(slice.reduce((acc, item) => acc + item.reach, 0) / slice.length);
        return {
          date: formatDateShort(d.full_date),
          reach: d.reach,
          ma7,
          stl_expected_reach: d.stl_expected_reach ?? null,
          modified_z_score: d.modified_z_score ?? null,
          anomaly_type: d.anomaly_type ?? "normal",
        };
      }),
    [daily_series]
  );

  const chartSnapshots = useMemo(
    () =>
      snapshots.map((item) => ({
        ...item,
        periodo: formatDateShort(item.full_date),
      })),
    [snapshots]
  );

  const surfaceData = useMemo(
    () => [
      { name: "Stories", views: sb.views_story, reach: sb.reach_story },
      { name: "Reels", views: sb.views_reels, reach: sb.reach_reels },
      { name: "Carrossel", views: sb.views_carousel, reach: sb.reach_carousel },
      { name: "Post Único", views: sb.views_post, reach: sb.reach_post },
    ],
    [sb]
  );
  const totalSurfViews = surfaceData.reduce((acc, s) => acc + s.views, 0) || 1;
  const storySharePct = (sb.views_story / totalSurfViews) * 100;

  const topCities = useMemo(
    () =>
      activeDemo.top_cities.map((c) => ({
        ...c,
        shortLabel: c.label.split(",")[0] ?? c.label,
      })),
    [activeDemo.top_cities]
  );

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard
          label="Seguidores & Ritmo Anual"
          value={formatInt(account?.followers_count)}
          badge={`${formatSignedPct(s90.annualized_growth_pct, 1)} a.a.`}
          subtitle={`${formatSignedInt(s90.total_delta_followers)} líquidos em 90d (meta 1K–5K: +22% a.a.)`}
          tone="green"
          icon={<Users className="h-4 w-4" />}
        />
        <KpiCard
          label="Alcance Diário Mediano & Views"
          value={`${formatInt(s90.median_daily_reach)}/dia`}
          badge={`${formatInt(s90.total_views)} views`}
          subtitle={`Soma 3×30d (não aditivo): ${formatInt(s90.total_reach)} · ${formatPct(storySharePct, 1)} Stories`}
          tone="cyan"
          icon={<Radar className="h-4 w-4" />}
        />
        <KpiCard
          label="Horário Nobre & Não-Seguidores"
          value={s90.peak_online_hour_brt ?? "20h"}
          badge={`~${formatInt(s90.peak_online_followers)} online`}
          subtitle={`${formatPct(s90.non_follower_share_pct, 1)} do alcance total vem de não-seguidores`}
          tone="gold"
          icon={<Clock className="h-4 w-4" />}
        />
        <KpiCard
          label="Cliques na Bio (90d)"
          value={formatInt(s90.total_bio_taps)}
          badge={
            !account?.website
              ? "Sem site"
              : account.website.startsWith("https://")
                ? "HTTPS OK"
                : "HTTP sem SSL"
          }
          subtitle={
            s90.total_bio_taps === 0
              ? "Gargalo nº 1: zero cliques na bio — ver Auditoria SEO e Comment-to-DM"
              : "Taxa de conversão da bio sobre alcance"
          }
          tone={s90.total_bio_taps === 0 ? "red" : "green"}
          icon={<ExternalLink className="h-4 w-4" />}
        />
      </div>

      {/* Linha 1: Série Diária Real (91d) + Seguidores Online por Hora BRT */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-5">
        <SectionCard
          title={`Série Diária Real de Alcance (${dailyChartData.length} dias)`}
          subtitle="Alcance diário + média móvel 7d + detecção STL & Modified Z-Score (MAD |M| > 3,5)"
          action={
            <span className="tabular-nums inline-flex items-center gap-1.5 rounded-md border border-abyss-800 bg-abyss-950 px-2.5 py-1 text-[11px] text-salt-400">
              <Activity className="h-3.5 w-3.5 text-brass-gold" />
              <strong className="text-brass-gold">{anomalies.spikes_count}</strong> picos ·{" "}
              <strong className="text-flare-red">{anomalies.drops_count}</strong> quedas STL
            </span>
          }
          className="lg:col-span-3"
        >
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={dailyChartData} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
                <defs>
                  <linearGradient id="reachGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="var(--color-sonar-cyan)" stopOpacity={0.38} />
                    <stop offset="95%" stopColor="var(--color-sonar-cyan)" stopOpacity={0.02} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke={CHART_GRID_STROKE} />
                <XAxis
                  dataKey="date"
                  stroke={CHART_AXIS_STROKE}
                  tick={{ fontSize: 10 }}
                  minTickGap={22}
                />
                <YAxis stroke={CHART_AXIS_STROKE} tick={{ fontSize: 11 }} />
                <Tooltip
                  cursor={CHART_LINE_CURSOR}
                  content={({ active, payload }) => {
                    const pt = payload?.[0]?.payload as (typeof dailyChartData)[number] | undefined;
                    if (!active || !pt) return null;
                    const badge =
                      pt.anomaly_type === "spike"
                        ? `▲ Pico (M=${pt.modified_z_score})`
                        : pt.anomaly_type === "drop"
                          ? `▼ Queda (M=${pt.modified_z_score})`
                          : undefined;
                    return (
                      <ChartTooltipCard
                        title={`Dia ${pt.date}`}
                        badge={badge}
                        badgeClassName={
                          pt.anomaly_type === "spike"
                            ? "border-brass-gold/40 bg-brass-gold/15 text-brass-gold"
                            : "border-flare-red/40 bg-flare-red/15 text-flare-red"
                        }
                        rows={[
                          {
                            label: "Reach Diário",
                            value: formatInt(pt.reach),
                            valueClassName: "text-sonar-cyan",
                          },
                          {
                            label: "Média Móvel 7d",
                            value: formatInt(pt.ma7),
                            valueClassName: "text-brass-gold",
                          },
                          ...(pt.stl_expected_reach !== null
                            ? [
                                {
                                  label: "Esperado STL",
                                  value: formatInt(Math.round(pt.stl_expected_reach)),
                                  valueClassName: "text-salt-400",
                                },
                              ]
                            : []),
                        ]}
                      />
                    );
                  }}
                />
                <Legend wrapperStyle={CHART_LEGEND_STYLE} />
                <Area
                  type="monotone"
                  dataKey="reach"
                  name="Reach Diário"
                  stroke="var(--color-sonar-cyan)"
                  fill="url(#reachGrad)"
                  strokeWidth={1.5}
                />
                <Line
                  type="monotone"
                  dataKey="ma7"
                  name="Média Móvel 7d"
                  stroke="var(--color-brass-gold)"
                  strokeWidth={2.3}
                  dot={false}
                />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
          {anomalies.anomalous_days.length > 0 ? (
            <div className="mt-3 flex flex-wrap gap-1.5 border-t border-abyss-800 pt-2.5 text-[11px] tabular-nums">
              {anomalies.anomalous_days.slice(0, 6).map((day) => (
                <span
                  key={day.date_key}
                  className={`rounded border px-2 py-0.5 ${
                    day.anomaly_type === "spike"
                      ? "border-brass-gold/40 bg-brass-gold/10 text-brass-gold"
                      : "border-flare-red/40 bg-flare-red/10 text-flare-red"
                  }`}
                >
                  {day.anomaly_type === "spike" ? "▲" : "▼"} {formatDateShort(day.full_date)}:{" "}
                  {formatInt(day.reach)} (M={day.modified_z_score})
                </span>
              ))}
            </div>
          ) : null}
        </SectionCard>

        <SectionCard
          title="Horários Mais Ativos da Base (@pesca.icrj em BRT)"
          subtitle="Média de seguidores online simultaneamente (online_followers últimos 28d)"
          className="lg:col-span-2"
        >
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={online_hours} margin={{ top: 8, right: 8, left: -8, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke={CHART_GRID_STROKE} />
                <XAxis
                  dataKey="hour_label"
                  stroke={CHART_AXIS_STROKE}
                  tick={{ fontSize: 10 }}
                  interval={2}
                />
                <YAxis stroke={CHART_AXIS_STROKE} tick={{ fontSize: 11 }} />
                <Tooltip
                  cursor={CHART_BAR_CURSOR}
                  content={({ active, payload }) => {
                    const pt = payload?.[0]?.payload as (typeof online_hours)[number] | undefined;
                    if (!active || !pt) return null;
                    const isPrime = pt.hour_brt >= 18 && pt.hour_brt <= 21;
                    return (
                      <ChartTooltipCard
                        title={`${pt.hour_label} (BRT)`}
                        badge={isPrime ? "Horário Nobre" : undefined}
                        badgeClassName="border-brass-gold/40 bg-brass-gold/15 text-brass-gold"
                        rows={[
                          {
                            label: "Seguidores Online",
                            value: pt.avg_online_followers.toLocaleString("pt-BR", {
                              minimumFractionDigits: 1,
                              maximumFractionDigits: 1,
                            }),
                            valueClassName: isPrime ? "text-brass-gold" : "text-kelp-green",
                          },
                          {
                            label: "Dias Amostrados",
                            value: `${pt.days_sampled} dias`,
                            valueClassName: "text-salt-400",
                          },
                        ]}
                      />
                    );
                  }}
                />
                <Bar
                  dataKey="avg_online_followers"
                  name="Seguidores Online"
                  fill="var(--color-kelp-green)"
                  radius={[3, 3, 0, 0]}
                >
                  {online_hours.map((entry) => {
                    const isPrime = entry.hour_brt >= 18 && entry.hour_brt <= 21;
                    return (
                      <Cell
                        key={entry.hour_brt}
                        fill={
                          isPrime ? "var(--color-brass-gold)" : "var(--color-kelp-green)"
                        }
                        fillOpacity={isPrime ? 0.95 : 0.72}
                      />
                    );
                  })}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </SectionCard>
      </div>

      {/* Linha 2: Superfícies (Stories vs Reels vs Carrossel) + Janelas 30d + Gênero */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <SectionCard
          title="Views por Superfície (90 dias)"
          subtitle="Stories sustentam recorrência; Reels lideram descoberta"
        >
          <div className="h-60 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={surfaceData} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke={CHART_GRID_STROKE} />
                <XAxis dataKey="name" stroke={CHART_AXIS_STROKE} tick={{ fontSize: 11 }} />
                <YAxis stroke={CHART_AXIS_STROKE} tick={{ fontSize: 11 }} />
                <Tooltip
                  cursor={CHART_BAR_CURSOR}
                  contentStyle={CHART_TOOLTIP_STYLE}
                  labelStyle={CHART_TOOLTIP_LABEL_STYLE}
                  itemStyle={CHART_TOOLTIP_ITEM_STYLE}
                />
                <Bar
                  dataKey="views"
                  name="Views"
                  fill="var(--color-brass-gold)"
                  radius={[4, 4, 0, 0]}
                />
                <Bar
                  dataKey="reach"
                  name="Reach"
                  fill="var(--color-sonar-cyan)"
                  radius={[4, 4, 0, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </SectionCard>

        <SectionCard
          title="Janelas 30d: Seguidor vs. Não-Seguidor"
          subtitle="Evolução das 3 fatias determinísticas de 30 dias"
        >
          <div className="h-60 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={chartSnapshots} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke={CHART_GRID_STROKE} />
                <XAxis dataKey="periodo" stroke={CHART_AXIS_STROKE} tick={{ fontSize: 11 }} />
                <YAxis stroke={CHART_AXIS_STROKE} tick={{ fontSize: 11 }} />
                <Tooltip
                  cursor={CHART_BAR_CURSOR}
                  contentStyle={CHART_TOOLTIP_STYLE}
                  labelStyle={CHART_TOOLTIP_LABEL_STYLE}
                  itemStyle={CHART_TOOLTIP_ITEM_STYLE}
                />
                <Legend wrapperStyle={CHART_LEGEND_STYLE} />
                <Bar
                  dataKey="reach_follower"
                  name="Seguidor"
                  fill="var(--color-sonar-cyan)"
                  radius={[4, 4, 0, 0]}
                />
                <Bar
                  dataKey="reach_non_follower"
                  name="Não-Seguidor"
                  fill="var(--color-brass-gold)"
                  radius={[4, 4, 0, 0]}
                />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </SectionCard>

        <SectionCard
          title="Saldo de Seguidores & Gênero"
          subtitle={`Semana demográfica: ${demographics.week_key ?? "—"}`}
        >
          <div className="space-y-4">
            <div className="grid grid-cols-3 gap-2">
              <div className="rounded-lg border border-abyss-800 bg-abyss-950 p-2.5">
                <p className="text-[10px] text-salt-400">Novos</p>
                <p className="tabular-nums mt-0.5 text-base font-bold text-kelp-green">
                  +{formatInt(s90.total_follows)}
                </p>
              </div>
              <div className="rounded-lg border border-abyss-800 bg-abyss-950 p-2.5">
                <p className="text-[10px] text-salt-400">Saídas</p>
                <p className="tabular-nums mt-0.5 text-base font-bold text-flare-red">
                  -{formatInt(s90.total_unfollows)}
                </p>
              </div>
              <div className="rounded-lg border border-abyss-800 bg-abyss-950 p-2.5">
                <p className="text-[10px] text-salt-400">Líquido</p>
                <p className="tabular-nums mt-0.5 flex items-center gap-1 text-base font-bold text-brass-gold">
                  <TrendingUp className="h-3.5 w-3.5" />
                  {formatSignedInt(s90.total_delta_followers)}
                </p>
              </div>
            </div>

            <div className="space-y-2">
              {demographics.gender.map((item) => (
                <div key={item.label} className="space-y-1">
                  <div className="flex justify-between text-xs">
                    <span className="text-salt-100">
                      {GENDER_LABELS[item.label] ?? item.label}
                    </span>
                    <span className="tabular-nums text-salt-400">
                      {formatInt(item.count)} ({formatPct(item.share_pct, 1)})
                    </span>
                  </div>
                  <div className="h-1.5 overflow-hidden rounded-full bg-abyss-950">
                    <div
                      className="h-full rounded-full bg-sonar-cyan"
                      style={{ width: `${Math.min(100, item.share_pct ?? 0)}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>

            <div className="flex flex-wrap gap-1.5 pt-1">
              {demographics.top_countries.slice(0, 5).map((country) => (
                <span
                  key={country.label}
                  className="tabular-nums rounded border border-abyss-800 bg-abyss-950 px-2 py-0.5 text-[11px] text-salt-100"
                >
                  <Compass className="mr-1 inline h-3 w-3 text-sonar-cyan" />
                  {country.label}: {formatInt(country.count)}
                </span>
              ))}
            </div>
          </div>
        </SectionCard>
      </div>

      {/* Linha 3: Pirâmide Etária + Top 10 Cidades (Seguidores vs. Audiência Engajada) */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <SectionCard
          title={
            demoMode === "engaged" && hasEngagedDemo
              ? "Pirâmide Etária — Audiência Engajada (Mês)"
              : "Pirâmide Etária — Seguidores Históricos"
          }
          subtitle="Compare follower_demographics vs. engaged_audience_demographics para detectar mudanças de público ativo"
          action={
            hasEngagedDemo ? (
              <div className="no-print flex items-center gap-1 rounded-lg border border-abyss-800 bg-abyss-950 p-1 text-[11px]">
                <button
                  type="button"
                  onClick={() => setDemoMode("followers")}
                  className={`rounded px-2 py-0.5 font-semibold ${
                    demoMode === "followers"
                      ? "bg-sonar-cyan/15 text-sonar-cyan"
                      : "text-salt-400 hover:text-salt-100"
                  }`}
                >
                  Seguidores
                </button>
                <button
                  type="button"
                  onClick={() => setDemoMode("engaged")}
                  className={`rounded px-2 py-0.5 font-semibold ${
                    demoMode === "engaged"
                      ? "bg-brass-gold/15 text-brass-gold"
                      : "text-salt-400 hover:text-salt-100"
                  }`}
                >
                  Engajados
                </button>
              </div>
            ) : null
          }
        >
          <div className="h-60 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={activeDemo.age} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke={CHART_GRID_STROKE} />
                <XAxis dataKey="label" stroke={CHART_AXIS_STROKE} tick={{ fontSize: 11 }} />
                <YAxis stroke={CHART_AXIS_STROKE} tick={{ fontSize: 11 }} />
                <Tooltip
                  cursor={CHART_BAR_CURSOR}
                  contentStyle={CHART_TOOLTIP_STYLE}
                  labelStyle={CHART_TOOLTIP_LABEL_STYLE}
                  itemStyle={CHART_TOOLTIP_ITEM_STYLE}
                />
                <Bar
                  dataKey="count"
                  name={demoMode === "engaged" ? "Contas Engajadas" : "Seguidores"}
                  fill={
                    demoMode === "engaged"
                      ? "var(--color-brass-gold)"
                      : "var(--color-sonar-cyan)"
                  }
                  radius={[4, 4, 0, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </SectionCard>

        <SectionCard
          title={
            demoMode === "engaged" && hasEngagedDemo
              ? "Top 10 Cidades — Audiência Engajada (Mês)"
              : "Top 10 Cidades — Seguidores Históricos"
          }
          subtitle="Predominância geográfica no Rio de Janeiro e polos náuticos"
        >
          <div className="h-60 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={topCities}
                layout="vertical"
                margin={{ top: 4, right: 16, left: 16, bottom: 0 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke={CHART_GRID_STROKE} />
                <XAxis type="number" stroke={CHART_AXIS_STROKE} tick={{ fontSize: 11 }} />
                <YAxis
                  type="category"
                  dataKey="shortLabel"
                  width={118}
                  stroke={CHART_AXIS_STROKE}
                  tick={{ fontSize: 11 }}
                />
                <Tooltip
                  cursor={CHART_BAR_CURSOR}
                  contentStyle={CHART_TOOLTIP_STYLE}
                  labelStyle={CHART_TOOLTIP_LABEL_STYLE}
                  itemStyle={CHART_TOOLTIP_ITEM_STYLE}
                />
                <Bar
                  dataKey="count"
                  name={demoMode === "engaged" ? "Contas Engajadas" : "Seguidores"}
                  fill={
                    demoMode === "engaged"
                      ? "var(--color-kelp-green)"
                      : "var(--color-brass-gold)"
                  }
                  radius={[0, 4, 4, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </SectionCard>
      </div>
    </div>
  );
}
