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

Also reported (dashboard "confronto con il passato"): similarity of every comparable case in % (method stated),
how many times price went UP / DOWN in the 12 bars after the setup and the average move in ATR, MFE / MAE (best and
worst excursion before the exit, in R and in ATR), results split by session and by timeframe. With fewer than 30
cases no percentage is shown: only counts, and the label INSUFFICIENTE.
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
    out = {"n": n, "wins": int((r > 0).sum()),
           "win_rate_hist": round(float((r > 0).mean()), 3) if n >= MIN_N else None,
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


SIMILARITY_METHOD = ("caratteristiche standardizzate (z-score sull'intero archivio della stessa famiglia e direzione): "
                     "volatilità percentile, rapporto ATR, ADX, RSI, distanza dal livello opposto in ATR, posizione "
                     "nel range di 100 barre, gamba precedente in ATR, efficienza; distanza = radice della media dei "
                     "quadrati delle differenze; somiglianza % = 100 x (1 - distanza / distanza massima ammessa). "
                     "Contano solo casi con stesso regime, sessione, allineamento al bias superiore e alla struttura.")


def forward(c: pd.DataFrame, d: int, now: int | None = None) -> dict:
    """What price did after the setup: up/down after FWD_BARS bars, average move in ATR, MFE/MAE.
    Forward moves not yet known at `now` are left out. No percentages below MIN_N cases."""
    if c.empty:
        return {"n": 0}
    fw = c[c["fwd_atr"].notna()]
    if now is not None:
        fw = fw[fw["fwd_t"] < now]
    mv = fw["fwd_atr"].to_numpy(float)
    n = len(mv)
    out = {"bars": M.FWD_BARS, "n": n, "up": int((mv > 0).sum()), "down": int((mv < 0).sum())}
    if n:
        out.update(mean_move_atr=round(float(mv.mean()), 2), median_move_atr=round(float(np.median(mv)), 2),
                   mean_move_setup_dir_atr=round(float((mv * d).mean()), 2))
        if n >= MIN_N:
            out.update(up_pct=round(100 * out["up"] / n), down_pct=round(100 * out["down"] / n))
    ra = c["risk_atr"].to_numpy(float) if "risk_atr" in c else np.full(len(c), np.nan)
    out["mfe_r"] = round(float(c["mfe"].mean()), 2)
    out["mae_r"] = round(float(c["mae"].mean()), 2)
    if np.isfinite(ra).any():
        out["mfe_atr"] = round(float(np.nanmean(c["mfe"].to_numpy(float) * ra)), 2)
        out["mae_atr"] = round(float(np.nanmean(c["mae"].to_numpy(float) * ra)), 2)
    out["reliability"] = "INSUFFICIENTE" if n < MIN_N else "SUFFICIENTE_PER_DESCRIVERE"
    return out


def _compact(c: pd.DataFrame, d: int, now: int) -> dict:
    s = stats(c["r"].to_numpy(float))
    fw = forward(c, d, now)
    return {k: s.get(k) for k in ("n", "wins", "win_rate_hist", "expectancy_r", "profit_factor", "reliability")} | \
        {"up": fw.get("up"), "down": fw.get("down"), "mean_move_atr": fw.get("mean_move_atr")}


def by_session(c: pd.DataFrame, d: int, now: int) -> dict:
    if c.empty:
        return {}
    g = c["session"].map(SESSION_GROUP).fillna("FUORI")
    return {k: _compact(x, d, now) for k, x in c.groupby(g)}


def by_timeframe(con, source, symbol, family, d, now) -> dict:
    out = {}
    for s in M.summary(con):
        if s["source"] == source and s["symbol"] == symbol:
            c = M.cases(con, source, symbol, s["tf"], family, d, before=now)
            out[s["tf"]] = _compact(c, d, now) if len(c) else {"n": 0}
    return out


def compare(con, source: str, symbol: str, tf: str, current: dict, now: int, k: int = 60,
            max_dist: float = 1.5) -> dict:
    """current = {family, dir, session, regime, htf_align, trend_align, <FEATS>} (history.case_features + session)."""
    allc = M.cases(con, source, symbol, tf, current["family"], current["dir"], before=now)
    out = {"source": source, "source_note": M.SOURCES[source], "family": current["family"], "dir": current["dir"],
           "note": "simili non significa identici; frequenze storiche, non probabilità del prossimo trade"}
    d = current["dir"]
    mem = [s for s in M.summary(con) if s["source"] == source and s["symbol"] == symbol and s["tf"] == tf]
    out["archive"] = {"tf": tf, "from": mem[0]["first"][:10], "to": mem[0]["last"][:10], "cases": mem[0]["cases"]} \
        if mem else {}
    out["visual"] = {**stats(allc["r"].to_numpy(float)), **_period(allc), "after": forward(allc, d, now),
                     "what": "stessa famiglia e direzione (somiglianza a vista)"}
    out["by_session"] = by_session(allc, d, now)
    out["by_timeframe"] = by_timeframe(con, source, symbol, current["family"], d, now)
    out["similarity_method"] = SIMILARITY_METHOD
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
    if not near.empty:
        near = near.assign(similarity=(100 * (1 - near["dist"] / max_dist)).clip(0, 100))
    comp = {**stats(near["r"].to_numpy(float)), **_period(near), "after": forward(near, d, now),
            "similarity_mean_pct": round(float(near["similarity"].mean())) if not near.empty else None,
            "similarity_range_pct": [round(float(near["similarity"].min())), round(float(near["similarity"].max()))]
            if not near.empty else None,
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
                             "reason": r.reason, "dist": round(float(r.dist), 2),
                             "similarity_pct": round(float(r.similarity)),
                             "move_atr": None if pd.isna(r.fwd_atr) or r.fwd_t >= now else round(float(r.fwd_atr), 2),
                             "session": r.session}
                            for r in near.nsmallest(8, "dist").itertuples()]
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
