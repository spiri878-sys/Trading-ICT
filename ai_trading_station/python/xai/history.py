"""Historical Price Action Analysis (addendum §2). Reads the CLOSED bars of D1 / H4 / H1 (and the setup TF) up to
`now` and rebuilds where price comes from, what structure it built and where it sits in the move. It reuses the
single structure definition of ta.py (swings, BOS/CHOCH, FVG, order blocks, sweeps): nothing is re-implemented.

Everything is causal: a swing exists only once confirmed, a zone only from swings confirmed before now, a reaction
or a breakout outcome only once the bars that measure it are closed (otherwise it is reported as "in corso").
Labels such as "possibile accumulo" are hypotheses with their evidence, not facts.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import ta
from .sessions import session_ranges


def _atr(df, n=14):
    return float(ta.atr(df, n).iloc[-1])


def _trend_word(change_atr: float, er: float) -> str:
    if abs(change_atr) < 1.0 or er < 0.15:
        return "laterale"
    return "rialzo" if change_atr > 0 else "ribasso"


def horizons(h1: pd.DataFrame, d1: pd.DataFrame) -> dict:
    """Last hours / sessions / days / weeks / months / whole available history."""
    spec = {"ultime_24_ore": (h1, 24), "ultime_3_sessioni": (h1, 27), "ultimi_5_giorni": (d1, 5),
            "ultime_4_settimane": (d1, 20), "ultimi_6_mesi": (d1, 126), "storico_disponibile": (d1, len(d1))}
    a_h1, a_d1 = _atr(h1), _atr(d1)
    out = {}
    for name, (df, n) in spec.items():
        x = df.iloc[-n:]
        if len(x) < 3:
            continue
        a = a_h1 if df is h1 else a_d1
        ch = (x["close"].iloc[-1] - x["open"].iloc[0]) / a
        path = np.abs(np.diff(x["close"].to_numpy())).sum()
        er = abs(x["close"].iloc[-1] - x["open"].iloc[0]) / path if path > 0 else 0.0
        hi, lo = float(x["high"].max()), float(x["low"].min())
        out[name] = {"from": str(x.index[0]), "to": str(x.index[-1]), "bars": len(x), "change_atr": round(float(ch), 2),
                     "high": hi, "low": lo, "pos_in_range": round((x["close"].iloc[-1] - lo) / (hi - lo), 2) if hi > lo else 0.5,
                     "trend": _trend_word(ch, er), "efficiency": round(float(er), 2)}
    return out


def significant_swings(df: pd.DataFrame, S=None, min_prom_atr: float = 1.5, last: int = 10) -> list:
    """Confirmed swings whose distance from the previous opposite swing is >= min_prom_atr x ATR (noise removed)."""
    S = S or ta.analyse_structure(df)
    a = ta.atr(df).to_numpy()
    pts = sorted([(c, p, v, "H") for c, p, v in S.swings_high] + [(c, p, v, "L") for c, p, v in S.swings_low],
                 key=lambda x: x[1])
    out, prev = [], None
    for c, p, v, k in pts:
        if np.isnan(a[p]):
            continue
        if prev is not None and prev[3] == k:            # two highs in a row: keep the more extreme one
            if (k == "H" and v > prev[2]) or (k == "L" and v < prev[2]):
                out[-1] = (c, p, v, k)
                prev = out[-1]
            continue
        if prev is None or abs(v - prev[2]) >= min_prom_atr * a[p]:
            out.append((c, p, v, k))
            prev = (c, p, v, k)
    return [{"time": str(df.index[p]), "price": float(v), "type": "massimo" if k == "H" else "minimo"}
            for c, p, v, k in out[-last:]]


def zones(frames: dict, tol_atr_d1: float = 0.25, min_touches: int = 2, max_zones: int = 12) -> list:
    """Support/resistance zones = clusters of confirmed swing highs and lows from D1, H4 and H1.
    For each zone: bounds, touches, timeframes, last touch, closes through it (breaks), the average reaction after
    a touch (H1 move in ATR over the next 12 closed H1 bars; touches without 12 closed bars are not averaged),
    and its role now (support below price / resistance above)."""
    d1, h1 = frames["D1"], frames["H1"]
    tol = tol_atr_d1 * _atr(d1)
    pts = []
    for tf, w in (("D1", 3), ("H4", 2), ("H1", 1)):
        if tf not in frames or len(frames[tf]) < 60:
            continue
        df = frames[tf]
        S = ta.analyse_structure(df.iloc[-1500:])
        base = df.index[-1500:] if len(df) > 1500 else df.index
        for c, p, v in S.swings_high:
            pts.append((v, tf, w, base[p], "H"))
        for c, p, v in S.swings_low:
            pts.append((v, tf, w, base[p], "L"))
    if not pts:
        return []
    pts.sort(key=lambda x: x[0])
    rel = tol / float(d1["close"].iloc[-1])            # tolerance as a fraction of price (history spans many levels)
    clusters, cur = [], [pts[0]]
    for x in pts[1:]:
        if x[0] - cur[-1][0] <= rel * x[0] and x[0] - cur[0][0] <= 2 * rel * x[0]:     # no chaining: width cap
            cur.append(x)
        else:
            clusters.append(cur)
            cur = [x]
    clusters.append(cur)
    price = float(h1["close"].iloc[-1])
    a_h1 = ta.atr(h1).to_numpy()
    hc, hh, hl = h1["close"].to_numpy(), h1["high"].to_numpy(), h1["low"].to_numpy()
    out = []
    for cl in clusters:
        if len(cl) < min_touches:
            continue
        lo, hi = min(x[0] for x in cl), max(x[0] for x in cl)
        mid = (lo + hi) / 2
        reac = []
        for _, _, _, t, k in cl:
            j = h1.index.searchsorted(t)
            if j + 12 >= len(h1) or np.isnan(a_h1[j]):
                continue
            mv = (hh[j + 1:j + 13].max() - mid) if k == "L" else (mid - hl[j + 1:j + 13].min())
            reac.append(mv / a_h1[j])
        first = min(x[3] for x in cl)
        after = h1[h1.index > first]
        crosses = int(np.sum(np.diff(np.sign(after["close"].to_numpy() - mid)) != 0)) if len(after) > 1 else 0
        out.append({"low": round(lo, 2), "high": round(hi, 2), "touches": len(cl),
                    "timeframes": sorted({x[1] for x in cl}), "weight": sum(x[2] for x in cl),
                    "last_touch": str(max(x[3] for x in cl)), "closes_through": crosses,
                    "reaction_atr": round(float(np.mean(reac)), 2) if reac else None, "n_reactions": len(reac),
                    "role": "supporto" if mid < price else "resistenza",
                    "dist_atr": round((mid - price) / a_h1[-1], 2)})
    out.sort(key=lambda z: abs(z["dist_atr"]))
    return out[:max_zones]


def liquidity(frames: dict, now: pd.Timestamp) -> dict:
    """Resting liquidity: equal highs/lows on H1 not yet swept, previous day/week extremes and today's session
    ranges, each marked TAKEN or UNTAKEN by the price action after it formed."""
    h1 = frames["H1"]
    a = _atr(h1)
    S = ta.analyse_structure(h1.iloc[-800:])
    base = h1.iloc[-800:]
    out = {"equal_highs": [], "equal_lows": [], "levels": {}}
    for key, sw, side in (("equal_highs", S.swings_high[-30:], 1), ("equal_lows", S.swings_low[-30:], -1)):
        for (c1, p1, v1), (c2, p2, v2) in zip(sw, sw[1:]):
            if abs(v1 - v2) <= 0.1 * a:
                lvl = max(v1, v2) if side == 1 else min(v1, v2)
                later = base.iloc[c2 + 1:]
                taken = bool((later["high"] > lvl).any()) if side == 1 else bool((later["low"] < lvl).any())
                if not taken:
                    out[key].append({"price": float(lvl), "since": str(base.index[p2])})
    lv = ta.levels(h1, now)
    price = float(h1["close"].iloc[-1])
    for k, v in lv.items():
        if k in ("DAY_OPEN", "WEEK_OPEN") or k.split("_")[0] in ("ASIA", "LONDON", "NY"):
            continue                                       # session ranges come from sessions.py (DST-aware)
        out["levels"][k] = {"price": float(v), "dist_atr": round((v - price) / a, 2)}
    out["sessions_today"] = session_ranges(h1, now)
    return out


def breakouts(h1: pd.DataFrame, look: int = 300, horizon: int = 12) -> list:
    """Recent breakouts of the 20-bar range on H1 with their fate: CONTINUED (moved >= 1 ATR beyond within the
    horizon), FAILED (closed back inside within 3 bars), RETESTED (came back to the level and held), or IN_CORSO."""
    df = h1.iloc[-(look + 30):]
    o, h, l, c = (df[k].to_numpy() for k in ("open", "high", "low", "close"))
    a = ta.atr(df).to_numpy()
    hh = pd.Series(h).rolling(20).max().shift(1).to_numpy()
    ll = pd.Series(l).rolling(20).min().shift(1).to_numpy()
    out = []
    i = 21
    while i < len(df):
        d = 1 if c[i] > hh[i] + 0.1 * a[i] else -1 if c[i] < ll[i] - 0.1 * a[i] else 0
        if d == 0 or np.isnan(a[i]):
            i += 1
            continue
        lvl = hh[i] if d == 1 else ll[i]
        end = min(i + horizon, len(df) - 1)
        fate = "IN_CORSO" if i + horizon >= len(df) else None
        back = [k for k in range(i + 1, min(i + 4, len(df))) if (c[k] - lvl) * d < 0]
        if back:
            fate = "FALLITA"
        elif fate is None:
            ext = (h[i + 1:end + 1].max() - c[i]) if d == 1 else (c[i] - l[i + 1:end + 1].min())
            touched = ((l[i + 1:end + 1] <= lvl + 0.2 * a[i]) if d == 1 else (h[i + 1:end + 1] >= lvl - 0.2 * a[i])).any()
            fate = ("RETEST_TENUTO" if touched else "CONTINUATA") if ext >= a[i] else "SENZA_SEGUITO"
        out.append({"time": str(df.index[i]), "dir": "rialzo" if d == 1 else "ribasso", "level": float(lvl), "esito": fate})
        i += 5
    return out[-12:]


def volatility_phase(df: pd.DataFrame) -> dict:
    """Current compression/expansion phase (Bollinger width percentile) and how long it has lasted."""
    p = ta.pct_rank(ta.bb_width(df["close"])).to_numpy()
    if np.isnan(p[-1]):
        return {"phase": "SCONOSCIUTA"}
    ph = "COMPRESSIONE" if p[-1] <= 20 else "ESPANSIONE" if p[-1] >= 80 else "NORMALE"
    k = 0
    for v in p[::-1]:
        if np.isnan(v) or (ph == "COMPRESSIONE" and v > 20) or (ph == "ESPANSIONE" and v < 80) or \
           (ph == "NORMALE" and not 20 < v < 80):
            break
        k += 1
    return {"phase": ph, "bb_width_pct": round(float(p[-1]), 1), "bars": k}


def accumulation_distribution(df: pd.DataFrame, look: int = 60) -> dict:
    """Hypothesis on the last `look` bars of a TF: a sideways range (ADX < 20, efficiency < 0.3) that follows a
    decline is a POSSIBLE ACCUMULATION, after a rise a POSSIBLE DISTRIBUTION. Evidence: prior move, range width,
    sweeps of the range edges, tick-volume trend (tick volume = number of ticks, not real volume)."""
    if len(df) < look * 2 + 20:
        return {"label": "DATI_INSUFFICIENTI"}
    x, prev = df.iloc[-look:], df.iloc[-2 * look:-look]
    a = _atr(df)
    adx = float(ta.adx(df).iloc[-1, 0])
    path = np.abs(np.diff(x["close"].to_numpy())).sum()
    er = abs(x["close"].iloc[-1] - x["close"].iloc[0]) / path if path > 0 else 0
    prior = (prev["close"].iloc[-1] - prev["close"].iloc[0]) / a
    ev = [f"ADX {adx:.0f}", f"efficienza {er:.2f}", f"movimento precedente {prior:+.1f} ATR"]
    if adx >= 20 or er >= 0.3:
        return {"label": "NESSUN_RANGE", "evidence": ev}
    hi, lo = x["high"].max(), x["low"].min()
    ev.append(f"range {lo:.2f}-{hi:.2f} ({(hi - lo) / a:.1f} ATR)")
    if "volume" in x and x["volume"].fillna(0).sum() > 0:
        v = x["volume"].to_numpy(float)
        ev.append(f"tick volume {'in aumento' if v[-look // 3:].mean() > v[:look // 3].mean() else 'in calo'} (non volume reale)")
    if prior <= -3:
        return {"label": "POSSIBILE_ACCUMULO", "evidence": ev}
    if prior >= 3:
        return {"label": "POSSIBILE_DISTRIBUZIONE", "evidence": ev}
    return {"label": "RANGE", "evidence": ev}


def origin(h4: pd.DataFrame, look: int = 120) -> dict:
    """Where price comes from: the last major leg on H4 = from the most extreme point of the last `look` bars that
    is opposite to the current direction, with size, duration and how much of it has been retraced."""
    x = h4.iloc[-look:]
    a = _atr(h4)
    c = float(x["close"].iloc[-1])
    i_hi, i_lo = int(np.argmax(x["high"].to_numpy())), int(np.argmin(x["low"].to_numpy()))
    if i_lo < i_hi:                                         # low first, then high: up leg
        start, end, d = i_lo, i_hi, 1
    else:
        start, end, d = i_hi, i_lo, -1
    p0 = float(x["low"].iloc[start] if d == 1 else x["high"].iloc[start])
    p1 = float(x["high"].iloc[end] if d == 1 else x["low"].iloc[end])
    size = abs(p1 - p0)
    retr = (p1 - c) / (p1 - p0) if size > 0 else 0.0
    zone = "premium (parte alta)" if (c - min(p0, p1)) / size > 0.5 else "discount (parte bassa)" if size > 0 else ""
    return {"direction": "rialzo" if d == 1 else "ribasso", "from_price": p0, "from_time": str(x.index[start]),
            "to_price": p1, "to_time": str(x.index[end]), "size_atr": round(size / a, 1),
            "duration_h4_bars": end - start, "retracement": round(float(retr), 2), "zone": zone,
            "text": (f"il prezzo arriva da un {'rialzo' if d == 1 else 'ribasso'} di {size / a:.1f} ATR H4 "
                     f"({p0:.2f} → {p1:.2f}); ora ha ritracciato il {retr * 100:.0f}% della gamba")}


def open_imbalances(df: pd.DataFrame, tf: str, max_age: int = 200) -> dict:
    """FVG and order blocks still OPEN at the last closed bar (state computed through now only)."""
    S = ta.analyse_structure(df.iloc[-800:])
    n = min(len(df), 800)
    base = df.index[-n:]
    fv = [{"tf": tf, "dir": "rialzo" if g["dir"] == 1 else "ribasso", "bottom": round(g["bottom"], 2),
           "top": round(g["top"], 2), "since": str(base[g["i"]])}
          for g in S.fvgs if g["state"] == "OPEN" and n - g["i"] <= max_age]
    ob = [{"tf": tf, "dir": "rialzo" if o["dir"] == 1 else "ribasso", "low": round(o["low"], 2),
           "high": round(o["high"], 2), "state": o["state"], "since": str(base[o["i"]])}
          for o in S.order_blocks if o["state"] in ("OPEN", "BREAKER") and n - o["i"] <= max_age]
    ev = S.events[-6:]
    return {"fvg": fv[-6:], "order_blocks": ob[-6:],
            "structure_events": [{"tf": tf, "type": e["type"], "dir": "rialzo" if e["dir"] == 1 else "ribasso",
                                  "level": round(e["level"], 2), "time": str(base[e["i"]])} for e in ev]}


def analyse(frames: dict, now: pd.Timestamp) -> dict:
    """Full historical context for the Brain and the dashboard. frames: tf -> CLOSED bars (UTC)."""
    h1, h4, d1 = frames["H1"], frames["H4"], frames["D1"]
    return {
        "asof": str(now),
        "data": {tf: {"bars": len(df), "from": str(df.index[0]), "to": str(df.index[-1])} for tf, df in frames.items()},
        "horizons": horizons(h1, d1),
        "origin": origin(h4),
        "swings_h4": significant_swings(h4),
        "swings_h1": significant_swings(h1, min_prom_atr=1.5, last=8),
        "zones": zones(frames),
        "liquidity": liquidity(frames, now),
        "breakouts_h1": breakouts(h1),
        "volatility": {"H1": volatility_phase(h1), "D1": volatility_phase(d1)},
        "phase_h4": accumulation_distribution(h4),
        "phase_d1": accumulation_distribution(d1),
        "imbalances": {tf: open_imbalances(frames[tf], tf) for tf in ("H4", "H1") if tf in frames},
    }


# ------------------------------------------------------------------ compact causal features for the memory


def case_features(f, i: int, d: int, bias: int = 0) -> dict:
    """Numeric/categorical description of the situation at bar i of a strategies.F (all causal): used to store
    cases in the memory and to search analogues. dist_level_atr = distance to the nearest confirmed opposite swing
    (resistance above for a BUY, support below for a SELL) in ATR; range_pos = position in the 100-bar range."""
    c, a = f.c[i], f.atr[i]
    if d == 1:
        opp = [v for (cf, p, v) in f.S.swings_high if cf <= i and v > c]
    else:
        opp = [v for (cf, p, v) in f.S.swings_low if cf <= i and v < c]
    near = min(opp, key=lambda v: abs(v - c)) if opp else None
    lo, hi = f.l[max(0, i - 99):i + 1].min(), f.h[max(0, i - 99):i + 1].max()
    leg = (c - f.c[max(0, i - 50)]) / a
    return {"regime": f.regime[i], "htf_align": int(np.sign(bias) * d), "trend_align": int(f.trend[i] * d),
            "vol_pct": float(f.bbw_pct[i]) if not np.isnan(f.bbw_pct[i]) else 50.0,
            "atr_ratio": float(f.atr_ratio[i]) if not np.isnan(f.atr_ratio[i]) else 1.0,
            "adx": float(f.adx[i]), "rsi": float(f.rsi[i]),
            "dist_level_atr": float(abs(near - c) / a) if near is not None else 10.0,
            "range_pos": float((c - lo) / (hi - lo)) if hi > lo else 0.5, "leg_atr": float(leg * d),
            "er": float(f.er[i]) if not np.isnan(f.er[i]) else 0.0}
