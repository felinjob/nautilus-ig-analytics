"use client";

import { Anchor } from "lucide-react";

import { formatModality } from "@/shared/lib/format";

export const ICRJ_MODALITIES = [
  "ALL",
  "Oceanica",
  "Costeira",
  "Open 25",
  "Pesca de Cais",
  "Pesca Submarina",
  "Institucional",
] as const;

export type ModalityFilterValue = (typeof ICRJ_MODALITIES)[number];

interface ModalityFilterProps {
  selected: ModalityFilterValue;
  onChange: (value: ModalityFilterValue) => void;
  counts?: Record<string, number>;
}

export function ModalityFilter({ selected, onChange, counts }: ModalityFilterProps) {
  return (
    <div className="no-print flex flex-wrap items-center gap-1.5">
      <span className="mr-1 inline-flex items-center gap-1 text-[11px] font-medium uppercase tracking-wider text-salt-400">
        <Anchor className="h-3.5 w-3.5 text-brass-gold" />
        Modalidade:
      </span>
      {ICRJ_MODALITIES.map((mod) => {
        const isActive = selected === mod;
        const label = mod === "ALL" ? "Todas" : formatModality(mod);
        const count =
          mod === "ALL"
            ? Object.values(counts ?? {}).reduce((acc, n) => acc + n, 0)
            : (counts?.[mod] ?? 0);
        return (
          <button
            key={mod}
            type="button"
            onClick={() => onChange(mod)}
            className={`tabular-nums rounded-lg border px-2.5 py-1 text-xs font-medium transition-colors ${
              isActive
                ? "border-brass-gold/60 bg-brass-gold/20 text-brass-gold"
                : "border-abyss-800 bg-abyss-950 text-salt-400 hover:border-salt-400/40 hover:text-salt-100"
            }`}
          >
            {label}
            {counts ? <span className="ml-1.5 opacity-75">({count})</span> : null}
          </button>
        );
      })}
    </div>
  );
}
