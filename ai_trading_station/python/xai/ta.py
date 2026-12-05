"""Technical analysis core: indicators, regime, structure, levels. Deterministic and causal: every value at bar i
uses only bars <= i (closed bars). Definitions follow the specification and are precise and testable.

Bars: DataFrame indexed by UTC open time with columns open, high, low, close (closed bars only).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

# ---------------------------------------------------------------- indicators (Wilder where specified)


def ema(x: pd.Series, n: int) -> pd.Series:
    return x.ewm(span=n, adjust=False, min_periods=n).mean()


def true_range(df: pd.DataFrame) -> pd.Series:
    pc = df["close"].shift(1)
    return pd.concat([df["high"] - df["low"], (df["high"] - pc).abs(), (df["low"] - pc).abs()], axis=1).max(axis=1)


def wilder(x: pd.Series, n: int) -> pd.Series:
    return x.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()


def atr(df: pd.DataFrame, n: int = 14) -> pd.Series:
    return wilder(true_range(df), n)


def rsi(x: pd.Series, n: int = 14) -> pd.Series:
    d = x.diff()
    up, dn = wilder(d.clip(lower=0), n), wilder((-d).clip(lower=0), n)
    tot = up + dn
    return (100 * up / tot.where(tot > 0)).where(tot > 0, 50.0).where(up.notna())


def adx(df: pd.DataFrame, n: int = 14) -> pd.DataFrame:
    up = df["high"].diff()
    dn = -df["low"].diff()
    pdm = pd.Series(np.where((up > dn) & (up > 0), up, 0.0), index=df.index)
    mdm = pd.Series(np.where((dn > up) & (dn > 0), dn, 0.0), index=df.index)
    tr = wilder(true_range(df), n)
    pdi = 100 * wilder(pdm, n) / tr
    mdi = 100 * wilder(mdm, n) / tr
    dx = 100 * (pdi - mdi).abs() / (pdi + mdi).replace(0, np.nan)
    return pd.DataFrame({"adx": wilder(dx, n), "pdi": pdi, "mdi": mdi})


def bb_width(x: pd.Series, n: int = 20, k: float = 2.0) -> pd.Series:
    m = x.rolling(n).mean()
    return 2 * k * x.rolling(n).std(ddof=0) / m


def efficiency_ratio(x: pd.Series, n: int = 20) -> pd.Series:
    return (x - x.shift(n)).abs() / x.diff().abs().rolling(n).sum()


def pct_rank(x: pd.Series, n: int = 250) -> pd.Series:
    """Percentile (0-100) of the last value inside its trailing window (causal)."""
    return x.rolling(n, min_periods=max(20, n // 5)).apply(lambda w: (w[:-1] < w[-1]).mean() * 100, raw=True)

# ---------------------------------------------------------------- regime


REGIMES = ["STRONG_TREND", "WEAK_TREND", "RANGE", "COMPRESSION", "HIGH_VOLATILITY", "NEWS_SHOCK", "TRANSITION"]


@dataclass
class RegimeConfig:
    range_ratio: float = 0.80
    range_adx: float = 20.0
    trend_ratio_hi: float = 1.80
    trend_adx: float = 22.0
    strong_adx: float = 30.0
    strong_er: float = 0.35
    shock_ratio: float = 2.20
    compression_bbw_pct: float = 15.0
    confirm: int = 2                      # consecutive raw readings needed to change regime (hysteresis)


def raw_regime(atr_ratio: float, adx_h1: float, er: float, bbw_pct: float, news_shock: bool,
               cfg: RegimeConfig = RegimeConfig()) -> str:
    if news_shock:
        return "NEWS_SHOCK"
    if any(np.isnan(v) for v in (atr_ratio, adx_h1)):
        return "TRANSITION"
    if atr_ratio > cfg.shock_ratio:
        return "HIGH_VOLATILITY"
    if atr_ratio < cfg.range_ratio and adx_h1 < cfg.range_adx:
        return "COMPRESSION" if (not np.isnan(bbw_pct) and bbw_pct <= cfg.compression_bbw_pct) else "RANGE"
    if cfg.range_ratio <= atr_ratio <= cfg.trend_ratio_hi and adx_h1 >= cfg.trend_adx:
        return "STRONG_TREND" if adx_h1 >= cfg.strong_adx and not np.isnan(er) and er >= cfg.strong_er else "WEAK_TREND"
    return "TRANSITION"


class RegimeTracker:
    """Hysteresis: a new regime is confirmed after `confirm` identical consecutive readings. Safety regimes
    (NEWS_SHOCK, HIGH_VOLATILITY) are applied immediately. Every change is recorded with its reason."""

    def __init__(self, cfg: RegimeConfig = RegimeConfig()):
        self.cfg, self.current, self.pending, self.count, self.changes = cfg, "TRANSITION", None, 0, []

    def update(self, raw: str, when=None, why: str = "") -> str:
        if raw in ("NEWS_SHOCK", "HIGH_VOLATILITY") and raw != self.current:
            self.changes.append((when, self.current, raw, why or "safety: immediate"))
            self.current, self.pending, self.count = raw, None, 0
            return self.current
        if raw == self.current:
            self.pending, self.count = None, 0
            return self.current
        if raw == self.pending:
            self.count += 1
        else:
            self.pending, self.count = raw, 1
        if self.count >= self.cfg.confirm:
            self.changes.append((when, self.current, raw, why))
            self.current, self.pending, self.count = raw, None, 0
        return self.current

# ---------------------------------------------------------------- structure


@dataclass
class Structure:
    swings_high: list = field(default_factory=list)   # (confirm_index, pivot_index, price)
    swings_low: list = field(default_factory=list)
    events: list = field(default_factory=list)        # dicts: i, type (BOS/CHOCH), dir, level
    trend: int = 0                                     # +1 up, -1 down, 0 unknown
    fvgs: list = field(default_factory=list)
    order_blocks: list = field(default_factory=list)
    sweeps: list = field(default_factory=list)
    displacements: list = field(default_factory=list)


def analyse_structure(df: pd.DataFrame, n_swing: int = 3, bos_buffer_atr: float = 0.15, fvg_min_atr: float = 0.35,
                      ob_impulse_atr: float = 1.5, disp_body_atr: float = 1.2, sweep_lookback: int = 50) -> Structure:
    """Single causal pass. A swing at pivot p is CONFIRMED at bar p + n (when n bars to its right are closed);
    BOS/CHoCH use the close of the bar beyond the last confirmed, still unbroken swing + buffer x ATR.
    CHoCH = break against the current trend; BOS = break in the trend direction (first break sets the trend)."""
    o, h, l, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    a = atr(df).to_numpy()
    n = len(df)
    S = Structure()
    last_hi = last_lo = None            # (pivot_index, price, broken)
    for i in range(n):
        ai = a[i] if not np.isnan(a[i]) else np.nan
        # --- confirm the pivot at p = i - n_swing
        p = i - n_swing
        if p >= n_swing:
            if h[p] > h[p - n_swing:p].max() and h[p] >= h[p + 1:i + 1].max():
                S.swings_high.append((i, p, h[p]))
                last_hi = [p, h[p], False]
            if l[p] < l[p - n_swing:p].min() and l[p] <= l[p + 1:i + 1].min():
                S.swings_low.append((i, p, l[p]))
                last_lo = [p, l[p], False]
        if np.isnan(ai):
            continue
        # --- break of structure / change of character
        if last_hi and not last_hi[2] and c[i] > last_hi[1] + bos_buffer_atr * ai:
            kind = "CHOCH" if S.trend == -1 else "BOS"
            S.events.append({"i": i, "type": kind, "dir": 1, "level": last_hi[1]})
            last_hi[2] = True
            S.trend = 1
            _order_block(S, o, h, l, c, i, 1, ai, ob_impulse_atr)
        if last_lo and not last_lo[2] and c[i] < last_lo[1] - bos_buffer_atr * ai:
            kind = "CHOCH" if S.trend == 1 else "BOS"
            S.events.append({"i": i, "type": kind, "dir": -1, "level": last_lo[1]})
            last_lo[2] = True
            S.trend = -1
            _order_block(S, o, h, l, c, i, -1, ai, ob_impulse_atr)
        # --- fair value gaps (three candles i-2, i-1, i)
        if i >= 2:
            if l[i] - h[i - 2] >= fvg_min_atr * ai:
                S.fvgs.append({"i": i, "dir": 1, "bottom": h[i - 2], "top": l[i], "ce": (h[i - 2] + l[i]) / 2,
                               "state": "OPEN"})
            if l[i - 2] - h[i] >= fvg_min_atr * ai:
                S.fvgs.append({"i": i, "dir": -1, "bottom": h[i], "top": l[i - 2], "ce": (h[i] + l[i - 2]) / 2,
                               "state": "OPEN"})
        for g in S.fvgs:
            if g["state"] == "INVALID" or g["i"] >= i or i - g["i"] > 500:
                continue
            if g["dir"] == 1:
                if c[i] < g["bottom"]:
                    g["state"] = "INVALID"
                elif l[i] <= g["top"]:
                    g["state"] = "MITIGATED"
            else:
                if c[i] > g["top"]:
                    g["state"] = "INVALID"
                elif h[i] >= g["bottom"]:
                    g["state"] = "MITIGATED"
        for ob in S.order_blocks:
            if ob["state"] in ("BREAKER",) or ob["i"] >= i or i - ob["i"] > 500:
                continue
            if ob["dir"] == 1 and c[i] < ob["low"]:
                ob["state"], ob["dir"] = "BREAKER", -1       # failed bullish OB becomes bearish breaker
            elif ob["dir"] == -1 and c[i] > ob["high"]:
                ob["state"], ob["dir"] = "BREAKER", 1
            elif ob["state"] == "OPEN" and ((ob["dir"] == 1 and l[i] <= ob["high"]) or (ob["dir"] == -1 and h[i] >= ob["low"])):
                ob["state"] = "MITIGATED"
        # --- displacement
        body = abs(c[i] - o[i])
        if body >= disp_body_atr * ai and body >= 0.6 * (h[i] - l[i]):
            S.displacements.append({"i": i, "dir": 1 if c[i] > o[i] else -1, "body_atr": body / ai})
        # --- liquidity sweep of the last confirmed swings: wick beyond, close back inside
        for sw in reversed(S.swings_high[-5:]):
            if i - sw[1] <= sweep_lookback and sw[0] < i and h[i] > sw[2] and c[i] < sw[2]:
                S.sweeps.append({"i": i, "dir": -1, "level": sw[2], "depth_atr": (h[i] - sw[2]) / ai})
                break
        for sw in reversed(S.swings_low[-5:]):
            if i - sw[1] <= sweep_lookback and sw[0] < i and l[i] < sw[2] and c[i] > sw[2]:
                S.sweeps.append({"i": i, "dir": 1, "level": sw[2], "depth_atr": (sw[2] - l[i]) / ai})
                break
    return S


def _order_block(S, o, h, l, c, i, d, ai, impulse_atr):
    """OB = last opposite candle before the impulse that produced the break; impulse >= 2 candles in the break
    direction with aggregate body > impulse_atr x ATR."""
    k = i
    bodies = 0.0
    while k >= 1 and (c[k] - o[k]) * d > 0:
        bodies += abs(c[k] - o[k])
        k -= 1
    count = i - k
    if count >= 2 and bodies > impulse_atr * ai and (c[k] - o[k]) * d < 0:
        S.order_blocks.append({"i": i, "src": k, "dir": d, "low": l[k], "high": h[k], "state": "OPEN"})


def equal_levels(prices: list[float], tol: float) -> list[tuple[float, float]]:
    """Pairs of swing prices within tol (equal highs / equal lows = resting liquidity)."""
    out = []
    for a_ in range(len(prices)):
        for b_ in range(a_ + 1, len(prices)):
            if abs(prices[a_] - prices[b_]) <= tol:
                out.append((prices[a_], prices[b_]))
    return out

# ---------------------------------------------------------------- levels


def levels(df_m: pd.DataFrame, now: pd.Timestamp) -> dict:
    """PDH/PDL, PWH/PWL, day/week open, Asian (00-07 UTC), London (07-12), New York (12-21) ranges of the current
    UTC day. Only bars that opened before `now` are used."""
    d = df_m[df_m.index < now]
    if d.empty:
        return {}
    day = now.normalize()
    week = day - pd.Timedelta(days=day.weekday())
    out = {}
    prev = d[(d.index < day) & (d.index >= day - pd.Timedelta(days=4))]
    if not prev.empty:
        last_day = prev.index[-1].normalize()
        pdx = prev[prev.index >= last_day]
        out.update(PDH=pdx["high"].max(), PDL=pdx["low"].min())
    pw = d[(d.index < week) & (d.index >= week - pd.Timedelta(days=7))]
    if not pw.empty:
        out.update(PWH=pw["high"].max(), PWL=pw["low"].min())
    today = d[d.index >= day]
    if not today.empty:
        out["DAY_OPEN"] = today["open"].iloc[0]
    tw = d[d.index >= week]
    if not tw.empty:
        out["WEEK_OPEN"] = tw["open"].iloc[0]
    for name, (a_, b_) in {"ASIA": (0, 7), "LONDON": (7, 12), "NY": (12, 21)}.items():
        s = today[(today.index.hour >= a_) & (today.index.hour < b_)]
        if not s.empty:
            out[f"{name}_HIGH"], out[f"{name}_LOW"] = s["high"].max(), s["low"].min()
    return out
