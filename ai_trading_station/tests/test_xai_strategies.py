"""Strategy engine: causality (no look-ahead) of every family, signal geometry, merge rules, lifecycle."""
import numpy as np
import pandas as pd
import pytest

from xai import strategies as SE


def walk(n=1200, seed=5):
    r = np.random.default_rng(seed)
    c = 2000 + np.cumsum(r.normal(0, 3, n) + np.sin(np.arange(n) / 60) * 0.8)
    o = np.r_[c[0], c[:-1]]
    w = np.abs(r.normal(0, 1.5, (2, n)))
    idx = pd.date_range("2025-01-06", periods=n, freq="1h", tz="UTC")
    df = pd.DataFrame({"open": o, "high": np.maximum(o, c) + w[0], "low": np.minimum(o, c) - w[1], "close": c},
                      index=idx)
    drv = pd.Series(100 + np.cumsum(r.normal(0, 0.1, n)), index=idx)
    return df, drv


@pytest.fixture(scope="module")
def full():
    df, drv = walk()
    return df, drv, SE.F(df, drv)


def test_every_family_fires_or_is_declared_blocked(full):
    df, drv, f = full
    seen = {k: 0 for k in SE.FAMILIES}
    for i in range(210, f.n):
        for name, fam in SE.FAMILIES.items():
            seen[name] += len([s for s in fam.scan(f, i, fam.params) if s])
    blocked = {k for k, v in SE.FAMILIES.items() if "point-in-time" in v.needs}
    assert blocked == {"MACRO_EVENT"} and seen["MACRO_EVENT"] == 0
    silent = [k for k, v in seen.items() if v == 0 and k not in blocked
              and SE.FAMILIES[k].management != "INTRADAY_3R"]       # intraday rules: tests/test_xai_intraday.py
    assert not silent, f"families never firing on 1000 random bars: {silent}"


def test_signal_geometry(full):
    df, drv, f = full
    for i in range(210, f.n):
        for fam in SE.FAMILIES.values():
            for s in fam.scan(f, i, fam.params):
                if s is None:
                    continue
                d = s.direction
                assert (s.entry - s.sl) * d > 0 and (s.tp - s.entry) * d > 0
                assert s.rr >= 1.0 - 1e-9
                assert 0.5 * f.atr[i] < abs(s.entry - s.sl) < 4 * f.atr[i]
                assert s.invalidation and s.reasons


def test_no_lookahead_all_families(full):
    """Signals at bar i computed on the full history == signals computed on history cut at i."""
    df, drv, f = full
    hits = []
    for i in range(300, f.n - 1):
        for name, fam in SE.FAMILIES.items():
            if any(fam.scan(f, i, fam.params)):
                hits.append((i, name))
    rng = np.random.default_rng(0)
    pick = [hits[k] for k in rng.choice(len(hits), size=min(60, len(hits)), replace=False)]
    names = {n for _, n in hits}
    pick += [next(h for h in hits if h[1] == n) for n in names]           # at least one per family
    for i, name in pick:
        fam = SE.FAMILIES[name]
        fc = SE.F(df.iloc[: i + 1], drv.iloc[: i + 1])
        a = [(s.direction, round(s.sl, 6), round(s.tp, 6)) for s in fam.scan(f, i, fam.params) if s]
        b = [(s.direction, round(s.sl, 6), round(s.tp, 6)) for s in fam.scan(fc, i, fam.params) if s]
        assert a == b, (name, i)


def _sig(fam, d, sc, i=500):
    s = SE.Signal(fam, i, d, 100, 100 - d, 100 + 2 * d, "x", ["r"])
    return s


def test_merge_same_direction_confluence(full, monkeypatch):
    df, drv, f = full
    i = 600
    monkeypatch.setitem(SE.FAMILIES, "BREAKOUT", SE.Family("BREAKOUT", lambda f_, i_, p: [_sig("BREAKOUT", 1, 0, i_)], ("*",)))
    monkeypatch.setitem(SE.FAMILIES, "MOMENTUM", SE.Family("MOMENTUM", lambda f_, i_, p: [_sig("MOMENTUM", 1, 0, i_)], ("*",)))
    p = SE.evaluate(f, i, ["BREAKOUT", "MOMENTUM"], SE.EngineConfig(min_score=0), htf_bias=1)
    assert p.action == "BUY" and len(p.signal.confluence) == 1


def test_merge_opposite_is_wait(full, monkeypatch):
    df, drv, f = full
    monkeypatch.setitem(SE.FAMILIES, "BREAKOUT", SE.Family("BREAKOUT", lambda f_, i_, p: [_sig("BREAKOUT", 1, 0, i_)], ("*",)))
    monkeypatch.setitem(SE.FAMILIES, "MOMENTUM", SE.Family("MOMENTUM", lambda f_, i_, p: [_sig("MOMENTUM", -1, 0, i_)], ("*",)))
    p = SE.evaluate(f, 600, ["BREAKOUT", "MOMENTUM"], SE.EngineConfig(min_score=0))
    assert p.action == "WAIT" and "opposti" in p.reasons[0]


def test_score_htf_against_penalised(full):
    df, drv, f = full
    s = _sig("BREAKOUT", 1, 0, 600)
    assert SE.score(s, f, htf_bias=1) - SE.score(s, f, htf_bias=-1) == 35


def test_lifecycle_rules():
    L = SE.Lifecycle("FVG")
    with pytest.raises(ValueError):
        L.promote("DEMO", "r1")                         # no skipping
    with pytest.raises(ValueError):
        L.promote("IMPLEMENTED", "")                    # proof needed
    for st in SE.STAGES[1:9]:
        L.promote(st, f"report-{st}")
    assert L.stage == "DEMO" and L.may_trade_demo and not L.may_trade_real
    with pytest.raises(ValueError):
        L.promote("APPROVED", "demo-8w")                # only the user approves
    L.promote("APPROVED", "demo-8w", by="user")
    assert L.may_trade_real
    L.suspend("drift: expectancy < 50% OOS")
    assert L.stage == "SUSPENDED" and not L.may_trade_demo
    with pytest.raises(ValueError):
        L.promote("APPROVED", "x", by="user")           # back only through DEMO
    L.promote("DEMO", "re-validation")
    assert L.stage == "DEMO"
