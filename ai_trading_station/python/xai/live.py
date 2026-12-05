"""Real-time chart observation (addendum §1). INFORMATIVE ONLY: nothing here can open a trade; entries are decided
only on CLOSED setup bars by the Brain and authorised only by the Executor/Risk Manager in MT5.

Inputs come from MT5 (MT5Source.ticks / MT5Source.forming): ticks with bid/ask and the bar that is still forming.
Every observation says whether it is IN CORSO (on live ticks / forming bar: can still change) or CONFERMATO
(on a closed bar). Tick volume = number of price changes, NOT the real traded volume (spot gold has none).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

IN_CORSO, CONFERMATO = "IN_CORSO", "CONFERMATO"


def tick_stats(ticks: pd.DataFrame, now: pd.Timestamp, short_s: int = 60, long_s: int = 900) -> dict:
    """ticks: UTC index, columns bid, ask. Speed/intensity of the last `short_s` seconds against the last `long_s`:
    ticks per minute, price speed ($/min), spread now/median/max, biggest single jump."""
    if ticks is None or ticks.empty:
        return {"available": False}
    t = ticks[ticks.index <= now]
    if t.empty:
        return {"available": False}
    mid = (t["bid"] + t["ask"]) / 2
    spr = t["ask"] - t["bid"]
    s = t.index >= now - pd.Timedelta(seconds=short_s)
    lg = t.index >= now - pd.Timedelta(seconds=long_s)
    n_s, n_l = int(s.sum()), int(lg.sum())
    rate_s = n_s * 60 / short_s
    rate_l = n_l * 60 / long_s
    ms = mid[s]
    move = float(ms.iloc[-1] - ms.iloc[0]) if len(ms) > 1 else 0.0
    jumps = mid[lg].diff().abs()
    return {"available": True, "last_tick_age_s": round((now - t.index[-1]).total_seconds(), 1),
            "ticks_per_min": round(rate_s, 1), "ticks_per_min_ref": round(rate_l, 1),
            "intensity": round(rate_s / rate_l, 2) if rate_l > 0 else None,
            "speed_usd_per_min": round(move * 60 / short_s, 3),
            "spread_now": round(float(spr.iloc[-1]), 3), "spread_median": round(float(spr[lg].median()), 3),
            "spread_max": round(float(spr[lg].max()), 3),
            "max_jump": round(float(jumps.max()), 3) if jumps.notna().any() else 0.0,
            "note": "volume tick = numero di variazioni di prezzo, non volume reale"}


def forming_bar(bar: dict | None, tf_sec: int, now: pd.Timestamp) -> dict:
    """The bar still open (MT5 position 0). bar = {time (UTC ts), open, high, low, close, tick_volume}."""
    if not bar:
        return {"available": False}
    t0 = pd.Timestamp(bar["time"], unit="s", tz="UTC") if not isinstance(bar["time"], pd.Timestamp) else bar["time"]
    el = (now - t0).total_seconds() / tf_sec
    rng = bar["high"] - bar["low"]
    body = bar["close"] - bar["open"]
    return {"available": True, "status": IN_CORSO, "open_time": str(t0), "elapsed_pct": round(min(1.0, max(0.0, el)) * 100),
            "open": bar["open"], "high": bar["high"], "low": bar["low"], "close": bar["close"],
            "direction": "rialzo" if body > 0 else ("ribasso" if body < 0 else "piatta"),
            "body_pct": round(abs(body) / rng * 100) if rng > 0 else 0,
            "tick_volume": int(bar.get("tick_volume", 0))}


def level_state(name: str, level: float, closed: pd.DataFrame, price: float, look: int = 6) -> dict:
    """State of one level from the closed bars and the live price.
    ROTTURA_CONFERMATA: last closed bar closed beyond the level, the bar before was on the other side.
    ROTTURA_IN_CORSO:   the live price is beyond, the last close is not (wait for the close).
    RECLAIM_CONFERMATO: broken (close beyond) in the last `look` bars, last close back on the original side.
    RECLAIM_IN_CORSO:   broken recently, the live price is back but the bar is not closed.
    SWEEP_CONFERMATO:   last closed bar pierced the level with the wick and closed back (liquidity taken).
    else SOPRA / SOTTO."""
    c = closed["close"].to_numpy(float)
    h, lo = closed["high"].to_numpy(float), closed["low"].to_numpy(float)
    if len(c) < 2:
        return {"name": name, "level": level, "state": "DATI_INSUFFICIENTI"}
    side_last = np.sign(c[-1] - level)
    side_prev = np.sign(c[-2] - level)
    side_live = np.sign(price - level)
    rec = c[-look - 1:-1] if len(c) > look else c[:-1]
    st, status = ("SOPRA" if side_live > 0 else "SOTTO"), IN_CORSO
    if side_last != side_prev and side_last != 0 and side_prev != 0:
        st, status = "ROTTURA_CONFERMATA", CONFERMATO
        if (np.sign(rec - level) == side_last).any():                 # was already on this side recently
            st = "RECLAIM_CONFERMATO"
    elif side_live != side_last and side_live != 0:
        st = "ROTTURA_IN_CORSO"
        if (np.sign(rec - level) == side_live).any():
            st = "RECLAIM_IN_CORSO"
    elif (h[-1] > level > c[-1] and side_prev < 0) or (lo[-1] < level < c[-1] and side_prev > 0):
        st, status = "SWEEP_CONFERMATO", CONFERMATO
    return {"name": name, "level": round(float(level), 2), "state": st, "status": status,
            "dist": round(float(price - level), 2)}


def new_extremes(closed: pd.DataFrame, price: float, now: pd.Timestamp) -> dict:
    """New high/low of the day and of the week in progress (IN CORSO until the period closes)."""
    out = {}
    for name, start in (("giorno", now.normalize()), ("settimana", (now - pd.Timedelta(days=now.weekday())).normalize())):
        x = closed[closed.index >= start]
        if x.empty:
            continue
        hi, lo = float(x["high"].max()), float(x["low"].min())
        out[name] = {"high": hi, "low": lo, "nuovo_massimo": price > hi, "nuovo_minimo": price < lo, "status": IN_CORSO}
    return out


def observe(closed_m1: pd.DataFrame, ticks: pd.DataFrame | None, forming: dict | None, levels: dict,
            now: pd.Timestamp, tf_sec: int = 60) -> dict:
    """Snapshot for the Brain state and the dashboard. closed_m1 = closed M1 (or M5) bars."""
    t = tick_stats(ticks, now) if ticks is not None else {"available": False}
    fb = forming_bar(forming, tf_sec, now)
    if fb.get("available"):
        price = fb["close"]
    elif t.get("available"):
        last = ticks[ticks.index <= now].iloc[-1]
        price = float((last["bid"] + last["ask"]) / 2)
    else:
        price = float(closed_m1["close"].iloc[-1])
    lv = [level_state(k, v, closed_m1, price) for k, v in levels.items() if v and np.isfinite(v)]
    lv.sort(key=lambda x: abs(x.get("dist", 1e9)))
    return {"price": round(price, 2), "ticks": t, "forming": fb, "levels": lv[:12],
            "extremes": new_extremes(closed_m1, price, now),
            "rule": "solo osservazione: le entrate si valutano solo a candela chiusa"}
