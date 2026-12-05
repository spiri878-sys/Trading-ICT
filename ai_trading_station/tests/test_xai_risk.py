"""M2 Risk Manager / preflight: shared vectors + period, loss streak, kill switch and lot invariants."""
import calendar
import csv
import dataclasses
from pathlib import Path

import pytest

from xai import risk as R

V = Path(__file__).parent / "xai_vectors"
ROWS = list(csv.DictReader(open(V / "risk_cases.csv"), delimiter=";"))


def build(row):
    def conv(cls):
        out = {}
        for f in dataclasses.fields(cls):
            if f.name not in row:
                continue
            v = row[f.name]
            t = f.type if isinstance(f.type, str) else f.type.__name__
            if f.name in ("symbol", "symbol_alias", "lot_mode"):
                out[f.name] = v
                continue
            out[f.name] = (v == "1") if t == "bool" else int(float(v)) if t == "int" else float(v) if t == "float" else v
        return cls(**out)
    return conv(R.RiskConfig), conv(R.RiskState), conv(R.Snapshot), conv(R.Request)


@pytest.mark.parametrize("row", ROWS, ids=[r["name"] for r in ROWS])
def test_risk_vectors(row):
    cfg, st, snap, req = build(row)
    res = R.preflight(cfg, st, snap, req)
    assert res.code == row["expected"], res.detail
    if res.code == "OK":
        assert res.lot == pytest.approx(float(row["exp_lot"]))


def base():
    return build(ROWS[0])


def test_fixed_lot_is_never_changed():
    """Whatever the outcome, in FIXED_LOT mode the lot reported is exactly the user's lot (or nothing)."""
    for row in ROWS:
        cfg, st, snap, req = build(row)
        if cfg.lot_mode != R.FIXED_LOT:
            continue
        res = R.preflight(cfg, st, snap, req)
        assert res.lot in (0.0, cfg.fixed_lot), row["name"]


def test_day_and_week_reset_at_server_midnight():
    st = R.RiskState()
    t_wed = calendar.timegm((2026, 12, 2, 23, 59, 0))
    R.roll_periods(st, t_wed, 9900)
    st.trades_today = 5
    R.roll_periods(st, t_wed + 30, 9800)             # same day: nothing resets
    assert st.day_start_equity == 9900 and st.trades_today == 5
    R.roll_periods(st, t_wed + 60, 9800)             # Thursday 00:00 server
    assert st.day_start_equity == 9800 and st.trades_today == 0 and st.week_start_equity == 9900
    t_mon = calendar.timegm((2026, 12, 7, 0, 0, 0))  # Monday
    R.roll_periods(st, t_mon, 9700)
    assert st.week_start_equity == 9700
    assert R.week_key(t_mon) == t_mon // 86400


def test_deposit_is_not_profit():
    st = R.RiskState()
    R.roll_periods(st, 1_796_205_600, 10000)
    R.on_balance_operation(st, 5000)
    assert st.day_start_equity == 15000 and st.peak_equity == 15000
    R.on_balance_operation(st, -5000)
    assert st.day_start_equity == 10000


def test_three_losses_pause_until_next_day():
    cfg, st, snap, req = base()
    t = snap.server_time
    for _ in range(3):
        R.on_trade_closed(st, -10, t, cfg)
    assert st.paused_until == (t // 86400 + 1) * 86400
    snap.server_time = snap.tick_time = t + 3600
    assert R.preflight(cfg, st, snap, req).code == "PAUSED_CONSEC_LOSSES"
    snap.server_time = snap.tick_time = st.paused_until
    R.roll_periods(st, snap.server_time, snap.equity)
    assert R.preflight(cfg, st, snap, req).code == "OK"


def test_win_resets_streak():
    cfg, st, *_ = base()
    R.on_trade_closed(st, -10, 1, cfg)
    R.on_trade_closed(st, -10, 2, cfg)
    R.on_trade_closed(st, +5, 3, cfg)
    R.on_trade_closed(st, -10, 4, cfg)
    assert st.consec_losses == 1 and st.paused_until == 0


def test_kill_switch_needs_explicit_rearm():
    cfg, st, snap, req = base()
    R.trip_kill(st, "MAX_DRAWDOWN")
    assert R.preflight(cfg, st, snap, req).code == "KILL_SWITCH"
    assert not R.rearm(st, "ok") and st.kill_switch
    assert R.rearm(st, "RIARMA") and R.preflight(cfg, st, snap, req).code == "OK"


def test_trade_counter_blocks_sixth_trade():
    cfg, st, snap, req = base()
    for _ in range(5):
        assert R.preflight(cfg, st, snap, req).code == "OK"
        R.on_trade_opened(st)
    assert R.preflight(cfg, st, snap, req).code == "MAX_TRADES_DAY"
