"""Data acquisition with provenance (Data Intelligence).

Sources (all declared, none invented):
- MT5 broker via the official `MetaTrader5` Python package (Windows VPS, live): XAUUSD and every analysis symbol the
  broker offers. This is the primary source in production.
- Yahoo Finance chart API (free, unofficial, research only): COMEX gold/silver futures, DXY, FX pairs, indices,
  VIX, oil, copper, 10y yield index. Futures are NOT spot XAUUSD (basis, different session): research proxy only.
- FRED (Federal Reserve Bank of St. Louis, free CSV): DGS10, DGS2, DFII10 (10y TIPS real yield), T10YIE. Daily,
  published with a delay: context only, never used for intraday decisions.
Every series is stored with source, retrieval time (UTC) and the delay class. Cached under ai_trading_station/data/
(not versioned).
"""
from __future__ import annotations

import io
import json
import time
from contextlib import contextmanager
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

import pandas as pd

from .servertime import ServerClock

DATA = Path(__file__).resolve().parents[2] / "data"
UA = {"User-Agent": "Mozilla/5.0"}          # generic client name, no personal data

YAHOO = {   # name in the system -> Yahoo symbol
    "GOLD_FUT": "GC=F", "SILVER_FUT": "SI=F", "DXY": "DX-Y.NYB", "EURUSD": "EURUSD=X", "GBPUSD": "GBPUSD=X",
    "USDJPY": "JPY=X", "USDCHF": "CHF=X", "USDCAD": "CAD=X", "AUDUSD": "AUDUSD=X", "NZDUSD": "NZDUSD=X",
    "USDCNH": "CNH=X", "US10Y_IDX": "^TNX", "SPX": "^GSPC", "NDX": "^NDX", "VIX": "^VIX", "WTI": "CL=F",
    "BRENT": "BZ=F", "COPPER": "HG=F",
}
FRED = {"US10Y": "DGS10", "US2Y": "DGS2", "US10Y_REAL": "DFII10", "BREAKEVEN10": "T10YIE"}


@dataclass
class Provenance:
    name: str
    source: str
    symbol: str
    interval: str
    retrieved_utc: str
    delay_class: str            # REALTIME | DELAYED_INTRADAY | DAILY_DELAYED | WEEKLY_DELAYED
    rows: int
    first: str
    last: str
    note: str = ""


def _get(url: str, tries: int = 3, headers: dict | None = None) -> bytes:
    for k in range(tries):
        try:
            with urlopen(Request(url, headers=UA if headers is None else headers), timeout=20) as r:
                return r.read()
        except Exception:                      # network errors / 429: back off, then give up loudly
            if k == tries - 1:
                raise
            time.sleep(2 * (k + 1))
    raise RuntimeError("unreachable")


def yahoo(name: str, interval: str = "1h", rng: str = "730d") -> tuple[pd.DataFrame, Provenance]:
    sym = YAHOO[name]
    url = f"https://query2.finance.yahoo.com/v8/finance/chart/{sym}?interval={interval}&range={rng}"
    js = json.loads(_get(url))
    res = js["chart"]["result"][0]
    q = res["indicators"]["quote"][0]
    df = pd.DataFrame({"open": q["open"], "high": q["high"], "low": q["low"], "close": q["close"],
                       "volume": q.get("volume")}, index=pd.to_datetime(res["timestamp"], unit="s", utc=True))
    df = df.dropna(subset=["open", "high", "low", "close"])
    df = df[~df.index.duplicated(keep="last")].sort_index()
    p = Provenance(name, "Yahoo Finance chart API (unofficial)", sym, interval,
                   datetime.now(timezone.utc).isoformat(timespec="seconds"), "DELAYED_INTRADAY", len(df),
                   str(df.index[0]) if len(df) else "", str(df.index[-1]) if len(df) else "",
                   "futures, not spot XAUUSD" if sym.endswith("=F") else "")
    return df, p


def fred(name: str) -> tuple[pd.Series, Provenance]:
    sid = FRED[name]
    # FRED stalls requests that claim to be a browser: generic client name
    raw = _get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}", headers={"User-Agent": "xai-research/1.0"})
    df = pd.read_csv(io.BytesIO(raw))
    df.columns = ["date", "value"]
    s = pd.to_numeric(df["value"], errors="coerce")
    s.index = pd.to_datetime(df["date"], utc=True)
    s = s.dropna()
    p = Provenance(name, "FRED, Federal Reserve Bank of St. Louis", sid, "1d",
                   datetime.now(timezone.utc).isoformat(timespec="seconds"), "DAILY_DELAYED", len(s),
                   str(s.index[0]), str(s.index[-1]), "published with a delay: context only")
    return s, p


def cache_all(interval: str = "1h", rng: str = "730d", names=None, out: Path = DATA) -> dict:
    """Download and cache research data with a provenance manifest. Missing series are reported, not filled."""
    out.mkdir(parents=True, exist_ok=True)
    manifest, missing = {}, {}
    for n in names or YAHOO:
        try:
            df, p = yahoo(n, interval, rng)
            if len(df) == 0:
                missing[n] = "EMPTY"
                continue
            df.to_parquet(out / f"{n}_{interval}.parquet")
            manifest[f"{n}_{interval}"] = asdict(p)
        except Exception as e:                 # noqa: BLE001 - recorded in the manifest
            missing[n] = f"ERROR {type(e).__name__}"
        time.sleep(1.0)
    if interval == "1d":
        for n in FRED:
            try:
                s, p = fred(n)
                s.to_frame("value").to_parquet(out / f"{n}_1d.parquet")
                manifest[f"{n}_1d"] = asdict(p)
            except Exception as e:             # noqa: BLE001
                missing[n] = f"ERROR {type(e).__name__}"
    old = json.loads((out / "manifest.json").read_text()) if (out / "manifest.json").exists() else {"series": {}, "missing": {}}
    old["series"].update(manifest)
    old["missing"].update({f"{k}_{interval}": v for k, v in missing.items()})
    (out / "manifest.json").write_text(json.dumps(old, indent=1))
    return {"ok": list(manifest), "missing": missing}


def load(name: str, interval: str, out: Path = DATA) -> pd.DataFrame:
    return pd.read_parquet(out / f"{name}_{interval}.parquet")


@contextmanager
def mt5_session(symbol: str | None = None, path: str | None = None):
    """Open the MetaTrader5 terminal connection (defect A2): initialize() with error, symbol_select() check,
    shutdown() always. Raises RuntimeError with MT5's own error; never continues on a failed connection."""
    import MetaTrader5 as mt5                  # noqa: PLC0415 - optional dependency, Windows VPS only
    ok = mt5.initialize(path) if path else mt5.initialize()
    if not ok:
        raise RuntimeError(f"MT5 initialize fallito: {mt5.last_error()}")
    try:
        if symbol and not mt5.symbol_select(symbol, True):
            raise RuntimeError(f"MT5: simbolo {symbol} non disponibile: {mt5.last_error()}")
        yield mt5
    finally:
        mt5.shutdown()


def mt5_bars(symbol: str, timeframe: str, count: int, clock: ServerClock = ServerClock(), start_pos: int = 1):
    """Closed bars from the broker (position 1 = last CLOSED bar; the forming bar is excluded) with a UTC index
    (defect A1: MT5 times are the SERVER wall clock and are converted with the server rule). The original server
    time is kept in column time_server. Requires an initialized terminal (mt5_session). Never returns invented data."""
    import MetaTrader5 as mt5                  # noqa: PLC0415
    tf = getattr(mt5, f"TIMEFRAME_{timeframe}")
    rates = mt5.copy_rates_from_pos(symbol, tf, start_pos, count)
    if rates is None or len(rates) == 0:
        raise RuntimeError(f"MT5: nessun dato per {symbol} {timeframe}: {mt5.last_error()}")
    df = pd.DataFrame(rates)
    df.index = clock.to_utc(df["time"].to_numpy())
    df.index.name = "utc"
    df["time_server"] = df["time"].astype("int64")
    cols = ["open", "high", "low", "close", "tick_volume", "spread", "time_server"]
    return df[[c for c in cols if c in df]]


def mt5_bars_max(symbol: str, timeframe: str, clock: ServerClock = ServerClock(), limit: int = 2_000_000):
    """As many closed bars as the terminal serves (doubling the request until it stops growing). The amount depends
    on the terminal setting 'Max bars in chart' and on what the broker's server holds."""
    n, last = 50_000, 0
    while n <= limit:
        try:
            df = mt5_bars(symbol, timeframe, n, clock)
        except RuntimeError:
            if last:
                break
            raise
        if len(df) <= last or len(df) < n:
            return df
        last, n = len(df), n * 2
    return mt5_bars(symbol, timeframe, last or 50_000, clock)
