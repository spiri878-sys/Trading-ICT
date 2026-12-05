"""Correlation engine on SYNTHETIC series with known properties (unit tests, not market results)."""
import numpy as np
import pandas as pd
import pytest

from xai import intermarket as I

N = 1200
IDX = pd.date_range("2026-11-01", periods=N + 1, freq="15min")


def price(rets, start=100.0):
    return pd.Series(start * np.exp(np.concatenate([[0], np.cumsum(rets)])), index=IDX)


def metas(*names):
    return {n: I.FeedMeta(source="synthetic test") for n in names}


@pytest.fixture
def rng():
    return np.random.default_rng(7)


def test_stable_negative_dollar(rng):
    d = rng.normal(0, 1e-3, N)
    g = -0.8 * d + rng.normal(0, 5e-4, N)
    out = I.analyse(price(g, 2650), {"DXY": price(d)}, metas("DXY"), IDX[-1])
    r = out["drivers"]["DXY"]
    assert r["stability"] == "STABLE_NEG"
    assert r["horizons"]["long"]["corr"] < -0.7
    assert out["authorizes_trade"] is False


def test_independent_is_weak_or_unstable(rng):
    out = I.analyse(price(rng.normal(0, 1e-3, N)), {"X": price(rng.normal(0, 1e-3, N))}, metas("X"), IDX[-1])
    r = out["drivers"]["X"]
    assert r["stability"] in ("WEAK", "UNSTABLE")
    assert not r["divergence"]["significant"]
    assert out["context"] == "INSUFFICIENT"


def test_correlation_change_detected(rng):
    d = rng.normal(0, 1e-3, N)
    g = np.where(np.arange(N) < N - 48, 0.8 * d, -0.8 * d) + rng.normal(0, 4e-4, N)
    r = I.analyse(price(g), {"X": price(d)}, metas("X"), IDX[-1])["drivers"]["X"]
    assert r["change"]["changed"]
    assert r["stability"] == "UNSTABLE"


def test_lead_lag_found_only_when_real(rng):
    d = rng.normal(0, 1e-3, N + 2)
    g = 0.7 * d[:-2] + rng.normal(0, 5e-4, N)          # gold_t follows driver_{t-2}
    r = I.analyse(price(g), {"X": price(d[2:])}, metas("X"), IDX[-1])["drivers"]["X"]
    assert r["lead_lag"]["significant"] and r["lead_lag"]["lag_bars"] == 2
    # false alarms on independent series must stay near the nominal 1% (Bonferroni over lags)
    fp = sum(I.lead_lag(rng.normal(0, 1, 1000), rng.normal(0, 1, 1000), I.EngineConfig())["significant"]
             for _ in range(200))
    assert fp / 200 <= 0.03


def test_divergence_last_bars(rng):
    d = rng.normal(0, 1e-3, N)
    g = -0.8 * d + rng.normal(0, 3e-4, N)
    d[-12:] = abs(d[-12:])                              # dollar rises...
    g[-12:] = abs(rng.normal(1.5e-3, 3e-4, 12))         # ...but gold rises too
    r = I.analyse(price(g), {"DXY": price(d)}, metas("DXY"), IDX[-1])["drivers"]["DXY"]
    assert r["divergence"]["significant"] and r["divergence"]["residual"] > 0


def test_context_supportive_buy(rng):
    base = rng.normal(0, 1e-3, N)
    dxy = -base + rng.normal(0, 3e-4, N)
    eur = base + rng.normal(0, 3e-4, N)
    gold = 0.8 * base + rng.normal(0, 4e-4, N)
    dxy[-12:] = -abs(dxy[-12:])                         # dollar falling recently
    eur[-12:] = abs(eur[-12:])                          # EURUSD rising
    out = I.analyse(price(gold), {"DXY": price(dxy), "EURUSD": price(eur, 1.08)}, metas("DXY", "EURUSD"), IDX[-1])
    assert out["context"] == "SUPPORTIVE_BUY" and out["authorizes_trade"] is False
    assert "FATTI" in out["explanation"] and "non autorizza" in out["explanation"]


def test_stale_delayed_missing_are_excluded_not_filled(rng):
    g = price(rng.normal(0, 1e-3, N))
    stale = price(rng.normal(0, 1e-3, N)).iloc[:-10]      # last value 150 minutes old
    cot = price(rng.normal(0, 1e-3, N))
    m = {"STALE": I.FeedMeta("t"), "COT": I.FeedMeta("CFTC", delayed=True), "EMPTY": I.FeedMeta("t")}
    out = I.analyse(g, {"STALE": stale, "COT": cot, "EMPTY": pd.Series(dtype=float)}, m, IDX[-1])
    assert out["excluded"] == {"STALE": "STALE", "COT": "DELAYED_SOURCE", "EMPTY": "MISSING"}
    assert out["drivers"] == {} and out["context"] == "INSUFFICIENT"


def test_no_look_ahead(rng):
    d = rng.normal(0, 1e-3, N)
    g = -0.6 * d + rng.normal(0, 5e-4, N)
    t = IDX[900]
    full = I.analyse(price(g), {"DXY": price(d)}, metas("DXY"), t)
    cut = I.analyse(price(g)[:901], {"DXY": price(d)[:901]}, metas("DXY"), t)
    assert full == cut


def test_misaligned_driver_does_not_erase_the_others():
    """Defect A3: one driver with different hours (US-only index stamped at :30) must not empty the others."""
    idx = pd.date_range("2026-01-05", periods=1200, freq="1h", tz="UTC")
    r = np.random.default_rng(5)
    d = np.cumsum(r.normal(0, 1e-3, len(idx)))
    gold = pd.Series(2000 * np.exp(-0.8 * d + np.cumsum(r.normal(0, 4e-4, len(idx)))), idx)
    dxy = pd.Series(100 * np.exp(d), idx)
    us = idx[(idx.hour >= 14) & (idx.hour < 21)] + pd.Timedelta(minutes=30)
    spx = pd.Series(5000 * np.exp(np.cumsum(r.normal(0, 1e-3, len(us)))), us)
    metas = {k: I.FeedMeta("test", max_age_sec=10**8) for k in ("DXY", "SPX")}
    res = I.analyse(gold, {"DXY": dxy, "SPX": spx}, metas, idx[-1])
    assert res["drivers"]["DXY"]["stability"] == "STABLE_NEG"
    assert res["excluded"]["SPX"].startswith("MISALIGNED")
