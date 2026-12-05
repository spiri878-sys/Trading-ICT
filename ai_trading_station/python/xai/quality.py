"""M3 - Data quality (reference implementation, twin: mql5/Include/XAI/DataQuality.mqh).

Status per series: VALID < DEGRADED < STALE < INVALID (the worst reason wins). New entries require VALID on every
required timeframe and on the XAUUSD quote; DEGRADED/STALE/INVALID block new entries but never the protection of an
open position. Missing data is never filled in or invented.

Bars are CLOSED bars, ascending: (open_time, open, high, low, close). Times are server time in seconds.
"""
from __future__ import annotations

from dataclasses import dataclass

VALID, DEGRADED, STALE, INVALID = 0, 1, 2, 3
NAMES = ["VALID", "DEGRADED", "STALE", "INVALID"]

# reason codes -> severity
REASONS = {
    "INSUFFICIENT_BARS": INVALID,
    "NONPOSITIVE_PRICE": INVALID,
    "OHLC_INCONSISTENT": INVALID,
    "TIME_ORDER": INVALID,
    "MISSING_BARS_SEVERE": INVALID,
    "LAST_BAR_OLD": STALE,
    "FROZEN_PRICE": STALE,
    "MISSING_BARS": DEGRADED,
    "SPIKE": DEGRADED,
    # quotes
    "STALE_TICK": STALE,
    "FROZEN_QUOTE": STALE,
    "CROSSED_QUOTE": INVALID,
    "SPREAD_ANOMALY": DEGRADED,
    "FEED_LAG": DEGRADED,
}


@dataclass
class QualityConfig:
    min_bars: int = 20
    stale_bars: float = 2.0         # last CLOSED bar may end at most this many bars ago (market open)
    ignore_gap_sec: int = 3 * 3600  # longer gaps = market pause (weekend, holiday): not counted
    daily_break_sec: int = 3600     # market pause after server midnight, excluded from the age of the last bar
    daily_break_midnight: bool = True  # a gap that crosses server midnight is the daily break (gold: ~23:58-01:00
                                       # on Vantage, every day): not counted as missing bars
    missing_degraded: float = 0.02  # share of missing bars in the window
    missing_invalid: float = 0.10
    spike_k: float = 15.0           # bar range > k x median range of the window
    spike_recent: int = 3           # only the last N bars matter for new entries
    frozen_bars: int = 5            # last N bars flat and identical
    tick_max_age_sec: int = 10
    frozen_quote_sec: int = 120
    spread_mult: float = 3.0
    max_feed_lag_sec: int = 30


def market_age(last_close: int, now: int, cfg: QualityConfig) -> int:
    """Seconds of OPEN market between the close of the last bar and now (server clock): Saturdays, Sundays and the
    daily break after server midnight do not count (on Monday the last D1 bar is Friday's, and that is not old)."""
    age = now - last_close
    for day in range(last_close // 86400, now // 86400 + 1):
        a, b = day * 86400, (day + 1) * 86400
        wd = (day + 3) % 7                                      # 1970-01-01 was a Thursday; Monday = 0
        pause_end = b if wd >= 5 else a + cfg.daily_break_sec
        age -= max(0, min(now, pause_end) - max(last_close, a))
    return age


def _status(reasons: list[str]) -> int:
    return max((REASONS[r] for r in reasons), default=VALID)


def check_bars(bars, tf_sec: int, now: int, market_open: bool, cfg: QualityConfig = QualityConfig()):
    """Return (status, sorted reasons) for one timeframe."""
    reasons: set[str] = set()
    if len(bars) < cfg.min_bars:
        return INVALID, ["INSUFFICIENT_BARS"]
    for t, o, h, l, c in bars:
        if min(o, h, l, c) <= 0:
            reasons.add("NONPOSITIVE_PRICE")
        elif h < max(o, c) or l > min(o, c) or h < l:
            reasons.add("OHLC_INCONSISTENT")
    expected = missing = 0
    for (t0, *_), (t1, *_) in zip(bars, bars[1:]):
        d = t1 - t0
        if d <= 0 or d % tf_sec != 0:
            reasons.add("TIME_ORDER")
            continue
        if d > tf_sec and cfg.daily_break_midnight and t0 // 86400 != t1 // 86400:
            continue
        if d <= cfg.ignore_gap_sec:
            expected += d // tf_sec
            missing += d // tf_sec - 1
    if "TIME_ORDER" in reasons:
        expected = 0                    # gap statistics are meaningless on a broken time axis
    if expected and missing / expected > cfg.missing_invalid:
        reasons.add("MISSING_BARS_SEVERE")
    elif expected and missing / expected > cfg.missing_degraded:
        reasons.add("MISSING_BARS")
    ranges = sorted(h - l for _, _, h, l, _ in bars)
    med = ranges[len(ranges) // 2]
    if med > 0 and any(h - l > cfg.spike_k * med for _, _, h, l, _ in bars[-cfg.spike_recent:]):
        reasons.add("SPIKE")
    if market_open:
        last_close = bars[-1][0] + tf_sec
        if market_age(last_close, now, cfg) > cfg.stale_bars * tf_sec:
            reasons.add("LAST_BAR_OLD")
        tail = bars[-cfg.frozen_bars:]
        if len(tail) == cfg.frozen_bars and all(o == h == l == c == tail[0][4] for _, o, h, l, c in tail):
            reasons.add("FROZEN_PRICE")
    r = sorted(reasons)
    return _status(r), r


def check_quote(bid: float, ask: float, tick_time: int, last_change_time: int, now: int, point: float,
                spread_median_points: float, market_open: bool, cfg: QualityConfig = QualityConfig()):
    reasons = set()
    if bid <= 0 or ask <= 0:
        return INVALID, ["NONPOSITIVE_PRICE"]
    if ask < bid:
        reasons.add("CROSSED_QUOTE")
    if market_open:
        if now - tick_time > cfg.tick_max_age_sec:
            reasons.add("STALE_TICK")
        if now - last_change_time > cfg.frozen_quote_sec:
            reasons.add("FROZEN_QUOTE")
    if spread_median_points > 0 and (ask - bid) / point > cfg.spread_mult * spread_median_points + 1e-9:
        reasons.add("SPREAD_ANOMALY")
    r = sorted(reasons)
    return _status(r), r


def check_sync(last_tick: dict[str, int], reference: str, cfg: QualityConfig = QualityConfig()):
    """Feeds not synchronised with the reference symbol (XAUUSD). Returns {symbol: lag_sec} of lagging feeds.
    A lagging analysis feed is DEGRADED: it is excluded from intermarket, never replaced by invented values."""
    ref = last_tick[reference]
    return {s: ref - t for s, t in last_tick.items() if s != reference and ref - t > cfg.max_feed_lag_sec}


def aggregate(per_tf: dict[str, tuple[int, list[str]]], quote: tuple[int, list[str]]):
    """Overall status = worst of the 7 timeframes and the quote, with 'TF:REASON' details for the dashboard."""
    worst, details = quote[0], [f"QUOTE:{r}" for r in quote[1]]
    for tf, (st, rs) in per_tf.items():
        worst = max(worst, st)
        details += [f"{tf}:{r}" for r in rs]
    return worst, details
