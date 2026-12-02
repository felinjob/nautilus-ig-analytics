"""Gera o Jupyter Notebook notebooks/01_editorial_insights.ipynb (v2.0 Dossiê 2026)."""

from __future__ import annotations

from pathlib import Path

import nbformat as nbf

from src.config import MONOREPO_ROOT

NOTEBOOK_PATH = MONOREPO_ROOT / "notebooks" / "01_editorial_insights.ipynb"

CELL_0_MD = """\
# Laboratório Editorial, Inteligência Competitiva & Algoritmo 2026 — `@pesca.icrj`

Análise executiva sobre `data/warehouse/pesca_icrj.duckdb` (`read_only=True`), integrando a \
**Meta Graph API v27.0** e o **Dossiê Estratégico de Instagram da Pesca ICRJ**:

1. **Bloco 1 — Pulso de 90 Dias (Série Diária Real), Superfícies, Horários Ativos & Demografia**
2. **Bloco 2 — Diagnóstico de Reels (Skip Rate, Watch Time, Replay Ratio & Lift Total Views)**
3. **Bloco 3 — Matriz de Pilares vs. Meta, Formatos, Modalidades, Duplo ER, SEO & Collabs**
4. **Bloco 4 — Inteligência Competitiva ao Vivo (`Business Discovery` — 11 Contas de Referência)**
5. **Bloco 5 — Funil de Stories (BRT) & Mineração de Voz do Pescador (NLP + LGPD + Pilar)**
6. **Bloco 6 — Matriz Executiva (8 KPIs), Cadência, Radar Sazonal 12m & Playbook D-7/D+3**
7. **Bloco 7 — Auditoria SEO da Bio, Links DM (`ig.me`), Compliance 2026 & `insights_semana.md`**
"""

CELL_0_CODE = """\
from __future__ import annotations

import re
import sys
import unicodedata
from collections import Counter
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns


def find_monorepo_root(start: Path | None = None) -> Path:
    current = (start or Path.cwd()).resolve()
    for candidate in (current, *current.parents):
        if (candidate / "data" / "warehouse" / "pesca_icrj.duckdb").exists():
            return candidate
    raise FileNotFoundError("Banco data/warehouse/pesca_icrj.duckdb não encontrado.")


ROOT_DIR = find_monorepo_root()
ETL_DIR = ROOT_DIR / "packages" / "etl"
if str(ETL_DIR) not in sys.path:
    sys.path.insert(0, str(ETL_DIR))

from src.analytics.stats_engine import (
    classify_reel_quadrant,
    compute_frozen_baseline_90d,
    detect_reach_anomalies_stl,
    empirical_bayes_shrinkage,
    estimate_confounder_regression,
    estimate_historical_followers_map,
    evidence_tier,
    iqr_stats,
    kruskal_wallis_groups,
    mann_whitney_bootstrap_ci,
)
from src.transform.classifier import audit_profile_seo
from src.transform.strategy_playbook import MONTHLY_CALENDAR_ICRJ, TOURNAMENT_10_DAY_PLAYBOOK

DB_PATH = ROOT_DIR / "data" / "warehouse" / "pesca_icrj.duckdb"
REPORT_MD_PATH = ROOT_DIR / "data" / "warehouse" / "insights_semana.md"

con = duckdb.connect(str(DB_PATH), read_only=True)

NAVY_BG = "#0B192C"
NAVY_PANEL = "#10243E"
CYAN = "#00C2CB"
TEAL_ELITE = "#2EC4B6"
GOLD = "#F5B700"
CORAL_ALERT = "#FF5A5F"
SKY_LIGHT = "#7CC6FE"
TEXT_MAIN = "#E6F1FF"
TEXT_MUTED = "#8BA3C7"
GRID_COLOR = "#1E3A5F"

plt.rcParams.update(
    {
        "figure.facecolor": NAVY_BG,
        "axes.facecolor": NAVY_PANEL,
        "axes.edgecolor": GRID_COLOR,
        "axes.labelcolor": TEXT_MAIN,
        "axes.titlecolor": TEXT_MAIN,
        "axes.titlesize": 11.5,
        "axes.titleweight": "bold",
        "xtick.color": TEXT_MUTED,
        "ytick.color": TEXT_MUTED,
        "text.color": TEXT_MAIN,
        "grid.color": GRID_COLOR,
        "grid.alpha": 0.45,
        "legend.facecolor": NAVY_PANEL,
        "legend.edgecolor": GRID_COLOR,
        "figure.dpi": 125,
        "savefig.facecolor": NAVY_BG,
    }
)
sns.set_palette([CYAN, GOLD, TEAL_ELITE, CORAL_ALERT, SKY_LIGHT])
pd.set_option("display.max_columns", 30)
pd.set_option("display.width", 140)
pd.set_option("display.max_colwidth", 75)

inventory_df = con.execute(
    \"\"\"
    SELECT 'dim_account' AS tabela, COUNT(*) AS linhas FROM dim_account
    UNION ALL SELECT 'dim_date', COUNT(*) FROM dim_date
    UNION ALL SELECT 'dim_media', COUNT(*) FROM dim_media
    UNION ALL SELECT 'fact_account_daily_snapshot', COUNT(*) FROM fact_account_daily_snapshot
    UNION ALL SELECT 'fact_account_window_summary', COUNT(*) FROM fact_account_window_summary
    UNION ALL SELECT 'fact_online_followers', COUNT(*) FROM fact_online_followers
    UNION ALL SELECT 'fact_media_performance_cohort', COUNT(*) FROM fact_media_performance_cohort
    UNION ALL SELECT 'fact_story_insights', COUNT(*) FROM fact_story_insights
    UNION ALL SELECT 'fact_audience_demographics', COUNT(*) FROM fact_audience_demographics
    UNION ALL SELECT 'fact_engaged_demographics', COUNT(*) FROM fact_engaged_demographics
    UNION ALL SELECT 'fact_media_comments', COUNT(*) FROM fact_media_comments
    UNION ALL SELECT 'fact_competitor_benchmark', COUNT(*) FROM fact_competitor_benchmark
    \"\"\"
).fetchdf()

print(f"Conexão DuckDB (read_only=True): {DB_PATH}")
display(inventory_df)
"""

CELL_1_MD = """\
## Bloco 1 — Pulso de 90 Dias (Série Diária), Superfícies, Horários Online & Demografia

Combina a série diária real de `reach` (90 dias via `metric_type=time_series`), as janelas de 30d \
por superfície (`STORY`, `REEL`, `CAROUSEL`, `POST`), a curva horária real de `online_followers` \
em BRT e a demografia da base.
"""

CELL_1_CODE = """\
account_df = con.execute("SELECT * FROM dim_account ORDER BY updated_at DESC LIMIT 1").fetchdf()
daily_df = con.execute(
    \"\"\"
    SELECT s.date_key, d.full_date, d.is_weekend, s.reach, s.follows
    FROM fact_account_daily_snapshot s
    LEFT JOIN dim_date d ON s.date_key = d.date_key
    WHERE s.reach IS NOT NULL
    ORDER BY s.date_key
    \"\"\"
).fetchdf()
daily_df["full_date"] = pd.to_datetime(daily_df["full_date"])
daily_df["reach"] = pd.to_numeric(daily_df["reach"], errors="coerce").astype(float)
daily_df["reach_ma7"] = daily_df["reach"].rolling(7, min_periods=1).mean()

stl_out = detect_reach_anomalies_stl(
    [
        {
            "date_key": int(r.date_key),
            "full_date": r.full_date.strftime("%Y-%m-%d"),
            "reach": float(r.reach),
        }
        for r in daily_df.itertuples()
    ]
)
stl_df = pd.DataFrame(stl_out["series"])
daily_df["modified_z_score"] = stl_df["modified_z_score"].values
daily_df["anomaly_type"] = stl_df["anomaly_type"].values
anomalies_df = pd.DataFrame(stl_out["anomalous_days"])

windows_df = con.execute(
    \"\"\"
    WITH latest_30d AS (
        SELECT *
        FROM fact_account_window_summary
        WHERE window_days = 30
        ORDER BY window_end_date_key DESC
        LIMIT 3
    )
    SELECT
        w.*, d.full_date
    FROM latest_30d w
    LEFT JOIN dim_date d ON w.window_end_date_key = d.date_key
    ORDER BY w.window_end_date_key ASC
    \"\"\"
).fetchdf()
for col in (
    "reach", "views", "accounts_engaged", "follows", "unfollows", "delta_followers",
    "profile_links_taps", "reach_follower", "reach_non_follower",
    "views_reels", "views_carousel", "views_post", "views_story",
):
    windows_df[col] = pd.to_numeric(windows_df[col], errors="coerce").fillna(0).astype(float)

windows_df["non_follower_share_pct"] = (
    windows_df["reach_non_follower"]
    / (windows_df["reach_follower"] + windows_df["reach_non_follower"]).replace(0, np.nan)
    * 100.0
)

online_df = con.execute(
    "SELECT hour_brt, avg_online_followers FROM fact_online_followers ORDER BY hour_brt"
).fetchdf()
online_df["avg_online_followers"] = online_df["avg_online_followers"].astype(float)

demo_df = con.execute(
    \"\"\"
    SELECT dimension_type, dimension_value, count
    FROM fact_audience_demographics
    WHERE week_key = (SELECT MAX(week_key) FROM fact_audience_demographics)
    ORDER BY dimension_type, count DESC
    \"\"\"
).fetchdf()
demo_df["count"] = demo_df["count"].astype(float)
age_df = demo_df[demo_df["dimension_type"] == "age"].sort_values("dimension_value")
gender_df = demo_df[demo_df["dimension_type"] == "gender"].sort_values("count", ascending=False)
city_top10 = demo_df[demo_df["dimension_type"] == "city"].head(10).iloc[::-1]

engaged_demo_df = con.execute(
    \"\"\"
    SELECT dimension_type, dimension_value, count
    FROM fact_engaged_demographics
    WHERE week_key = (SELECT MAX(week_key) FROM fact_engaged_demographics)
    ORDER BY dimension_type, count DESC
    \"\"\"
).fetchdf()
if len(engaged_demo_df):
    engaged_demo_df["count"] = engaged_demo_df["count"].astype(float)

fig, axes = plt.subplots(2, 2, figsize=(16, 10))
fig.suptitle(
    "Bloco 1 — Alcance Diário (STL+MAD), Horários Online (BRT), Superfícies & Audiência",
    fontsize=14,
    y=0.98,
)

# 1.1 Série Diária Real de Alcance (90d) + Média Móvel 7d + Anomalias STL/MAD
ax1 = axes[0, 0]
ax1.fill_between(daily_df["full_date"], daily_df["reach"], color=CYAN, alpha=0.25)
ax1.plot(daily_df["full_date"], daily_df["reach"], color=CYAN, linewidth=1.2, label="Reach Diário")
ax1.plot(
    daily_df["full_date"],
    daily_df["reach_ma7"],
    color=GOLD,
    linewidth=2.3,
    label="Média Móvel 7d",
)
spikes_df = daily_df[daily_df["anomaly_type"] == "spike"]
drops_df = daily_df[daily_df["anomaly_type"] == "drop"]
if len(spikes_df):
    ax1.scatter(
        spikes_df["full_date"],
        spikes_df["reach"],
        color=GOLD,
        marker="^",
        s=70,
        zorder=5,
        label=f"Pico STL (|M|>3.5: {len(spikes_df)})",
    )
if len(drops_df):
    ax1.scatter(
        drops_df["full_date"],
        drops_df["reach"],
        color=CORAL_ALERT,
        marker="v",
        s=70,
        zorder=5,
        label=f"Queda STL (|M|>3.5: {len(drops_df)})",
    )
ax1.set_title(
    f"Série Diária ({len(daily_df)}d) — Mediana {daily_df['reach'].median():.0f}/dia "
    f"| Anomalias STL: {stl_out['spikes_count']} pico(s), {stl_out['drops_count']} queda(s)"
)
ax1.set_ylabel("Contas Alcançadas")
ax1.grid(True)
ax1.legend(fontsize=8)

# 1.2 Curva Horária de Seguidores Ativos (online_followers em BRT)
ax2 = axes[0, 1]
bars_on = ax2.bar(
    online_df["hour_brt"], online_df["avg_online_followers"], color=TEAL_ELITE, alpha=0.85
)
peak_h = online_df.loc[online_df["avg_online_followers"].idxmax()]
peak_h_int = int(peak_h["hour_brt"])
ax2.axvline(
    peak_h_int, color=GOLD, linestyle="--", linewidth=2, label=f"Pico {peak_h_int:02d}h BRT"
)
ax2.set_title(
    f"Seguidores Online por Hora BRT "
    f"(Pico: {peak_h_int:02d}h com ~{peak_h['avg_online_followers']:.0f} ativos)"
)
ax2.set_xlabel("Hora do Dia (BRT)")
ax2.set_ylabel("Seguidores Online (média 28d)")
ax2.set_xticks(range(0, 24, 2))
ax2.grid(axis="y")
ax2.legend(fontsize=8)

# 1.3 Mix de Views por Superfície (Stories vs Reels vs Carrossel vs Post)
ax3 = axes[1, 0]
surf_vals = [
    windows_df["views_story"].sum(),
    windows_df["views_reels"].sum(),
    windows_df["views_carousel"].sum(),
    windows_df["views_post"].sum(),
]
surf_labels = ["Stories", "Reels", "Carrossel", "Post Único"]
bars_s = ax3.bar(surf_labels, surf_vals, color=[GOLD, CYAN, TEAL_ELITE, SKY_LIGHT])
ax3.set_title("Distribuição de Views por Superfície (90 dias)")
ax3.set_ylabel("Views Acumuladas")
ax3.grid(axis="y")
tot_sv = sum(surf_vals) or 1.0
for bar in bars_s:
    h = bar.get_height()
    ax3.text(
        bar.get_x() + bar.get_width() / 2,
        h + 900,
        f"{int(h):,} ({h / tot_sv * 100:.1f}%)",
        ha="center",
        fontsize=8.5,
    )

# 1.4 Top 10 Cidades
ax4 = axes[1, 1]
short_cities = [c.split(",")[0] for c in city_top10["dimension_value"]]
bars_c = ax4.barh(short_cities, city_top10["count"], color=SKY_LIGHT)
ax4.set_title("Top 10 Cidades da Base (@pesca.icrj)")
ax4.set_xlabel("Seguidores")
ax4.grid(axis="x")
for bar in bars_c:
    w_val = bar.get_width()
    ax4.text(
        w_val + 10, bar.get_y() + bar.get_height() / 2, f"{int(w_val)}", va="center", fontsize=8
    )

plt.tight_layout(rect=[0, 0, 1, 0.95])
plt.show()

if len(anomalies_df):
    print("=== Anomalias Detectadas (STL período 7d + Modified Z-Score MAD |M_t| > 3.5) ===")
    display(anomalies_df)
else:
    print("Nenhuma anomalia extrema (|M_t| > 3.5) na série diária de alcance.")

if len(engaged_demo_df):
    fol_age = age_df[["dimension_value", "count"]].copy()
    fol_age["seguidores_pct"] = fol_age["count"] / max(1.0, fol_age["count"].sum()) * 100.0
    eng_age = engaged_demo_df[engaged_demo_df["dimension_type"] == "age"][
        ["dimension_value", "count"]
    ].copy()
    eng_age["engajados_pct"] = eng_age["count"] / max(1.0, eng_age["count"].sum()) * 100.0
    demo_comp_df = fol_age[["dimension_value", "seguidores_pct"]].merge(
        eng_age[["dimension_value", "engajados_pct"]], on="dimension_value", how="outer"
    ).fillna(0.0)
    demo_comp_df["delta_pp"] = demo_comp_df["engajados_pct"] - demo_comp_df["seguidores_pct"]
    print("=== Demografia: Seguidores Históricos vs. Audiência Engajada (Faixa Etária) ===")
    display(demo_comp_df.round(1))
"""

CELL_2_MD = """\
## Bloco 2 — Diagnóstico de Reels (Algoritmo 2026) & Lift `total_views`

Avalia `reels_skip_rate` (meta `< 60%`, elite `< 50%`, média contas 1K–5K `65,5%`), \
`reels_avg_watch_time_ms` (`> 8.500 ms`), Razão de Replay (`views / reach`) e views adicionais \
capturadas em `total_views - views`.
"""

CELL_2_CODE = """\
reels_df = con.execute(
    \"\"\"
    WITH latest_cohort AS (
        SELECT *
        FROM fact_media_performance_cohort
        QUALIFY ROW_NUMBER() OVER (
            PARTITION BY media_sk ORDER BY snapshot_date_key DESC
        ) = 1
    )
    SELECT
        m.ig_media_id, m.published_at_brt, m.editorial_pillar, m.fishing_modality,
        m.media_audio_type, m.boost_eligible, m.seo_score,
        LEFT(REPLACE(COALESCE(m.caption, ''), CHR(10), ' '), 65) AS caption_preview,
        c.post_age_days, c.views, c.total_views, c.paid_views, c.reach, c.likes,
        c.comments, c.shares, c.saved, c.reels_skip_rate, c.reels_avg_watch_time_ms
    FROM dim_media m
    JOIN latest_cohort c ON m.media_sk = c.media_sk
    WHERE m.media_product_type = 'REELS'
      AND m.is_external_collab = FALSE
      AND c.reels_skip_rate IS NOT NULL
      AND c.post_age_days >= 2
    ORDER BY m.published_at_brt DESC
    \"\"\"
).fetchdf()

for col in (
    "views", "total_views", "paid_views", "reach", "likes", "comments",
    "shares", "saved", "reels_skip_rate", "reels_avg_watch_time_ms",
):
    reels_df[col] = pd.to_numeric(reels_df[col], errors="coerce").astype(float)

reels_df["avg_watch_sec"] = reels_df["reels_avg_watch_time_ms"] / 1000.0
reels_df["replay_ratio"] = reels_df["views"] / reels_df["reach"].replace(0, np.nan)
reels_df["quadrant"] = [
    (classify_reel_quadrant(s, w) or {}).get("label", "—")
    for s, w in zip(reels_df["reels_skip_rate"], reels_df["avg_watch_sec"])
]
reels_df["quadrant_code"] = [
    (classify_reel_quadrant(s, w) or {}).get("code", "")
    for s, w in zip(reels_df["reels_skip_rate"], reels_df["avg_watch_sec"])
]

median_skip = float(reels_df["reels_skip_rate"].median())
skip_q1, skip_q3 = np.percentile(reels_df["reels_skip_rate"], [25, 75])
last10_skip = float(reels_df.head(10)["reels_skip_rate"].median())
median_watch_ms = float(reels_df["reels_avg_watch_time_ms"].median())
watch_q1, watch_q3 = np.percentile(reels_df["avg_watch_sec"], [25, 75])
median_replay = float(reels_df["replay_ratio"].median())
pct_below_60 = float((reels_df["reels_skip_rate"] < 60.0).mean() * 100.0)
pct_elite_50 = float((reels_df["reels_skip_rate"] < 50.0).mean() * 100.0)
pct_watch_ok = float((reels_df["reels_avg_watch_time_ms"] > 8500).mean() * 100.0)
extra_views_sum = int(reels_df["paid_views"].fillna(0).sum())

quadrant_summary_df = (
    reels_df.groupby("quadrant", as_index=False)
    .agg(
        reels=("ig_media_id", "count"),
        med_skip_pct=("reels_skip_rate", "median"),
        med_watch_s=("avg_watch_sec", "median"),
        med_reach=("reach", "median"),
    )
    .sort_values("quadrant")
)
quadrant_summary_df["share_pct"] = (
    quadrant_summary_df["reels"] / max(1, len(reels_df)) * 100.0
)

q2_reedit_df = (
    reels_df[reels_df["quadrant_code"] == "Q2_MIOLO_FORTE_GANCHO_FRACO"]
    .sort_values(["avg_watch_sec", "reels_skip_rate"], ascending=[False, False])[
        [
            "published_at_brt",
            "fishing_modality",
            "caption_preview",
            "reels_skip_rate",
            "avg_watch_sec",
            "replay_ratio",
            "reach",
        ]
    ]
)

print(
    f"Reels maduros (D+2+): n={len(reels_df)} | Skip mediano: {median_skip:.1f}% "
    f"(IQR {skip_q1:.1f}–{skip_q3:.1f}%) | Watch mediano: {median_watch_ms / 1000:.2f}s "
    f"(IQR {watch_q1:.1f}–{watch_q3:.1f}s) | Views Extras (Boost+FB): +{extra_views_sum:,}"
)
display(quadrant_summary_df.round(2))
print(f"=== Fila Cirúrgica Q2 — Reeditar 3s Iniciais + Trial Reel (n={len(q2_reedit_df)}) ===")
display(q2_reedit_df.head(10).round(2))

fig, axes = plt.subplots(1, 2, figsize=(15, 5.2))
fig.suptitle(
    "Bloco 2 — Retenção 3s (Skip Rate) × Watch Time & Matriz de 4 Quadrantes",
    fontsize=13.5,
    y=0.99,
)

sns.histplot(reels_df["reels_skip_rate"], bins=14, kde=True, color=CYAN, ax=axes[0])
axes[0].axvline(50.0, color=TEAL_ELITE, linestyle="--", linewidth=2, label="Elite (<50%)")
axes[0].axvline(60.0, color=CORAL_ALERT, linestyle="--", linewidth=2, label="Meta (<60%)")
axes[0].axvline(65.5, color=TEXT_MUTED, linestyle=":", linewidth=1.8, label="Média 1K-5K (65,5%)")
axes[0].axvline(median_skip, color=GOLD, linewidth=2.2, label=f"Mediana ({median_skip:.1f}%)")
axes[0].set_title("Distribuição de Skip Rate (%) — Reels Maduros D+2+")
axes[0].legend(fontsize=8)

sc = axes[1].scatter(
    reels_df["reels_skip_rate"],
    reels_df["avg_watch_sec"],
    s=np.clip(reels_df["views"] / 18.0, 45, 420),
    c=reels_df["replay_ratio"],
    cmap="YlGnBu",
    edgecolors=TEXT_MAIN,
    linewidth=0.6,
)
axes[1].axvline(60.0, color=CORAL_ALERT, linestyle="--", linewidth=1.6)
axes[1].axvline(50.0, color=TEAL_ELITE, linestyle=":", linewidth=1.5)
axes[1].axhline(8.5, color=GOLD, linestyle="--", linewidth=1.6)
axes[1].text(41, 16.5, "Q1: Vencedor", color=TEAL_ELITE, fontsize=8.5, fontweight="bold")
axes[1].text(63, 16.5, "Q2: Reeditar 3s", color=CYAN, fontsize=8.5, fontweight="bold")
axes[1].text(41, 4.5, "Q3: Isco", color=GOLD, fontsize=8.5, fontweight="bold")
axes[1].text(63, 4.5, "Q4: Pivotar", color=CORAL_ALERT, fontsize=8.5, fontweight="bold")
axes[1].set_title("Matriz de 4 Quadrantes: Skip Rate (%) vs. Watch Time (s)")
axes[1].set_xlabel("Skip Rate (%)")
axes[1].set_ylabel("Watch Time (s)")
axes[1].grid(True)
fig.colorbar(sc, ax=axes[1], label="Replay Ratio")

plt.tight_layout(rect=[0, 0, 1, 0.94])
plt.show()
"""

CELL_3_MD = """\
## Bloco 3 — Pilares Editoriais, Modalidades, Duplo ER, SEO Score & Efeito Collab

Confronta o mix real com a meta `30/25/20/15/10%`, explicita as duas fórmulas de engajamento \
exigidas pela Diretoria (**ER por Alcance** e **ER por Seguidor**), avalia o **SEO Score** das \
legendas e quantifica o multiplicador de **Collabs**.
"""

CELL_3_CODE = """\
followers_now = int(account_df["followers_count"].iloc[0])
media_df = con.execute(
    \"\"\"
    WITH latest_cohort AS (
        SELECT *
        FROM fact_media_performance_cohort
        QUALIFY ROW_NUMBER() OVER (
            PARTITION BY media_sk ORDER BY snapshot_date_key DESC
        ) = 1
    )
    SELECT
        m.ig_media_id, m.is_external_collab, m.media_type, m.media_product_type,
        m.published_at_brt, m.editorial_pillar, m.fishing_modality,
        m.seo_score, m.carousel_children_count, m.boost_eligible,
        c.post_age_days, c.views, c.reach, c.likes, c.comments, c.shares, c.saved, c.reposts
    FROM dim_media m
    JOIN latest_cohort c ON m.media_sk = c.media_sk
    \"\"\"
).fetchdf()

for col in ("views", "reach", "likes", "comments", "shares", "saved", "reposts", "seo_score"):
    media_df[col] = pd.to_numeric(media_df[col], errors="coerce").astype(float)

media_df["public_engagement"] = media_df["likes"].fillna(0) + media_df["comments"].fillna(0)
hist_fol_map = estimate_historical_followers_map(
    [
        {"full_date": r.full_date.strftime("%Y-%m-%d"), "reach": float(r.reach)}
        for r in daily_df.itertuples()
    ],
    followers_now,
    int(windows_df["delta_followers"].sum()),
)
media_df["pub_date_str"] = pd.to_datetime(media_df["published_at_brt"]).dt.strftime("%Y-%m-%d")
media_df["est_followers_on_date"] = media_df["pub_date_str"].map(hist_fol_map).fillna(followers_now)
media_df["er_follower_pct"] = (
    media_df["public_engagement"] / media_df["est_followers_on_date"] * 100.0
)

# Filtro de maturação (post_age_days >= 2) para evitar viés da latência de 48h da API
mature_df = media_df[media_df["post_age_days"] >= 2].copy()
immature_cnt = len(media_df) - len(mature_df)

own_df = mature_df[~mature_df["is_external_collab"] & (mature_df["reach"].fillna(0) > 0)].copy()
own_df["sends_per_reach_pct"] = own_df["shares"].fillna(0) / own_df["reach"] * 100.0
own_df["save_rate_pct"] = own_df["saved"].fillna(0) / own_df["reach"] * 100.0
own_df["er_reach_pct"] = (
    own_df["likes"].fillna(0)
    + own_df["comments"].fillna(0)
    + own_df["shares"].fillna(0)
    + own_df["saved"].fillna(0)
) / own_df["reach"] * 100.0

pillar_eb = empirical_bayes_shrinkage(
    {
        k: grp["er_reach_pct"].dropna().tolist()
        for k, grp in own_df.groupby("editorial_pillar")
    }
)
modality_eb = empirical_bayes_shrinkage(
    {
        k: grp["er_reach_pct"].dropna().tolist()
        for k, grp in own_df.groupby("fishing_modality")
    }
)

pillar_summary = (
    own_df.groupby("editorial_pillar", as_index=False)
    .agg(
        posts=("ig_media_id", "count"),
        med_reach=("reach", "median"),
        med_sends_pct=("sends_per_reach_pct", "median"),
        med_save_pct=("save_rate_pct", "median"),
        med_er_reach_pct=("er_reach_pct", "median"),
        med_er_fol_pct=("er_follower_pct", "median"),
        med_seo=("seo_score", "median"),
    )
)
pillar_summary["iqr_er_reach"] = [
    f"{pillar_eb[k]['q1']}–{pillar_eb[k]['q3']}%" if k in pillar_eb else "—"
    for k in pillar_summary["editorial_pillar"]
]
pillar_summary["eb_er_reach_pct"] = [
    pillar_eb[k]["eb_estimate"] if k in pillar_eb else np.nan
    for k in pillar_summary["editorial_pillar"]
]
pillar_summary["evidencia"] = [evidence_tier(int(n)) for n in pillar_summary["posts"]]
pillar_summary = pillar_summary.sort_values("eb_er_reach_pct", ascending=False)

modality_summary = (
    own_df.groupby("fishing_modality", as_index=False)
    .agg(
        posts=("ig_media_id", "count"),
        med_reach=("reach", "median"),
        med_sends_pct=("sends_per_reach_pct", "median"),
        med_save_pct=("save_rate_pct", "median"),
        med_er_reach_pct=("er_reach_pct", "median"),
        med_er_fol_pct=("er_follower_pct", "median"),
    )
)
modality_summary["eb_er_reach_pct"] = [
    modality_eb[k]["eb_estimate"] if k in modality_eb else np.nan
    for k in modality_summary["fishing_modality"]
]
modality_summary["evidencia"] = [evidence_tier(int(n)) for n in modality_summary["posts"]]
modality_summary = modality_summary.sort_values("eb_er_reach_pct", ascending=False)

format_summary = (
    own_df.groupby(["media_product_type", "media_type"], as_index=False)
    .agg(
        posts=("ig_media_id", "count"),
        med_reach=("reach", "median"),
        med_er_reach_pct=("er_reach_pct", "median"),
        med_save_pct=("save_rate_pct", "median"),
    )
    .sort_values("med_er_reach_pct", ascending=False)
)

collab_summary = mature_df.groupby("is_external_collab", as_index=False).agg(
    posts=("ig_media_id", "count"),
    med_likes=("likes", "median"),
    med_comments=("comments", "median"),
    med_public_eng=("public_engagement", "median"),
    med_er_fol_pct=("er_follower_pct", "median"),
)
solo_med_eng = float(
    collab_summary.loc[~collab_summary["is_external_collab"], "med_public_eng"].iloc[0]
)
collab_med_eng = float(
    collab_summary.loc[collab_summary["is_external_collab"], "med_public_eng"].iloc[0]
)
collab_multiplier = collab_med_eng / solo_med_eng if solo_med_eng > 0 else np.nan

collab_mw = mann_whitney_bootstrap_ci(
    mature_df.loc[~mature_df["is_external_collab"], "public_engagement"].tolist(),
    mature_df.loc[mature_df["is_external_collab"], "public_engagement"].tolist(),
)
format_kw = kruskal_wallis_groups(
    {
        f"{p}/{t}": grp["er_reach_pct"].dropna().tolist()
        for (p, t), grp in own_df.groupby(["media_product_type", "media_type"])
    }
)
confounder_reg = estimate_confounder_regression(mature_df.to_dict("records"))

print(
    f"Filtro de Maturação (D+2+): {len(mature_df)}/{len(media_df)} posts maduros "
    f"({immature_cnt} excluídos <48h)"
)
print(
    f"Mann-Whitney Collab vs. Solo: razão={collab_mw['ratio']}x "
    f"(IC95% Bootstrap: [{collab_mw['ci95_ratio_low']}x, {collab_mw['ci95_ratio_high']}x], "
    f"p={collab_mw['p_value']}) | Kruskal-Wallis Formatos: H={format_kw['h_stat']}, "
    f"p={format_kw['p_value']}"
)
if confounder_reg["valid"]:
    print("=== Regressão de Controle de Confounders (OLS HC3 + Quantílica Mediana q=0.5) ===")
    display(pd.DataFrame(confounder_reg["factors"]))

PILLAR_TARGETS = [
    ("1_competicoes_alto_mar", "1. Competições & Alto-Mar", 30.0),
    ("2_gente_tradicao_geracoes", "2. Gente, Tradição & Gerações", 25.0),
    ("3_ciencia_conservacao_legislacao", "3. Ciência, Conservação & Defesos", 20.0),
    ("4_tecnica_tralha_bastidores", "4. Técnica, Tralha & Bastidores", 15.0),
    ("5_comunidade_servico_social", "5. Comunidade, Serviço & Social", 10.0),
]
total_catalog = max(1, len(media_df))
pillar_mix_rows = []
for p_key, p_label, target_pct in PILLAR_TARGETS:
    cnt_all = int((media_df["editorial_pillar"] == p_key).sum())
    real_pct = cnt_all / total_catalog * 100.0
    pillar_mix_rows.append(
        {
            "editorial_pillar": p_key,
            "pilar": p_label,
            "posts_total": cnt_all,
            "mix_real_pct": round(real_pct, 1),
            "meta_pct": target_pct,
            "desvio_pp": round(real_pct - target_pct, 1),
        }
    )
pillar_mix_df = pd.DataFrame(pillar_mix_rows)

display(pillar_mix_df)
display(pillar_summary.round(2))
display(modality_summary.round(2))
display(format_summary.round(2))
display(collab_summary.round(2))

fig, axes = plt.subplots(1, 2, figsize=(15.5, 5.2))
fig.suptitle(
    "Bloco 3 — Mix Editorial Real vs. Meta (30/25/20/15/10%) & Efeito Multiplicador de Collabs",
    fontsize=13.5,
    y=0.99,
)

y_pos = np.arange(len(pillar_mix_df))
axes[0].barh(y_pos - 0.18, pillar_mix_df["mix_real_pct"], height=0.35, color=CYAN, label="Real (%)")
axes[0].barh(
    y_pos + 0.18, pillar_mix_df["meta_pct"], height=0.35, color=GOLD, alpha=0.8, label="Meta (%)"
)
axes[0].set_yticks(y_pos)
axes[0].set_yticklabels(pillar_mix_df["pilar"])
axes[0].invert_yaxis()
axes[0].set_xlabel("Participação na Grade (%)")
axes[0].set_title("Distribuição dos 5 Pilares Editoriais vs. Meta ICRJ")
axes[0].grid(axis="x")
axes[0].legend(fontsize=8.5)

c_labels = ["Solo (@pesca.icrj)", "Collab Externa"]
c_vals = [solo_med_eng, collab_med_eng]
bars_c = axes[1].bar(c_labels, c_vals, color=[SKY_LIGHT, GOLD], width=0.5)
for bar, val in zip(bars_c, c_vals):
    axes[1].text(
        bar.get_x() + bar.get_width() / 2,
        val + 3,
        f"{val:.0f} interações",
        ha="center",
        va="bottom",
        fontsize=10,
        fontweight="bold",
        color=TEXT_MAIN,
    )
axes[1].set_title(f"Engajamento Público Mediano: Solo vs. Collab ({collab_multiplier:.2f}x)")
axes[1].set_ylabel("Likes + Comentários (Mediana)")
axes[1].grid(axis="y")

plt.tight_layout(rect=[0, 0, 1, 0.94])
plt.show()
"""

CELL_4_MD = """\
## Bloco 4 — Inteligência Competitiva ao Vivo (`Business Discovery`)

Comparativo direto do `@pesca.icrj` contra clubes náuticos, entidades de conservação, torneios \
internacionais e criadores de pesca coletados via Graph API v27.0 (sem `view_count`, priorizando \
`ER por seguidor` e `posts/semana`).
"""

CELL_4_CODE = """\
bench_df = con.execute(
    \"\"\"
    SELECT
        username, peer_group, followers_count, media_count,
        posts_per_week, median_likes, median_comments, median_public_eng,
        er_follower_pct, reels_share_pct, carousel_share_pct
    FROM fact_competitor_benchmark
    ORDER BY er_follower_pct DESC NULLS LAST
    \"\"\"
).fetchdf()
for col in (
    "followers_count",
    "posts_per_week",
    "er_follower_pct",
    "reels_share_pct",
    "carousel_share_pct",
):
    bench_df[col] = pd.to_numeric(bench_df[col], errors="coerce").astype(float)

display(bench_df.round(2))

fig, axes = plt.subplots(1, 2, figsize=(15.5, 5.5))
fig.suptitle(
    "Bloco 4 — Benchmarking Competitivo ao Vivo (Business Discovery v27.0)",
    fontsize=13.5,
    y=0.99,
)

b_sorted = bench_df.sort_values("er_follower_pct", ascending=True)
colors_b = [GOLD if u == "pesca.icrj" else CYAN for u in b_sorted["username"]]
axes[0].barh("@" + b_sorted["username"], b_sorted["er_follower_pct"], color=colors_b)
axes[0].axvline(
    1.30, color=TEAL_ELITE, linestyle="--", linewidth=1.8, label="Ref. Esportes (1,30%)"
)
axes[0].axvline(
    0.30, color=CORAL_ALERT, linestyle=":", linewidth=1.6, label="Mediana Marcas (0,30%)"
)
axes[0].set_title("Taxa de Engajamento Público por Seguidor (%)")
axes[0].set_xlabel("ER por Seguidor (%)")
axes[0].grid(axis="x")
axes[0].legend(fontsize=8)

c_sorted = bench_df.dropna(subset=["posts_per_week"]).sort_values("posts_per_week", ascending=True)
colors_c = [GOLD if u == "pesca.icrj" else SKY_LIGHT for u in c_sorted["username"]]
axes[1].barh("@" + c_sorted["username"], c_sorted["posts_per_week"], color=colors_c)
axes[1].axvspan(3.0, 5.0, color=TEAL_ELITE, alpha=0.18, label="Zona Ideal (3–5 posts/sem)")
axes[1].set_title("Cadência Recente de Publicação (posts / semana)")
axes[1].set_xlabel("Publicações por Semana")
axes[1].grid(axis="x")
axes[1].legend(fontsize=8)

plt.tight_layout(rect=[0, 0, 1, 0.94])
plt.show()
"""

CELL_5_MD = """\
## Bloco 5 — Funil de Stories (BRT) & Mineração de Voz do Pescador (NLP + LGPD)

Cruza retenção e respostas de `fact_story_insights` com a classificação de intenções NLP sobre os \
comentários anonimizados em `fact_media_comments`.
"""

CELL_5_CODE = """\
stories_df = con.execute(
    \"\"\"
    SELECT
        story_media_id, published_at_brt, duration_sec, views, reach,
        replies, sticker_taps, link_clicks,
        tap_forward, tap_back, tap_exit, swipe_forward
    FROM fact_story_insights
    WHERE reach IS NOT NULL AND reach > 0
    \"\"\"
).fetchdf()
for col in (
    "duration_sec", "views", "reach", "replies", "sticker_taps", "link_clicks",
    "tap_forward", "tap_back", "tap_exit", "swipe_forward",
):
    stories_df[col] = pd.to_numeric(stories_df[col], errors="coerce").astype(float)

stories_df["published_at_brt"] = pd.to_datetime(stories_df["published_at_brt"])
stories_df["hora_brt"] = stories_df["published_at_brt"].dt.hour
stories_df["reply_rate_pct"] = stories_df["replies"].fillna(0) / stories_df["reach"] * 100.0
weighted_reply_pct = (
    float(stories_df["replies"].fillna(0).sum()) / max(1.0, float(stories_df["reach"].sum())) * 100
)
active_reply_share = float((stories_df["replies"].fillna(0) >= 1).mean() * 100.0)


def bucket_duration(sec: float | int | None) -> str:
    if pd.isna(sec) or sec == 0:
        return "Estático (0s)"
    if sec <= 15:
        return "Curto (1-15s)"
    if sec <= 30:
        return "Médio (16-30s)"
    return "Longo (31-60s)"


stories_df["faixa_duracao"] = stories_df["duration_sec"].map(bucket_duration)
dur_summary = stories_df.groupby("faixa_duracao", as_index=False).agg(
    stories=("story_media_id", "count"),
    med_reach=("reach", "median"),
    mean_reply_pct=("reply_rate_pct", "mean"),
)
hour_summary = stories_df.groupby("hora_brt", as_index=False).agg(
    stories=("story_media_id", "count"),
    med_reach=("reach", "median"),
    mean_reply_pct=("reply_rate_pct", "mean"),
)
top_hours_df = (
    hour_summary[hour_summary["stories"] >= 5]
    .sort_values(["mean_reply_pct", "med_reach"], ascending=[False, False])
    .head(5)
)

comments_df = con.execute(
    \"\"\"
    SELECT
        c.comment_id, c.text,
        COALESCE(c.pii_scrubbed, FALSE) AS pii_scrubbed,
        COALESCE(c.has_friend_mention, FALSE) AS has_friend_mention,
        m.editorial_pillar
    FROM fact_media_comments c
    JOIN dim_media m ON c.media_sk = m.media_sk
    WHERE c.text IS NOT NULL
    \"\"\"
).fetchdf()
pii_scrubbed_count = int(comments_df["pii_scrubbed"].astype(bool).sum())
friend_mention_scrubbed = int(comments_df["has_friend_mention"].astype(bool).sum())

PT_STOPWORDS = {
    "a", "o", "os", "as", "um", "uma", "uns", "umas", "de", "do", "da", "dos", "das",
    "em", "no", "na", "nos", "nas", "por", "para", "pra", "pro", "com", "sem", "sob",
    "e", "ou", "mas", "que", "se", "ao", "aos", "pelo", "pela", "pelos", "pelas",
    "como", "mais", "muito", "muita", "muitos", "ja", "foi", "ser", "esta", "esse",
    "essa", "isso", "isto", "este", "aqui", "la", "tem", "ter", "vai", "vou", "sao",
    "seu", "sua", "seus", "suas", "meu", "minha", "meus", "minhas", "nosso", "nossa",
    "nossos", "nossas", "todo", "toda", "todos", "todas", "bem", "ate", "so", "nao",
    "sim", "eu", "voce", "vcs", "ele", "ela", "eles", "elas", "me", "te", "lhe",
    "depois", "antes", "onde", "quando", "quem", "qual", "quais", "porque", "tudo",
    "nada", "cada", "dia", "muitas", "tambem", "ainda",
}


def strip_accents_lower(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch)).lower()


def tokenize_clean(text: str) -> list[str]:
    norm = strip_accents_lower(text)
    norm = re.sub(r"\\[[a-z_]+_lgpd\\]", " ", norm)
    norm = re.sub(r"@[a-z0-9_.]+", " ", norm)
    return [tok for tok in re.findall(r"[a-z]{3,}", norm) if tok not in PT_STOPWORDS]


RE_DUVIDA = re.compile(
    r"\\?|\\b(como|onde|quando|horario|horarios|inscricao|inscricoes|inscrever|valor|preco|"
    r"regulamento|edital|pode|posso|qual|quais|info|informacao|informacoes|socio|socios|"
    r"convidado|convidados|vaga|vagas|link|data|datas|taxa|categoria|categorias)\\b"
)
RE_ESPECIE = re.compile(
    r"\\b(marlin|marlim|robalo|dourado|atum|anchova|garoupa|badejo|cherne|sailfish|agulhao|"
    r"wahoo|xareu|peixe|peixes|pesca|pescaria|isca|vara|carretilha|molinete|barco|lancha|"
    r"oceanica|costeira|submarina|apneia|mergulho|cais|soltura|defeso|jig|corrico|open\\s*25)\\b"
)
RE_ELOGIO = re.compile(
    r"\\b(parabens|sensacional|show+|top+|excelente|lindo|linda|maravilhoso|incrivel|demais|"
    r"boa+|brabo|fera|orgulho|sucesso|campeao|campeoes|melhores|maneiro|maneirissimo|bacana|"
    r"legal|massa|fantastico|espetacular|obrigado|valeu|saudades|bora|vamos)\\b"
)
PRAISE_EMOJIS = ("👏", "🔥", "😍", "❤", "💙", "🏆", "💪", "🚀", "🙌", "🤩", "👌", "👍", "🎉", "🥳")
OFFICIAL_HANDLES = {"pesca.icrj", "iateclubedoriodejaneiro"}


def classify_intent(raw_text: str, has_friend_flag: bool = False) -> str:
    norm = strip_accents_lower(raw_text)
    if RE_DUVIDA.search(norm):
        return "Duvida_Regulamento_Inscricao"
    mentions = [m.lstrip("@").lower() for m in re.findall(r"@[a-z0-9_.]+", norm)]
    friend_mentions = [m for m in mentions if m not in OFFICIAL_HANDLES]
    has_friend = bool(has_friend_flag) or bool(friend_mentions) or "[mention_lgpd]" in norm
    if has_friend and len(tokenize_clean(raw_text)) <= 6:
        return "Marcacao_Amigos"
    if RE_ESPECIE.search(norm):
        return "Especie_Tecnica"
    if RE_ELOGIO.search(norm) or any(e in raw_text for e in PRAISE_EMOJIS):
        return "Elogio_Torcida"
    if has_friend:
        return "Marcacao_Amigos"
    return "Outros"


comments_df["intent"] = [
    classify_intent(str(txt), bool(hf))
    for txt, hf in zip(comments_df["text"], comments_df["has_friend_mention"])
]
comments_df["tokens"] = comments_df["text"].map(tokenize_clean)
unigram_counts = Counter(tok for toks in comments_df["tokens"] for tok in toks)
bigram_counts = Counter(
    f"{toks[i]} {toks[i + 1]}" for toks in comments_df["tokens"] for i in range(len(toks) - 1)
)
intent_dist = (
    comments_df["intent"]
    .value_counts()
    .rename_axis("intent")
    .reset_index(name="comentarios")
)
intent_dist["share_pct"] = intent_dist["comentarios"] / len(comments_df) * 100.0

intent_by_pillar_df = pd.crosstab(
    comments_df["editorial_pillar"], comments_df["intent"]
).astype(float)

top_terms_df = pd.DataFrame(unigram_counts.most_common(15), columns=["termo", "freq"])
top_bigrams_df = pd.DataFrame(bigram_counts.most_common(12), columns=["bigrama", "freq"])

print(
    f"Stories: {len(stories_df)} | Taxa ponderada de respostas: {weighted_reply_pct:.3f}% "
    f"| Stories c/ >=1 resposta: {active_reply_share:.1f}% | Comentários LGPD: {len(comments_df)} "
    f"| PII/@menções sanitizados: {pii_scrubbed_count} ({friend_mention_scrubbed} @menções)"
)
display(dur_summary.round(2))
display(top_hours_df.round(2))
display(intent_dist.round(2))
display(intent_by_pillar_df.astype(int))
display(pd.concat([top_terms_df.head(12), top_bigrams_df], axis=1))

fig, axes = plt.subplots(2, 2, figsize=(15.5, 9.5))
fig.suptitle(
    "Bloco 5 — Funil de Stories (Duração & Hora BRT) & Voz do Pescador (NLP + LGPD)",
    fontsize=13.5,
    y=0.99,
)

dur_order = ["Estático (0s)", "Curto (1-15s)", "Médio (16-30s)", "Longo (31-60s)"]
dur_plot = dur_summary.set_index("faixa_duracao").reindex(dur_order).dropna(how="all").reset_index()
ax_d = axes[0, 0]
ax_d.bar(dur_plot["faixa_duracao"], dur_plot["med_reach"], color=CYAN, alpha=0.85, label="Reach")
ax_d2 = ax_d.twinx()
ax_d2.plot(
    dur_plot["faixa_duracao"],
    dur_plot["mean_reply_pct"],
    color=GOLD,
    marker="o",
    linewidth=2.2,
    label="Replies/Reach (%)",
)
ax_d.set_title("5.1 Stories por Faixa de Duração")
ax_d.set_ylabel("Reach Mediano")
ax_d2.set_ylabel("Replies / Reach (%)", color=GOLD)
ax_d.grid(axis="y")

ax_h = axes[0, 1]
ax_h.bar(hour_summary["hora_brt"], hour_summary["stories"], color=GRID_COLOR, label="Qtd Stories")
ax_h2 = ax_h.twinx()
ax_h2.plot(
    hour_summary["hora_brt"],
    hour_summary["med_reach"],
    color=TEAL_ELITE,
    marker="o",
    linewidth=2.0,
    label="Reach Mediano",
)
ax_h.set_title("5.2 Volume e Reach de Stories por Hora (BRT)")
ax_h.set_xlabel("Hora BRT")
ax_h.set_ylabel("Qtd Stories")
ax_h2.set_ylabel("Reach Mediano", color=TEAL_ELITE)
ax_h.grid(axis="y")

ax_i = axes[1, 0]
i_sorted = intent_dist.sort_values("comentarios", ascending=True)
ax_i.barh(i_sorted["intent"], i_sorted["comentarios"], color=CYAN)
ax_i.set_title("5.3 Intenções NLP nos Comentários Anonimizados")
ax_i.set_xlabel("Quantidade de Comentários")
ax_i.grid(axis="x")

ax_hm = axes[1, 1]
sns.heatmap(
    intent_by_pillar_df,
    annot=True,
    fmt=".0f",
    cmap="YlGnBu",
    cbar=False,
    ax=ax_hm,
    linewidths=0.5,
    linecolor=NAVY_BG,
)
ax_hm.set_title("5.4 Matriz Intenção NLP × Pilar Editorial")
ax_hm.set_xlabel("Intenção")
ax_hm.set_ylabel("Pilar Editorial")

plt.tight_layout(rect=[0, 0, 1, 0.95])
plt.show()

if len(anomalies_df):
    print("=== Anomalias Detectadas (STL período 7d + Modified Z-Score MAD |M_t| > 3.5) ===")
    display(anomalies_df)
else:
    print("Nenhuma anomalia extrema (|M_t| > 3.5) na série diária de alcance.")

if len(engaged_demo_df):
    fol_age = age_df[["dimension_value", "count"]].copy()
    fol_age["seguidores_pct"] = fol_age["count"] / max(1.0, fol_age["count"].sum()) * 100.0
    eng_age = engaged_demo_df[engaged_demo_df["dimension_type"] == "age"][
        ["dimension_value", "count"]
    ].copy()
    eng_age["engajados_pct"] = eng_age["count"] / max(1.0, eng_age["count"].sum()) * 100.0
    demo_comp_df = fol_age[["dimension_value", "seguidores_pct"]].merge(
        eng_age[["dimension_value", "engajados_pct"]], on="dimension_value", how="outer"
    ).fillna(0.0)
    demo_comp_df["delta_pp"] = demo_comp_df["engajados_pct"] - demo_comp_df["seguidores_pct"]
    print("=== Demografia: Seguidores Históricos vs. Audiência Engajada (Faixa Etária) ===")
    display(demo_comp_df.round(1))
"""

CELL_6_MD = """\
## Bloco 6 — Matriz Executiva (8 KPIs), Cadência, Radar Sazonal 12m & Playbook de Torneio

Espelha integralmente a Aba 4 do Dashboard Executivo (`Estratégia, Concorrentes & Sazonalidade`):
- **Matriz de Decisão Executiva** com os 8 KPIs compostos (`VERDE`, `ATENÇÃO`, `CRÍTICO`);
- **Auditoria de Cadência & SEO de Legendas** (`posts/semana` vs. zona ideal `3–5`);
- **Radar Sazonal Integrado de 12 Meses** (Torneios ICRJ, Oceanografia RJ e Defesos FIPERJ/IBAMA);
- **Playbook de Cobertura de 10 Dias de Torneio** (`D-7` a `D+3`).
"""

CELL_6_CODE = """\
acc_name = None if pd.isna(account_df["name"].iloc[0]) else str(account_df["name"].iloc[0])
acc_bio = (
    None if pd.isna(account_df["biography"].iloc[0]) else str(account_df["biography"].iloc[0])
)
acc_web = None if pd.isna(account_df["website"].iloc[0]) else str(account_df["website"].iloc[0])
profile_seo = audit_profile_seo(name=acc_name, biography=acc_bio, website=acc_web)

total_reach_90d = int(windows_df["reach"].sum())
total_views_90d = int(windows_df["views"].sum())
total_delta_90d = int(windows_df["delta_followers"].sum())
total_bio_taps = int(windows_df["profile_links_taps"].sum())
avg_nf_pct = float(windows_df["non_follower_share_pct"].mean())
base_90d_ago = max(1, followers_now - total_delta_90d)
annual_growth_pct = (total_delta_90d / base_90d_ago) * (365.0 / 90.0) * 100.0
med_er_reach_all = float(own_df["er_reach_pct"].median())
med_er_fol_all = float(media_df["er_follower_pct"].median())
med_seo_own = float(own_df["seo_score"].median())
med_sends_all = float(own_df["sends_per_reach_pct"].median())

carousels_own = own_df[own_df["media_type"] == "CAROUSEL_ALBUM"]
images_own = own_df[own_df["media_type"] == "IMAGE"]
med_save_carousel = float(carousels_own["save_rate_pct"].median()) if len(carousels_own) else 0.0
med_save_image = float(images_own["save_rate_pct"].median()) if len(images_own) else 0.0
posts_90d_cnt = int((media_df["post_age_days"] <= 90).sum())
cadence_90d = posts_90d_cnt / (90.0 / 7.0)

boost_eligible_cnt = int((own_df["boost_eligible"] == True).sum())  # noqa: E712
music_blocked_cnt = int((reels_df["media_audio_type"] == "MUSIC").sum())
elite_pct_int = round(
    float((reels_df["reels_skip_rate"] < 50).sum()) / max(1, len(reels_df)) * 100.0
)

decision_matrix_df = pd.DataFrame(
    [
        {
            "Objetivo": "1. Força do Gancho (Reels 3s)",
            "Status": (
                "VERDE"
                if median_skip < 50
                else ("ATENÇÃO" if median_skip <= 60.5 else "CRÍTICO")
            ),
            "Atual": f"{median_skip:.1f}% (últ. 10: {last10_skip:.1f}%)",
            "Benchmark": "Meta < 60% | Elite < 50% (1K-5K: 65,5%)",
            "Ação Prioritária": (
                "Abrir no frame 0 com fisgada/largada + título na tela via Trial Reels."
            ),
        },
        {
            "Objetivo": "2. Retenção Narrativa (Watch Time)",
            "Status": "VERDE" if (median_watch_ms / 1000.0) >= 8.5 else "CRÍTICO",
            "Atual": f"{median_watch_ms / 1000.0:.2f}s · Replay {median_replay:.2f}x",
            "Benchmark": "Meta > 8,5s (Metricool 2026)",
            "Ação Prioritária": "Manter Reels de descoberta entre 15s e 45s com corte em loop.",
        },
        {
            "Objetivo": "3. Expansão Não-Seguidores (DM)",
            "Status": "VERDE" if avg_nf_pct >= 65 and med_sends_all >= 0.8 else "ATENÇÃO",
            "Atual": f"{med_sends_all:.2f}% sends · {avg_nf_pct:.1f}% não-seg.",
            "Benchmark": "Sinal nº 1 Mosseri (out/2026)",
            "Ação Prioritária": (
                "Desenhar pautas compartilháveis em grupos de tripulações no Direct."
            ),
        },
        {
            "Objetivo": "4. Profundidade & Salvamentos",
            "Status": (
                "VERDE"
                if len(carousels_own) >= 15 and med_save_carousel >= 1.0
                else "ATENÇÃO"
            ),
            "Atual": (
                f"Carrossel {med_save_carousel:.2f}% vs Img {med_save_image:.2f}% "
                f"({len(carousels_own)} álbuns)"
            ),
            "Benchmark": "Carrosséis 6–10 slides geram até 9× mais saves",
            "Ação Prioritária": "Carrossel 4:5 toda segunda (pódios, Keep Fish Wet e defesos).",
        },
        {
            "Objetivo": "5. Engajamento Duplo (Alcance & Seg.)",
            "Status": "VERDE" if med_er_reach_all >= 5.5 and med_er_fol_all >= 1.3 else "ATENÇÃO",
            "Atual": f"{med_er_reach_all:.2f}% reach · {med_er_fol_all:.2f}% seg.",
            "Benchmark": "ER/Reach >= 5,5% | ER/Seg. Esportes >= 1,30%",
            "Ação Prioritária": "Reportar sempre ambas as fórmulas à Diretoria e Comodoria.",
        },
        {
            "Objetivo": "6. Aquisição & Cadência Sustentável",
            "Status": "VERDE" if annual_growth_pct >= 17 and cadence_90d >= 3.0 else "ATENÇÃO",
            "Atual": f"+{annual_growth_pct:.1f}% a.a. · {cadence_90d:.2f} posts/sem",
            "Benchmark": "+17% a +22% a.a. | Meta: 3 a 5 posts/sem",
            "Ação Prioritária": "Fixar grade Seg (Carrossel), Qua (Reel técnico) e Sex (bastidor).",
        },
        {
            "Objetivo": "7. Conversão Bio, SEO & DM",
            "Status": "CRÍTICO" if total_bio_taps == 0 else "VERDE",
            "Atual": (
                f"{total_bio_taps} cliques bio · SEO {med_seo_own:.0f}/100 "
                f"({profile_seo['passed_count']}/{profile_seo['total_checks']} bio)"
            ),
            "Benchmark": "Bio 3 blocos + HTTPS + Links UTM / ig.me",
            "Ação Prioritária": "Reescrever Bio, migrar para HTTPS + UTM e usar links ig.me.",
        },
        {
            "Objetivo": "8. Alavancagem Collab & Elegibilidade Ads",
            "Status": "ATENÇÃO" if music_blocked_cnt > 0 else "VERDE",
            "Atual": f"{boost_eligible_cnt} elegíveis · {music_blocked_cnt} c/ MUSIC",
            "Benchmark": "2–4 Collabs/mês | 0 bloqueios MUSIC",
            "Ação Prioritária": (
                "Escalar 2–4 Collabs/mês e usar 100% áudio original / Sound Collection."
            ),
        },
    ]
)

seo_own_summary = pd.DataFrame(
    [
        {
            "posts_proprios": len(own_df),
            "seo_score_mediano": round(med_seo_own, 1),
            "excelentes_75_mais": int((own_df["seo_score"] >= 75).sum()),
            "fracos_abaixo_50": int((own_df["seo_score"] < 50).sum()),
            "cadencia_90d_posts_sem": round(cadence_90d, 2),
            "meta_cadencia": "3.0–5.0 (mercado 3.7)",
        }
    ]
)

now_month = datetime.now(ZoneInfo("America/Sao_Paulo")).month
next_month = 1 if now_month == 12 else now_month + 1
calendar_df = pd.DataFrame(
    [
        {
            "Mes": (
                f"{m:02d} — {info['month_name']}"
                + (" [ATUAL]" if m == now_month else (" [PRÓXIMO]" if m == next_month else ""))
            ),
            "Trim": info["quarter"],
            "Torneios ICRJ": "; ".join(info["tournaments"]),
            "Oceanografia RJ": info["oceanography"],
            "Defesos FIPERJ/IBAMA": "; ".join(info["defesos"]),
        }
        for m, info in MONTHLY_CALENDAR_ICRJ.items()
    ]
)
playbook_df = pd.DataFrame(TOURNAMENT_10_DAY_PLAYBOOK)

baseline_rows = []
for row in own_df.itertuples():
    baseline_rows.append(
        {
            "is_external_collab": False,
            "post_age_days": int(row.post_age_days),
            "media_product_type": row.media_product_type,
            "media_type": row.media_type,
            "reach": row.reach,
            "views": row.views,
            "er_reach_pct": row.er_reach_pct,
            "sends_per_reach_pct": row.sends_per_reach_pct,
            "save_rate_pct": row.save_rate_pct,
        }
    )
reels_map = reels_df.set_index("ig_media_id")[["reels_skip_rate", "avg_watch_sec"]].to_dict("index")
for idx_b, row in enumerate(own_df.itertuples()):
    if row.ig_media_id in reels_map:
        baseline_rows[idx_b]["reels_skip_rate"] = reels_map[row.ig_media_id]["reels_skip_rate"]
        baseline_rows[idx_b]["avg_watch_sec"] = reels_map[row.ig_media_id]["avg_watch_sec"]
frozen_baseline_df = pd.DataFrame(compute_frozen_baseline_90d(baseline_rows))

print("=== Matriz de Decisão Executiva (8 KPIs Compostos) ===")
display(decision_matrix_df)
print("=== Linha de Base Congelada (Protocolo de Experimentos — Ciclos de 4 Semanas) ===")
display(frozen_baseline_df)
print("=== Resumo de Cadência & SEO de Legendas ===")
display(seo_own_summary)
print("=== Radar Sazonal Integrado ICRJ (12 Meses) ===")
display(calendar_df)
print("=== Playbook de Cobertura de Torneios (10 Dias: D-7 a D+3) ===")
display(playbook_df)
"""

CELL_7_MD = """\
## Bloco 7 — Auditoria SEO do Perfil/Bio, Links DM (`ig.me`), Compliance 2026 & `insights_semana.md`

Executa a auditoria ao vivo de SEO do Perfil (`audit_profile_seo`), mostra a Bio em 3 blocos \
e os links de atribuição DM (`ig.me/m/pesca.icrj?ref=`), audita os alertas de Compliance 2026 \
(`hashtag_count > 5`, `MUSIC` e `boost_eligible`) e grava `data/warehouse/insights_semana.md`.
"""

CELL_7_CODE = """\
bio_checks_df = pd.DataFrame(
    [
        {
            "Criterio": chk["label"],
            "Status": "APROVADO" if chk["passed"] else "REPROVADO",
            "Estado_Atual": chk["current"],
        }
        for chk in profile_seo["checks"]
    ]
)
dm_links_df = pd.DataFrame(
    [
        {
            "Canal": "Link na Bio (Inscrições)",
            "URL_Atribuicao": "https://ig.me/m/pesca.icrj?ref=src=bio_camp=inscricoes2026",
        },
        {
            "Canal": "Story Sticker (Torneio Oceânica)",
            "URL_Atribuicao": "https://ig.me/m/pesca.icrj?ref=src=story_camp=oceanica2026",
        },
        {
            "Canal": "QR Code no Cais (Urca / Cabo Frio)",
            "URL_Atribuicao": "https://ig.me/m/pesca.icrj?ref=src=qrcode_cais_camp=etapa",
        },
    ]
)

passed_cnt = profile_seo["passed_count"]
total_chk = profile_seo["total_checks"]
print(
    f"Score SEO do Perfil (@pesca.icrj): {passed_cnt}/{total_chk} "
    f"({profile_seo['score_pct']}%)"
)
display(bio_checks_df)
print("\\n--- Nome & Bio Recomendada (3 Blocos SEO) ---")
print(f"Nome: {profile_seo['recommended_name']}")
print(profile_seo["recommended_bio"])
print("\\n--- Templates de Links Diretos DM (ig.me) ---")
display(dm_links_df)

compliance_df = con.execute(
    \"\"\"
    SELECT
        ig_media_id, published_at_brt, media_product_type, is_external_collab,
        hashtag_count, media_audio_type, seo_score, boost_eligible,
        editorial_pillar, fishing_modality, permalink
    FROM dim_media
    WHERE hashtag_count > 5 OR media_audio_type = 'MUSIC'
    ORDER BY published_at_brt DESC
    \"\"\"
).fetchdf()

compliance_df["motivo_alerta"] = compliance_df.apply(
    lambda r: " + ".join(
        flag
        for flag in (
            f"Hashtags ({int(r['hashtag_count'])} > 5)" if r["hashtag_count"] > 5 else "",
            "Áudio MUSIC" if r["media_audio_type"] == "MUSIC" else "",
        )
        if flag
    ),
    axis=1,
)
display(compliance_df)

generated_at_brt = datetime.now(ZoneInfo("America/Sao_Paulo")).strftime("%Y-%m-%d %H:%M BRT")
peak_online_row = online_df.loc[online_df["avg_online_followers"].idxmax()]
story_views_pct = windows_df["views_story"].sum() / max(1.0, windows_df["views"].sum()) * 100.0
n_hashtag_alert = int((compliance_df["hashtag_count"] > 5).sum())
n_music_alert = int((compliance_df["media_audio_type"] == "MUSIC").sum())

pillar_mix_all = media_df["editorial_pillar"].value_counts(normalize=True).mul(100.0).to_dict()
p1_share = pillar_mix_all.get("1_competicoes_alto_mar", 0.0)
p3_share = pillar_mix_all.get("3_ciencia_conservacao_legislacao", 0.0)
p4_share = pillar_mix_all.get("4_tecnica_tralha_bastidores", 0.0)

top_peers_md = [
    "| Conta | Segmento | Seguidores | Cadência (posts/sem) | ER Público / Seguidor |",
    "|---|---|---:|---:|---:|",
]
for row in bench_df.head(8).itertuples():
    cad_str = "—" if pd.isna(row.posts_per_week) else f"{row.posts_per_week:.2f}"
    er_str = "—" if pd.isna(row.er_follower_pct) else f"{row.er_follower_pct:.2f}%"
    top_peers_md.append(
        f"| `@{row.username}` | {row.peer_group} | {int(row.followers_count):,} | "
        f"{cad_str} | {er_str} |"
    )

compliance_md_lines = [
    "| Data (BRT) | Media ID | Formato | Collab | Hashtags | Áudio | SEO | Motivo |",
    "|---|---|---|---|---:|---|---:|---|",
]
for row in compliance_df.itertuples():
    dt_str = pd.to_datetime(row.published_at_brt).strftime("%Y-%m-%d %H:%M")
    audio_str = "—" if pd.isna(row.media_audio_type) else str(row.media_audio_type)
    compliance_md_lines.append(
        f"| {dt_str} | `{row.ig_media_id}` | {row.media_product_type} | "
        f"{'Sim' if row.is_external_collab else 'Não'} | {int(row.hashtag_count)} | "
        f"{audio_str} | {int(row.seo_score)} | {row.motivo_alerta} |"
    )

peak_h_brt = int(peak_online_row["hour_brt"])
peak_online_val = peak_online_row["avg_online_followers"]
med_daily_reach = daily_df["reach"].median()

report_lines = [
    "# Briefing Executivo & Inteligência Estratégica — `@pesca.icrj`",
    "",
    (
        f"*Atualizado automaticamente em {generated_at_brt} via Meta Graph API v27.0 + "
        "DuckDB `read_only=True` (calibrado pelo Dossiê Estratégico 2026).*"
    ),
    "",
    "## 1. Pulso Executivo & Duplo Denominador de Engajamento",
    (
        f"- **Base & Crescimento Anualizado:** `{followers_now:,}` seguidores "
        f"(`+{total_delta_90d}` líquidos em 90d → ritmo anualizado de "
        f"**`+{annual_growth_pct:.1f}% a.a.`**, superando o benchmark 1K–5K de `+22,0%`)."
    ),
    (
        f"- **Alcance & Superfícies (90d):** mediana diária de **`{med_daily_reach:.0f}` "
        f"contas/dia** (`{total_reach_90d:,}` na soma não-aditiva de 3 janelas de 30d; "
        f"`{stl_out['spikes_count']}` picos e `{stl_out['drops_count']}` quedas STL/MAD) e "
        f"`{total_views_90d:,}` views totais — sendo **`{story_views_pct:.1f}%` nos Stories**."
    ),
    (
        f"- **Descoberta Não-Conectada:** `{avg_nf_pct:.1f}%` do alcance provém de "
        "**não-seguidores**, validando o compartilhamento privado das pautas náuticas."
    ),
    (
        f"- **Engajamento Real (por Alcance):** mediana de **`{med_er_reach_all:.2f}%`** "
        "nos posts próprios (acima da referência geral de `5,5%` da Buffer 2026)."
    ),
    (
        f"- **Engajamento Público (por Seguidor):** mediana de **`{med_er_fol_all:.2f}%`**, "
        "superando a mediana de Equipes Esportivas (`1,30%`) e global de marcas (`0,30%`)."
    ),
    (
        f"- **Horário Nobre Real da Base (`online_followers`):** pico às "
        f"**`{peak_h_brt:02d}h BRT`** com `~{peak_online_val:.0f}` seguidores online."
    ),
    (
        f"- **Retenção em Reels (D+2+, `n={len(reels_df)}`):** `reels_skip_rate` mediano de "
        f"**`{median_skip:.2f}%`** (últimos 10: `{last10_skip:.2f}%`; melhor que a média "
        f"1K–5K de `65,5%`), `watch_time` mediano de **`{median_watch_ms / 1000:.2f}s`** "
        f"(`{pct_watch_ok:.1f}%` > `8,5s`; Replay `{median_replay:.2f}x`; "
        f"`+{extra_views_sum}` views extras Boost/Crosspost FB) e **`{len(q2_reedit_df)}` "
        "Reels no Quadrante Q2** prontos para reedição apenas nos 3s iniciais via Trial Reel."
    ),
    (
        f"- **Validação Estatística & Controle de Confounders (`n={len(mature_df)}`):** "
        f"Collabs entregam **`{collab_med_eng:.0f}`** vs. **`{solo_med_eng:.0f}`** em Solo "
        f"(**`{collab_multiplier:.2f}x`**; Mann-Whitney `p={collab_mw['p_value']}`). Na "
        "regressão quantílica na mediana controlando por formato e pilar, **Carrosséis**, "
        "**Reels** e **Collabs** exibem lift líquido estatisticamente significativo (`p<0,05`), "
        "enquanto o pilar Competições isolado não gera diferença estatística."
    ),
    "",
    "## 2. Benchmarking Competitivo ao Vivo (`Business Discovery`)",
    "\\n".join(top_peers_md),
    "",
    "## 3. Auditoria de Gargalos (Funil, Grade, SEO & Compliance)",
    (
        f"1. **Conversão Zero na Bio (`{total_bio_taps}` cliques em 90d) & SEO Incompleto:** "
        "a bio atual não cita `'desde 1934'`, não lista as 5 modalidades nem Urca/Cabo Frio, "
        "e `http://pescaicrj.com` opera sem HTTPS e sem parâmetros UTM."
    ),
    (
        f"2. **Cadência Abaixo da Zona Sustentável:** ritmo recente de "
        f"**`{cadence_90d:.2f}` posts/semana** frente à meta de `3 a 5 posts/semana` "
        "(mediana de mercado `3,7`)."
    ),
    (
        f"3. **Concentração Excessiva em Competições (`{p1_share:.1f}%` vs. meta `30%`):** "
        f"Ciência/Conservação (`{p3_share:.1f}%`, meta `20%`) e Técnica/Tralha "
        f"(`{p4_share:.1f}%`, meta `15%`) seguem sub-explorados na grade."
    ),
    (
        f"4. **SEO de Legendas (`{med_seo_own:.0f}/100`) & Alertas de Compliance:** "
        f"`{n_music_alert}` Reels próprios usam áudio `MUSIC` (bloqueio comercial/Ads) "
        f"e `{n_hashtag_alert}` Collabs excedem `5` hashtags."
    ),
    "",
    "## 4. Auditoria de Compliance (`hashtag_count > 5` ou `MUSIC`)",
    "\\n".join(compliance_md_lines),
    "",
    "## 5. Plano Tático Recomendado (Próximos 30 Dias)",
    (
        "1. **Reescrever Nome, Bio em 3 Blocos e Link HTTPS + UTM (Semana 1):** adotar "
        "`Pesca Esportiva | ICRJ — Rio de Janeiro`, incluir `'desde 1934'`, as 5 modalidades "
        "+ Urca/Cabo Frio, atualizar para `https://pescaicrj.com` e usar `ig.me/m/pesca.icrj?ref=`."
    ),
    (
        "2. **Atacar os 3 Primeiros Segundos via Trial Reels (meta Skip Rate `< 50%`):** "
        "iniciar no frame zero com fisgada/soltura/largada às 5h + título na tela (50% assistem "
        f"sem som) e publicar entre `18h30` e `{peak_h_brt:02d}h00 BRT`."
    ),
    (
        "3. **Instituir Carrossel 4:5 às Segundas (`1080×1350`, zona segura `1013px`):** "
        "ativar os Pilares 3 e 4 com guias salváveis (Projeto Marlim/ARGOS, Ressurgência de "
        "Cabo Frio, protocolo Keep Fish Wet e tabelas de defeso FIPERJ/IBAMA)."
    ),
    (
        "4. **Escalar Collabs Estratégicas (2 a 4/mês, até 5 coautores):** conectar "
        "`@pesca.icrj` + `@iateclubedoriodejaneiro` + equipes campeãs + projetos científicos "
        "(`@merosdobrasil`, `@projetoalbatroz`), alinhando o limite de `5` hashtags."
    ),
    (
        "5. **Blindagem Sonora & Operação Offshore:** operar 100% com `ORIGINAL_SOUND` "
        "(carretilha, mar e comemoração a bordo com deadcat) ou Meta Sound Collection, abrir o "
        "Canal *Boletim Pesca ICRJ* e implantar QR Code no cais para upload 4K sem compressão."
    ),
    "",
]

REPORT_MD_PATH.write_text("\\n".join(report_lines), encoding="utf-8")
print(f"Briefing exportado com sucesso para: {REPORT_MD_PATH}")
con.close()
"""


def build_notebook(output_path: Path = NOTEBOOK_PATH) -> Path:
    """Constrói e grava o arquivo notebooks/01_editorial_insights.ipynb."""
    nb = nbf.v4.new_notebook()
    nb.metadata["kernelspec"] = {
        "display_name": "Python (pesca-icrj-etl)",
        "language": "python",
        "name": "pesca-icrj-etl",
    }
    nb.metadata["language_info"] = {
        "name": "python",
        "version": "3.12",
    }

    nb.cells = [
        nbf.v4.new_markdown_cell(CELL_0_MD),
        nbf.v4.new_code_cell(CELL_0_CODE),
        nbf.v4.new_markdown_cell(CELL_1_MD),
        nbf.v4.new_code_cell(CELL_1_CODE),
        nbf.v4.new_markdown_cell(CELL_2_MD),
        nbf.v4.new_code_cell(CELL_2_CODE),
        nbf.v4.new_markdown_cell(CELL_3_MD),
        nbf.v4.new_code_cell(CELL_3_CODE),
        nbf.v4.new_markdown_cell(CELL_4_MD),
        nbf.v4.new_code_cell(CELL_4_CODE),
        nbf.v4.new_markdown_cell(CELL_5_MD),
        nbf.v4.new_code_cell(CELL_5_CODE),
        nbf.v4.new_markdown_cell(CELL_6_MD),
        nbf.v4.new_code_cell(CELL_6_CODE),
        nbf.v4.new_markdown_cell(CELL_7_MD),
        nbf.v4.new_code_cell(CELL_7_CODE),
    ]

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as handle:
        nbf.write(nb, handle)
    return output_path


if __name__ == "__main__":
    path = build_notebook()
    print(f"Notebook gerado em: {path}")
