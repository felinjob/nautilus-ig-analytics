import type { ReactNode } from "react";

type AccentTone = "cyan" | "gold" | "green" | "red";

const TONE_CLASSES: Record<AccentTone, { border: string; badge: string; value: string }> = {
  cyan: {
    border: "border-l-sonar-cyan",
    badge: "bg-sonar-cyan/15 text-sonar-cyan border-sonar-cyan/30",
    value: "text-salt-100",
  },
  gold: {
    border: "border-l-brass-gold",
    badge: "bg-brass-gold/15 text-brass-gold border-brass-gold/30",
    value: "text-brass-gold",
  },
  green: {
    border: "border-l-kelp-green",
    badge: "bg-kelp-green/15 text-kelp-green border-kelp-green/30",
    value: "text-kelp-green",
  },
  red: {
    border: "border-l-flare-red",
    badge: "bg-flare-red/15 text-flare-red border-flare-red/30",
    value: "text-flare-red",
  },
};

interface KpiCardProps {
  label: string;
  value: string;
  subtitle?: string;
  badge?: string;
  tone?: AccentTone;
  icon?: ReactNode;
}

export function KpiCard({
  label,
  value,
  subtitle,
  badge,
  tone = "cyan",
  icon,
}: KpiCardProps) {
  const styles = TONE_CLASSES[tone];
  return (
    <div
      className={`telemetry-card rounded-xl border border-abyss-800 border-l-2 ${styles.border} bg-abyss-900 p-4 transition-colors hover:border-abyss-800/80`}
    >
      <div className="flex items-start justify-between gap-2">
        <span className="telemetry-muted text-[11px] font-semibold uppercase tracking-wider text-salt-400">
          {label}
        </span>
        {icon ? <span className="text-salt-400">{icon}</span> : null}
      </div>

      <div className="mt-2 flex items-baseline justify-between gap-2">
        <span className={`tabular-nums text-2xl font-bold tracking-tight ${styles.value}`}>
          {value}
        </span>
        {badge ? (
          <span
            className={`tabular-nums rounded-md border px-2 py-0.5 text-[11px] font-medium ${styles.badge}`}
          >
            {badge}
          </span>
        ) : null}
      </div>

      {subtitle ? (
        <p className="telemetry-muted mt-2 text-xs text-salt-400">{subtitle}</p>
      ) : null}
    </div>
  );
}
