"""Multi-timeframe reading (7 mandatory TFs, MN1/W1 optional context).

Each TF is read on CLOSED bars only and gets: direction (structure trend + EMA slope), trend strength (ADX),
momentum (RSI), volatility (ATR vs its own 100-bar mean), regime, last structure event. Roles weight the TFs:
D1/H4 = bias, H1 = structure, M30/M15 = setup, M5/M1 = trigger. Conflicts are listed explicitly, never hidden:
a higher-TF bias against the setup direction is a conflict the strategy must justify or the trade is skipped.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from . import ta

TFS = ["D1", "H4", "H1", "M30", "M15", "M5", "M1"]
OPTIONAL = ["MN1", "W1"]
ROLE = {"MN1": "CONTEXT", "W1": "CONTEXT", "D1": "BIAS", "H4": "BIAS", "H1": "STRUCTURE", "M30": "SETUP",
        "M15": "SETUP", "M5": "TRIGGER", "M1": "TRIGGER"}
WEIGHT = {"MN1": 0.5, "W1": 0.75, "D1": 1.5, "H4": 1.5, "H1": 1.25, "M30": 1.0, "M15": 1.0, "M5": 0.5, "M1": 0.25}
MIN_BARS = 120


@dataclass
class TFReading:
    tf: str
    ok: bool
    direction: int = 0          # +1 / -1 / 0
    adx: float = float("nan")
    rsi: float = float("nan")
    vol_ratio: float = float("nan")
    regime: str = "TRANSITION"
    last_event: str = ""
    note: str = ""


@dataclass
class MTFSummary:
    readings: dict = field(default_factory=dict)
    score: float = 0.0          # weighted direction in [-1, 1]
    bias: int = 0               # direction of D1+H4 (0 if they disagree or are flat)
    alignment: float = 0.0      # share of available weight agreeing with sign(score)
    conflicts: list = field(default_factory=list)
    missing: list = field(default_factory=list)


def read_tf(tf: str, df: pd.DataFrame) -> TFReading:
    if df is None or len(df) < MIN_BARS:
        return TFReading(tf, False, note="INSUFFICIENT_BARS")
    c = df["close"]
    e_fast, e_slow = ta.ema(c, 20), ta.ema(c, 50)
    slope = e_slow.iloc[-1] - e_slow.iloc[-6]
    st = ta.analyse_structure(df.iloc[-600:])
    ema_dir = int(np.sign(e_fast.iloc[-1] - e_slow.iloc[-1])) if np.sign(slope) == np.sign(e_fast.iloc[-1] - e_slow.iloc[-1]) else 0
    direction = st.trend if st.trend == ema_dir else (ema_dir if st.trend == 0 else 0)
    a = ta.atr(df)
    vol_ratio = float(a.iloc[-1] / a.iloc[-100:].mean())
    dx = ta.adx(df).iloc[-1, 0]
    er = ta.efficiency_ratio(c).iloc[-1]
    bbw = ta.pct_rank(ta.bb_width(c)).iloc[-1]
    ev = st.events[-1] if st.events else None
    return TFReading(tf, True, direction, float(dx), float(ta.rsi(c).iloc[-1]), vol_ratio,
                     ta.raw_regime(vol_ratio, dx, er, bbw, False),
                     f"{ev['type']}{'+' if ev['dir'] > 0 else '-'}@{len(df) - 1 - ev['i']}" if ev else "")


def summarise(frames: dict) -> MTFSummary:
    """frames: tf -> DataFrame of closed bars. Missing mandatory TFs are reported (and reduce alignment)."""
    S = MTFSummary()
    for tf in OPTIONAL + TFS:
        if tf not in frames:
            if tf in TFS:
                S.missing.append(tf)
            continue
        r = read_tf(tf, frames[tf])
        S.readings[tf] = r
        if not r.ok and tf in TFS:
            S.missing.append(tf)
    ok = {k: r for k, r in S.readings.items() if r.ok}
    tot = sum(WEIGHT[k] for k in TFS + OPTIONAL if k in ok or k in TFS)
    S.score = sum(WEIGHT[k] * r.direction for k, r in ok.items()) / tot if tot else 0.0
    sgn = int(np.sign(S.score))
    S.alignment = (sum(WEIGHT[k] for k, r in ok.items() if sgn and r.direction == sgn) / tot) if tot else 0.0
    d1, h4 = ok.get("D1"), ok.get("H4")
    if d1 and h4 and d1.direction == h4.direction:
        S.bias = d1.direction
    for k, r in ok.items():
        if ROLE[k] in ("SETUP", "TRIGGER", "STRUCTURE") and S.bias and r.direction == -S.bias:
            S.conflicts.append(f"{k} contro il bias D1/H4")
        if r.regime == "HIGH_VOLATILITY":
            S.conflicts.append(f"{k} volatilità anomala")
    if d1 and h4 and d1.direction and h4.direction and d1.direction != h4.direction:
        S.conflicts.append("D1 e H4 in disaccordo")
    return S


def resample(df_m1: pd.DataFrame, tf: str) -> pd.DataFrame:
    """Build higher TFs from M1 (research). Labels on the bar open; the last, possibly incomplete bar is dropped."""
    rule = {"M5": "5min", "M15": "15min", "M30": "30min", "H1": "1h", "H4": "4h", "D1": "1D", "W1": "W-MON"}[tf]
    agg = df_m1.resample(rule, label="left", closed="left").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    return agg.iloc[:-1]
