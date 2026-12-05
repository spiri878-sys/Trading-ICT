"""Technical analysis core: hand-built price paths with known answers + no look-ahead on random walks."""
import numpy as np
import pandas as pd
import pytest

from xai import ta


def frame(closes, spread=0.5, start="2026-01-05 00:00", freq="1h"):
    c = np.asarray(closes, float)
    o = np.r_[c[0], c[:-1]]
    h = np.maximum(o, c) + spread
    l = np.minimum(o, c) - spread
    idx = pd.date_range(start, periods=len(c), freq=freq, tz="UTC")
    return pd.DataFrame({"open": o, "high": h, "low": l, "close": c}, index=idx)


def walk(n=1500, seed=1):
    r = np.random.default_rng(seed)
    return frame(2000 + np.cumsum(r.normal(0, 2, n)), spread=1.0)


# ---------------------------------------------------------------- indicators

def test_atr_constant_range():
    df = frame([100.0] * 60, spread=1.0)
    assert ta.atr(df).iloc[-1] == pytest.approx(2.0)


def test_rsi_extremes():
    up = pd.Series(np.arange(100, 160, dtype=float))
    assert ta.rsi(up).iloc[-1] == pytest.approx(100.0)
    assert ta.rsi(-up).iloc[-1] == pytest.approx(0.0, abs=1e-9)


def test_efficiency_ratio():
    assert ta.efficiency_ratio(pd.Series(np.arange(50, dtype=float))).iloc[-1] == pytest.approx(1.0)
    zig = pd.Series([0.0, 1.0] * 25)
    assert ta.efficiency_ratio(zig).iloc[-1] < 0.1


def test_adx_trend_vs_noise():
    trend = frame(np.linspace(100, 200, 200))
    assert ta.adx(trend).iloc[-1, 0] > 40
    noise = walk(400, seed=3)
    assert ta.adx(noise).iloc[-1, 0] < ta.adx(trend).iloc[-1, 0]


# ---------------------------------------------------------------- regime

@pytest.mark.parametrize("args,exp", [
    ((1.0, 25, 0.2, 50, True), "NEWS_SHOCK"),
    ((2.5, 25, 0.2, 50, False), "HIGH_VOLATILITY"),
    ((0.7, 15, 0.1, 50, False), "RANGE"),
    ((0.7, 15, 0.1, 10, False), "COMPRESSION"),
    ((1.2, 25, 0.2, 50, False), "WEAK_TREND"),
    ((1.2, 35, 0.5, 50, False), "STRONG_TREND"),
    ((1.2, 35, 0.2, 50, False), "WEAK_TREND"),
    ((1.0, 21, 0.2, 50, False), "TRANSITION"),
    ((float("nan"), 25, 0.2, 50, False), "TRANSITION"),
])
def test_raw_regime(args, exp):
    assert ta.raw_regime(*args) == exp


def test_regime_hysteresis_and_safety():
    t = ta.RegimeTracker()
    assert t.update("RANGE") == "TRANSITION"        # 1 reading: not yet
    assert t.update("RANGE") == "RANGE"             # 2 readings: confirmed
    assert t.update("WEAK_TREND") == "RANGE"
    assert t.update("RANGE") == "RANGE"             # flip-flop resets the counter
    assert t.update("WEAK_TREND") == "RANGE"
    assert t.update("NEWS_SHOCK") == "NEWS_SHOCK"   # safety regime: immediate
    assert len(t.changes) == 2


# ---------------------------------------------------------------- structure

def test_swing_confirmed_only_after_n_bars():
    closes = [100, 101, 102, 103, 110, 104, 103, 102, 101, 100]
    s = ta.analyse_structure(frame(closes), n_swing=3)
    hi = [x for x in s.swings_high if x[1] == 4]
    assert hi and hi[0][0] == 7                     # pivot at 4, confirmed at 4 + 3
    s2 = ta.analyse_structure(frame(closes[:7]), n_swing=3)
    assert not [x for x in s2.swings_high if x[1] == 4]


def test_bos_then_choch():
    flat = [100 + (i % 2) * 0.3 for i in range(30)]           # warm-up for ATR
    up = [101, 103, 106, 104, 102, 101, 103, 108, 112, 115]   # swing high 106, then break above it
    down = [113, 110, 106, 100, 95, 90]                       # break below the last swing low
    s = ta.analyse_structure(frame(flat + up + down, spread=0.3))
    kinds = [(e["type"], e["dir"]) for e in s.events]
    assert ("BOS", 1) in kinds
    i_bull = next(e["i"] for e in s.events if e["dir"] == 1 and e["level"] > 105)
    after = [e for e in s.events if e["i"] > i_bull]
    assert after and after[0]["type"] == "CHOCH" and after[0]["dir"] == -1


def test_fvg_open_then_mitigated_then_invalid():
    flat = [100 + (i % 2) * 0.2 for i in range(30)]
    df = frame(flat + [100.2, 104, 108, 109, 110], spread=0.2)
    s = ta.analyse_structure(df)
    bull = [g for g in s.fvgs if g["dir"] == 1]
    assert bull and all(g["state"] == "OPEN" for g in bull)
    g = bull[0]
    df2 = frame(flat + [100.2, 104, 108, 109, 110, 107, (g["top"] + g["bottom"]) / 2 + 0.3], spread=0.2)
    g2 = [x for x in ta.analyse_structure(df2).fvgs if x["i"] == g["i"]][0]
    assert g2["state"] == "MITIGATED"
    df3 = frame(flat + [100.2, 104, 108, 109, 110, 107, g["bottom"] - 2], spread=0.2)
    g3 = [x for x in ta.analyse_structure(df3).fvgs if x["i"] == g["i"]][0]
    assert g3["state"] == "INVALID"


def test_order_block_and_breaker():
    flat = [100 + (i % 2) * 0.3 for i in range(30)]
    leg = [101, 103, 105, 103, 101.5, 101, 104, 107, 110]     # 101 = last bearish candle, then impulse up
    s = ta.analyse_structure(frame(flat + leg, spread=0.3))
    obs = [o for o in s.order_blocks if o["dir"] == 1]
    assert obs and obs[0]["state"] == "OPEN"
    src = obs[0]["src"]
    s2 = ta.analyse_structure(frame(flat + leg + [106, 102, 97], spread=0.3))
    o2 = [o for o in s2.order_blocks if o["src"] == src][0]
    assert o2["state"] == "BREAKER" and o2["dir"] == -1


def test_sweep_wick_beyond_close_inside():
    flat = [100 + (i % 2) * 0.3 for i in range(30)]
    closes = flat + [101, 103, 106, 104, 102, 101, 102, 103]
    df = frame(closes, spread=0.3)
    df.iloc[-1, df.columns.get_loc("high")] = 108                 # wick above swing 106, close 103
    s = ta.analyse_structure(df)
    assert s.sweeps and s.sweeps[-1]["dir"] == -1 and s.sweeps[-1]["i"] == len(df) - 1


def test_no_lookahead_structure():
    """Every event found on the full series must be identical when the series is cut right after it."""
    df = walk(800, seed=7)
    full = ta.analyse_structure(df)
    assert len(full.events) > 5
    for e in full.events[::3]:
        part = ta.analyse_structure(df.iloc[: e["i"] + 1])
        assert part.events[-1] == e
    for sw in full.swings_high[::10]:
        part = ta.analyse_structure(df.iloc[: sw[0] + 1])
        assert part.swings_high[-1] == sw


def test_no_lookahead_indicators():
    df = walk(600, seed=9)
    k = 400
    for f in (lambda d: ta.atr(d), lambda d: ta.adx(d).iloc[:, 0], lambda d: ta.rsi(d["close"]),
              lambda d: ta.pct_rank(ta.bb_width(d["close"]))):
        a, b = f(df).iloc[:k], f(df.iloc[:k])
        pd.testing.assert_series_equal(a, b, check_names=False)


def test_equal_levels():
    assert ta.equal_levels([100, 100.4, 105], 0.5) == [(100, 100.4)]


# ---------------------------------------------------------------- levels

def test_levels_sessions_utc():
    idx = pd.date_range("2026-01-05 00:00", "2026-01-07 23:00", freq="1h", tz="UTC")   # Mon..Wed
    v = np.arange(len(idx), dtype=float)
    df = pd.DataFrame({"open": v, "high": v + 1, "low": v - 1, "close": v}, index=idx)
    now = pd.Timestamp("2026-01-07 13:30", tz="UTC")
    lv = ta.levels(df, now)
    tue = df.loc["2026-01-06"]
    assert lv["PDH"] == tue["high"].max() and lv["PDL"] == tue["low"].min()
    assert lv["DAY_OPEN"] == df.loc["2026-01-07 00:00", "open"]
    assert lv["WEEK_OPEN"] == df.loc["2026-01-05 00:00", "open"]
    wed = df.loc["2026-01-07"]
    assert lv["ASIA_HIGH"] == wed[wed.index.hour < 7]["high"].max()
    assert lv["NY_HIGH"] == df.loc["2026-01-07 13:00", "high"]          # only bars opened before now
    assert "PWH" not in lv                                               # no previous week in the data


# ---------------------------------------------------------------- multi-timeframe
from xai import mtf  # noqa: E402


def _trend(n, step, seed):
    r = np.random.default_rng(seed)
    return frame(2000 + np.cumsum(step + r.normal(0, 1, n)), spread=0.8)


def test_mtf_all_up_aligned():
    fr = {tf: _trend(400, 1.0, i) for i, tf in enumerate(mtf.TFS)}
    s = mtf.summarise(fr)
    assert s.bias == 1 and s.score > 0.6 and s.alignment > 0.6 and not s.missing
    assert not [c for c in s.conflicts if "bias" in c]


def test_mtf_conflict_reported():
    fr = {tf: _trend(400, 1.0, i) for i, tf in enumerate(mtf.TFS)}
    fr["M15"] = _trend(400, -1.0, 99)
    s = mtf.summarise(fr)
    assert "M15 contro il bias D1/H4" in s.conflicts


def test_mtf_missing_tf_lowers_alignment():
    fr = {tf: _trend(400, 1.0, i) for i, tf in enumerate(mtf.TFS)}
    full = mtf.summarise(fr).alignment
    del fr["H1"]
    fr["M5"] = fr["M5"].iloc[:50]
    s = mtf.summarise(fr)
    assert s.missing == ["H1", "M5"] and s.alignment < full


def test_resample_drops_incomplete_bar():
    idx = pd.date_range("2026-01-05 00:00", periods=150, freq="1min", tz="UTC")
    v = np.arange(150, dtype=float)
    m1 = pd.DataFrame({"open": v, "high": v + 1, "low": v - 1, "close": v}, index=idx)
    h1 = mtf.resample(m1, "H1")
    assert len(h1) == 2 and h1["high"].iloc[0] == 60 and h1["close"].iloc[1] == 119
