"use client";

import { useState } from "react";
import {
  AlertTriangle,
  Check,
  CheckCircle2,
  Copy,
  ExternalLink,
  FileText,
  Hash,
  Link2,
  Music,
  SearchCheck,
  XCircle,
} from "lucide-react";

import type { ComplianceResponse } from "@/entities/media/types";
import type { DmAttributionTemplate, ProfileSeoAudit } from "@/entities/strategy/types";
import {
  formatDateTimeBrt,
  formatInt,
  formatModality,
  formatPillar,
} from "@/shared/lib/format";
import { KpiCard } from "@/shared/ui/KpiCard";
import { MarkdownBriefing } from "@/shared/ui/MarkdownBriefing";
import { SectionCard } from "@/shared/ui/SectionCard";

interface ComplianceBriefingViewProps {
  data: ComplianceResponse;
  profileSeo: ProfileSeoAudit;
  dmTemplates: DmAttributionTemplate[];
}

export function ComplianceBriefingView({
  data,
  profileSeo,
  dmTemplates,
}: ComplianceBriefingViewProps) {
  const { summary, alerts, governance_cadence, insights_markdown, insights_updated_at } = data;
  const [copiedKey, setCopiedKey] = useState<string | null>(null);

  const handleCopy = async (key: string, value: string) => {
    try {
      await navigator.clipboard.writeText(value);
      setCopiedKey(key);
      window.setTimeout(() => {
        setCopiedKey((prev) => (prev === key ? null : prev));
      }, 2000);
    } catch {
      // Ignora em ambientes sem clipboard disponível
    }
  };

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard
          label="Total de Posts com Alerta"
          value={formatInt(summary.total_alerts)}
          badge="Governança 2026"
          subtitle="Posts fora das regras de áudio ou teto de 5 hashtags"
          tone={summary.total_alerts > 0 ? "red" : "green"}
          icon={<AlertTriangle className="h-4 w-4" />}
        />
        <KpiCard
          label="Reels com Áudio MUSIC"
          value={formatInt(summary.music_alerts)}
          badge={`${summary.own_music_alerts} próprios`}
          subtitle="Substituir por ORIGINAL_SOUND para liberar Boost e alcance"
          tone={summary.music_alerts > 0 ? "red" : "green"}
          icon={<Music className="h-4 w-4" />}
        />
        <KpiCard
          label="Posts com > 5 Hashtags"
          value={formatInt(summary.hashtag_alerts)}
          badge={`${summary.collab_hashtag_alerts} collabs`}
          subtitle="Alinhar teto de 5 hashtags com parceiros antes de aceitar Collabs"
          tone={summary.hashtag_alerts > 0 ? "gold" : "green"}
          icon={<Hash className="h-4 w-4" />}
        />
        <KpiCard
          label="Score SEO Perfil & Bio"
          value={`${profileSeo.passed_count}/${profileSeo.total_checks}`}
          badge={`${profileSeo.score_pct}% aprovado`}
          subtitle="Auditoria automática de Nome, Bio 3 blocos e HTTPS/UTM"
          tone={
            profileSeo.score_pct >= 80
              ? "green"
              : profileSeo.score_pct >= 50
                ? "gold"
                : "red"
          }
          icon={<SearchCheck className="h-4 w-4" />}
        />
      </div>

      <SectionCard
        title="Diagnóstico de SEO do Perfil & Bio + Atribuição DM (2026)"
        subtitle="Indexação Instagram/Google (jul/2025+) e rastreio de conversão privada sem depender apenas do link da bio"
      >
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <div className="space-y-2.5">
            <p className="text-xs font-semibold uppercase tracking-wider text-salt-400">
              Checklist de Auditoria ao Vivo (@pesca.icrj)
            </p>
            <div className="divide-y divide-abyss-800/70 rounded-lg border border-abyss-800 bg-abyss-950/60">
              {profileSeo.checks.map((chk) => (
                <div key={chk.id} className="flex items-start gap-2.5 p-3 text-xs">
                  {chk.passed ? (
                    <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-kelp-green" />
                  ) : (
                    <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-flare-red" />
                  )}
                  <div className="min-w-0 flex-1">
                    <p className="font-semibold text-salt-100">{chk.label}</p>
                    <p className="mt-0.5 break-words text-[11px] text-salt-400">
                      Estado atual: <span className="font-mono text-salt-100/90">{chk.current}</span>
                    </p>
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="space-y-4">
            <div className="rounded-lg border border-brass-gold/30 bg-abyss-950/80 p-3.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="text-xs font-bold uppercase tracking-wider text-brass-gold">
                  Nome + Bio Recomendada em 3 Blocos (Pronta para Colar)
                </p>
                <button
                  type="button"
                  onClick={() =>
                    void handleCopy(
                      "bio",
                      `${profileSeo.recommended_name}\n\n${profileSeo.recommended_bio}`
                    )
                  }
                  className="no-print inline-flex items-center gap-1.5 rounded-md border border-brass-gold/40 bg-brass-gold/10 px-2.5 py-1 text-[11px] font-semibold text-brass-gold hover:bg-brass-gold/20"
                >
                  {copiedKey === "bio" ? (
                    <>
                      <Check className="h-3.5 w-3.5" /> Copiado
                    </>
                  ) : (
                    <>
                      <Copy className="h-3.5 w-3.5" /> Copiar Nome + Bio
                    </>
                  )}
                </button>
              </div>
              <p className="mt-2 text-xs font-semibold text-sonar-cyan">
                Nome: {profileSeo.recommended_name}
              </p>
              <pre className="mt-2 whitespace-pre-wrap rounded border border-abyss-800 bg-abyss-900 p-2.5 font-sans text-xs leading-relaxed text-salt-100">
                {profileSeo.recommended_bio}
              </pre>
            </div>

            <div className="rounded-lg border border-abyss-800 bg-abyss-950/60 p-3.5">
              <p className="mb-2 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-sonar-cyan">
                <Link2 className="h-3.5 w-3.5" /> Links Diretos de Atribuição DM (ig.me + ref)
              </p>
              <div className="space-y-2">
                {dmTemplates.map((tpl) => (
                  <div
                    key={tpl.url}
                    className="flex flex-wrap items-center justify-between gap-2 rounded border border-abyss-800 bg-abyss-900/70 px-2.5 py-1.5 text-xs"
                  >
                    <div className="min-w-0 flex-1">
                      <p className="font-semibold text-salt-100">{tpl.channel}</p>
                      <p className="truncate font-mono text-[11px] text-sonar-cyan">{tpl.url}</p>
                    </div>
                    <button
                      type="button"
                      onClick={() => void handleCopy(tpl.url, tpl.url)}
                      className="no-print inline-flex shrink-0 items-center gap-1 rounded border border-abyss-800 bg-abyss-950 px-2 py-1 text-[11px] text-salt-100 hover:border-sonar-cyan/40"
                    >
                      {copiedKey === tpl.url ? (
                        <>
                          <Check className="h-3 w-3 text-kelp-green" /> OK
                        </>
                      ) : (
                        <>
                          <Copy className="h-3 w-3 text-sonar-cyan" /> Copiar
                        </>
                      )}
                    </button>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      </SectionCard>

      <SectionCard
        title="Auditoria de Compliance 2026 — Posts Fora do Padrão"
        subtitle="Regras: hashtag_count <= 5, media_audio_type != 'MUSIC' e elegibilidade para impulsionamento"
      >
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-abyss-800 text-[11px] uppercase tracking-wider text-salt-400">
                <th className="py-2 pr-3">Data (BRT)</th>
                <th className="px-2 py-2">Media ID</th>
                <th className="px-2 py-2">Formato</th>
                <th className="px-2 py-2">Origem</th>
                <th className="px-2 py-2">Pilar / Modalidade</th>
                <th className="px-2 py-2 text-right">Hashtags</th>
                <th className="px-2 py-2">Áudio</th>
                <th className="px-2 py-2 text-right">SEO</th>
                <th className="px-2 py-2">Boost / Ads</th>
                <th className="px-2 py-2">Motivo do Alerta</th>
                <th className="pl-2 py-2 text-right">Post</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-abyss-800/60 tabular-nums">
              {alerts.length === 0 ? (
                <tr>
                  <td colSpan={11} className="py-8 text-center text-xs text-kelp-green">
                    Nenhum post fora das regras de compliance (≤ 5 hashtags e áudio comercial limpo).
                  </td>
                </tr>
              ) : null}
              {alerts.map((item) => (
                <tr key={item.ig_media_id} className="hover:bg-abyss-950/60">
                  <td className="whitespace-nowrap py-2.5 pr-3 text-salt-400">
                    {formatDateTimeBrt(item.published_at_brt)}
                  </td>
                  <td className="px-2 py-2.5 font-mono text-[11px] text-salt-400">
                    {item.ig_media_id}
                  </td>
                  <td className="px-2 py-2.5 text-salt-100">{item.media_product_type ?? "—"}</td>
                  <td className="px-2 py-2.5">
                    {item.is_external_collab ? (
                      <span className="rounded bg-brass-gold/15 px-1.5 py-0.5 text-[10px] font-semibold text-brass-gold">
                        Collab Externa
                      </span>
                    ) : (
                      <span className="rounded bg-sonar-cyan/15 px-1.5 py-0.5 text-[10px] font-semibold text-sonar-cyan">
                        Próprio
                      </span>
                    )}
                  </td>
                  <td className="px-2 py-2.5 text-salt-400">
                    {formatPillar(item.editorial_pillar)} ·{" "}
                    {formatModality(item.fishing_modality)}
                  </td>
                  <td className="px-2 py-2.5 text-right font-semibold">
                    <span
                      className={
                        item.hashtag_count > 5 ? "text-flare-red" : "text-salt-400"
                      }
                    >
                      {item.hashtag_count}
                    </span>
                  </td>
                  <td className="px-2 py-2.5">
                    {item.media_audio_type === "MUSIC" ? (
                      <span className="rounded bg-flare-red/15 px-1.5 py-0.5 text-[10px] font-semibold text-flare-red">
                        MUSIC
                      </span>
                    ) : (
                      <span className="text-salt-400">{item.media_audio_type ?? "—"}</span>
                    )}
                  </td>
                  <td className="px-2 py-2.5 text-right font-semibold">
                    <span
                      className={
                        item.seo_score >= 75
                          ? "text-kelp-green"
                          : item.seo_score >= 50
                            ? "text-sonar-cyan"
                            : "text-flare-red"
                      }
                    >
                      {item.seo_score}
                    </span>
                  </td>
                  <td className="whitespace-nowrap px-2 py-2.5">
                    {item.boost_eligible === false ? (
                      <span className="rounded bg-flare-red/15 px-1.5 py-0.5 text-[10px] font-semibold text-flare-red">
                        Restrito
                      </span>
                    ) : item.boost_eligible === true ? (
                      <span className="rounded bg-kelp-green/15 px-1.5 py-0.5 text-[10px] font-semibold text-kelp-green">
                        Elegível
                      </span>
                    ) : (
                      <span className="text-salt-400">—</span>
                    )}
                  </td>
                  <td className="px-2 py-2.5">
                    <div className="flex flex-wrap gap-1">
                      {item.reasons.map((reason) => (
                        <span
                          key={reason}
                          className="rounded border border-flare-red/30 bg-flare-red/10 px-2 py-0.5 text-[10px] font-medium text-flare-red"
                        >
                          {reason}
                        </span>
                      ))}
                    </div>
                  </td>
                  <td className="pl-2 py-2.5 text-right">
                    {item.permalink ? (
                      <a
                        href={item.permalink}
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

      {governance_cadence && governance_cadence.length > 0 ? (
        <SectionCard
          title="Cadência de Governança, Search Console & Risco 2026"
          subtitle="Rotina fixa semanal (15 min) e mensal — inclui fim de quick-reply DM (out/2026), direitos musicais e SPA/MF Brasil"
        >
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-abyss-800 text-[11px] uppercase tracking-wider text-salt-400">
                  <th className="py-2 pr-3">Frequência</th>
                  <th className="px-2 py-2">Indicador / Auditoria</th>
                  <th className="px-2 py-2">Referência Prática 2026</th>
                  <th className="pl-2 py-2">Ação Corretiva Imediata</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-abyss-800/60">
                {governance_cadence.map((row) => (
                  <tr key={row.indicator} className="hover:bg-abyss-950/60">
                    <td className="whitespace-nowrap py-2.5 pr-3">
                      <span
                        className={`rounded px-1.5 py-0.5 text-[10px] font-semibold ${
                          row.frequency.startsWith("Semanal")
                            ? "bg-sonar-cyan/15 text-sonar-cyan"
                            : "bg-brass-gold/15 text-brass-gold"
                        }`}
                      >
                        {row.frequency}
                      </span>
                    </td>
                    <td className="px-2 py-2.5 font-semibold text-salt-100">{row.indicator}</td>
                    <td className="px-2 py-2.5 text-salt-400">{row.target}</td>
                    <td className="pl-2 py-2.5 text-salt-100/90">{row.action}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </SectionCard>
      ) : null}

      <SectionCard
        title="Briefing Executivo Semanal (insights_semana.md)"
        subtitle={
          insights_updated_at
            ? `Última atualização do briefing: ${formatDateTimeBrt(insights_updated_at)}`
            : "Síntese editorial gerada automaticamente pelo notebook analítico"
        }
        action={
          <span className="inline-flex items-center gap-1.5 rounded-md border border-abyss-800 bg-abyss-950 px-2.5 py-1 text-[11px] text-salt-400">
            <FileText className="h-3.5 w-3.5 text-brass-gold" />
            data/warehouse/insights_semana.md
          </span>
        }
      >
        <MarkdownBriefing markdown={insights_markdown} />
      </SectionCard>
    </div>
  );
}
