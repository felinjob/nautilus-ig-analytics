import type { CSSProperties } from "react";

export const CHART_GRID_STROKE = "var(--color-abyss-800)";
export const CHART_AXIS_STROKE = "var(--color-salt-400)";

export const CHART_TOOLTIP_STYLE: CSSProperties = {
  backgroundColor: "var(--color-abyss-950)",
  borderColor: "var(--color-abyss-800)",
  borderRadius: "8px",
  fontSize: "12px",
  color: "var(--color-salt-100)",
  boxShadow: "0 10px 25px rgba(0, 0, 0, 0.45)",
};

export const CHART_TOOLTIP_LABEL_STYLE: CSSProperties = {
  color: "var(--color-salt-100)",
  fontWeight: 600,
  marginBottom: "4px",
};

export const CHART_TOOLTIP_ITEM_STYLE: CSSProperties = {
  color: "var(--color-salt-100)",
  padding: "1px 0",
};

export const CHART_BAR_CURSOR = {
  fill: "rgba(148, 163, 184, 0.12)",
};

export const CHART_LINE_CURSOR = {
  stroke: "var(--color-sonar-cyan)",
  strokeDasharray: "3 3",
};

export const CHART_LEGEND_STYLE: CSSProperties = {
  fontSize: "11px",
  color: "var(--color-salt-400)",
};
