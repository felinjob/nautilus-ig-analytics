"""Motor estatístico compartilhado entre FastAPI e Jupyter Notebook (v3.0).

Implementa rigor estatístico para métricas assimétricas de redes sociais:
- Detecção robusta de anomalias (STL + Iglewicz & Hoaglin Modified Z-Score / MAD);
- Quadrantes operacionais de Reels (Skip Rate × Watch Time);
- IQR (Q1–Q3), níveis de evidência amostral e Empirical Bayes Shrinkage;
- Testes não-paramétricos (Mann-Whitney U + Bootstrap IC 95%, Kruskal-Wallis);
- Controle de variáveis de confusão via regressão log-linear (OLS HC3) e quantílica (mediana);
- Linha de base congelada (90d–180d) para ciclos de experimentação de 4 semanas.
"""

from __future__ import annotations

import math
import warnings
from typing import Any

import numpy as np
import statsmodels.api as sm
from scipy import stats as sp_stats
from statsmodels.tsa.seasonal import STL

REEL_QUADRANT_META: dict[str, dict[str, str]] = {
    "Q1_VENCEDOR": {
        "label": "Q1 · Vencedor Completo",
        "action": "Escalar formato, ritmo e estrutura narrativa",
    },
    "Q2_MIOLO_FORTE_GANCHO_FRACO": {
        "label": "Q2 · Miolo Forte, Gancho Fraco",
        "action": "Reeditar apenas os 3s iniciais + título na tela e validar em Trial Reel",
    },
    "Q3_ISCO_SEM_ENTREGA": {
        "label": "Q3 · Isco Sem Entrega",
        "action": "Cortar vinhetas pós-gancho e alinhar promessa ao ritmo (30–60s)",
    },
    "Q4_DESALINHAMENTO": {
        "label": "Q4 · Desalinhamento Total",
        "action": "Não insistir na edição; pivotar pauta, ângulo ou formato",
    },
}


def classify_reel_quadrant(
    skip_rate: float | None,
    avg_watch_sec: float | None,
    *,
    skip_cutoff: float = 60.0,
    watch_cutoff: float = 8.5,
) -> dict[str, str] | None:
    """Classifica um Reel num dos 4 quadrantes operacionais (Skip Rate × Watch Time)."""
    if skip_rate is None or avg_watch_sec is None:
        return None
    if math.isnan(skip_rate) or math.isnan(avg_watch_sec):
        return None

    if skip_rate < skip_cutoff and avg_watch_sec >= watch_cutoff:
        code = "Q1_VENCEDOR"
    elif skip_rate >= skip_cutoff and avg_watch_sec >= watch_cutoff:
        code = "Q2_MIOLO_FORTE_GANCHO_FRACO"
    elif skip_rate < skip_cutoff and avg_watch_sec < watch_cutoff:
        code = "Q3_ISCO_SEM_ENTREGA"
    else:
        code = "Q4_DESALINHAMENTO"

    meta = REEL_QUADRANT_META[code]
    return {"code": code, "label": meta["label"], "action": meta["action"]}


def evidence_tier(n: int) -> str:
    """Classifica robustez amostral para evitar decisões sobre falsos positivos (n < 5)."""
    if n >= 8:
        return "Consolidado (n>=8)"
    if n >= 5:
        return "Moderado (5-7)"
    return "Exploratório (n<5)"


def iqr_stats(values: list[float | int | None]) -> dict[str, Any]:
    """Calcula n, mediana, Q1, Q3, IQR e nível de evidência amostral."""
    clean = [
        float(v) for v in values if v is not None and not (isinstance(v, float) and math.isnan(v))
    ]
    n = len(clean)
    if n == 0:
        return {
            "n": 0,
            "median": None,
            "q1": None,
            "q3": None,
            "iqr": None,
            "evidence_tier": evidence_tier(0),
        }
    arr = np.asarray(clean, dtype=float)
    q1, med, q3 = np.percentile(arr, [25.0, 50.0, 75.0])
    return {
        "n": n,
        "median": round(float(med), 2),
        "q1": round(float(q1), 2),
        "q3": round(float(q3), 2),
        "iqr": round(float(q3 - q1), 2),
        "evidence_tier": evidence_tier(n),
    }


def empirical_bayes_shrinkage(
    groups: dict[str, list[float]],
) -> dict[str, dict[str, Any]]:
    """Aplica Empirical Bayes Shrinkage em escala log1p sobre taxas por grupo.

    Grupos com n = 1 utilizam variância agrupada (pooled variance), evitando divisão por zero
    e puxando estimativas ruidosas para perto da média global da conta até ganharem volume.
    """
    cleaned: dict[str, np.ndarray] = {}
    for key, vals in groups.items():
        arr = np.asarray(
            [
                float(v)
                for v in vals
                if v is not None and not math.isnan(float(v)) and float(v) >= 0
            ],
            dtype=float,
        )
        if len(arr) > 0:
            cleaned[key] = arr

    if not cleaned:
        return {}

    all_log = np.concatenate([np.log1p(arr) for arr in cleaned.values()])
    mu_global = float(np.mean(all_log))

    # Variância intra-grupo agrupada (pooled) para proteger grupos com n = 1
    ss_within = 0.0
    df_within = 0
    for arr in cleaned.values():
        if len(arr) >= 2:
            lz = np.log1p(arr)
            ss_within += float(np.sum((lz - np.mean(lz)) ** 2))
            df_within += len(arr) - 1
    sigma2_pooled = (
        (ss_within / df_within) if df_within > 0 else float(np.var(all_log, ddof=1) or 0.05)
    )
    sigma2_pooled = max(sigma2_pooled, 1e-4)

    # Variância entre grupos (tau^2) quando há >= 3 grupos
    group_means = [float(np.mean(np.log1p(arr))) for arr in cleaned.values()]
    group_ns = [len(arr) for arr in cleaned.values()]
    if len(cleaned) >= 3:
        raw_between = float(np.var(group_means, ddof=1))
        avg_se2 = float(np.mean([sigma2_pooled / n for n in group_ns]))
        tau2 = max(raw_between - avg_se2, 1e-4)
    else:
        tau2 = max(float(np.var(all_log)) * 0.25, 1e-4)

    results: dict[str, dict[str, Any]] = {}
    for key, arr in cleaned.items():
        n = len(arr)
        lz = np.log1p(arr)
        ybar = float(np.mean(lz))
        # Usa variância agrupada para n < 3; combina empírica + agrupada para n >= 3
        s2_j = 0.5 * float(np.var(lz, ddof=1)) + 0.5 * sigma2_pooled if n >= 3 else sigma2_pooled
        se2_j = max(s2_j / n, 1e-6)
        b_j = se2_j / (se2_j + tau2)
        b_j = min(max(b_j, 0.0), 1.0)
        theta_log = (1.0 - b_j) * ybar + b_j * mu_global
        theta_eb = max(0.0, float(np.expm1(theta_log)))
        q1, med, q3 = np.percentile(arr, [25.0, 50.0, 75.0])
        results[key] = {
            "n": n,
            "raw_median": round(float(med), 2),
            "q1": round(float(q1), 2),
            "q3": round(float(q3), 2),
            "iqr": round(float(q3 - q1), 2),
            "eb_estimate": round(theta_eb, 2),
            "shrinkage_b": round(float(b_j), 3),
            "evidence_tier": evidence_tier(n),
        }

    return results


def mann_whitney_bootstrap_ci(
    group_a: list[float],
    group_b: list[float],
    *,
    n_boot: int = 2000,
    seed: int = 42,
) -> dict[str, Any]:
    """Teste U de Mann-Whitney (bicaudal) + IC 95% via Bootstrap para razão de medianas (B / A)."""
    a = np.asarray([float(v) for v in group_a if v is not None and not math.isnan(float(v))])
    b = np.asarray([float(v) for v in group_b if v is not None and not math.isnan(float(v))])
    if len(a) < 2 or len(b) < 2:
        return {
            "valid": False,
            "n_a": len(a),
            "n_b": len(b),
            "median_a": round(float(np.median(a)), 2) if len(a) else None,
            "median_b": round(float(np.median(b)), 2) if len(b) else None,
            "ratio": None,
            "ci95_ratio_low": None,
            "ci95_ratio_high": None,
            "u_stat": None,
            "p_value": None,
            "significant_05": False,
        }

    u_res = sp_stats.mannwhitneyu(b, a, alternative="two-sided")
    med_a = float(np.median(a))
    med_b = float(np.median(b))
    q1_a, q3_a = np.percentile(a, [25.0, 75.0])
    q1_b, q3_b = np.percentile(b, [25.0, 75.0])
    ratio = (med_b / med_a) if med_a > 0 else None

    rng = np.random.default_rng(seed)
    idx_a = rng.integers(0, len(a), size=(n_boot, len(a)))
    idx_b = rng.integers(0, len(b), size=(n_boot, len(b)))
    boot_med_a = np.median(a[idx_a], axis=1)
    boot_med_b = np.median(b[idx_b], axis=1)
    valid_mask = boot_med_a > 0
    if np.any(valid_mask):
        boot_ratios = boot_med_b[valid_mask] / boot_med_a[valid_mask]
        ci_low, ci_high = np.percentile(boot_ratios, [2.5, 97.5])
    else:
        ci_low, ci_high = float("nan"), float("nan")

    p_val = float(u_res.pvalue)
    return {
        "valid": True,
        "n_a": int(len(a)),
        "n_b": int(len(b)),
        "median_a": round(med_a, 2),
        "median_b": round(med_b, 2),
        "iqr_a": [round(float(q1_a), 2), round(float(q3_a), 2)],
        "iqr_b": [round(float(q1_b), 2), round(float(q3_b), 2)],
        "ratio": round(ratio, 2) if ratio is not None else None,
        "ci95_ratio_low": round(float(ci_low), 2) if not math.isnan(ci_low) else None,
        "ci95_ratio_high": round(float(ci_high), 2) if not math.isnan(ci_high) else None,
        "u_stat": round(float(u_res.statistic), 1),
        "p_value": round(p_val, 5),
        "significant_05": p_val < 0.05,
    }


def kruskal_wallis_groups(groups: dict[str, list[float]]) -> dict[str, Any]:
    """Teste não-paramétrico H de Kruskal-Wallis para 3+ grupos (mín. n >= 3 por grupo)."""
    valid_names: list[str] = []
    arrays: list[np.ndarray] = []
    for name, vals in groups.items():
        clean = [float(v) for v in vals if v is not None and not math.isnan(float(v))]
        if len(clean) >= 3:
            valid_names.append(name)
            arrays.append(np.asarray(clean, dtype=float))

    if len(arrays) < 2:
        return {
            "valid": False,
            "tested_groups": valid_names,
            "h_stat": None,
            "p_value": None,
            "significant_05": False,
        }

    h_stat, p_val = sp_stats.kruskal(*arrays)
    return {
        "valid": True,
        "tested_groups": valid_names,
        "h_stat": round(float(h_stat), 3),
        "p_value": round(float(p_val), 5),
        "significant_05": bool(float(p_val) < 0.05),
    }


def detect_reach_anomalies_stl(
    daily_rows: list[dict[str, Any]],
    *,
    threshold: float = 3.5,
) -> dict[str, Any]:
    """Decomposição STL (período 7d) em log1p(reach) + Modified Z-Score de Iglewicz & Hoaglin."""
    n = len(daily_rows)
    if n == 0:
        return {
            "series": [],
            "spikes_count": 0,
            "drops_count": 0,
            "mad_valid": False,
            "threshold": threshold,
            "anomalous_days": [],
        }

    reaches = np.asarray([max(0.0, float(r.get("reach") or 0.0)) for r in daily_rows], dtype=float)
    y_log = np.log1p(reaches)

    if n >= 14:
        stl_res = STL(y_log, period=7, robust=True).fit()
        trend = np.asarray(stl_res.trend, dtype=float)
        seasonal = np.asarray(stl_res.seasonal, dtype=float)
        resid = np.asarray(stl_res.resid, dtype=float)
    else:
        med_y = float(np.median(y_log))
        trend = np.full(n, med_y, dtype=float)
        seasonal = np.zeros(n, dtype=float)
        resid = y_log - med_y

    med_r = float(np.median(resid))
    mad = float(np.median(np.abs(resid - med_r)))
    mad_valid = mad > 1e-9

    enriched: list[dict[str, Any]] = []
    anomalous_days: list[dict[str, Any]] = []
    spikes_count = 0
    drops_count = 0

    for idx, row in enumerate(daily_rows):
        mod_z = (0.6745 * (float(resid[idx]) - med_r) / mad) if mad_valid else 0.0
        if mod_z > threshold:
            a_type = "spike"
            spikes_count += 1
        elif mod_z < -threshold:
            a_type = "drop"
            drops_count += 1
        else:
            a_type = "normal"

        expected_reach = max(0.0, float(np.expm1(trend[idx] + seasonal[idx])))
        item = {
            **row,
            "stl_expected_reach": round(expected_reach, 1),
            "modified_z_score": round(float(mod_z), 2),
            "anomaly_type": a_type,
        }
        enriched.append(item)
        if a_type != "normal":
            anomalous_days.append(
                {
                    "date_key": row.get("date_key"),
                    "full_date": row.get("full_date"),
                    "reach": int(row.get("reach") or 0),
                    "expected_reach": round(expected_reach, 1),
                    "modified_z_score": round(float(mod_z), 2),
                    "anomaly_type": a_type,
                }
            )

    anomalous_days.sort(key=lambda d: abs(float(d["modified_z_score"])), reverse=True)
    return {
        "series": enriched,
        "spikes_count": spikes_count,
        "drops_count": drops_count,
        "mad_valid": mad_valid,
        "threshold": threshold,
        "anomalous_days": anomalous_days,
    }


def estimate_confounder_regression(media_rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Regressão Log-Linear (OLS HC3) e Quantílica na Mediana para controle de confounders.

    Modela log1p(public_engagement) ~ is_external_collab + is_reel + is_carousel + is_comp_pillar
    sobre publicações maduras (post_age_days >= 2) para isolar o efeito marginal líquido de Collab.
    """
    mature = [
        m
        for m in media_rows
        if int(m.get("post_age_days") or 0) >= 2 and m.get("public_engagement") is not None
    ]
    if len(mature) < 20:
        return {"valid": False, "n_mature": len(mature), "factors": []}

    y = np.asarray([math.log1p(max(0.0, float(m["public_engagement"]))) for m in mature])
    col_specs = [
        ("is_external_collab", "Collab Externa vs. Solo"),
        ("is_reel", "Formato Reel vs. Foto Única"),
        ("is_carousel", "Formato Carrossel vs. Foto Única"),
        ("is_competition_pillar", "Pilar Competições vs. Demais Pilares"),
    ]

    x_cols: dict[str, np.ndarray] = {
        "is_external_collab": np.asarray(
            [1.0 if m.get("is_external_collab") else 0.0 for m in mature]
        ),
        "is_reel": np.asarray(
            [1.0 if m.get("media_product_type") == "REELS" else 0.0 for m in mature]
        ),
        "is_carousel": np.asarray(
            [1.0 if m.get("media_type") == "CAROUSEL_ALBUM" else 0.0 for m in mature]
        ),
        "is_competition_pillar": np.asarray(
            [1.0 if m.get("editorial_pillar") == "1_competicoes_alto_mar" else 0.0 for m in mature]
        ),
    }

    active_specs = [(k, lbl) for k, lbl in col_specs if np.std(x_cols[k]) > 1e-6]
    if not active_specs:
        return {"valid": False, "n_mature": len(mature), "factors": []}

    x_mat = np.column_stack([np.ones(len(mature)), *[x_cols[k] for k, _ in active_specs]])

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            ols_fit = sm.OLS(y, x_mat).fit(cov_type="HC3")
            qreg_fit = sm.QuantReg(y, x_mat).fit(q=0.5, max_iter=2000)
    except Exception:
        return {"valid": False, "n_mature": len(mature), "factors": []}

    factors: list[dict[str, Any]] = []
    for idx, (key, label) in enumerate(active_specs, start=1):
        beta_ols = float(ols_fit.params[idx])
        pval_ols = float(ols_fit.pvalues[idx])
        beta_q50 = float(qreg_fit.params[idx])
        pval_q50 = float(qreg_fit.pvalues[idx])
        factors.append(
            {
                "key": key,
                "label": label,
                "ols_net_lift_pct": round((math.exp(beta_ols) - 1.0) * 100.0, 1),
                "ols_multiplier": round(math.exp(beta_ols), 2),
                "ols_p_value": round(pval_ols, 5),
                "q50_net_lift_pct": round((math.exp(beta_q50) - 1.0) * 100.0, 1),
                "q50_multiplier": round(math.exp(beta_q50), 2),
                "q50_p_value": round(pval_q50, 5),
                "significant_05": bool(pval_ols < 0.05 or pval_q50 < 0.05),
            }
        )

    return {
        "valid": True,
        "n_mature": len(mature),
        "r2_ols": round(float(ols_fit.rsquared), 3),
        "factors": factors,
    }


def estimate_historical_followers_map(
    daily_rows: list[dict[str, Any]],
    current_followers: int,
    net_delta_90d: int,
) -> dict[str, int]:
    """Reconstrução aproximada da base diária de seguidores nos últimos 90d.

    Usada para mitigar o viés de dividir posts antigos pelo `followers_now` estático.
    """
    if not daily_rows or current_followers <= 0:
        return {}

    ordered = sorted(daily_rows, key=lambda r: str(r.get("full_date") or ""))
    n = len(ordered)
    start_followers = max(1, current_followers - net_delta_90d)
    result: dict[str, int] = {}
    for idx, row in enumerate(ordered):
        frac = idx / max(1, n - 1)
        est = round(start_followers + frac * (current_followers - start_followers))
        date_str = str(row.get("full_date") or "")[:10]
        if date_str:
            result[date_str] = max(1, int(est))
    return result


def compute_frozen_baseline_90d(media_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Linha de Base Congelada por formato (posts próprios maduros >= 2d) para ciclos de 4 sem."""
    own_mature = [
        m
        for m in media_rows
        if not m.get("is_external_collab")
        and int(m.get("post_age_days") or 0) >= 2
        and (m.get("reach") or 0) > 0
    ]

    format_defs = [
        ("REELS", "Reels", lambda m: m.get("media_product_type") == "REELS"),
        (
            "CAROUSEL_ALBUM",
            "Carrosséis (4:5)",
            lambda m: m.get("media_product_type") != "REELS"
            and m.get("media_type") == "CAROUSEL_ALBUM",
        ),
        (
            "IMAGE",
            "Imagens Únicas",
            lambda m: m.get("media_product_type") != "REELS" and m.get("media_type") == "IMAGE",
        ),
    ]

    rows: list[dict[str, Any]] = []
    for fmt_key, fmt_label, pred in format_defs:
        subset_all = [m for m in own_mature if pred(m)]
        subset_90 = [m for m in subset_all if int(m.get("post_age_days") or 999) <= 90]
        if len(subset_90) >= 5:
            grp = subset_90
            window_used = "90d"
        else:
            grp = subset_all
            window_used = "Histórico maduro (D+2+)"

        reach_s = iqr_stats([m.get("reach") for m in grp])
        views_s = iqr_stats([m.get("views") for m in grp])
        er_s = iqr_stats([m.get("er_reach_pct") for m in grp])
        sends_s = iqr_stats([m.get("sends_per_reach_pct") for m in grp])
        save_s = iqr_stats([m.get("save_rate_pct") for m in grp])
        skip_s = iqr_stats([m.get("reels_skip_rate") for m in grp]) if fmt_key == "REELS" else None
        watch_s = iqr_stats([m.get("avg_watch_sec") for m in grp]) if fmt_key == "REELS" else None

        rows.append(
            {
                "format_key": fmt_key,
                "label": fmt_label,
                "window_used": window_used,
                "n_posts": len(grp),
                "evidence_tier": evidence_tier(len(grp)),
                "med_views": views_s["median"],
                "med_reach": reach_s["median"],
                "iqr_reach": [reach_s["q1"], reach_s["q3"]],
                "med_er_reach_pct": er_s["median"],
                "med_sends_pct": sends_s["median"],
                "med_save_pct": save_s["median"],
                "med_skip_rate": skip_s["median"] if skip_s else None,
                "med_watch_sec": watch_s["median"] if watch_s else None,
            }
        )

    return rows
