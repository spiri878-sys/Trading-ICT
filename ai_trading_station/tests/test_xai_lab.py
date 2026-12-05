"""Research lab: execution model on hand-built bars (known answers), statistics helpers, drift, gate."""
import numpy as np
import pandas as pd
import pytest

from xai import lab as L
from xai import strategies as SE

N = 400


def bars(path=None):
    c = np.full(N, 100.0) if path is None else np.asarray(path, float)
    idx = pd.date_range("2026-01-05", periods=N, freq="1h", tz="UTC")
    df = pd.DataFrame({"open": c, "high": c + 0.5, "low": c - 0.5, "close": c}, index=idx)
    return df


def fixed(monkeypatch, at, d=1, sl=98.0, tp=104.0):
    def scan(f, i, p):
        return [SE.Signal("TEST", i, d, f.c[i], sl, tp, "x", ["t"])] if i in at else []
    monkeypatch.setitem(SE.FAMILIES, "TEST", SE.Family("TEST", scan, ("*",)))
    monkeypatch.setattr(SE.F, "ok", lambda self, i: True)
    monkeypatch.setattr(SE, "score", lambda *a, **k: 100.0)


NOCOST = L.BTConfig(costs=L.Costs(0, 0, 0))


def test_tp_hit(monkeypatch):
    df = bars()
    df.iloc[260, df.columns.get_loc("high")] = 104.5
    fixed(monkeypatch, {250})
    t = L.backtest(SE.F(df), ["TEST"], bt=NOCOST)
    assert len(t) == 1 and t[0].reason == "TP" and t[0].r == pytest.approx(2.0)


def test_both_touched_same_bar_stop_wins(monkeypatch):
    df = bars()
    df.iloc[260, df.columns.get_loc("high")] = 105
    df.iloc[260, df.columns.get_loc("low")] = 97
    fixed(monkeypatch, {250})
    t = L.backtest(SE.F(df), ["TEST"], bt=NOCOST)
    assert t[0].reason == "SL" and t[0].r == pytest.approx(-1.0)


def test_gap_through_stop_fills_at_open(monkeypatch):
    df = bars()
    for k in ("open", "high", "low", "close"):
        df.iloc[260, df.columns.get_loc(k)] = 96.0
    fixed(monkeypatch, {250})
    t = L.backtest(SE.F(df), ["TEST"], bt=NOCOST)
    assert t[0].exit == pytest.approx(96.0) and t[0].r == pytest.approx(-2.0)


def test_costs_reduce_r(monkeypatch):
    df = bars()
    df.iloc[260, df.columns.get_loc("high")] = 104.5
    fixed(monkeypatch, {250})
    t = L.backtest(SE.F(df), ["TEST"], bt=L.BTConfig(costs=L.Costs(spread=0.4, slippage=0.1)))
    # entry 100 + 0.3 = 100.3, risk 2.3, exit 104 - 0.3 = 103.7 -> 3.4 / 2.3
    assert t[0].r == pytest.approx(3.4 / 2.3)


def test_time_exit_and_one_position(monkeypatch):
    df = bars()
    fixed(monkeypatch, set(range(250, 260)))
    t = L.backtest(SE.F(df), ["TEST"], bt=L.BTConfig(max_hold=5, costs=L.Costs(0, 0, 0)))
    assert t[0].reason == "TIME" and t[0].r == pytest.approx(0.0)
    starts = [x.i_signal for x in t]
    assert starts[1] > starts[0] + 5 - 1                      # no overlap


def test_max_trades_per_day(monkeypatch):
    df = bars()
    fixed(monkeypatch, set(range(240, 400)))
    t = L.backtest(SE.F(df), ["TEST"], bt=L.BTConfig(max_hold=1, max_trades_day=2, costs=L.Costs(0, 0, 0)))
    per_day = pd.Series(1, index=[x.t_entry.normalize() for x in t]).groupby(level=0).sum()
    assert per_day.max() == 2


def test_break_even(monkeypatch):
    path = np.full(N, 100.0)
    path[252:256] = 102.5                                     # +1.25R close, then back to entry
    df = bars(path)
    fixed(monkeypatch, {250})
    t = L.backtest(SE.F(df), ["TEST"], bt=L.BTConfig(break_even_at_r=1.0, costs=L.Costs(0, 0, 0)))
    # stop moved to entry+0.05R; the next bar opens at 100 (gap below the stop) -> filled at the open, not at the stop
    assert t[0].reason == "BE" and t[0].r == pytest.approx(0.0)


def test_htf_bias_uses_completed_days_only():
    idx = pd.date_range("2026-01-01", periods=24 * 80, freq="1h", tz="UTC")
    c = np.r_[np.linspace(100, 200, 24 * 70), np.linspace(200, 100, 24 * 10)]
    df = pd.DataFrame({"open": c, "high": c + 1, "low": c - 1, "close": c}, index=idx)
    b = L.htf_bias(df)
    full = pd.Series(b, index=idx)
    cut = pd.Series(L.htf_bias(df.iloc[: 24 * 60 + 5]), index=idx[: 24 * 60 + 5])
    assert (full.iloc[: len(cut)] == cut).all()
    assert full.iloc[24 * 69] == 1


def test_monte_carlo_and_metrics():
    T = [L.Trade("X", 1, i, pd.Timestamp("2026-01-01", tz="UTC") + pd.Timedelta(days=i), 0, 0, 0, 0,
                 pd.Timestamp("2026-01-01", tz="UTC"), "TP", r, 0, "") for i, r in enumerate([2, -1] * 50)]
    m = L.metrics(T)
    assert m["n"] == 100 and m["expectancy_r"] == pytest.approx(0.5) and m["pf"] == pytest.approx(2.0)
    mc = L.monte_carlo(T)
    assert mc["ok"] and mc["total_p5"] > 0 and mc["prob_loss"] < 0.05


def test_drift_monitor():
    dm = L.DriftMonitor(reference=0.3)
    assert all(dm.add(r) == "OK" for r in [1.5, -1] * 10)
    dm2 = L.DriftMonitor(reference=0.3)
    out = [dm2.add(-1) for _ in range(10)]
    assert out[-1].startswith("SUSPEND")


def test_gate_requires_everything():
    good = {"n": 250, "expectancy_r": 0.2, "pf": 1.4, "years_positive": 0.8}
    g = L.gate(good, {"ok": True, "total_p5": 5}, {"ok": True, "p_value": 0.01}, {"share_positive": 0.9})
    assert g["pass"]
    g = L.gate(dict(good, n=150), {"ok": True, "total_p5": 5}, {"ok": True, "p_value": 0.01}, {"share_positive": 0.9})
    assert not g["pass"] and not g["checks"]["n_oos"][1]
