"""A stand-in for the MetaTrader5 package (tests only). It behaves like a broker whose server clock follows a given
rule: bars and ticks carry SERVER wall-clock epoch seconds, daily bars start at server midnight, the market is
closed from Friday 17:00 to Sunday 17:00 New York time. It proves the conversion logic; it does NOT prove that the
real terminal behaves the same way (that is checked on the VPS by scripts/vps_check.py)."""
from __future__ import annotations

import types

import numpy as np
import pandas as pd

from xai.servertime import ServerClock

TF_MIN = {"M1": 1, "M5": 5, "M15": 15, "M30": 30, "H1": 60, "H4": 240, "D1": 1440}
DT = np.dtype([("time", "<i8"), ("open", "<f8"), ("high", "<f8"), ("low", "<f8"), ("close", "<f8"),
               ("tick_volume", "<u8"), ("spread", "<i4"), ("real_volume", "<u8")])
TDT = np.dtype([("time", "<i8"), ("bid", "<f8"), ("ask", "<f8"), ("last", "<f8"), ("volume", "<u8"),
                ("time_msc", "<i8"), ("flags", "<u4"), ("volume_real", "<f8")])


def market_open(utc: pd.DatetimeIndex) -> np.ndarray:
    ny = utc.tz_convert("America/New_York")
    wd, h = ny.weekday, ny.hour
    return ~((wd == 5) | ((wd == 4) & (h >= 17)) | ((wd == 6) & (h < 17)))


def make(rule="NY_CLOSE", start="2025-01-01", end="2026-12-04", seed=1, symbols=("XAUUSD",), now=None,
         init_ok=True, tick_rule=None):
    clock = ServerClock(rule)
    tick_clock = ServerClock(tick_rule or rule)          # a different tick clock simulates a WRONG configured rule
    r = np.random.default_rng(seed)
    utc = pd.date_range(start, end, freq="15min", tz="UTC")
    utc = utc[market_open(utc)]
    n = len(utc)
    c = 2600 + np.cumsum(r.normal(0.01, 1.2, n))
    o = np.r_[c[0], c[:-1]]
    w = np.abs(r.normal(0, 0.8, (2, n))) + 0.1
    base = pd.DataFrame({"open": o, "high": np.maximum(o, c) + w[0], "low": np.minimum(o, c) - w[1], "close": c,
                         "tick_volume": r.integers(50, 900, n), "spread": r.integers(8, 40, n)}, index=utc)
    srv = np.array([clock.server_secs(t) for t in utc], dtype="int64")
    base["srv"] = srv
    cache = {}

    def bars(tf):
        if tf in cache:
            return cache[tf]
        m = TF_MIN[tf]
        if m < 15:                                      # finer TFs: split each M15 bar (enough for the tests)
            k = 15 // m
            rows = []
            for row in base.itertuples():
                for j in range(k):
                    rows.append((row.srv + j * m * 60, row.open, row.high, row.low, row.close, row.tick_volume // k,
                                 row.spread, 0))
            a = np.array(rows, dtype=DT)
        else:
            key = (base["srv"] // (m * 60)) * (m * 60)
            g = base.groupby(key.to_numpy())
            a = np.array(list(zip(g.size().index.to_numpy(), g["open"].first(), g["high"].max(), g["low"].min(),
                                  g["close"].last(), g["tick_volume"].sum(), g["spread"].median().astype(int),
                                  np.zeros(len(g), int))), dtype=DT)
        cache[tf] = a
        return a

    now = pd.Timestamp(now, tz="UTC") if now is not None else utc[-1] + pd.Timedelta(minutes=7)
    state = {"init": False, "shutdown_calls": 0, "err": (1, "Success")}
    mod = types.ModuleType("MetaTrader5")
    for k in TF_MIN:
        setattr(mod, f"TIMEFRAME_{k}", k)
    mod.COPY_TICKS_ALL = 1

    def initialize(*a, **k):
        state["init"] = init_ok
        if not init_ok:
            state["err"] = (-10005, "IPC timeout")
        return init_ok

    def shutdown():
        state["shutdown_calls"] += 1
        state["init"] = False

    def symbol_select(sym, on=True):
        ok = sym in symbols
        if not ok:
            state["err"] = (-1, "symbol not found")
        return ok

    def copy_rates_from_pos(sym, tf, pos, count):
        if not state["init"] or sym not in symbols:
            return None
        a = bars(tf)
        end = len(a) - pos
        return a[max(0, end - count):end].copy()

    def symbol_info_tick(sym):
        if sym not in symbols:
            return None
        last = base.iloc[-1]
        t_srv = tick_clock.server_secs(now - pd.Timedelta(seconds=2))
        return types.SimpleNamespace(time=t_srv, bid=float(last.close), ask=float(last.close) + 0.25,
                                     time_msc=t_srv * 1000, volume_real=0.0)

    def symbol_info(sym):
        return types.SimpleNamespace(point=0.01, spread=25, trade_mode=4, digits=2)

    def copy_ticks_from(sym, start, count, flags):
        s0 = int(start)
        ts = np.arange(s0, s0 + 900, 1, dtype="int64")
        bid = float(base.close.iloc[-1]) + np.cumsum(r.normal(0, 0.02, len(ts)))
        out = np.zeros(len(ts), dtype=TDT)
        out["time"], out["bid"], out["ask"], out["time_msc"] = ts, bid, bid + 0.25, ts * 1000 + 250
        return out

    mod.initialize, mod.shutdown, mod.symbol_select = initialize, shutdown, symbol_select
    mod.copy_rates_from_pos, mod.symbol_info_tick, mod.symbol_info = copy_rates_from_pos, symbol_info_tick, symbol_info
    mod.copy_ticks_from = copy_ticks_from
    mod.last_error = lambda: state["err"]
    mod._state, mod._base, mod._clock, mod._now = state, base, clock, now
    return mod
