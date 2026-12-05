"""Historical pattern comparison (addendum §4, points 4-5). Compares the current setup with the cases stored in the
memory of ONE source, at two levels that are reported separately:

  SIMILI A VISTA            same family and direction: the pattern "looks the same" on the chart. Nothing more.
  STATISTICAMENTE COMPARABILI  also same context (regime, alignment with the higher-TF bias and with the structure,
                            session group) AND nearest neighbours on the numeric features (volatility, ADX, RSI,
                            distance from the opposite level, position in the range, previous leg, efficiency),
                            standardised, within a maximum distance.

For each level: number of cases, wins, expectancy in R, profit factor, max drawdown in R (cases in time order),
bootstrap 90% interval of the expectancy, span of time and number of distinct months. No probability is given:
a historical frequency on few, overlapping-in-time cases is NOT the probability of the next trade.
Reliability: < 30 cases INSUFFICIENTE; interval containing 0 NON_SIGNIFICATIVO; otherwise INDICATIVO (still to be
confirmed out of sample in the lab before it can influence a decision, rule C17).
Only cases whose outcome was known BEFORE `now` are used (no look-ahead).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import memory as M

SESSION_GROUP = {"ASIA": "ASIA", "LONDON_OPEN": "LONDRA", "LONDON": "LONDRA", "LONDON_CLOSE": "LONDRA",
                 "OVERLAP": "OVERLAP", "NY_OPEN": "NEW_YORK", "NEW_YORK": "NEW_YORK", "NY_CLOSE": "NEW_YORK",
                 "OFF": "FUORI"}
MIN_N = 30


def stats(r: np.ndarray, seed: int = 7, boots: int = 2000) -> dict:
    n = len(r)
    if n == 0:
        return {"n": 0, "reliability": "NESSUN_CASO"}
    w = r[r > 0].sum()
    lo = -r[r < 0].sum()
    eq = np.cumsum(r)
    dd = float(np.max(np.maximum.accumulate(np.r_[0, eq]) - np.r_[0, eq]))
    out = {"n": n, "wins": int((r > 0).sum()), "win_rate_hist": round(float((r > 0).mean()), 3),
           "expectancy_r": round(float(r.mean()), 3), "profit_factor": round(float(w / lo), 2) if lo > 0 else None,
           "max_dd_r": round(dd, 2), "total_r": round(float(r.sum()), 2)}
    if n >= 5:
        rng = np.random.default_rng(seed)
        m = rng.choice(r, (boots, n), replace=True).mean(1)
        out["ci90"] = [round(float(np.quantile(m, 0.05)), 3), round(float(np.quantile(m, 0.95)), 3)]
    if n < MIN_N:
        out["reliability"] = "INSUFFICIENTE"
    elif out["ci90"][0] <= 0 <= out["ci90"][1]:
        out["reliability"] = "NON_SIGNIFICATIVO"
    else:
        out["reliability"] = "INDICATIVO"
    return out


def _period(c: pd.DataFrame) -> dict:
    if c.empty:
        return {}
    t = pd.to_datetime(c["t"], unit="s")
    return {"from": str(t.min().date()), "to": str(t.max().date()), "months": int(t.dt.to_period("M").nunique())}


def compare(con, source: str, symbol: str, tf: str, current: dict, now: int, k: int = 60,
            max_dist: float = 1.5) -> dict:
    """current = {family, dir, session, regime, htf_align, trend_align, <FEATS>} (history.case_features + session)."""
    allc = M.cases(con, source, symbol, tf, current["family"], current["dir"], before=now)
    out = {"source": source, "source_note": M.SOURCES[source], "family": current["family"], "dir": current["dir"],
           "note": "simili non significa identici; frequenze storiche, non probabilità del prossimo trade"}
    out["visual"] = {**stats(allc["r"].to_numpy(float)), **_period(allc),
                     "what": "stessa famiglia e direzione (somiglianza a vista)"}
    if allc.empty:
        out["comparable"] = {"n": 0, "reliability": "NESSUN_CASO"}
        return out
    g = SESSION_GROUP.get(current.get("session", "OFF"), "FUORI")
    ctx = allc[(allc["regime"] == current["regime"]) & (allc["htf_align"] == current["htf_align"])
               & (allc["trend_align"] == current["trend_align"])
               & (allc["session"].map(SESSION_GROUP).fillna("FUORI") == g)]
    X = allc[M.FEATS].to_numpy(float)
    mu, sd = np.nanmean(X, 0), np.nanstd(X, 0)
    sd[sd == 0] = 1
    x0 = (np.array([current[f] for f in M.FEATS], float) - mu) / sd
    if not ctx.empty:
        Z = (ctx[M.FEATS].to_numpy(float) - mu) / sd
        dist = np.sqrt(np.nanmean((Z - x0) ** 2, 1))
        ctx = ctx.assign(dist=dist)
        near = ctx[ctx["dist"] <= max_dist].nsmallest(k, "dist").sort_values("t")
    else:
        near = ctx
    comp = {**stats(near["r"].to_numpy(float)), **_period(near),
            "what": f"stesso regime {current['regime']}, stessa sessione ({g}), stesso allineamento al bias "
                    f"superiore ({current['htf_align']:+d}) e alla struttura ({current['trend_align']:+d}), "
                    f"caratteristiche numeriche entro distanza {max_dist}"}
    if not near.empty:
        diffs = []
        for f in M.FEATS:
            med = float(near[f].median())
            z = (current[f] - med) / sd[M.FEATS.index(f)]
            if abs(z) >= 0.5:
                diffs.append({"feature": f, "now": round(float(current[f]), 2), "cases_median": round(med, 2)})
        comp["differences"] = diffs
        comp["examples"] = [{"t": str(pd.Timestamp(r.t, unit="s", tz="UTC")), "r": round(float(r.r), 2),
                             "reason": r.reason, "dist": round(float(r.dist), 2)}
                            for r in near.nsmallest(5, "dist").itertuples()]
    out["comparable"] = comp
    out["verdict"] = _verdict(out)
    return out


def _verdict(o: dict) -> str:
    c, v = o["comparable"], o["visual"]
    if c.get("n", 0) == 0:
        return f"{v.get('n', 0)} casi simili a vista, nessuno comparabile nel contesto attuale: nessuna indicazione"
    s = (f"{v['n']} casi simili a vista; {c['n']} comparabili nel contesto: {c['wins']} positivi, aspettativa "
         f"{c['expectancy_r']:+.2f} R, PF {c['profit_factor']}, drawdown max {c['max_dd_r']} R")
    if c["reliability"] == "INSUFFICIENTE":
        return s + f". Meno di {MIN_N} casi: statistica INSUFFICIENTE, non usarla per decidere"
    if c["reliability"] == "NON_SIGNIFICATIVO":
        return s + f". Intervallo {c['ci90']} contiene lo zero: NON SIGNIFICATIVO"
    return s + f". Intervallo {c['ci90']}: INDICATIVO, da confermare fuori campione"
