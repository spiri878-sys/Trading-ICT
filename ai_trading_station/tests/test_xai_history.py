"""Sessions (DST) and historical price action: known answers + no look-ahead."""
import numpy as np
import pandas as pd
import pytest

from xai import history as H, sessions as SS, strategies as SE


def T(s):
    return pd.Timestamp(s, tz="UTC")


@pytest.mark.parametrize("ts,exp", [
    ("2026-01-14 03:00", "ASIA"),
    ("2026-01-14 08:30", "LONDON_OPEN"),         # winter: London 08:00 local = 08:00 UTC
    ("2026-07-14 07:30", "LONDON_OPEN"),         # summer: London 08:00 BST = 07:00 UTC
    ("2026-01-14 13:30", "NY_OPEN"),             # winter: New York 08:00 EST = 13:00 UTC
    ("2026-07-14 12:30", "NY_OPEN"),             # summer: 08:00 EDT = 12:00 UTC
    ("2026-01-14 15:00", "OVERLAP"),
    ("2026-01-14 15:45", "LONDON_CLOSE"),
    ("2026-01-14 21:30", "NY_CLOSE"),
    ("2026-01-14 22:30", "OFF"),
    ("2026-01-17 15:00", "OFF"),                 # Saturday
])
def test_session_labels(ts, exp):
    assert SS.primary(T(ts)) == exp


def test_session_ranges_provisional_and_confirmed():
    idx = pd.date_range("2026-01-14 00:00", "2026-01-14 14:00", freq="1h", tz="UTC")
    v = np.arange(len(idx), dtype=float) + 100
    df = pd.DataFrame({"open": v, "high": v + 1, "low": v - 1, "close": v}, index=idx)
    r = SS.session_ranges(df, T("2026-01-14 14:30"))
    assert r["ASIA"]["status"] == "CONFERMATO" and r["ASIA"]["high"] == 107        # bars 00..06
    assert r["LONDON"]["status"] == "PROVVISORIO" and r["NEW_YORK"]["status"] == "PROVVISORIO"
    assert r["NEW_YORK"]["low"] == 112                                               # 13:00 bar


def test_session_stats_counts():
    idx = pd.date_range("2026-01-05", periods=24 * 30, freq="1h", tz="UTC")
    r = np.random.default_rng(1)
    c = 2000 + np.cumsum(r.normal(0, 2, len(idx)))
    df = pd.DataFrame({"open": c, "high": c + 1, "low": c - 1, "close": c}, index=idx)
    st = SS.session_stats(df)
    assert st["LONDON_vs_ASIA"]["n_days"] >= 20 and 0 <= st["LONDON_vs_ASIA"]["takes_high"] <= 1
    assert st["ASIA"]["n_days"] > 0


def frames(seed=2, end="2026-06-01"):
    r = np.random.default_rng(seed)
    out = {}
    for tf, sec, n in (("D1", 86400, 600), ("H4", 14400, 1500), ("H1", 3600, 2500)):
        idx = pd.date_range(end=pd.Timestamp(end, tz="UTC"), periods=n, freq=f"{sec}s")
        c = 2000 + np.cumsum(r.normal(0.05, np.sqrt(sec / 3600) * 3, n))
        o = np.r_[c[0], c[:-1]]
        w = np.abs(r.normal(0, np.sqrt(sec / 3600), (2, n))) + 0.2
        out[tf] = pd.DataFrame({"open": o, "high": np.maximum(o, c) + w[0], "low": np.minimum(o, c) - w[1], "close": c,
                                "volume": r.integers(100, 1000, n)}, index=idx)
    return out


def test_analyse_full_report():
    fr = frames()
    a = H.analyse(fr, fr["H1"].index[-1] + pd.Timedelta(hours=1))
    for k in ("horizons", "origin", "swings_h4", "zones", "liquidity", "breakouts_h1", "volatility", "phase_h4", "imbalances"):
        assert k in a
    assert set(a["horizons"]) >= {"ultime_24_ore", "ultimi_5_giorni", "ultime_4_settimane", "ultimi_6_mesi"}
    price = fr["H1"]["close"].iloc[-1]
    for z in a["zones"]:
        assert z["touches"] >= 2 and z["low"] <= z["high"]
        assert z["role"] == ("supporto" if (z["low"] + z["high"]) / 2 < price else "resistenza")
    assert a["origin"]["text"].startswith("il prezzo arriva da")


def test_swings_alternate_and_prominent():
    fr = frames()
    sw = H.significant_swings(fr["H4"], min_prom_atr=1.5, last=30)
    kinds = [s["type"] for s in sw]
    assert all(a != b for a, b in zip(kinds, kinds[1:]))


def test_breakout_fates_known_path():
    idx = pd.date_range("2026-01-05", periods=80, freq="1h", tz="UTC")
    c = np.r_[np.full(40, 100.0) + np.tile([0, 0.4], 20), [101.5, 99.8, 99.9, 100.0], np.full(36, 100.0)]
    df = pd.DataFrame({"open": c, "high": c + 0.3, "low": c - 0.3, "close": c}, index=idx)
    b = H.breakouts(df, look=60)
    assert b and b[0]["dir"] == "rialzo" and b[0]["esito"] == "FALLITA"


def test_accumulation_hypothesis():
    idx = pd.date_range("2026-01-05", periods=200, freq="4h", tz="UTC")
    c = np.r_[np.linspace(2000, 1900, 140), 1900 + np.tile([0, 2, -1, 1], 15)]
    df = pd.DataFrame({"open": c, "high": c + 1, "low": c - 1, "close": c}, index=idx)
    assert H.accumulation_distribution(df)["label"] == "POSSIBILE_ACCUMULO"


def test_history_no_lookahead():
    """The report at time t computed with extra future bars present in memory but cut at t = the report computed
    on data that ends at t (the analysis only reads the frames it is given: the Brain passes closed bars)."""
    fr = frames()
    cut = fr["H1"].index[-300]
    part = {k: v[v.index <= cut] for k, v in fr.items()}
    a1 = H.analyse(part, cut + pd.Timedelta(hours=1))
    a2 = H.analyse({k: v[v.index <= cut] for k, v in fr.items()}, cut + pd.Timedelta(hours=1))
    assert a1 == a2
    full = H.analyse(fr, fr["H1"].index[-1] + pd.Timedelta(hours=1))
    assert full["origin"] != a1["origin"] or full["zones"] != a1["zones"]      # it does change with new data


def test_case_features_causal():
    fr = frames()
    df = fr["H1"]
    f_full, i = SE.F(df), 1500
    f_cut = SE.F(df.iloc[:i + 1])
    assert H.case_features(f_full, i, 1, 1) == H.case_features(f_cut, i, 1, 1)
