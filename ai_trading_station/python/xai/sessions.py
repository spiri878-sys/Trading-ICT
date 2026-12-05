"""Session Intelligence (addendum §5). One definition of the sessions for the whole system (ta.levels, Brain,
memory, lab, dashboard). Times are LOCAL exchange times converted with daylight saving (zoneinfo), so London and
New York opens move with DST instead of drifting by one hour twice a year.

  ASIA            00:00-07:00 UTC (Tokyo/Sydney/Singapore hours; no DST in Japan)
  LONDON          08:00-16:30 Europe/London      LONDON_OPEN   first hour 08:00-09:00
  NEW_YORK        08:00-17:00 America/New_York   NY_OPEN       08:00-09:30 (COMEX open 08:20, US data 08:30)
  OVERLAP         London and New York both open
  LONDON_CLOSE    15:30-16:30 Europe/London      NY_CLOSE      16:00-17:00 America/New_York
All bounds are configurable. Statistics are descriptive history (counts and averages with sample sizes), never a
promise that the same behaviour will repeat.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import time as dtime
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

LON, NY = ZoneInfo("Europe/London"), ZoneInfo("America/New_York")


@dataclass
class SessionConfig:
    asia_utc: tuple = (0, 7)
    london: tuple = (dtime(8, 0), dtime(16, 30))
    london_open: tuple = (dtime(8, 0), dtime(9, 0))
    london_close: tuple = (dtime(15, 30), dtime(16, 30))
    ny: tuple = (dtime(8, 0), dtime(17, 0))
    ny_open: tuple = (dtime(8, 0), dtime(9, 30))
    ny_close: tuple = (dtime(16, 0), dtime(17, 0))


def _in(t: dtime, a: dtime, b: dtime) -> bool:
    return a <= t < b


def flags(ts: pd.Timestamp, c: SessionConfig = SessionConfig()) -> set:
    """All session labels active at the UTC timestamp ts."""
    ts = ts.tz_convert("UTC") if ts.tzinfo else ts.tz_localize("UTC")
    out = set()
    if c.asia_utc[0] <= ts.hour < c.asia_utc[1]:
        out.add("ASIA")
    lt = ts.tz_convert(LON)
    nt = ts.tz_convert(NY)
    if lt.weekday() < 5:
        t = lt.time()
        if _in(t, *c.london):
            out.add("LONDON")
        if _in(t, *c.london_open):
            out.add("LONDON_OPEN")
        if _in(t, *c.london_close):
            out.add("LONDON_CLOSE")
    if nt.weekday() < 5:
        t = nt.time()
        if _in(t, *c.ny):
            out.add("NEW_YORK")
        if _in(t, *c.ny_open):
            out.add("NY_OPEN")
        if _in(t, *c.ny_close):
            out.add("NY_CLOSE")
    if "LONDON" in out and "NEW_YORK" in out:
        out.add("OVERLAP")
    return out


PRIORITY = ["NY_OPEN", "LONDON_OPEN", "LONDON_CLOSE", "NY_CLOSE", "OVERLAP", "NEW_YORK", "LONDON", "ASIA"]


# coarse groups used for statistics (memory, analogs, execution stats): one name per bar, from the flags:
# London and New York both open -> OVERLAP; else NEW_YORK, LONDON, ASIA, OFF.
GROUPS = ("ASIA", "LONDON", "OVERLAP", "NEW_YORK", "OFF")
# legacy: memory rows written with the detailed primary label
GROUP_OF = {"ASIA": "ASIA", "LONDON_OPEN": "LONDON", "LONDON": "LONDON", "LONDON_CLOSE": "LONDON",
            "OVERLAP": "OVERLAP", "NY_OPEN": "NEW_YORK", "NEW_YORK": "NEW_YORK", "NY_CLOSE": "NEW_YORK", "OFF": "OFF"}


def group(ts, c: SessionConfig = SessionConfig()) -> str:
    """ASIA / LONDON / OVERLAP / NEW_YORK / OFF for a UTC timestamp (or epoch seconds)."""
    ts = pd.Timestamp(ts, unit="s", tz="UTC") if isinstance(ts, (int, float, np.integer)) else pd.Timestamp(ts)
    f = flags(ts, c)
    if "LONDON" in f and "NEW_YORK" in f:
        return "OVERLAP"
    for g in ("NEW_YORK", "LONDON", "ASIA"):
        if g in f:
            return g
    return "OFF"


def group_index(idx: pd.DatetimeIndex, c: SessionConfig = SessionConfig()) -> np.ndarray:
    cache, out = {}, np.empty(len(idx), dtype=object)
    for k, t in enumerate(idx):
        key = t.floor("15min")
        if key not in cache:
            cache[key] = group(key, c)
        out[k] = cache[key]
    return out


def local_hours(idx: pd.DatetimeIndex) -> tuple[np.ndarray, np.ndarray]:
    """London and New York local clock hour of every UTC bar (daylight saving included)."""
    return np.asarray(idx.tz_convert(LON).hour), np.asarray(idx.tz_convert(NY).hour)


def primary(ts: pd.Timestamp, c: SessionConfig = SessionConfig()) -> str:
    f = flags(ts, c)
    for p in PRIORITY:
        if p in f:
            return p
    return "OFF"


def label_index(idx: pd.DatetimeIndex, c: SessionConfig = SessionConfig()) -> np.ndarray:
    """Primary session of every bar open time (vectorised enough for research: cached per hour/minute)."""
    cache, out = {}, np.empty(len(idx), dtype=object)
    for k, t in enumerate(idx):
        key = t.floor("15min")
        if key not in cache:
            cache[key] = primary(key, c)
        out[k] = cache[key]
    return out


def membership(idx: pd.DatetimeIndex, c: SessionConfig = SessionConfig()) -> dict:
    """Boolean arrays for the three main sessions (a bar can be in London and New York at once)."""
    cache = {}
    m = {s: np.zeros(len(idx), bool) for s in ("ASIA", "LONDON", "NEW_YORK")}
    for k, t in enumerate(idx):
        key = t.floor("15min")
        if key not in cache:
            cache[key] = flags(key, c)
        for s in m:
            m[s][k] = s in cache[key]
    return m


def session_ranges(df: pd.DataFrame, now: pd.Timestamp, c: SessionConfig = SessionConfig()) -> dict:
    """High/low of today's ASIA / LONDON / NEW_YORK (UTC day) from bars that OPENED before now.
    Each range says whether the session is still open (provisional) or finished (confirmed)."""
    d = df[(df.index < now) & (df.index >= now.normalize())]
    out = {}
    if d.empty:
        return out
    m = membership(d.index, c)
    nowf = flags(now, c)
    for s, mask in m.items():
        if mask.any():
            x = d[mask]
            out[s] = {"high": float(x["high"].max()), "low": float(x["low"].min()), "open": float(x["open"].iloc[0]),
                      "status": "PROVVISORIO" if s in nowf else "CONFERMATO"}
    return out


def session_stats(df: pd.DataFrame, c: SessionConfig = SessionConfig()) -> dict:
    """Descriptive history per session on intraday bars (UTC index), completed days only:
    - mean range in units of the previous 20-day mean daily range;
    - share of days where London takes the Asia high / low; and where, after taking it, London CLOSES back inside
      the Asia range (false move);
    - share of days where New York takes the London high / low, and how often it closes back inside.
    Every number comes with n (days)."""
    if df.empty:
        return {}
    days = df.index.normalize()
    m = membership(df.index, c)
    rows = []
    daily = df.groupby(days).agg(h=("high", "max"), l=("low", "min"))
    adr = (daily["h"] - daily["l"]).rolling(20, min_periods=10).mean().shift(1)
    for day, g in df.groupby(days):
        if day == days[-1]:
            continue                                     # today is not complete
        idx = (days == day)
        rec = {"day": day}
        for s in ("ASIA", "LONDON", "NEW_YORK"):
            x = df[idx & m[s]]
            rec[s] = (x["high"].max(), x["low"].min(), x["close"].iloc[-1]) if len(x) else None
        rec["adr"] = adr.get(day, np.nan)
        rows.append(rec)
    out = {}
    for s in ("ASIA", "LONDON", "NEW_YORK"):
        r = [(x[s][0] - x[s][1]) / x["adr"] for x in rows if x[s] and x["adr"] and not np.isnan(x["adr"])]
        out[s] = {"n_days": len(r), "range_vs_adr": round(float(np.mean(r)), 2) if r else None}

    def take(a, b):
        hs = hl = fh = fl = n = 0
        for x in rows:
            if not x[a] or not x[b]:
                continue
            n += 1
            ah, al, _ = x[a]
            bh, bl, bc = x[b]
            if bh > ah:
                hs += 1
                fh += bc < ah
            if bl < al:
                hl += 1
                fl += bc > al
        return {"n_days": n, "takes_high": round(hs / n, 2) if n else None, "takes_low": round(hl / n, 2) if n else None,
                "false_high": round(fh / hs, 2) if hs else None, "false_low": round(fl / hl, 2) if hl else None}
    out["LONDON_vs_ASIA"] = take("ASIA", "LONDON")
    out["NY_vs_LONDON"] = take("LONDON", "NEW_YORK")
    return out
