"""M2 - Risk Manager and Executor preflight (reference implementation).

Pure function `preflight` + small stateful helpers. The MQL5 twin is mql5/Include/XAI/RiskManager.mqh and it is
checked against the same vectors (tests/xai_vectors/risk_cases.csv).

Rules that never change:
- the lot chosen by the user (FIXED_LOT) is never modified: if it is not valid, above the cap, too risky or not
  covered by margin the order is REJECTED with a reason, never resized;
- one system position at a time, no martingale, grid, averaging or hedging;
- daily/weekly limits reset at 00:00 SERVER time (week = Monday 00:00 server); references are the equity at the
  start of the period, adjusted for deposits/withdrawals;
- max drawdown from the equity peak trips the kill switch, which stays on until an explicit manual re-arm.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, asdict

DAY = 86400

# reason codes (shared with mql5/Include/XAI/Common.mqh)
OK = "OK"
SYMBOL_NOT_ALLOWED = "SYMBOL_NOT_ALLOWED"
KILL_SWITCH = "KILL_SWITCH"
REAL_ACCOUNT_NOT_ALLOWED = "REAL_ACCOUNT_NOT_ALLOWED"
TRADING_DISABLED = "TRADING_DISABLED"
STALE_TICK = "STALE_TICK"
MAX_DRAWDOWN = "MAX_DRAWDOWN"
DAILY_LOSS_LIMIT = "DAILY_LOSS_LIMIT"
WEEKLY_LOSS_LIMIT = "WEEKLY_LOSS_LIMIT"
PAUSED_CONSEC_LOSSES = "PAUSED_CONSEC_LOSSES"
MAX_TRADES_DAY = "MAX_TRADES_DAY"
POSITION_OPEN = "POSITION_OPEN"
FOREIGN_POSITION = "FOREIGN_POSITION"
COOLDOWN = "COOLDOWN"
SPREAD_TOO_WIDE = "SPREAD_TOO_WIDE"
INVALID_STOP = "INVALID_STOP"
INVALID_TP = "INVALID_TP"
RR_TOO_LOW = "RR_TOO_LOW"
RISK_UNCOMPUTABLE = "RISK_UNCOMPUTABLE"
LOT_INVALID = "LOT_INVALID"
LOT_ABOVE_CAP = "LOT_ABOVE_CAP"
LOT_BELOW_MIN = "LOT_BELOW_MIN"
RISK_TOO_HIGH = "RISK_TOO_HIGH"
RISK_EXCEEDS_REMAINING = "RISK_EXCEEDS_REMAINING"
MARGIN_INSUFFICIENT = "MARGIN_INSUFFICIENT"
MARGIN_LEVEL_LOW = "MARGIN_LEVEL_LOW"

FIXED_LOT = "FIXED_LOT"
RISK_PERCENT = "RISK_PERCENT"
EPS = 1e-9


@dataclass
class RiskConfig:
    lot_mode: str = FIXED_LOT
    fixed_lot: float = 0.01
    risk_percent: float = 0.25
    max_lot_cap: float = 0.10
    max_risk_per_trade_pct: float = 0.50     # 0 = off. Check only: never resizes a fixed lot
    daily_loss_pct: float = 1.0              # 0 = off
    weekly_loss_pct: float = 3.0             # 0 = off
    max_drawdown_pct: float = 5.0            # 0 = off; trips the kill switch
    max_consec_losses: int = 3               # 0 = off; pause until next server day
    max_trades_per_day: int = 5              # 0 = off
    block_foreign_positions: bool = True     # manual trades / other EAs on the symbol block new entries
    min_rr: float = 1.5                      # reward/risk at the executable price
    max_spread_points: float = 50            # static cap
    spread_dyn_mult: float = 3.0             # reject if spread > median * mult (0 = off)
    max_tick_age_sec: int = 10
    cooldown_after_win_min: int = 0
    cooldown_after_loss_min: int = 15
    min_margin_level_pct: float = 300.0      # equity / (used + new margin) after the order
    allow_real_account: bool = False
    symbol_alias: str = ""                   # broker name of gold if it is not XAUUSD+suffix (e.g. "GOLD")


@dataclass
class RiskState:
    day_key: int = -1                # server day number (server_time // 86400)
    week_key: int = -1               # server day number of the Monday
    day_start_equity: float = 0.0
    week_start_equity: float = 0.0
    peak_equity: float = 0.0
    consec_losses: int = 0
    trades_today: int = 0
    paused_until: int = 0            # server time
    last_close_time: int = 0
    last_close_loss: bool = False
    kill_switch: bool = False
    kill_reason: str = ""


@dataclass
class Snapshot:
    """Everything preflight needs, filled from MT5 (or from a test vector)."""
    server_time: int
    tick_time: int                   # server time of the last tick
    is_real_account: bool
    trade_allowed: bool              # terminal + account + symbol trade mode
    equity: float
    balance: float
    margin_used: float
    free_margin: float
    bid: float
    ask: float
    point: float
    spread_median_points: float      # rolling median; 0 = unknown
    stops_level_points: int
    vol_min: float
    vol_max: float
    vol_step: float
    loss_per_lot: float              # money lost per 1.0 lot at SL incl. commission + slippage estimate
    margin_per_lot: float            # OrderCalcMargin for 1.0 lot
    system_positions: int            # positions + pending orders of this system on the symbol
    foreign_positions: int           # positions on the symbol with another magic / manual


@dataclass
class Request:
    symbol: str                      # must be XAUUSD (broker suffix allowed): the ONLY tradable instrument
    side: int                        # +1 BUY, -1 SELL
    sl: float
    tp: float


@dataclass
class Result:
    code: str
    detail: str = ""
    lot: float = 0.0
    risk_money: float = 0.0
    risk_pct: float = 0.0
    rr: float = 0.0
    margin: float = 0.0

    def as_dict(self):
        return asdict(self)


def week_key(server_time: int) -> int:
    days = server_time // DAY
    return days - (days + 3) % 7          # 1970-01-01 was a Thursday -> Monday = 0


def is_step(x: float, step: float) -> bool:
    k = x / step
    return abs(k - round(k)) < 1e-6


def floor_step(x: float, step: float) -> float:
    return round(math.floor(x / step + 1e-9) * step, 8)


def roll_periods(st: RiskState, server_time: int, equity: float) -> RiskState:
    """Call on every tick/timer before preflight. Starts a new day/week at 00:00 server time."""
    d = server_time // DAY
    if st.day_key != d:
        st.day_key = d
        st.day_start_equity = equity
        st.trades_today = 0
    w = week_key(server_time)
    if st.week_key != w:
        st.week_key = w
        st.week_start_equity = equity
    if equity > st.peak_equity:
        st.peak_equity = equity
    return st


def on_balance_operation(st: RiskState, amount: float) -> RiskState:
    """Deposit (+) or withdrawal (-): moves the references so it is not counted as profit or loss."""
    st.day_start_equity += amount
    st.week_start_equity += amount
    st.peak_equity = max(0.0, st.peak_equity + amount)
    return st


def on_trade_opened(st: RiskState) -> RiskState:
    st.trades_today += 1
    return st


def on_trade_closed(st: RiskState, net: float, server_time: int, cfg: RiskConfig) -> RiskState:
    st.last_close_time = server_time
    st.last_close_loss = net < 0
    if net < 0:
        st.consec_losses += 1
        if cfg.max_consec_losses > 0 and st.consec_losses >= cfg.max_consec_losses:
            st.paused_until = (server_time // DAY + 1) * DAY
            st.consec_losses = 0
    elif net > 0:
        st.consec_losses = 0
    return st


def trip_kill(st: RiskState, reason: str) -> RiskState:
    st.kill_switch = True
    st.kill_reason = reason
    return st


def rearm(st: RiskState, confirm: str) -> bool:
    """Manual re-arm only with the explicit confirmation word."""
    if confirm != "RIARMA":
        return False
    st.kill_switch = False
    st.kill_reason = ""
    return True


def is_tradable_symbol(sym: str, alias: str = "") -> bool:
    """Only gold vs USD can be traded. Accepts broker decorations: XAUUSD, XAUUSDm, XAUUSD.r, xauusd+, #XAUUSD.
    Every other instrument (EURUSD, XAGUSD, indices, ...) is analysis-only and always rejected."""
    if alias and sym == alias:
        return True
    core = "".join(ch for ch in sym.upper() if ch.isalnum())
    return core.startswith("XAUUSD") and len(core) - 6 <= 3


def preflight(cfg: RiskConfig, st: RiskState, s: Snapshot, r: Request) -> Result:
    """Return OK with the computed lot, or the FIRST failing check. Order is part of the specification."""
    if not is_tradable_symbol(r.symbol, cfg.symbol_alias):
        return Result(SYMBOL_NOT_ALLOWED, f"{r.symbol}: only XAUUSD can be traded")
    if st.kill_switch:
        return Result(KILL_SWITCH, st.kill_reason)
    if s.is_real_account and not cfg.allow_real_account:
        return Result(REAL_ACCOUNT_NOT_ALLOWED, "real account and allow_real_account=false")
    if not s.trade_allowed:
        return Result(TRADING_DISABLED)
    if s.server_time - s.tick_time > cfg.max_tick_age_sec:
        return Result(STALE_TICK, f"tick age {s.server_time - s.tick_time}s")
    if cfg.max_drawdown_pct > 0 and st.peak_equity > 0 and \
            s.equity <= st.peak_equity * (1 - cfg.max_drawdown_pct / 100) + EPS:
        return Result(MAX_DRAWDOWN, f"equity {s.equity:.2f} peak {st.peak_equity:.2f}")
    if cfg.daily_loss_pct > 0 and s.equity - st.day_start_equity <= -st.day_start_equity * cfg.daily_loss_pct / 100 + EPS:
        return Result(DAILY_LOSS_LIMIT)
    if cfg.weekly_loss_pct > 0 and s.equity - st.week_start_equity <= -st.week_start_equity * cfg.weekly_loss_pct / 100 + EPS:
        return Result(WEEKLY_LOSS_LIMIT)
    if s.server_time < st.paused_until:
        return Result(PAUSED_CONSEC_LOSSES, f"until {st.paused_until}")
    if cfg.max_trades_per_day > 0 and st.trades_today >= cfg.max_trades_per_day:
        return Result(MAX_TRADES_DAY)
    if s.system_positions > 0:
        return Result(POSITION_OPEN)
    if cfg.block_foreign_positions and s.foreign_positions > 0:
        return Result(FOREIGN_POSITION)
    if st.last_close_time > 0:
        cd = cfg.cooldown_after_loss_min if st.last_close_loss else cfg.cooldown_after_win_min
        if s.server_time < st.last_close_time + cd * 60:
            return Result(COOLDOWN)
    spread_pts = (s.ask - s.bid) / s.point
    if spread_pts > cfg.max_spread_points + EPS or \
            (cfg.spread_dyn_mult > 0 and s.spread_median_points > 0 and spread_pts > s.spread_median_points * cfg.spread_dyn_mult + EPS):
        return Result(SPREAD_TOO_WIDE, f"spread {spread_pts:.1f} pts")
    entry = s.ask if r.side > 0 else s.bid
    exit_ref = s.bid if r.side > 0 else s.ask          # price at which the stop is evaluated
    if r.side not in (1, -1) or r.sl <= 0 or (entry - r.sl) * r.side <= 0 or \
            abs(exit_ref - r.sl) < s.stops_level_points * s.point - EPS:
        return Result(INVALID_STOP)
    if r.tp <= 0 or (r.tp - entry) * r.side <= 0 or abs(r.tp - exit_ref) < s.stops_level_points * s.point - EPS:
        return Result(INVALID_TP)
    rr = abs(r.tp - entry) / abs(entry - r.sl)
    if rr < cfg.min_rr - EPS:
        return Result(RR_TOO_LOW, f"rr {rr:.2f}", rr=rr)
    if s.loss_per_lot <= 0:
        return Result(RISK_UNCOMPUTABLE, rr=rr)
    if cfg.lot_mode == FIXED_LOT:
        lot = cfg.fixed_lot
        if lot < s.vol_min - EPS or lot > s.vol_max + EPS or not is_step(lot, s.vol_step):
            return Result(LOT_INVALID, f"lot {lot} min {s.vol_min} max {s.vol_max} step {s.vol_step}", lot=lot, rr=rr)
        if cfg.max_lot_cap > 0 and lot > cfg.max_lot_cap + EPS:
            return Result(LOT_ABOVE_CAP, f"lot {lot} > cap {cfg.max_lot_cap}", lot=lot, rr=rr)
    else:
        allowed = s.equity * cfg.risk_percent / 100
        lot = floor_step(allowed / s.loss_per_lot, s.vol_step)
        top = min(s.vol_max, cfg.max_lot_cap) if cfg.max_lot_cap > 0 else s.vol_max
        lot = min(lot, floor_step(top, s.vol_step))
        if lot < s.vol_min - EPS:
            return Result(LOT_BELOW_MIN, f"min lot {s.vol_min} risks {s.vol_min * s.loss_per_lot:.2f} > {allowed:.2f}", rr=rr)
    risk = lot * s.loss_per_lot
    risk_pct = risk / s.equity * 100 if s.equity > 0 else float("inf")
    res = dict(lot=lot, risk_money=risk, risk_pct=risk_pct, rr=rr)
    if cfg.max_risk_per_trade_pct > 0 and risk_pct > cfg.max_risk_per_trade_pct + EPS:
        return Result(RISK_TOO_HIGH, f"risk {risk_pct:.3f}% > {cfg.max_risk_per_trade_pct}%", **res)
    if cfg.daily_loss_pct > 0:
        remaining = s.equity - st.day_start_equity * (1 - cfg.daily_loss_pct / 100)
        if risk > remaining + EPS:
            return Result(RISK_EXCEEDS_REMAINING, f"risk {risk:.2f} > remaining daily {remaining:.2f}", **res)
    margin = lot * s.margin_per_lot
    res["margin"] = margin
    if margin > s.free_margin + EPS:
        return Result(MARGIN_INSUFFICIENT, f"margin {margin:.2f} > free {s.free_margin:.2f}", **res)
    if cfg.min_margin_level_pct > 0 and s.equity / (s.margin_used + margin) * 100 < cfg.min_margin_level_pct - EPS:
        return Result(MARGIN_LEVEL_LOW, **res)
    return Result(OK, "", **res)
