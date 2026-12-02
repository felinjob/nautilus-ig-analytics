const INT_FORMATTER = new Intl.NumberFormat("pt-BR", {
  maximumFractionDigits: 0,
});

const DEC1_FORMATTER = new Intl.NumberFormat("pt-BR", {
  minimumFractionDigits: 1,
  maximumFractionDigits: 1,
});

const DEC2_FORMATTER = new Intl.NumberFormat("pt-BR", {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

const ISO_DATE_ONLY_RE = /^(\d{4})-(\d{2})-(\d{2})$/;

export function formatInt(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  return INT_FORMATTER.format(value);
}

export function formatSignedInt(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  const prefix = value > 0 ? "+" : "";
  return `${prefix}${INT_FORMATTER.format(value)}`;
}

export function formatPct(value: number | null | undefined, digits: 0 | 1 | 2 = 1): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  const fmt = digits === 0 ? INT_FORMATTER : digits === 1 ? DEC1_FORMATTER : DEC2_FORMATTER;
  return `${fmt.format(value)}%`;
}

export function formatSignedPct(value: number | null | undefined, digits: 0 | 1 | 2 = 1): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  const prefix = value > 0 ? "+" : "";
  return `${prefix}${formatPct(value, digits)}`;
}

export function formatMultiplier(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  return `${DEC2_FORMATTER.format(value)}x`;
}

export function formatSecondsFromMs(ms: number | null | undefined): string {
  if (ms === null || ms === undefined || Number.isNaN(ms)) return "—";
  return `${DEC2_FORMATTER.format(ms / 1000)}s`;
}

export function formatDateShort(iso: string | null | undefined): string {
  if (!iso) return "—";
  const trimmed = iso.trim();
  // Evita deslocamento de -1 dia em BRT (UTC-3) ao parsear strings date-only YYYY-MM-DD
  const dateOnlyMatch = ISO_DATE_ONLY_RE.exec(trimmed);
  if (dateOnlyMatch) {
    const [, year, month, day] = dateOnlyMatch;
    return `${day}/${month}/${year?.slice(-2) ?? ""}`;
  }
  const parsed = new Date(trimmed);
  if (Number.isNaN(parsed.getTime())) return trimmed.slice(0, 10);
  return parsed.toLocaleDateString("pt-BR", {
    day: "2-digit",
    month: "2-digit",
    year: "2-digit",
  });
}

export function formatDateTimeBrt(iso: string | null | undefined): string {
  if (!iso) return "—";
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) return iso;
  return parsed.toLocaleString("pt-BR", {
    day: "2-digit",
    month: "2-digit",
    year: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export const MODALITY_LABELS: Record<string, string> = {
  Oceanica: "Oceânica",
  Costeira: "Costeira",
  "Open 25": "Open 25",
  "Pesca de Cais": "Pesca de Cais",
  "Pesca Submarina": "Pesca Submarina",
  Institucional: "Institucional",
};

export const PILLAR_SHORT_LABELS: Record<string, string> = {
  "1_competicoes_alto_mar": "Competições & Alto-Mar",
  "2_gente_tradicao_geracoes": "Gente & Tradição",
  "3_ciencia_conservacao_legislacao": "Ciência & Defesos",
  "4_tecnica_tralha_bastidores": "Técnica & Tralha",
  "5_comunidade_servico_social": "Comunidade & Serviço",
};

export const INTENT_LABELS: Record<string, string> = {
  Elogio_Torcida: "Elogio / Torcida",
  Especie_Tecnica: "Espécie / Técnica",
  Duvida_Regulamento_Inscricao: "Dúvida Regulamento / Inscrição",
  Marcacao_Amigos: "Marcação de Amigos",
  Outros: "Outros",
};

export function formatModality(value: string | null | undefined): string {
  if (!value) return "—";
  return MODALITY_LABELS[value] ?? value;
}

export function formatPillar(value: string | null | undefined): string {
  if (!value) return "—";
  return PILLAR_SHORT_LABELS[value] ?? value;
}
