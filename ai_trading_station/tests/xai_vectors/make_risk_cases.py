"""Writes risk_cases.csv: one preflight case per row. EXPECTED CODES ARE WRITTEN BY HAND here (not computed by
python/xai/risk.py), so the same file tests both the Python reference and the MQL5 twin (XAI_SelfTest.mq5).
Run: python tests/xai_vectors/make_risk_cases.py"""
import calendar, csv
from pathlib import Path

T = calendar.timegm((2026, 12, 2, 10, 0, 0))      # Wednesday 10:00 server time
DAY = T // 86400
WEEK = DAY - (DAY + 3) % 7
BASE = dict(
    # config
    lot_mode="FIXED_LOT", fixed_lot=0.01, risk_percent=0.25, max_lot_cap=0.10, max_risk_per_trade_pct=0.5,
    daily_loss_pct=1.0, weekly_loss_pct=3.0, max_drawdown_pct=5.0, max_consec_losses=3, max_trades_per_day=5,
    block_foreign_positions=1, min_rr=1.5, max_spread_points=50, spread_dyn_mult=3.0, max_tick_age_sec=10,
    cooldown_after_win_min=0, cooldown_after_loss_min=15, min_margin_level_pct=300, allow_real_account=0, symbol_alias="",
    # state
    day_key=DAY, week_key=WEEK, day_start_equity=10000, week_start_equity=10000, peak_equity=10000,
    consec_losses=0, trades_today=0, paused_until=0, last_close_time=0, last_close_loss=0, kill_switch=0,
    # snapshot
    server_time=T, tick_time=T - 1, is_real_account=0, trade_allowed=1, equity=10000, balance=10000,
    margin_used=0, free_margin=10000, bid=2650.00, ask=2650.20, point=0.01, spread_median_points=20,
    stops_level_points=10, vol_min=0.01, vol_max=100, vol_step=0.01, loss_per_lot=1007, margin_per_lot=2650,
    system_positions=0, foreign_positions=0,
    # request
    symbol="XAUUSD", side=1, sl=2640.20, tp=2665.20,
)
CASES = [  # name, overrides, expected code, expected lot (only checked when OK)
    ("ok_fixed_buy", {}, "OK", 0.01),
    ("eurusd_never_tradable", dict(symbol="EURUSD"), "SYMBOL_NOT_ALLOWED", 0),
    ("xagusd_never_tradable", dict(symbol="XAGUSD"), "SYMBOL_NOT_ALLOWED", 0),
    ("xaueur_never_tradable", dict(symbol="XAUEUR"), "SYMBOL_NOT_ALLOWED", 0),
    ("symbol_before_kill_switch", dict(symbol="USDJPY", kill_switch=1), "SYMBOL_NOT_ALLOWED", 0),
    ("broker_suffix_ok", dict(symbol="XAUUSD.m"), "OK", 0.01),
    ("broker_suffix2_ok", dict(symbol="XAUUSDm"), "OK", 0.01),
    ("gold_alias_ok", dict(symbol="GOLD", symbol_alias="GOLD"), "OK", 0.01),
    ("gold_without_alias", dict(symbol="GOLD"), "SYMBOL_NOT_ALLOWED", 0),
    ("kill_switch_on", dict(kill_switch=1), "KILL_SWITCH", 0),
    ("kill_has_priority_over_stale", dict(kill_switch=1, tick_time=T - 100), "KILL_SWITCH", 0),
    ("real_account_blocked", dict(is_real_account=1), "REAL_ACCOUNT_NOT_ALLOWED", 0),
    ("real_account_allowed", dict(is_real_account=1, allow_real_account=1), "OK", 0.01),
    ("trading_disabled", dict(trade_allowed=0), "TRADING_DISABLED", 0),
    ("stale_tick_11s", dict(tick_time=T - 11), "STALE_TICK", 0),
    ("tick_age_10s_ok", dict(tick_time=T - 10), "OK", 0.01),
    ("max_drawdown_5pct", dict(peak_equity=10600, equity=10070, day_start_equity=10070, week_start_equity=10070), "MAX_DRAWDOWN", 0),
    ("drawdown_disabled", dict(max_drawdown_pct=0, peak_equity=20000), "OK", 0.01),
    ("daily_loss_1pct", dict(equity=9900, free_margin=9900), "DAILY_LOSS_LIMIT", 0),
    ("risk_exceeds_remaining_daily", dict(equity=9901, free_margin=9901), "RISK_EXCEEDS_REMAINING", 0),
    ("weekly_loss_3pct", dict(week_start_equity=10500, peak_equity=10500, day_start_equity=10100, equity=10090), "WEEKLY_LOSS_LIMIT", 0),
    ("paused_after_losses", dict(paused_until=T + 3600), "PAUSED_CONSEC_LOSSES", 0),
    ("max_trades_reached", dict(trades_today=5), "MAX_TRADES_DAY", 0),
    ("trades_4_of_5_ok", dict(trades_today=4), "OK", 0.01),
    ("position_already_open", dict(system_positions=1), "POSITION_OPEN", 0),
    ("foreign_position_blocks", dict(foreign_positions=1), "FOREIGN_POSITION", 0),
    ("foreign_position_allowed", dict(foreign_positions=1, block_foreign_positions=0), "OK", 0.01),
    ("cooldown_after_loss", dict(last_close_time=T - 600, last_close_loss=1), "COOLDOWN", 0),
    ("no_cooldown_after_win", dict(last_close_time=T - 60, last_close_loss=0), "OK", 0.01),
    ("cooldown_loss_expired", dict(last_close_time=T - 900, last_close_loss=1), "OK", 0.01),
    ("spread_static_60pts", dict(ask=2650.60, sl=2640.60, tp=2665.60), "SPREAD_TOO_WIDE", 0),
    ("spread_dynamic_4x_median", dict(spread_median_points=10, ask=2650.40, sl=2640.40, tp=2665.40), "SPREAD_TOO_WIDE", 0),
    ("sl_wrong_side", dict(sl=2655.00), "INVALID_STOP", 0),
    ("sl_inside_stops_level", dict(sl=2649.95), "INVALID_STOP", 0),
    ("sl_missing", dict(sl=0), "INVALID_STOP", 0),
    ("tp_wrong_side", dict(tp=2645.00), "INVALID_TP", 0),
    ("rr_1_too_low", dict(tp=2660.20), "RR_TOO_LOW", 0),
    ("ok_sell", dict(side=-1, sl=2660.00, tp=2635.00), "OK", 0.01),
    ("sell_sl_wrong_side", dict(side=-1, sl=2645.00, tp=2635.00), "INVALID_STOP", 0),
    ("fixed_lot_bad_step", dict(fixed_lot=0.015), "LOT_INVALID", 0),
    ("fixed_lot_below_broker_min", dict(fixed_lot=0.005), "LOT_INVALID", 0),
    ("fixed_lot_above_cap", dict(fixed_lot=0.20), "LOT_ABOVE_CAP", 0),
    ("fixed_lot_too_risky_not_resized", dict(fixed_lot=0.10), "RISK_TOO_HIGH", 0),
    ("loss_per_lot_unknown", dict(loss_per_lot=0), "RISK_UNCOMPUTABLE", 0),
    ("risk_percent_mode", dict(lot_mode="RISK_PERCENT", risk_percent=0.25), "OK", 0.02),
    ("risk_percent_below_min_lot", dict(lot_mode="RISK_PERCENT", risk_percent=0.05), "LOT_BELOW_MIN", 0),
    ("risk_percent_capped", dict(lot_mode="RISK_PERCENT", risk_percent=0.5, max_risk_per_trade_pct=1.0, loss_per_lot=100), "OK", 0.10),
    ("margin_insufficient", dict(free_margin=20), "MARGIN_INSUFFICIENT", 0),
    ("margin_level_low", dict(margin_used=3400, free_margin=6600), "MARGIN_LEVEL_LOW", 0),
    ("margin_level_ok", dict(margin_used=3300, free_margin=6700), "OK", 0.01),
]
cols = ["name", "expected", "exp_lot"] + list(BASE)
out = Path(__file__).with_name("risk_cases.csv")
with open(out, "w", newline="") as f:
    w = csv.writer(f, delimiter=";", lineterminator="\r\n")
    w.writerow(cols)
    for name, ov, exp, lot in CASES:
        row = dict(BASE, **ov)
        w.writerow([name, exp, lot] + [row[c] for c in BASE])
print(f"{out}: {len(CASES)} cases")
