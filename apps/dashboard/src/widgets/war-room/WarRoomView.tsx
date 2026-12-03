"use client";

import { useMemo, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  ExternalLink,
  MessageSquare,
  Search,
  ShieldCheck,
  Video,
} from "lucide-react";

import type { StoriesCommentsResponse } from "@/entities/comment/types";
import type { MediaItem } from "@/entities/media/types";
import {
  ModalityFilter,
  type ModalityFilterValue,
} from "@/features/modality-filter/ModalityFilter";
import {
  INTENT_LABELS,
  formatDateShort,
  formatInt,
  formatModality,
  formatPct,
  formatPillar,
  formatSecondsFromMs,
} from "@/shared/lib/format";
import {
  CHART_AXIS_STROKE,
  CHART_BAR_CURSOR,
  CHART_GRID_STROKE,
  CHART_LEGEND_STYLE,
  CHART_TOOLTIP_ITEM_STYLE,
  CHART_TOOLTIP_LABEL_STYLE,
  CHART_TOOLTIP_STYLE,
} from "@/shared/ui/chartTheme";
import { KpiCard } from "@/shared/ui/KpiCard";
import { SectionCard } from "@/shared/ui/SectionCard";

interface WarRoomViewProps {
  mediaCatalog: MediaItem[];
  storiesComments: StoriesCommentsResponse;
}

type OriginFilterValue = "ALL" | "OWN" | "COLLAB";

export function WarRoomView({ mediaCatalog, storiesComments }: WarRoomViewProps) {
  const [selectedModality, setSelectedModality] = useState<ModalityFilterValue>("ALL");
  const [originFilter, setOriginFilter] = useState<OriginFilterValue>("ALL");
  const [searchQuery, setSearchQuery] = useState<string>("");
  const [showAllRows, setShowAllRows] = useState(false);

  const modalityCounts = useMemo(() => {
    const counts: Record<string, number> = {};
    for (const item of mediaCatalog) {
      counts[item.fishing_modality] = (counts[item.fishing_modality] ?? 0) + 1;
    }
    return counts;
  }, [mediaCatalog]);

  const filteredMedia = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return mediaCatalog.filter((m) => {
      if (selectedModality !== "ALL" && m.fishing_modality !== selectedModality) {
        return false;
      }
      if (originFilter === "OWN" && m.is_external_collab) {
        return false;
      }
      if (originFilter === "COLLAB" && !m.is_external_collab) {
        return false;
      }
      if (q) {
        const hay = `${m.caption_preview} ${m.ig_media_id} ${m.owner_username ?? ""}`.toLowerCase();
        if (!hay.includes(q)) {
          return false;
        }
      }
      return true;
    });
  }, [mediaCatalog, selectedModality, originFilter, searchQuery]);

  const visibleMedia = showAllRows ? filteredMedia : filteredMedia.slice(0, 20);

  const {
    stories_summary: ss,
    story_navigation_breakdown: nav,
    stories_by_duration,
    stories_by_hour,
    comments_summary: cs,
    comment_intents,
    top_terms,
    top_bigrams,
  } = storiesComments;

  const intentsChartData = useMemo(
    () =>
      comment_intents.map((item) => ({
        ...item,
        label: INTENT_LABELS[item.intent] ?? item.intent,
      })),
    [comment_intents]
  );

  const duvidasCount =
    comment_intents.find((i) => i.intent === "Duvida_Regulamento_Inscricao")?.count ?? 0;

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard
          label="Stories Analisados (Zero-Inflated)"
          value={formatInt(ss.total_stories)}
          badge={`${formatPct(ss.active_reply_share_pct, 1)} c/ >=1 resp.`}
          subtitle={`Taxa pond.: ${formatPct(ss.weighted_reply_rate_pct, 2)} (ref. 2026: 1–3% · 2–7 frames/dia)`}
          tone="cyan"
          icon={<Video className="h-4 w-4" />}
        />
        <KpiCard
          label="Melhor Janela Horária (BRT)"
          value={ss.best_hour_brt ?? "—"}
          badge={`Pond. ${formatPct(ss.best_hour_reply_pct, 2)}`}
          subtitle={`Navegação API: ${nav.api_stories_with_nav} frames c/ TAP_BACK/EXIT`}
          tone="gold"
          icon={<MessageSquare className="h-4 w-4" />}
        />
        <KpiCard
          label="Comentários Minerados"
          value={formatInt(cs.total_comments)}
          badge="LGPD SHA-256 + @PII"
          subtitle={`${formatInt(cs.pii_scrubbed_count)} sanitizados (${formatInt(cs.friend_mentions_scrubbed_count)} @menções)`}
          tone="green"
          icon={<ShieldCheck className="h-4 w-4" />}
        />
        <KpiCard
          label="Dúvidas de Regulamento"
          value={formatInt(duvidasCount)}
          badge="Intenção NLP"
          subtitle="Oportunidades de FAQ nos Stories e Bio"
          tone="cyan"
          icon={<MessageSquare className="h-4 w-4" />}
        />
      </div>

      <SectionCard
        title="Sala de Guerra — Catálogo de Mídias Filtrável por Modalidade ICRJ"
        subtitle={`Exibindo ${visibleMedia.length} de ${filteredMedia.length} mídias (${selectedModality === "ALL" ? "todas as modalidades" : formatModality(selectedModality)})`}
        action={
          <ModalityFilter
            selected={selectedModality}
            onChange={(val) => {
              setSelectedModality(val);
              setShowAllRows(false);
            }}
            counts={modalityCounts}
          />
        }
      >
        <div className="no-print mb-3 flex flex-wrap items-center justify-between gap-3">
          <div className="relative min-w-[220px] flex-1 sm:max-w-sm">
            <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-salt-400" />
            <input
              type="search"
              value={searchQuery}
              onChange={(e) => {
                setSearchQuery(e.target.value);
                setShowAllRows(false);
              }}
              placeholder="Buscar por legenda, ID ou coautor..."
              className="w-full rounded-lg border border-abyss-800 bg-abyss-950 py-1.5 pl-8 pr-3 text-xs text-salt-100 placeholder:text-salt-400 focus:border-sonar-cyan/50 focus:outline-none"
            />
          </div>

          <div className="flex items-center gap-1 rounded-lg border border-abyss-800 bg-abyss-950 p-1 text-[11px]">
            {(
              [
                { id: "ALL", label: "Todos" },
                { id: "OWN", label: "Próprios" },
                { id: "COLLAB", label: "Collabs" },
              ] as const
            ).map((opt) => (
              <button
                key={opt.id}
                type="button"
                onClick={() => {
                  setOriginFilter(opt.id);
                  setShowAllRows(false);
                }}
                className={`rounded-md px-2.5 py-1 font-semibold transition-colors ${
                  originFilter === opt.id
                    ? "bg-sonar-cyan/15 text-sonar-cyan"
                    : "text-salt-400 hover:text-salt-100"
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-abyss-800 text-[11px] uppercase tracking-wider text-salt-400">
                <th className="py-2 pr-3">Data (BRT)</th>
                <th className="px-2 py-2">Formato</th>
                <th className="px-2 py-2">Modalidade</th>
                <th className="px-2 py-2">Pilar</th>
                <th className="px-2 py-2">Legenda</th>
                <th className="px-2 py-2 text-right">SEO</th>
                <th className="px-2 py-2 text-right">Reach</th>
                <th className="px-2 py-2 text-right">Likes</th>
                <th className="px-2 py-2 text-right">Coment.</th>
                <th className="px-2 py-2 text-right">ER/R</th>
                <th className="px-2 py-2 text-right">ER/Seg.</th>
                <th className="px-2 py-2 text-right">Skip / Watch</th>
                <th className="pl-2 py-2 text-right">Link</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-abyss-800/60 tabular-nums">
              {visibleMedia.length === 0 ? (
                <tr>
                  <td colSpan={13} className="py-8 text-center text-xs text-salt-400">
                    Nenhuma mídia encontrada para os filtros selecionados.
                  </td>
                </tr>
              ) : null}
              {visibleMedia.map((m) => (
                <tr key={m.ig_media_id} className="hover:bg-abyss-950/60">
                  <td className="whitespace-nowrap py-2.5 pr-3 text-salt-400">
                    {formatDateShort(m.published_at_brt)}
                  </td>
                  <td className="whitespace-nowrap px-2 py-2.5">
                    <span className="rounded border border-abyss-800 bg-abyss-950 px-1.5 py-0.5 text-[10px] font-medium text-salt-100">
                      {m.media_product_type ?? m.media_type}
                    </span>
                    {m.carousel_children_count && m.carousel_children_count > 1 ? (
                      <span className="ml-1 rounded bg-sonar-cyan/15 px-1.5 py-0.5 text-[10px] font-medium text-sonar-cyan">
                        {m.carousel_children_count}sl
                      </span>
                    ) : null}
                    {m.is_external_collab ? (
                      <span className="ml-1 rounded bg-brass-gold/15 px-1.5 py-0.5 text-[10px] font-semibold text-brass-gold">
                        Collab
                      </span>
                    ) : null}
                    {m.boost_eligible === false ? (
                      <span
                        className="ml-1 rounded bg-flare-red/15 px-1.5 py-0.5 text-[10px] font-semibold text-flare-red"
                        title="Inelegível para Boost / Ads (ex.: áudio MUSIC)"
                      >
                        Ads Bloq.
                      </span>
                    ) : null}
                  </td>
                  <td className="whitespace-nowrap px-2 py-2.5 text-salt-100">
                    {formatModality(m.fishing_modality)}
                  </td>
                  <td className="whitespace-nowrap px-2 py-2.5 text-salt-400">
                    {formatPillar(m.editorial_pillar)}
                  </td>
                  <td className="max-w-[195px] truncate px-2 py-2.5 text-salt-100">
                    {m.caption_preview || "—"}
                  </td>
                  <td className="px-2 py-2.5 text-right font-semibold">
                    {m.is_external_collab ? (
                      <span className="text-salt-400">—</span>
                    ) : (
                      <span
                        className={
                          m.seo_score >= 75
                            ? "text-kelp-green"
                            : m.seo_score >= 50
                              ? "text-sonar-cyan"
                              : "text-flare-red"
                        }
                      >
                        {m.seo_score}
                      </span>
                    )}
                  </td>
                  <td className="px-2 py-2.5 text-right">{formatInt(m.reach)}</td>
                  <td className="px-2 py-2.5 text-right">{formatInt(m.likes)}</td>
                  <td className="px-2 py-2.5 text-right">{formatInt(m.comments)}</td>
                  <td className="px-2 py-2.5 text-right font-semibold text-sonar-cyan">
                    {formatPct(m.er_reach_pct, 1)}
                  </td>
                  <td className="px-2 py-2.5 text-right text-brass-gold">
                    {formatPct(m.er_follower_pct, 2)}
                  </td>
                  <td className="whitespace-nowrap px-2 py-2.5 text-right text-[11px]">
                    {m.reels_skip_rate !== null ? (
                      <span
                        className={
                          m.reels_skip_rate < 50
                            ? "text-kelp-green"
                            : m.reels_skip_rate <= 60
                              ? "text-sonar-cyan"
                              : "text-flare-red"
                        }
                      >
                        {formatPct(m.reels_skip_rate, 1)} ·{" "}
                        {formatSecondsFromMs(m.reels_avg_watch_time_ms)}
                      </span>
                    ) : (
                      <span className="text-salt-400">—</span>
                    )}
                  </td>
                  <td className="pl-2 py-2.5 text-right">
                    {m.permalink ? (
                      <a
                        href={m.permalink}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex text-sonar-cyan hover:underline"
                        aria-label="Abrir post no Instagram"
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

        {filteredMedia.length > 20 ? (
          <div className="no-print mt-3 flex justify-center">
            <button
              type="button"
              onClick={() => setShowAllRows((prev) => !prev)}
              className="rounded-lg border border-abyss-800 bg-abyss-950 px-3 py-1.5 text-xs font-medium text-sonar-cyan hover:border-sonar-cyan/40"
            >
              {showAllRows
                ? "Mostrar apenas os 20 mais recentes"
                : `Ver todas as ${filteredMedia.length} mídias`}
            </button>
          </div>
        ) : null}
      </SectionCard>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <SectionCard
          title="Funil de Stories por Faixa de Duração"
          subtitle="Alcance mediano e taxa média de respostas (replies / reach)"
        >
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart
                data={stories_by_duration}
                margin={{ top: 8, right: 12, left: 0, bottom: 0 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke={CHART_GRID_STROKE} />
                <XAxis dataKey="bucket" stroke={CHART_AXIS_STROKE} tick={{ fontSize: 11 }} />
                <YAxis yAxisId="left" stroke={CHART_AXIS_STROKE} tick={{ fontSize: 11 }} />
                <YAxis
                  yAxisId="right"
                  orientation="right"
                  unit="%"
                  stroke="var(--color-brass-gold)"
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
                  yAxisId="left"
                  dataKey="med_reach"
                  name="Reach Mediano"
                  fill="var(--color-sonar-cyan)"
                  radius={[4, 4, 0, 0]}
                />
                <Line
                  yAxisId="right"
                  type="monotone"
                  dataKey="mean_reply_pct"
                  name="Replies/Reach (%)"
                  stroke="var(--color-brass-gold)"
                  strokeWidth={2.5}
                />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </SectionCard>

        <SectionCard
          title="Janela Horária de Stories (BRT)"
          subtitle="Volume publicado vs. alcance mediano por hora do dia"
        >
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart
                data={stories_by_hour}
                margin={{ top: 8, right: 12, left: 0, bottom: 0 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke={CHART_GRID_STROKE} />
                <XAxis
                  dataKey="hour_label"
                  stroke={CHART_AXIS_STROKE}
                  tick={{ fontSize: 10 }}
                />
                <YAxis yAxisId="left" stroke={CHART_AXIS_STROKE} tick={{ fontSize: 11 }} />
                <YAxis
                  yAxisId="right"
                  orientation="right"
                  stroke="var(--color-kelp-green)"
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
                  yAxisId="left"
                  dataKey="stories"
                  name="Qtd Stories"
                  fill="var(--color-abyss-800)"
                  radius={[3, 3, 0, 0]}
                />
                <Line
                  yAxisId="right"
                  type="monotone"
                  dataKey="med_reach"
                  name="Reach Mediano"
                  stroke="var(--color-kelp-green)"
                  strokeWidth={2.2}
                  dot={{ r: 3 }}
                />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </SectionCard>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <SectionCard
          title="Voz do Pescador — Intenções NLP (Comentários Anonimizados)"
          subtitle="Classificação determinística sobre 100% dos comentários sem PII"
        >
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={intentsChartData}
                layout="vertical"
                margin={{ top: 4, right: 16, left: 10, bottom: 0 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke={CHART_GRID_STROKE} />
                <XAxis type="number" stroke={CHART_AXIS_STROKE} tick={{ fontSize: 11 }} />
                <YAxis
                  type="category"
                  dataKey="label"
                  width={165}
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
                  name="Comentários"
                  fill="var(--color-sonar-cyan)"
                  radius={[0, 4, 4, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </SectionCard>

        <SectionCard
          title="Vocabulário da Comunidade — Top Termos & Bigramas"
          subtitle="Frequência de termos limpos em português nos comentários do @pesca.icrj"
        >
          <div className="space-y-4">
            <div>
              <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-salt-400">
                Top Termos
              </p>
              <div className="flex flex-wrap gap-1.5">
                {top_terms.map((item) => (
                  <span
                    key={item.term}
                    className="tabular-nums rounded-md border border-sonar-cyan/30 bg-sonar-cyan/10 px-2.5 py-1 text-xs text-salt-100"
                  >
                    {item.term}{" "}
                    <strong className="text-sonar-cyan">{formatInt(item.count)}</strong>
                  </span>
                ))}
              </div>
            </div>
            <div className="border-t border-abyss-800 pt-3">
              <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-salt-400">
                Top Bigramas
              </p>
              <div className="flex flex-wrap gap-1.5">
                {top_bigrams.map((item) => (
                  <span
                    key={item.bigram}
                    className="tabular-nums rounded-md border border-brass-gold/30 bg-brass-gold/10 px-2.5 py-1 text-xs text-salt-100"
                  >
                    {item.bigram}{" "}
                    <strong className="text-brass-gold">{formatInt(item.count)}</strong>
                  </span>
                ))}
              </div>
            </div>
          </div>
        </SectionCard>
      </div>
    </div>
  );
}
