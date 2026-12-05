"""Le entrate intraday dal vivo (intraday.live, solo le ultime barre come nel Brain) = quelle del laboratorio
(intraday.signals su tutta la storia, con filtro trend D1+H4)."""
import numpy as np
import pandas as pd
import pytest

from xai import intraday as ID


def synth(days=420, seed=3):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2024-01-01", periods=days * 96, freq="15min", tz="UTC")
    idx = idx[idx.dayofweek < 5]
    drift = np.sin(np.arange(len(idx)) / 6000.0) * 0.00012               # alternating up and down trends
    ret = drift + rng.normal(0, 0.0012, len(idx))
    c = 2000 * np.exp(np.cumsum(ret))
    o = np.r_[c[0], c[:-1]]
    w = np.abs(rng.normal(0, 0.0008, len(idx))) * c
    return pd.DataFrame({"open": o, "high": np.maximum(o, c) + w, "low": np.minimum(o, c) - w, "close": c}, index=idx)


@pytest.fixture(scope="module")
def lab():
    g = synth()
    x = ID.htf_context(g, ID.m15_context(g))
    sig, sl_l, sl_s = ID.signals(g, x)
    return g, x, sig, sl_l, sl_s


def lab_at(lab, i):
    g, x, sig, sl_l, sl_s = lab
    d1, h4 = x["d1"].iloc[i], x["h4"].iloc[i]
    out = []
    for r in ID.LIVE_RULES:
        d = sig[r][i]
        if d != 0 and d == d1 and d == h4:
            sd = float(ID.stop_distance(d, sl_l[i:i + 1], sl_s[i:i + 1], x["atr"].iloc[i])[0])
            out.append((r, int(d), round(sd, 6)))
    return out


def live_at(lab, i):
    g, x = lab[0], lab[1]
    m15 = g.iloc[max(0, i - 699):i + 1]
    h1 = g.iloc[:i + 1].resample("1h").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    if (h1.index[-1] + pd.Timedelta(hours=1)) > g.index[i] + pd.Timedelta(minutes=15):
        h1 = h1.iloc[:-1]                                                   # the forming H1 bar is not closed
    d1 = int(x["d1"].iloc[i])
    return [(s["family"], s["direction"], round(s["stop_dist"], 6)) for s in ID.live(m15, h1.tail(700), d1, ID.LIVE_RULES)]


def test_live_equals_lab_on_every_signal_and_random_bars(lab):
    g, x, sig = lab[0], lab[1], lab[2]
    start = 260 * 96
    fired = [i for i in range(start, len(g)) if any(sig[r][i] != 0 for r in ID.LIVE_RULES) and x["d1"].iloc[i] != 0]
    rng = np.random.default_rng(1)
    sample = sorted(set(fired[::7] + list(rng.integers(start, len(g), 150))))
    n_lab = 0
    for i in sample:
        a, b = lab_at(lab, i), live_at(lab, i)
        n_lab += len(a)
        assert [r[:2] for r in a] == [r[:2] for r in b], (g.index[i], a, b)
        for ra, rb in zip(a, b):
            assert abs(ra[2] - rb[2]) < 1e-3 * max(1.0, ra[2]), (g.index[i], ra, rb)
    assert n_lab >= 20                                   # the comparison really contains entries


def test_live_needs_trend_agreement(lab):
    g = lab[0]
    i = len(g) - 1
    h1 = g.resample("1h").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    assert ID.live(g.tail(700), h1.tail(700), 0, ID.LIVE_RULES) == []         # no daily trend -> no entry
    assert ID.live(g.tail(50), h1.tail(700), 1, ID.LIVE_RULES) == []          # too few bars -> no entry


def test_ny_orb_window_and_asia_window():
    """NY_ORB only 10:00-12:00 New York, ASIA_BREAK only 07:00-10:00 London (daylight saving included)."""
    g = synth(days=30, seed=5)
    x = ID.m15_context(g)
    sig = ID.signals(g, x)[0]
    ny = g.index.tz_convert("America/New_York")
    lo = g.index.tz_convert("Europe/London")
    nyh = ny.hour + ny.minute / 60
    assert ((sig["NY_ORB"] != 0) <= ((nyh >= 10) & (nyh < 12))).all()
    assert ((sig["ASIA_BREAK"] != 0) <= ((lo.hour >= 7) & (lo.hour < 10))).all()
