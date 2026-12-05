"""Entrate intraday M15 validate dalle prove di resistenza (research/STRESS_TEST.md). UNICA fonte delle regole:
la usano sia il laboratorio (scripts/intraday_search.py, scripts/stress_test.py) sia il Brain dal vivo, cosi' le
operazioni reali seguono le stesse regole dei test.

Regole tenute (verdetto DEBOLE ma le migliori: positive dal 2020, reggono costi doppi e ingresso in ritardo):
  NY_ORB          rottura della prima mezz'ora di New York (9:30-10:00 NY), ingresso 10:00-12:00 NY
  PULLBACK_EMA20  il prezzo tocca la EMA20 M15 e chiude sopra (sotto) con candela a favore, EMA20 oltre EMA50
  ASIA_BREAK      chiusura oltre il massimo (minimo) asiatico tra le 7 e le 10 di Londra
Sempre e solo nella direzione del trend D1 (strategies.d1_direction) E del trend H4 (EMA50 + pendenza).
Stop: oltre il minimo (massimo) delle ultime 6 barre M15 +/- 0,1 ATR, tra 0,5 e 3 ATR. Obiettivo 3 R.
Gestione (profilo Executor INTRADAY_3R): niente pareggio/parziale/stop mobile, chiusura dopo 48 barre M15 (12 ore).
Tutto con barre CHIUSE: nessuna informazione futura.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import ta

LIVE_RULES = ("NY_ORB", "ASIA_BREAK", "PULLBACK_EMA20")          # priority order when two fire together
TP_R = 3.0
HOLD_BARS = 48
STOP_LOOKBACK = 6
STOP_PAD_ATR = 0.1
STOP_MIN_ATR, STOP_MAX_ATR = 0.5, 3.0


def h4_trend(h4_close: pd.Series) -> pd.Series:
    """+1 close above EMA50 with EMA50 rising over 5 bars, -1 the opposite, 0 otherwise (per completed H4 bar)."""
    e = ta.ema(h4_close, 50)
    s = np.sign(h4_close - e)
    return (s * (np.sign(e.diff(5)) == s)).astype(float)


def h4_from(df: pd.DataFrame) -> pd.DataFrame:
    """UTC 4-hour bars (00, 04, 08 ... UTC) built from M15 or H1 bars, as in the research."""
    return df.resample("4h", label="left", closed="left").agg({"close": "last"}).dropna()


def m15_context(g: pd.DataFrame) -> pd.DataFrame:
    """M15 features; every column is known at the CLOSE of its bar. g: UTC index, open/high/low/close."""
    c = g["close"]
    x = pd.DataFrame(index=g.index)
    x["atr"] = ta.atr(g)
    x["ema20"], x["ema50"] = ta.ema(c, 20), ta.ema(c, 50)
    x["rsi"] = ta.rsi(c)
    x["adx"] = ta.adx(g).iloc[:, 0]
    mid, sd = c.rolling(20).mean(), c.rolling(20).std()
    x["bb_lo"], x["bb_hi"], x["bb_mid"] = mid - 2.5 * sd, mid + 2.5 * sd, mid
    x["hh20"], x["ll20"] = g["high"].rolling(20).max().shift(1), g["low"].rolling(20).min().shift(1)
    x["sw_lo"], x["sw_hi"] = g["low"].rolling(STOP_LOOKBACK).min(), g["high"].rolling(STOP_LOOKBACK).max()
    lo = g.index.tz_convert("Europe/London")
    ny = g.index.tz_convert("America/New_York")
    x["lon_h"] = lo.hour + lo.minute / 60
    nyh = ny.hour + ny.minute / 60
    x["ny_h"] = nyh
    ldate = lo.normalize().tz_localize(None)
    asia = lo.hour < 7
    ah = g["high"].where(asia).groupby(ldate).transform("max")
    al = g["low"].where(asia).groupby(ldate).transform("min")
    after = lo.hour >= 7
    x["asia_hi"], x["asia_lo"] = ah.where(after), al.where(after)
    orb = (nyh >= 9.5) & (nyh < 10)
    nd = ny.normalize().tz_localize(None)
    oh = g["high"].where(orb).groupby(nd).transform("max")
    ol = g["low"].where(orb).groupby(nd).transform("min")
    x["orb_hi"], x["orb_lo"] = oh.where(nyh >= 10), ol.where(nyh >= 10)
    return x


def htf_context(g: pd.DataFrame, x: pd.DataFrame) -> pd.DataFrame:
    """Research only (needs years of M15): H1/H4 trend of completed bars and D1 trend of completed NY days."""
    for tf, rule in (("h1", "1h"), ("h4", "4h")):
        hb = g.resample(rule, label="left", closed="left").agg({"close": "last"}).dropna()
        tr = h4_trend(hb["close"])
        tr.index = tr.index + pd.Timedelta(rule)                         # usable from the end of the bar
        x[tf] = tr.reindex(g.index + pd.Timedelta(minutes=15), method="ffill").to_numpy()
    ny = g.index.tz_convert("America/New_York")
    day = (ny + pd.Timedelta(hours=7)).normalize().tz_localize(None)
    d = g.groupby(day).agg(high=("high", "max"), low=("low", "min"), close=("close", "last"))
    e200 = ta.ema(d["close"], 200)
    mom = d["close"].pct_change(20)
    d1 = np.where((d["close"] > e200) & (mom > 0), 1, np.where((d["close"] < e200) & (mom < 0), -1, 0))
    prev = pd.DataFrame({"d1": d1, "pdh": d["high"], "pdl": d["low"]}, index=d.index).shift(1)
    prev.loc[prev.index[:220], "d1"] = 0
    for k in prev:
        x[k] = prev[k].reindex(day).to_numpy()
    x["day"] = day
    return x


def signals(g: pd.DataFrame, x: pd.DataFrame) -> tuple[dict, np.ndarray, np.ndarray]:
    """All tested entry rules (raw, without trend filter): name -> +1/-1/0 at each bar close; plus the structural
    stop distance for a long and for a short. Rules that need previous-day levels are skipped if absent."""
    o, h, l, c = (g[k].to_numpy() for k in ("open", "high", "low", "close"))
    a = x["atr"].to_numpy()
    X = {k: x[k].to_numpy() for k in x.columns if k != "day"}
    bull, bear = c > o, c < o
    rng = h - l
    out = {}

    def add(name, long_, short_):
        s = np.where(long_, 1, np.where(short_, -1, 0)).astype(np.int64)
        s[~np.isfinite(a)] = 0
        out[name] = s

    with np.errstate(invalid="ignore"):
        cp = np.r_[np.nan, c[:-1]]
        add("PULLBACK_EMA20", (l <= X["ema20"]) & (c > X["ema20"]) & bull & (X["ema20"] > X["ema50"]),
            (h >= X["ema20"]) & (c < X["ema20"]) & bear & (X["ema20"] < X["ema50"]))
        r, rp = X["rsi"], np.r_[np.nan, X["rsi"][:-1]]
        add("RSI_PULLBACK", (rp < 40) & (r >= 40), (rp > 60) & (r <= 60))
        lon = (X["lon_h"] >= 7) & (X["lon_h"] < 10)
        add("ASIA_BREAK", lon & (c > X["asia_hi"]) & (cp <= X["asia_hi"]), lon & (c < X["asia_lo"]) & (cp >= X["asia_lo"]))
        nyw = (X["ny_h"] >= 10) & (X["ny_h"] < 12)
        add("NY_ORB", nyw & (c > X["orb_hi"]) & (cp <= X["orb_hi"]), nyw & (c < X["orb_lo"]) & (cp >= X["orb_lo"]))
        if "pdl" in X:
            add("PD_SWEEP", (l < X["pdl"]) & (c > X["pdl"]) & bull, (h > X["pdh"]) & (c < X["pdh"]) & bear)
        ses = (X["lon_h"] >= 7) & (X["ny_h"] < 12)
        add("ASIA_SWEEP", ses & (l < X["asia_lo"]) & (c > X["asia_lo"]) & bull, ses & (h > X["asia_hi"]) & (c < X["asia_hi"]) & bear)
        add("MOMO_BREAK", (c > X["hh20"]) & (cp <= X["hh20"]), (c < X["ll20"]) & (cp >= X["ll20"]))
        calm = X["adx"] < 20
        add("MEAN_REV_BB", calm & (c < X["bb_lo"]) & (r < 30), calm & (c > X["bb_hi"]) & (r > 70))
        n = len(c)
        dn3 = np.zeros(n, bool)
        up3 = np.zeros(n, bool)
        if n > 3:
            dn3[3:] = (c[:-3] > c[1:-2]) & (c[1:-2] > c[2:-1])
            up3[3:] = (c[:-3] < c[1:-2]) & (c[1:-2] < c[2:-1])
        op = np.r_[np.nan, o[:-1]]
        add("ENGULF_PULLBACK", dn3 & bull & (c > op) & (o <= cp), up3 & bear & (c < op) & (o >= cp))
        imp = (rng > 1.2 * a) & (np.abs(c - o) > 0.6 * rng)
        add("IMPULSE", imp & bull, imp & bear)
        stop_long = c - (X["sw_lo"] - STOP_PAD_ATR * a)
        stop_short = (X["sw_hi"] + STOP_PAD_ATR * a) - c
    return out, stop_long, stop_short


def stop_distance(direction: int, stop_long, stop_short, atr):
    sd = np.where(direction == 1, stop_long, stop_short)
    return np.clip(sd, STOP_MIN_ATR * atr, STOP_MAX_ATR * atr)


def live(m15: pd.DataFrame, h1: pd.DataFrame, d1_dir: int, enabled) -> list[dict]:
    """Signals at the LAST closed M15 bar, same rules as the research. m15/h1: CLOSED bars, UTC index.
    Returns [{family, direction, entry (bar close), stop_dist, reasons}] in priority order, only with the trend."""
    rules = [r for r in LIVE_RULES if r in enabled]
    if not rules or len(m15) < 120 or len(h1) < 220 or d1_dir == 0:
        return []
    end = m15.index[-1] + pd.Timedelta(minutes=15)                   # close time of the last M15 bar
    h4 = h4_from(h1)
    h4 = h4[h4.index + pd.Timedelta(hours=4) <= end]                 # completed 4-hour bars only
    if len(h4) < 60:
        return []
    t4 = int(h4_trend(h4["close"]).iloc[-1])
    if t4 != d1_dir:
        return []
    x = m15_context(m15)
    sig, sl_l, sl_s = signals(m15, x)
    a = float(x["atr"].iloc[-1])
    out = []
    for r in rules:
        d = int(sig[r][-1])
        if d != d1_dir or not np.isfinite(a) or a <= 0:
            continue
        sd = float(stop_distance(d, sl_l[-1:], sl_s[-1:], a)[0])
        if not np.isfinite(sd) or sd <= 0:
            continue
        out.append({"family": r, "direction": d, "entry": float(m15["close"].iloc[-1]), "stop_dist": sd,
                    "reasons": [f"{r} a favore del trend (D1 {d1_dir:+d}, H4 {t4:+d})",
                                f"stop {sd:.2f} oltre la struttura delle ultime {STOP_LOOKBACK} barre, obiettivo {TP_R:g} R, "
                                f"chiusura dopo {HOLD_BARS} barre M15"]})
    return out
