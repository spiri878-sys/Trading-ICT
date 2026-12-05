"""Strategy Engine (section 7 of the master prompt): 18 families, scoring, correlated-signal merge, lifecycle.

Rules that make the research honest:
- every scan at bar i reads ONLY arrays up to i (the `F` object is causal; FVG / order-block "states" are recomputed
  from prices up to i, never read from the final state of the structure pass);
- each family declares entry, stop, target, invalidation, timeframe, preferred regimes, parameters and its data needs;
- a family that needs data we do not have (point-in-time economic calendar) produces no signal and says why;
- signals are PROPOSALS: the Risk Manager / Executor decide. The engine never sets the lot.
"""
from __future__ import annotations

import bisect
from dataclasses import dataclass, field
from typing import Callable

import numpy as np
import pandas as pd

from . import sessions as SS, ta

# ------------------------------------------------------------------ causal feature set


class F:
    """Pre-computed causal features for one setup timeframe. All arrays are aligned with df rows."""

    def __init__(self, df: pd.DataFrame, driver: pd.Series | None = None, n_swing: int = 3):
        self.df = df
        self.t = df.index
        self.o, self.h, self.l, self.c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
        self.n = len(df)
        self.atr = ta.atr(df).to_numpy()
        self.atr_ratio = (ta.atr(df) / ta.atr(df).rolling(100, min_periods=50).mean()).to_numpy()
        c = df["close"]
        self.e20, self.e50, self.e200 = (ta.ema(c, k).to_numpy() for k in (20, 50, 200))
        self.rsi = ta.rsi(c).to_numpy()
        self.adx = ta.adx(df).iloc[:, 0].to_numpy()
        self.er = ta.efficiency_ratio(c).to_numpy()
        bbw = ta.bb_width(c)
        self.bbw_pct = ta.pct_rank(bbw).to_numpy()
        mid = c.rolling(20).mean()
        sd = c.rolling(20).std(ddof=0)
        self.bb_up, self.bb_dn = (mid + 2.5 * sd).to_numpy(), (mid - 2.5 * sd).to_numpy()
        self.hh20 = df["high"].rolling(20).max().shift(1).to_numpy()     # previous 20 bars, excluding i
        self.ll20 = df["low"].rolling(20).min().shift(1).to_numpy()
        self.hh50 = df["high"].rolling(50).max().shift(1).to_numpy()
        self.ll50 = df["low"].rolling(50).min().shift(1).to_numpy()
        self.regime = np.array([ta.raw_regime(r, a, e, b, False) for r, a, e, b in
                                zip(self.atr_ratio, self.adx, self.er, self.bbw_pct)], dtype=object)
        self.hour = np.asarray(self.t.hour)                              # UTC hour (daily anchors only)
        self.lon_hour, self.ny_hour = SS.local_hours(self.t)             # session logic: local clocks (DST)
        self.day = np.asarray(self.t.normalize().asi8)
        # anchored daily VWAP (volume if present and positive, else equal weights: declared as a proxy)
        tp = (df["high"] + df["low"] + df["close"]) / 3
        vol = df["volume"] if "volume" in df and (df["volume"].fillna(0) > 0).mean() > 0.9 else pd.Series(1.0, df.index)
        self.vwap_proxy = vol.eq(1.0).all()
        g = pd.Series(self.day, index=df.index)
        self.vwap = ((tp * vol).groupby(g).cumsum() / vol.groupby(g).cumsum()).to_numpy()
        # previous day high/low (completed days only)
        dd = df.groupby(g).agg(h=("high", "max"), l=("low", "min"))
        prev = dd.shift(1)
        self.pdh = g.map(prev["h"]).to_numpy()
        self.pdl = g.map(prev["l"]).to_numpy()
        self.S = ta.analyse_structure(df, n_swing=n_swing)
        self.ev_at = {}
        for e in self.S.events:
            self.ev_at.setdefault(e["i"], []).append(e)
        self.sw_at = {}
        for s in self.S.sweeps:
            self.sw_at.setdefault(s["i"], []).append(s)
        self.trend = np.zeros(self.n, dtype=int)                  # structure trend known at bar i
        cur = 0
        for i in range(self.n):
            for e in self.ev_at.get(i, []):
                cur = e["dir"]
            self.trend[i] = cur
        self.swing_lo_at, self.swing_hi_at = self._last_swing(self.S.swings_low), self._last_swing(self.S.swings_high)
        self.driver = None
        if driver is not None:                                   # e.g. DXY close aligned on df index (causal ffill)
            d = driver.reindex(df.index, method="ffill").to_numpy(float)
            self.driver = d

    def _last_swing(self, sw):
        out = np.full(self.n, np.nan)
        j, cur = 0, np.nan
        for i in range(self.n):
            while j < len(sw) and sw[j][0] <= i:
                cur = sw[j][2]
                j += 1
            out[i] = cur
        return out

    def ok(self, i: int) -> bool:
        return i >= 210 and not np.isnan(self.atr[i]) and not np.isnan(self.adx[i])


# ------------------------------------------------------------------ signals


@dataclass
class Signal:
    family: str
    i: int
    direction: int              # +1 BUY / -1 SELL
    entry: float                # reference price (close of bar i); the executor fills at market
    sl: float
    tp: float
    invalidation: str
    reasons: list = field(default_factory=list)
    score: float = 0.0
    confluence: list = field(default_factory=list)

    @property
    def rr(self) -> float:
        risk = abs(self.entry - self.sl)
        return abs(self.tp - self.entry) / risk if risk > 0 else 0.0


def _mk(fam, f: F, i, d, sl, rr, inval, *why, tp=None):
    e = f.c[i]
    risk = (e - sl) * d
    if not (risk > 0.5 * f.atr[i] and risk < 4.0 * f.atr[i]):          # stop too tight / too wide
        return None
    tp = e + d * rr * risk if tp is None else tp
    if (tp - e) * d < 1.0 * risk:                                       # targets below 1R are not taken
        return None
    return Signal(fam, i, d, e, sl, tp, inval, list(why))


def _first_touch(f: F, i, j0, lo, hi):
    """Bar i is the FIRST bar after j0 whose range overlaps [lo, hi]."""
    if not (f.l[i] <= hi and f.h[i] >= lo):
        return False
    seg_l, seg_h = f.l[j0 + 1:i], f.h[j0 + 1:i]
    return not np.any((seg_l <= hi) & (seg_h >= lo))


# each scanner: (f, i, p) -> list[Signal]

def s_breakout(f, i, p):
    out = []
    if f.bbw_pct[i - 1] > p.get("max_bbw_pct", 30):
        return out
    b = p.get("buffer_atr", 0.10) * f.atr[i]
    if f.c[i] > f.hh20[i] + b:
        out.append(_mk("BREAKOUT", f, i, 1, f.ll20[i] if f.c[i] - f.ll20[i] < 3 * f.atr[i] else f.c[i] - 1.5 * f.atr[i],
                       p.get("rr", 2.0), "chiusura di nuovo dentro il range", "rottura massimo 20 barre dopo compressione"))
    if f.c[i] < f.ll20[i] - b:
        out.append(_mk("BREAKOUT", f, i, -1, f.hh20[i] if f.hh20[i] - f.c[i] < 3 * f.atr[i] else f.c[i] + 1.5 * f.atr[i],
                       p.get("rr", 2.0), "chiusura di nuovo dentro il range", "rottura minimo 20 barre dopo compressione"))
    return out


def s_breakout_retest(f, i, p):
    out, k = [], p.get("lookback", 10)
    for j in range(i - k, i - 1):
        b = 0.10 * f.atr[j]
        if f.c[j] > f.hh20[j] + b and f.c[j - 1] <= f.hh20[j - 1] + 0.10 * f.atr[j - 1]:
            lvl = f.hh20[j]
            if f.l[i] <= lvl + 0.2 * f.atr[i] and f.c[i] > lvl and np.all(f.c[j:i] > lvl):
                out.append(_mk("BREAKOUT_RETEST", f, i, 1, min(f.l[j:i + 1].min(), lvl) - 0.3 * f.atr[i], p.get("rr", 2.0),
                               "chiusura sotto il livello rotto", f"retest del livello {lvl:.2f} rotto a barra {j}"))
                break
        if f.c[j] < f.ll20[j] - b and f.c[j - 1] >= f.ll20[j - 1] - 0.10 * f.atr[j - 1]:
            lvl = f.ll20[j]
            if f.h[i] >= lvl - 0.2 * f.atr[i] and f.c[i] < lvl and np.all(f.c[j:i] < lvl):
                out.append(_mk("BREAKOUT_RETEST", f, i, -1, max(f.h[j:i + 1].max(), lvl) + 0.3 * f.atr[i], p.get("rr", 2.0),
                               "chiusura sopra il livello rotto", f"retest del livello {lvl:.2f} rotto a barra {j}"))
                break
    return out


def s_sweep_reclaim(f, i, p):
    out = []
    for s in f.sw_at.get(i, []):
        if s["depth_atr"] < p.get("min_depth_atr", 0.10):
            continue
        d = s["dir"]
        wick = f.l[i] if d == 1 else f.h[i]
        out.append(_mk("SWEEP_RECLAIM", f, i, d, wick - d * 0.2 * f.atr[i], p.get("rr", 2.0),
                       "nuova chiusura oltre lo swing spazzato", f"sweep {s['level']:.2f} e chiusura di nuovo dentro"))
    return out


def s_trend_pullback(f, i, p):
    out = []
    up = f.e50[i] > f.e200[i] and f.e20[i] > f.e50[i] and f.e50[i] > f.e50[i - 5]
    dn = f.e50[i] < f.e200[i] and f.e20[i] < f.e50[i] and f.e50[i] < f.e50[i - 5]
    if up and f.l[i] <= f.e20[i] and f.c[i] > f.e20[i] and f.c[i] > f.o[i] and f.rsi[i] > 40:
        out.append(_mk("TREND_PULLBACK", f, i, 1, min(f.l[i - 3:i + 1].min(), f.e50[i]) - 0.3 * f.atr[i], p.get("rr", 2.0),
                       "chiusura sotto EMA50", "trend rialzista EMA 20>50>200, ritracciamento su EMA20 e ripresa"))
    if dn and f.h[i] >= f.e20[i] and f.c[i] < f.e20[i] and f.c[i] < f.o[i] and f.rsi[i] < 60:
        out.append(_mk("TREND_PULLBACK", f, i, -1, max(f.h[i - 3:i + 1].max(), f.e50[i]) + 0.3 * f.atr[i], p.get("rr", 2.0),
                       "chiusura sopra EMA50", "trend ribassista EMA 20<50<200, ritracciamento su EMA20 e ripresa"))
    return out


def s_trend_continuation(f, i, p):
    out = []
    for e in f.ev_at.get(i, []):
        if e["type"] != "BOS":
            continue
        d = e["dir"]
        if (f.e50[i] - f.e200[i]) * d <= 0:
            continue
        sl = (f.swing_lo_at[i] if d == 1 else f.swing_hi_at[i])
        if np.isnan(sl):
            continue
        out.append(_mk("TREND_CONTINUATION", f, i, d, sl - d * 0.2 * f.atr[i], p.get("rr", 2.0),
                       "CHOCH contrario", f"BOS {'rialzista' if d == 1 else 'ribassista'} a favore del trend EMA50/200"))
    return out


def s_range(f, i, p):
    out = []
    if f.adx[i] > 20:                                   # the regime filter is applied by evaluate()
        return out
    top, bot = f.hh50[i], f.ll50[i]
    w = top - bot
    if w < 3 * f.atr[i]:
        return out
    mid = (top + bot) / 2
    if f.h[i] >= top - 0.15 * w and f.c[i] < f.o[i] and f.c[i] < top:
        out.append(_mk("RANGE", f, i, -1, top + 0.5 * f.atr[i], 0, "chiusura sopra il range", "rifiuto alto del range",
                       tp=mid))
    if f.l[i] <= bot + 0.15 * w and f.c[i] > f.o[i] and f.c[i] > bot:
        out.append(_mk("RANGE", f, i, 1, bot - 0.5 * f.atr[i], 0, "chiusura sotto il range", "rifiuto basso del range",
                       tp=mid))
    return out


def s_failed_breakout(f, i, p):
    out = []
    for j in range(i - 3, i):
        if f.h[j] > f.hh20[j] + 0.1 * f.atr[j] and f.c[i] < f.hh20[j] and f.c[i] < f.o[i] and f.c[i - 1] >= f.hh20[j]:
            out.append(_mk("FAILED_BREAKOUT", f, i, -1, f.h[j:i + 1].max() + 0.2 * f.atr[i], p.get("rr", 2.0),
                           "nuovo massimo oltre la falsa rottura", "rottura del massimo fallita, rientro nel range"))
            break
        if f.l[j] < f.ll20[j] - 0.1 * f.atr[j] and f.c[i] > f.ll20[j] and f.c[i] > f.o[i] and f.c[i - 1] <= f.ll20[j]:
            out.append(_mk("FAILED_BREAKOUT", f, i, 1, f.l[j:i + 1].min() - 0.2 * f.atr[i], p.get("rr", 2.0),
                           "nuovo minimo oltre la falsa rottura", "rottura del minimo fallita, rientro nel range"))
            break
    return out


def s_vol_expansion(f, i, p):
    out = []
    if f.bbw_pct[i - 1] > p.get("max_bbw_pct", 15):
        return out
    body = f.c[i] - f.o[i]
    if abs(body) >= 1.2 * f.atr[i] and abs(body) >= 0.6 * (f.h[i] - f.l[i]):
        d = 1 if body > 0 else -1
        out.append(_mk("VOL_EXPANSION", f, i, d, f.o[i] - d * 0.2 * f.atr[i], p.get("rr", 2.0),
                       "ritorno oltre l'apertura della candela d'espansione", "compressione seguita da displacement"))
    return out


def s_session(f, i, p):
    """London opening range: high/low of the first London hour (08:00-09:00 London time, daylight saving included,
    sessions.py); break between 09:00 and 12:59 London time (first break only)."""
    out = []
    if not (9 <= f.lon_hour[i] <= 12):
        return out
    js = [j for j in range(max(0, i - 24), i) if f.day[j] == f.day[i] and f.lon_hour[j] == 8]
    if not js:
        return out
    j0, j = js[0], js[-1]
    hi, lo = f.h[j0:j + 1].max(), f.l[j0:j + 1].min()
    prev_c = f.c[j + 1:i]
    if f.c[i] > hi and not np.any(prev_c > hi) and not np.any(prev_c < lo):
        out.append(_mk("SESSION", f, i, 1, lo if f.c[i] - lo < 3 * f.atr[i] else f.c[i] - 1.5 * f.atr[i], p.get("rr", 2.0),
                       "rientro nel range d'apertura", "rottura rialzista del range di apertura di Londra"))
    if f.c[i] < lo and not np.any(prev_c < lo) and not np.any(prev_c > hi):
        out.append(_mk("SESSION", f, i, -1, hi if hi - f.c[i] < 3 * f.atr[i] else f.c[i] + 1.5 * f.atr[i], p.get("rr", 2.0),
                       "rientro nel range d'apertura", "rottura ribassista del range di apertura di Londra"))
    return out


def s_mean_reversion(f, i, p):
    out = []
    if f.regime[i] in ("STRONG_TREND", "HIGH_VOLATILITY") or f.adx[i] > 25:
        return out
    if f.c[i - 1] < f.bb_dn[i - 1] and f.c[i] > f.bb_dn[i] and f.rsi[i - 1] < 30:
        out.append(_mk("MEAN_REVERSION", f, i, 1, f.l[i - 2:i + 1].min() - 0.3 * f.atr[i], 0, "nuovo minimo",
                       "eccesso sotto Bollinger 2,5 rientrato", tp=f.e20[i]))
    if f.c[i - 1] > f.bb_up[i - 1] and f.c[i] < f.bb_up[i] and f.rsi[i - 1] > 70:
        out.append(_mk("MEAN_REVERSION", f, i, -1, f.h[i - 2:i + 1].max() + 0.3 * f.atr[i], 0, "nuovo massimo",
                       "eccesso sopra Bollinger 2,5 rientrato", tp=f.e20[i]))
    return out


def s_momentum(f, i, p):
    out = []
    if f.adx[i] < 25:
        return out
    if f.rsi[i - 1] < 60 <= f.rsi[i] and f.c[i] > np.max(f.h[i - 10:i]):
        out.append(_mk("MOMENTUM", f, i, 1, f.c[i] - 1.5 * f.atr[i], p.get("rr", 2.0), "RSI sotto 50",
                       "RSI oltre 60 con ADX>25 e nuovo massimo 10 barre"))
    if f.rsi[i - 1] > 40 >= f.rsi[i] and f.c[i] < np.min(f.l[i - 10:i]):
        out.append(_mk("MOMENTUM", f, i, -1, f.c[i] + 1.5 * f.atr[i], p.get("rr", 2.0), "RSI sopra 50",
                       "RSI sotto 40 con ADX>25 e nuovo minimo 10 barre"))
    return out


def s_reversal(f, i, p):
    out = []
    for e in f.ev_at.get(i, []):
        if e["type"] != "CHOCH":
            continue
        d = e["dir"]
        ext = np.max(np.abs(f.c[i - 20:i] - f.e50[i - 20:i])) / f.atr[i]
        if ext < p.get("min_extension_atr", 3.0):
            continue
        sl = f.l[i - 10:i + 1].min() if d == 1 else f.h[i - 10:i + 1].max()
        out.append(_mk("REVERSAL", f, i, d, sl - d * 0.2 * f.atr[i], p.get("rr", 2.0), "nuovo estremo oltre l'origine",
                       f"CHOCH dopo estensione {ext:.1f} ATR dalla EMA50"))
    return out


def s_vwap(f, i, p):
    out = []
    if f.lon_hour[i] < 9 or f.day[i - 6] != f.day[i]:
        return out
    v = f.vwap[i]
    above = np.all(f.c[i - 6:i - 1] > f.vwap[i - 6:i - 1])
    below = np.all(f.c[i - 6:i - 1] < f.vwap[i - 6:i - 1])
    if above and f.l[i] <= v and f.c[i] > v and f.c[i] > f.o[i]:
        out.append(_mk("VWAP", f, i, 1, f.l[i] - 0.3 * f.atr[i], p.get("rr", 2.0), "chiusura sotto VWAP",
                       "giornata sopra VWAP, test e riconquista" + (" (VWAP senza volumi: proxy)" if f.vwap_proxy else "")))
    if below and f.h[i] >= v and f.c[i] < v and f.c[i] < f.o[i]:
        out.append(_mk("VWAP", f, i, -1, f.h[i] + 0.3 * f.atr[i], p.get("rr", 2.0), "chiusura sopra VWAP",
                       "giornata sotto VWAP, test e rifiuto" + (" (VWAP senza volumi: proxy)" if f.vwap_proxy else "")))
    return out


def _recent(items, i, age):
    """Items (sorted by creation bar 'i') created in [i - age, i)."""
    lo = bisect.bisect_left([x["i"] for x in items], i - age) if len(items) < 64 else _bis(items, i - age)
    return items[lo:]


def _bis(items, v):
    a, b = 0, len(items)
    while a < b:
        m = (a + b) // 2
        if items[m]["i"] < v:
            a = m + 1
        else:
            b = m
    return a


def s_fvg(f, i, p):
    out = []
    for g in _recent(f.S.fvgs, i, p.get("max_age", 60)):
        j = g["i"]
        if j >= i - 1 or i - j > p.get("max_age", 60):
            continue
        d = g["dir"]
        if f.trend[i] != d:
            continue
        if not _first_touch(f, i, j, g["bottom"], g["top"]):
            continue
        far = g["bottom"] if d == 1 else g["top"]
        if (f.c[i] - far) * d <= 0 or (f.c[i] - f.o[i]) * d <= 0:
            continue
        out.append(_mk("FVG", f, i, d, far - d * 0.3 * f.atr[i], p.get("rr", 2.0), "chiusura oltre il bordo lontano dell'FVG",
                       f"primo ritorno nell'FVG {g['bottom']:.2f}-{g['top']:.2f} a favore della struttura"))
    return out


def _ob_like(f, i, p, kind):
    out = []
    for ob in _recent(f.S.order_blocks, i, p.get("max_age", 80)):
        j = ob["i"]
        if j >= i - 1 or i - j > p.get("max_age", 80):
            continue
        orig = ob["dir"] if ob["state"] != "BREAKER" else -ob["dir"]     # direction when the OB was formed
        broke = None
        for k in range(j + 1, i):
            if (orig == 1 and f.c[k] < ob["low"]) or (orig == -1 and f.c[k] > ob["high"]):
                broke = k
                break
        if kind == "ORDER_BLOCK":
            if broke is not None:
                continue
            d, j0 = orig, j
        else:                                            # BREAKER: the break happened before i
            if broke is None or broke >= i - 1:
                continue
            d = -orig
            j0 = broke
        lo, hi = ob["low"], ob["high"]
        if not _first_touch(f, i, j0, lo, hi):
            continue
        mid = (lo + hi) / 2
        if (f.c[i] - mid) * d <= 0 or (f.c[i] - f.o[i]) * d <= 0:
            continue
        far = lo if d == 1 else hi
        out.append(_mk(kind, f, i, d, far - d * 0.3 * f.atr[i], p.get("rr", 2.0), "chiusura oltre la zona",
                       f"primo ritorno su {kind.lower()} {lo:.2f}-{hi:.2f}"))
    return out


def s_order_block(f, i, p):
    return _ob_like(f, i, p, "ORDER_BLOCK")


def s_breaker(f, i, p):
    return _ob_like(f, i, p, "BREAKER")


def s_macro_event(f, i, p):
    """Needs a point-in-time economic calendar (actual vs consensus at release time). Not available in research:
    no signals. Live, the News module (M9) supplies the scenario; this family stays RESEARCH until history exists."""
    return []


def s_intermarket(f, i, p):
    """Gold vs driver (DXY) residual: rolling beta of gold returns on driver returns; when the residual drift over
    10 bars is beyond 2 sigma AND price structure turns in the reverting direction, propose the reversion."""
    if f.driver is None or i < 300:
        return []
    w = p.get("window", 200)
    rg = np.diff(np.log(f.c[i - w:i + 1]))
    rd = np.diff(np.log(f.driver[i - w:i + 1]))
    if np.any(~np.isfinite(rd)) or np.std(rd) == 0:
        return []
    beta = np.cov(rg, rd)[0, 1] / np.var(rd)
    res = rg - beta * rd
    k = 10
    roll = np.convolve(res, np.ones(k), "valid")
    z = (roll[-1] - roll[:-1].mean()) / (roll[:-1].std() + 1e-12)
    out = []
    if z < -2 and f.c[i] > f.h[i - 1]:
        out.append(_mk("INTERMARKET", f, i, 1, f.l[i - 3:i + 1].min() - 0.3 * f.atr[i], p.get("rr", 2.0),
                       "nuovo minimo", f"oro sottoperformante rispetto al driver (z={z:.1f}), beta {beta:.2f}"))
    if z > 2 and f.c[i] < f.l[i - 1]:
        out.append(_mk("INTERMARKET", f, i, -1, f.h[i - 3:i + 1].max() + 0.3 * f.atr[i], p.get("rr", 2.0),
                       "nuovo massimo", f"oro sovraperformante rispetto al driver (z={z:.1f}), beta {beta:.2f}"))
    return out


def s_trend_follow(f, i, p):
    """Classic trend following on H4 (validated in scripts/trend_follow.py, 2008-2026, every parameter of the grid
    positive in both 2008-2017 and 2018-2026): close beyond the N-bar channel of the PREVIOUS bars; initial stop
    k ATR; far target (the exit is the Executor's k-ATR trailing stop, management profile TREND_H4)."""
    n, k = int(p.get("n", 55)), float(p.get("k", 3.0))
    if i < n + 1 or not np.isfinite(f.atr[i]):
        return []
    hh, ll = f.h[i - n:i].max(), f.l[i - n:i].min()
    d = 1 if f.c[i] > hh else (-1 if f.c[i] < ll else 0)
    if not d:
        return []
    a = f.atr[i]
    e = f.c[i]
    sig = Signal("TREND_FOLLOW_H4", i, d, e, e - d * k * a, e + d * float(p.get("tp_atr", 10.0)) * a,
                 f"chiusura {'sotto' if d == 1 else 'sopra'} lo stop mobile di {k:g} ATR",
                 [f"chiusura oltre il {'massimo' if d == 1 else 'minimo'} delle ultime {n} candele H4",
                  f"stop iniziale {k:g} ATR, poi stop mobile {k:g} ATR (si lascia correre il trend)"])
    return [sig]


def d1_direction(d1_close) -> int:
    """Daily trend from COMPLETED daily closes: +1 above EMA200 and 20-day return > 0, -1 below and < 0, else 0.
    On H1, trading only in this direction was the one filter better in BOTH 2008-2017 and 2018-2026
    (research/trades_1h.csv.gz)."""
    c = pd.Series(np.asarray(d1_close, dtype=float))
    if len(c) < 221:
        return 0
    e200 = ta.ema(c, 200).iloc[-1]
    r20 = c.iloc[-1] / c.iloc[-21] - 1
    if c.iloc[-1] > e200 and r20 > 0:
        return 1
    if c.iloc[-1] < e200 and r20 < 0:
        return -1
    return 0


@dataclass
class Family:
    name: str
    scan: Callable
    regimes: tuple             # preferred regimes ("*" = any)
    timeframe: str = "H1/M15"
    params: dict = field(default_factory=dict)
    needs: str = ""            # data dependency (empty = price only)
    management: str = "STANDARD"   # STANDARD (Guardian defaults) | TREND_H4 (trend profile) | INTRADAY_3R (intraday.py)


ANY = ("*",)
TRENDY = ("STRONG_TREND", "WEAK_TREND", "TRANSITION")
FAMILIES = {f.name: f for f in [
    Family("BREAKOUT", s_breakout, ("COMPRESSION", "RANGE", "TRANSITION")),
    Family("BREAKOUT_RETEST", s_breakout_retest, ANY),
    Family("SWEEP_RECLAIM", s_sweep_reclaim, ANY),
    Family("TREND_PULLBACK", s_trend_pullback, TRENDY),
    Family("TREND_CONTINUATION", s_trend_continuation, TRENDY),
    Family("RANGE", s_range, ("RANGE", "COMPRESSION", "TRANSITION")),
    Family("FAILED_BREAKOUT", s_failed_breakout, ("RANGE", "COMPRESSION", "TRANSITION", "WEAK_TREND")),
    Family("VOL_EXPANSION", s_vol_expansion, ANY),
    Family("SESSION", s_session, ANY, "H1 (range 07 UTC)"),
    Family("MEAN_REVERSION", s_mean_reversion, ("RANGE", "COMPRESSION", "TRANSITION", "WEAK_TREND")),
    Family("MOMENTUM", s_momentum, TRENDY),
    Family("REVERSAL", s_reversal, ANY),
    Family("VWAP", s_vwap, ANY, "intraday", needs="volume (altrimenti proxy a pesi uguali)"),
    Family("FVG", s_fvg, ANY),
    Family("ORDER_BLOCK", s_order_block, ANY),
    Family("BREAKER", s_breaker, ANY),
    Family("MACRO_EVENT", s_macro_event, ANY, "evento", needs="calendario economico storico point-in-time"),
    Family("INTERMARKET", s_intermarket, ANY, needs="serie del driver (DXY) allineata"),
    Family("TREND_FOLLOW_H4", s_trend_follow, ANY, "H4", {"n": 55, "k": 3.0, "tp_atr": 10.0}, management="TREND_H4"),
    # intraday M15 entries: rules and live evaluation in intraday.py (same code as the research), not scanned here
    Family("NY_ORB", lambda f, i, p: [], ANY, "M15", management="INTRADAY_3R"),
    Family("ASIA_BREAK", lambda f, i, p: [], ANY, "M15", management="INTRADAY_3R"),
    Family("PULLBACK_EMA20", lambda f, i, p: [], ANY, "M15", management="INTRADAY_3R"),
]}
STANDARD = [k for k, v in FAMILIES.items() if v.management == "STANDARD"]

# ------------------------------------------------------------------ scoring and merge


@dataclass
class EngineConfig:
    min_score: float = 60.0
    use_regime_filter: bool = True
    use_htf_filter: bool = True       # ablation switch
    params: dict = field(default_factory=dict)


def score(sig: Signal, f: F, htf_bias: int = 0, intermarket: str = "") -> float:
    """0-100, transparent additive points (no hidden probability):
    base 40; R:R up to +15; structure trend agreement +10 / against -10; HTF bias agreement +15 / against -20;
    regime fit +10; volatility sane (0.6-1.8 ATR ratio) +5, abnormal -10; intermarket context +5 / against -5."""
    i, d = sig.i, sig.direction
    s = 40 + min(15, max(0, (sig.rr - 1) * 10))
    s += 10 if f.trend[i] == d else (-10 if f.trend[i] == -d else 0)
    s += 15 if htf_bias == d else (-20 if htf_bias == -d else 0)
    fam = FAMILIES[sig.family]
    s += 10 if ("*" in fam.regimes or f.regime[i] in fam.regimes) else 0
    r = f.atr_ratio[i]
    s += 5 if 0.6 <= r <= 1.8 else -10
    if intermarket:
        s += 5 if intermarket == ("SUPPORTIVE_BUY" if d == 1 else "SUPPORTIVE_SELL") else (
            -5 if intermarket in ("SUPPORTIVE_BUY", "SUPPORTIVE_SELL") else 0)
    return float(max(0, min(100, s)))


@dataclass
class Proposal:
    action: str                    # BUY | SELL | WAIT
    signal: Signal | None
    reasons: list
    candidates: list


def evaluate(f: F, i: int, enabled: list[str], cfg: EngineConfig = EngineConfig(), htf_bias: int = 0,
             intermarket: str = "", d1_dir: int | None = None) -> Proposal:
    """Run the enabled families at bar i; merge correlated signals into ONE proposal.
    Same direction -> best score kept, the others become confluence (+3 points each, max +9).
    Opposite directions both above threshold -> WAIT (conflict). Never more than one proposal per bar."""
    if not f.ok(i):
        return Proposal("WAIT", None, ["dati insufficienti"], [])
    cands = []
    for name in enabled:
        fam = FAMILIES[name]
        if cfg.use_regime_filter and "*" not in fam.regimes and f.regime[i] not in fam.regimes:
            continue
        for sg in fam.scan(f, i, cfg.params.get(name, fam.params)):
            if sg is None:
                continue
            sg.score = score(sg, f, htf_bias if cfg.use_htf_filter else 0, intermarket)
            cands.append(sg)
    if not cands:
        return Proposal("WAIT", None, ["nessun setup"], [])
    if d1_dir is not None:                       # only in the direction of the daily trend
        n0 = len(cands)
        cands = [c for c in cands if c.direction == d1_dir]
        if not cands:
            why = "trend giornaliero assente" if d1_dir == 0 else "setup contro il trend giornaliero"
            return Proposal("WAIT", None, [f"{why} ({n0} segnali scartati)"], [])
    good = [c for c in cands if c.score >= cfg.min_score]
    if not good:
        return Proposal("WAIT", None, [f"punteggio sotto {cfg.min_score:.0f}"], cands)
    dirs = {c.direction for c in good}
    if len(dirs) > 1:
        return Proposal("WAIT", None, ["segnali opposti nello stesso momento"], cands)
    good.sort(key=lambda c: (-c.score, -c.rr))
    best = good[0]
    others = sorted({c.family for c in good[1:] if c.family != best.family})
    best.confluence = others
    best.score = min(100.0, best.score + min(9, 3 * len(others)))
    return Proposal("BUY" if best.direction == 1 else "SELL", best, best.reasons + [f"confluenza: {', '.join(others)}"]
                    if others else best.reasons, cands)


# ------------------------------------------------------------------ lifecycle

STAGES = ["RESEARCH", "IMPLEMENTED", "BACKTESTED", "OOS_PASSED", "WALK_FORWARD_PASSED", "MONTE_CARLO_PASSED",
          "PERTURBATION_PASSED", "ABLATION_PASSED", "DEMO", "APPROVED", "ACTIVE", "MONITORING", "SUSPENDED"]


@dataclass
class Lifecycle:
    """Each promotion needs a recorded proof; SUSPENDED is reachable from any stage (automatic on degradation)
    and goes back only to DEMO. APPROVED needs a human decision (by=user). No skipping of stages."""
    name: str
    stage: str = "RESEARCH"
    history: list = field(default_factory=list)

    def promote(self, to: str, proof: str, by: str = "system", when: str = "") -> None:
        if to == "SUSPENDED":
            raise ValueError("use suspend()")
        cur = STAGES.index(self.stage) if self.stage != "SUSPENDED" else STAGES.index("ABLATION_PASSED")
        if STAGES.index(to) != cur + 1:
            raise ValueError(f"{self.name}: {self.stage} -> {to} not allowed (no skipping)")
        if not proof:
            raise ValueError("a promotion needs a proof (test report id)")
        if to == "APPROVED" and by != "user":
            raise ValueError("APPROVED only by the user")
        self.history.append((when, self.stage, to, proof, by))
        self.stage = to

    def suspend(self, reason: str, when: str = "") -> None:
        self.history.append((when, self.stage, "SUSPENDED", reason, "system"))
        self.stage = "SUSPENDED"

    @property
    def may_trade_demo(self) -> bool:
        return self.stage in ("DEMO", "APPROVED", "ACTIVE", "MONITORING")

    @property
    def may_trade_real(self) -> bool:
        return self.stage in ("APPROVED", "ACTIVE", "MONITORING")
