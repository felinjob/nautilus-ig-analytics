"use client";

import type { ReactNode } from "react";

interface ChartTooltipCardProps {
  title?: string;
  subtitle?: string;
  badge?: string;
  badgeClassName?: string;
  rows: { label: string; value: ReactNode; valueClassName?: string }[];
}

export function ChartTooltipCard({
  title,
  subtitle,
  badge,
  badgeClassName = "border-sonar-cyan/40 bg-sonar-cyan/15 text-sonar-cyan",
  rows,
}: ChartTooltipCardProps) {
  return (
    <div className="max-w-[260px] rounded-lg border border-abyss-800 bg-abyss-950/95 px-3 py-2.5 text-xs text-salt-100 shadow-xl backdrop-blur">
      {title || badge ? (
        <div className="mb-1.5 flex items-start justify-between gap-2">
          {title ? <p className="font-semibold leading-snug text-salt-100">{title}</p> : null}
          {badge ? (
            <span
              className={`shrink-0 rounded border px-1.5 py-0.5 text-[10px] font-semibold ${badgeClassName}`}
            >
              {badge}
            </span>
          ) : null}
        </div>
      ) : null}
      {subtitle ? (
        <p className="mb-2 text-[11px] leading-snug text-salt-400">{subtitle}</p>
      ) : null}
      <div className="space-y-1 tabular-nums">
        {rows.map((row) => (
          <div key={row.label} className="flex items-center justify-between gap-4 text-[11px]">
            <span className="text-salt-400">{row.label}</span>
            <span className={`font-semibold ${row.valueClassName ?? "text-salt-100"}`}>
              {row.value}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}
