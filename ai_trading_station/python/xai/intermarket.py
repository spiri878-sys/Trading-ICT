"""Global Market Intelligence - Correlation Engine (master prompt section 4.4).

Analysis only: the other instruments are NEVER traded (the Executor rejects every symbol but XAUUSD) and the
intermarket context NEVER authorises a trade on its own (`authorizes_trade` is always False). It can only raise or
lower the quality of a technical setup.

What it computes, for every driver (DXY, EURUSD, US10Y, XAGUSD, ...), using only data available at `asof`:
- rolling Pearson correlation of log returns on several horizons, with a Fisher 95% confidence interval;
- stability label: STABLE_POS / STABLE_NEG (every horizon's interval excludes 0 with the same sign), WEAK, UNSTABLE;
- correlation change: short vs long horizon, Fisher z-test (|z| > 2.58);
- lead/lag: cross-correlation at lags 1..L, Bonferroni-corrected threshold (a lead is reported only if significant);
- divergence: gold move over the last k bars vs the move implied by the driver (OLS beta fitted on earlier data),
  empirical p-value against the historical distribution of k-bar residuals;
- context: weighted vote of the STABLE drivers only -> SUPPORTIVE_BUY / SUPPORTIVE_SELL / MIXED / INSUFFICIENT.
Missing, stale or delayed feeds are excluded and reported, never filled in.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from statistics import NormalDist

import numpy as np
import pandas as pd

Z95 = 1.959964


@dataclass
class FeedMeta:
    source: str                       # e.g. "MT5 broker", "FRED DFII10", "ICE via broker CFD"
    delayed: bool = False             # COT, ETF flows, daily FRED series: not usable intraday
    max_age_sec: int = 1800           # older last observation -> excluded as STALE


@dataclass
class EngineConfig:
    horizons: dict = field(default_factory=lambda: {"short": 48, "intraday": 240, "long": 1000})
    min_obs: int = 40
    weak_abs_corr: float = 0.2
    change_z: float = 2.58
    max_lag: int = 6
    lead_alpha: float = 0.01
    div_bars: int = 12
    div_alpha: float = 0.05
    div_min_abs_corr: float = 0.3
    context_threshold: float = 0.3


def fisher_ci(r: float, n: int) -> tuple[float, float]:
    r = max(min(r, 0.999999), -0.999999)
    z, se = math.atanh(r), 1 / math.sqrt(max(n - 3, 1))
    return math.tanh(z - Z95 * se), math.tanh(z + Z95 * se)


def corr(x: np.ndarray, y: np.ndarray) -> float:
    if len(x) < 3 or np.std(x) == 0 or np.std(y) == 0:
        return float("nan")
    return float(np.corrcoef(x, y)[0, 1])


def align(gold: pd.Series, drivers: dict[str, pd.Series], metas: dict[str, FeedMeta], asof: pd.Timestamp,
          intraday: bool = True, min_common: int = 40):
    """Log returns of gold and of EACH driver on the timestamps they have in common, up to `asof` (inclusive).
    Every driver is aligned with gold SEPARATELY (defect A3): a driver with different hours (an index that trades
    only in US hours, bars stamped at :30) can no longer erase the others. A driver with fewer than `min_common`
    common bars is excluded as MISALIGNED and reported, never filled.
    Returns ({name: (gold_ret, driver_ret)}, excluded)."""
    excluded = {}
    g = gold[gold.index <= asof].dropna()
    out = {}
    for name, s in drivers.items():
        m = metas.get(name, FeedMeta(source="unknown"))
        if not s.empty:
            s = s[s.index <= asof].dropna()
        if s.empty:
            excluded[name] = "MISSING"
            continue
        if intraday and m.delayed:
            excluded[name] = "DELAYED_SOURCE"
            continue
        if (asof - s.index[-1]).total_seconds() > m.max_age_sec:
            excluded[name] = "STALE"
            continue
        df = pd.concat({"XAUUSD": g, name: s}, axis=1, join="inner").sort_index()
        rets = np.log(df).diff().dropna()
        if len(rets) < min_common:
            excluded[name] = f"MISALIGNED ({len(rets)} barre in comune)"
            continue
        out[name] = (rets["XAUUSD"], rets[name])
    return out, excluded


def lead_lag(g: np.ndarray, d: np.ndarray, cfg: EngineConfig):
    """Does the driver lead gold? r_k = corr(g_t, d_{t-k}), k = 1..L. Bonferroni over L lags."""
    n = len(g)
    thr_z = NormalDist().inv_cdf(1 - cfg.lead_alpha / (2 * cfg.max_lag))
    best = (0, 0.0)
    for k in range(1, cfg.max_lag + 1):
        r = corr(g[k:], d[:-k])
        if not math.isnan(r) and abs(r) > abs(best[1]):
            best = (k, r)
    k, r = best
    significant = k > 0 and abs(r) * math.sqrt(n - k) > thr_z
    return {"lag_bars": k if significant else 0, "corr": round(r, 4), "significant": significant}


def divergence(g: np.ndarray, d: np.ndarray, cfg: EngineConfig):
    """Residual of gold vs the move implied by the driver over the last k bars (beta fitted BEFORE them)."""
    k = cfg.div_bars
    gf, df_ = g[:-k], d[:-k]
    if len(gf) < cfg.min_obs or np.var(df_) == 0:
        return None
    beta = float(np.cov(gf, df_, ddof=0)[0, 1] / np.var(df_))
    resid_hist = gf - beta * df_
    hist = np.convolve(resid_hist, np.ones(k), mode="valid")          # rolling k-bar residual sums
    last = float(np.sum(g[-k:] - beta * d[-k:]))
    p = float((np.sum(np.abs(hist) >= abs(last)) + 1) / (len(hist) + 1))
    return {"beta": round(beta, 4), "residual": last, "p_value": round(p, 4),
            "implied_gold_move": float(beta * np.sum(d[-k:])), "actual_gold_move": float(np.sum(g[-k:]))}


def analyse_driver(g: pd.Series, d: pd.Series, cfg: EngineConfig):
    gv, dv = g.values, d.values
    hz = {}
    for name, w in cfg.horizons.items():
        if len(gv) < min(w, cfg.min_obs):
            continue
        x, y = gv[-w:], dv[-w:]
        r = corr(x, y)
        if math.isnan(r):
            continue
        lo, hi = fisher_ci(r, len(x))
        hz[name] = {"corr": round(r, 4), "ci95": (round(lo, 4), round(hi, 4)), "n": len(x)}
    if not hz:
        return {"stability": "INSUFFICIENT_DATA"}
    if all(h["ci95"][0] > 0 for h in hz.values()):
        stab = "STABLE_POS"
    elif all(h["ci95"][1] < 0 for h in hz.values()):
        stab = "STABLE_NEG"
    elif all(abs(h["corr"]) < cfg.weak_abs_corr for h in hz.values()):
        stab = "WEAK"
    else:
        stab = "UNSTABLE"
    res = {"horizons": hz, "stability": stab}
    names = list(hz)
    if len(names) >= 2:
        a, b = hz[names[0]], hz[names[-1]]
        za, zb = math.atanh(max(min(a["corr"], .999999), -.999999)), math.atanh(max(min(b["corr"], .999999), -.999999))
        z = (za - zb) / math.sqrt(1 / max(a["n"] - 3, 1) + 1 / max(b["n"] - 3, 1))
        res["change"] = {"z": round(z, 2), "changed": abs(z) > cfg.change_z, "from": names[-1], "to": names[0]}
    longest = cfg.horizons[names[-1]]
    res["lead_lag"] = lead_lag(gv[-longest:], dv[-longest:], cfg)
    div = divergence(gv[-longest:], dv[-longest:], cfg)
    if div is not None:
        div["significant"] = div["p_value"] < cfg.div_alpha and abs(hz[names[-1]]["corr"]) >= cfg.div_min_abs_corr
        res["divergence"] = div
    res["recent_move"] = float(np.sum(dv[-cfg.div_bars:]))
    return res


def analyse(gold: pd.Series, drivers: dict[str, pd.Series], metas: dict[str, FeedMeta], asof: pd.Timestamp,
            cfg: EngineConfig = EngineConfig(), intraday: bool = True):
    pairs, excluded = align(gold, drivers, metas, asof, intraday, cfg.min_obs)
    per = {name: analyse_driver(g, d, cfg) for name, (g, d) in pairs.items()}
    votes, weight = 0.0, 0.0
    for name, r in per.items():
        if r.get("stability") not in ("STABLE_POS", "STABLE_NEG"):
            continue
        long_r = list(r["horizons"].values())[-1]["corr"]
        implied = math.copysign(1, long_r) * np.sign(r["recent_move"])   # gold direction implied by the driver
        votes += abs(long_r) * implied
        weight += abs(long_r)
    if weight == 0:
        label, bias = "INSUFFICIENT", 0.0
    else:
        bias = votes / weight
        label = ("SUPPORTIVE_BUY" if bias > cfg.context_threshold else
                 "SUPPORTIVE_SELL" if bias < -cfg.context_threshold else "MIXED")
    return {"asof": str(asof), "drivers": per, "excluded": excluded, "context": label,
            "bias": round(float(bias), 3), "authorizes_trade": False,
            "explanation": explain(per, excluded, label)}


def explain(per: dict, excluded: dict, label: str) -> str:
    facts = []
    for n, r in per.items():
        hz = r.get("horizons")
        if not hz:
            facts.append(f"{n}: dati insufficienti")
            continue
        h = list(hz.values())[-1]
        txt = f"{n}: correlazione {h['corr']:+.2f} (IC95 {h['ci95'][0]:+.2f}/{h['ci95'][1]:+.2f}, n={h['n']}), {r['stability']}"
        if r.get("change", {}).get("changed"):
            txt += ", correlazione CAMBIATA di recente"
        if r.get("divergence", {}).get("significant"):
            txt += f", divergenza significativa (p={r['divergence']['p_value']})"
        if r.get("lead_lag", {}).get("significant"):
            txt += f", anticipa l'oro di {r['lead_lag']['lag_bars']} barre"
        facts.append(txt)
    for n, why in excluded.items():
        facts.append(f"{n}: escluso ({why})")
    interp = {"SUPPORTIVE_BUY": "il contesto intermarket sostiene uno scenario rialzista sull'oro",
              "SUPPORTIVE_SELL": "il contesto intermarket sostiene uno scenario ribassista sull'oro",
              "MIXED": "segnali intermarket contrastanti",
              "INSUFFICIENT": "nessuna relazione stabile: l'intermarket non aggiunge informazione"}[label]
    return ("FATTI: " + "; ".join(facts) + ". INTERPRETAZIONE: " + interp +
            ". Serve comunque la conferma della struttura tecnica: l'intermarket non autorizza ingressi.")
