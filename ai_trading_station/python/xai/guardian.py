"""M5a - Position Guardian (reference; MQL5 twin: mql5/Include/XAI/PositionGuardian.mqh).

Deterministic management of the single open XAUUSD position. Works without AI, news service or network.
Rules:
- the stop loss is NEVER widened: every SL change must move it in the favourable direction;
- position without stop -> restore the initial stop, or close if it cannot be placed;
- break-even (default +1R, offset covering costs), partial (default 50% at +1.5R, once, only if both parts respect
  the broker minimum), trailing (default from +2R, 1.2 x ATR M15, optional swing level), time stop, structural
  invalidation (decided by the deterministic structure module, not by the AI), news policy;
- broker stop level and freeze level are respected: if a change is not allowed now it is skipped, never forced.
Values are configurable starting points, not universal rules: they must be validated in the lab.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

EPS = 1e-9


@dataclass
class GuardConfig:
    be_at_r: float = 1.0
    be_offset_price: float = 0.30        # covers spread + commission per unit (XAUUSD price units)
    partial_at_r: float = 1.5
    partial_frac: float = 0.5
    trail_start_r: float = 2.0
    trail_atr_mult: float = 1.2
    swing_buffer_price: float = 0.20
    min_sl_step_points: int = 10         # do not spam modifications for tiny improvements
    time_stop_bars: int = 48             # bars of the management timeframe (0 = off)
    time_stop_min_r: float = 0.5         # time stop only if the trade has not reached this R
    news_policy: str = "BE_BEFORE"       # HOLD | BE_BEFORE | CLOSE_BEFORE


@dataclass
class Position:
    side: int                 # +1 BUY / -1 SELL
    entry: float
    sl: float                 # current broker stop (0 = none)
    tp: float
    volume: float
    initial_sl: float
    bars_open: int = 0
    partial_done: bool = False
    be_done: bool = False


@dataclass
class Market:
    bid: float
    ask: float
    point: float
    atr: float                # ATR(14) M15 of the last closed bar
    stops_level_points: int
    freeze_level_points: int
    vol_min: float
    vol_step: float
    swing: float = 0.0        # last confirmed protective swing (0 = none)
    invalidated: bool = False # structure module: contrary structure confirmed on a closed bar
    news_phase: str = "NONE"  # NONE | PRE_EVENT | SHOCK | STABILIZING


def trend_profile(base: GuardConfig, trail_atr_mult: float = 3.0) -> GuardConfig:
    """TREND_H4 management (trend following H4): no break-even, no partial, no time stop, trailing stop at
    trail_atr_mult x ATR(14) H4 from the start. Market.atr must be the ATR H4; swing and invalidation hints
    (M15 structure) are not used. The user's news policy is kept. Twin of XaiGuardTrendProfile."""
    from dataclasses import replace
    return replace(base, be_at_r=1e9, partial_at_r=1e9, trail_start_r=0.0, trail_atr_mult=trail_atr_mult,
                   time_stop_bars=0)


def intraday_profile(base: GuardConfig, hold_bars: int = 48) -> GuardConfig:
    """INTRADAY_3R management (intraday.py entries, as in the research): fixed stop and 3 R target, no break-even,
    no partial, no trailing; always closed after hold_bars M15 bars. Swing/invalidation hints are not used.
    The user's news policy is kept. Twin of XaiGuardIntradayProfile."""
    from dataclasses import replace
    return replace(base, be_at_r=1e9, partial_at_r=1e9, trail_start_r=1e9, time_stop_bars=hold_bars,
                   time_stop_min_r=1e9)


def floor_step(x, step):
    return round(math.floor(x / step + 1e-9) * step, 8)


def manage(cfg: GuardConfig, p: Position, m: Market) -> list[dict]:
    s = p.side
    px = m.bid if s > 0 else m.ask                     # price at which the position would close
    r0 = abs(p.entry - p.initial_sl)
    acts: list[dict] = []
    if r0 <= 0:
        return [{"type": "CLOSE", "reason": "NO_INITIAL_RISK"}]
    stop_min = m.stops_level_points * m.point
    if p.sl <= 0:
        if (px - p.initial_sl) * s > stop_min - EPS:
            return [{"type": "MODIFY_SL", "sl": p.initial_sl, "reason": "STOP_MISSING_RESTORED"}]
        return [{"type": "CLOSE", "reason": "STOP_MISSING_CANNOT_RESTORE"}]
    if (px - p.sl) * s <= 0:
        return [{"type": "CLOSE", "reason": "STOP_NOT_EXECUTED"}]   # price beyond the stop (gap/slippage)
    pr = (px - p.entry) * s / r0
    if m.invalidated:
        return [{"type": "CLOSE", "reason": "INVALIDATED"}]
    if cfg.time_stop_bars > 0 and p.bars_open >= cfg.time_stop_bars and pr < cfg.time_stop_min_r:
        return [{"type": "CLOSE", "reason": "TIME_STOP"}]
    if m.news_phase == "PRE_EVENT" and cfg.news_policy == "CLOSE_BEFORE":
        return [{"type": "CLOSE", "reason": "NEWS_CLOSE_BEFORE"}]

    if not p.partial_done and pr >= cfg.partial_at_r - EPS:
        part = floor_step(p.volume * cfg.partial_frac, m.vol_step)
        if part >= m.vol_min - EPS and p.volume - part >= m.vol_min - EPS:
            acts.append({"type": "PARTIAL", "volume": part, "reason": "PARTIAL_AT_R"})
        else:
            acts.append({"type": "NOTE", "reason": "PARTIAL_SKIPPED_MIN_VOLUME"})

    cands = []
    be_level = p.entry + s * cfg.be_offset_price
    if pr >= cfg.be_at_r - EPS or (m.news_phase == "PRE_EVENT" and cfg.news_policy == "BE_BEFORE"
                                   and (px - be_level) * s > stop_min):
        cands.append((be_level, "BREAK_EVEN" if pr >= cfg.be_at_r - EPS else "NEWS_BREAK_EVEN"))
    if pr >= cfg.trail_start_r - EPS and m.atr > 0:
        cands.append((px - s * cfg.trail_atr_mult * m.atr, "TRAIL_ATR"))
        if m.swing > 0 and (px - m.swing) * s > 0:
            cands.append((m.swing - s * cfg.swing_buffer_price, "TRAIL_SWING"))
    best = None
    for lvl, why in cands:
        if (px - lvl) * s < stop_min - EPS:          # too close to price for the broker
            continue
        if best is None or (lvl - best[0]) * s > 0:
            best = (lvl, why)
    if best is not None:
        new = round(best[0], 8)
        improves = (new - p.sl) * s >= cfg.min_sl_step_points * m.point - EPS
        frozen = abs(px - p.sl) <= m.freeze_level_points * m.point + EPS or \
            (p.tp > 0 and abs(p.tp - px) <= m.freeze_level_points * m.point + EPS)
        if improves and frozen:
            acts.append({"type": "NOTE", "reason": "FREEZE_LEVEL"})
        elif improves:
            assert (new - p.sl) * s > 0, "stop would be widened"
            acts.append({"type": "MODIFY_SL", "sl": new, "reason": best[1]})
    return acts
