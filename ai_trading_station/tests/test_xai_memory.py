"""Real-time observation, market memory, analogs, context and their Brain integration."""
import json

import numpy as np
import pandas as pd
import pytest

from xai import analogs as A, context as CX, history as H, lab, live as LV, memory as M, sessions as SS, \
    strategies as SE


def series(n=6000, seed=4, freq="1h"):
    r = np.random.default_rng(seed)
    idx = pd.date_range("2024-01-01", periods=n, freq=freq, tz="UTC")
    c = 2000 + np.cumsum(r.normal(0.02, 3, n))
    o = np.r_[c[0], c[:-1]]
    w = np.abs(r.normal(0, 1.5, (2, n))) + 0.2
    return pd.DataFrame({"open": o, "high": np.maximum(o, c) + w[0], "low": np.minimum(o, c) - w[1], "close": c},
                        index=idx)


# ------------------------------------------------------------------ live (real-time observation)
def T(s):
    return pd.Timestamp(s, tz="UTC")


def closed(closes, start="2026-03-02 10:00"):
    idx = pd.date_range(start, periods=len(closes), freq="1min", tz="UTC")
    c = np.array(closes, float)
    return pd.DataFrame({"open": c, "high": c + 0.1, "low": c - 0.1, "close": c}, index=idx)


def test_level_break_in_progress_vs_confirmed():
    df = closed([99, 99.5, 99.6, 99.7])
    assert LV.level_state("R", 100, df, 100.3)["state"] == "ROTTURA_IN_CORSO"            # live only
    df2 = closed([99, 99.5, 99.6, 100.4])
    s = LV.level_state("R", 100, df2, 100.5)
    assert s["state"] == "ROTTURA_CONFERMATA" and s["status"] == "CONFERMATO"
    df3 = closed([101, 101, 99.5, 100.4])                                                  # back above after a dip
    assert LV.level_state("S", 100, df3, 100.5)["state"] == "RECLAIM_CONFERMATO"


def test_sweep_confirmed():
    df = closed([99, 99.5, 99.6, 99.7])
    df.iloc[-1, df.columns.get_loc("high")] = 100.6
    assert LV.level_state("R", 100, df, 99.7)["state"] == "SWEEP_CONFERMATO"


def test_tick_stats_and_forming():
    now = T("2026-03-02 10:30")
    idx = pd.date_range(now - pd.Timedelta(seconds=899), now, freq="1s")
    bid = 2000 + np.r_[np.zeros(840), np.linspace(0, 3, 60)]
    t = pd.DataFrame({"bid": bid, "ask": bid + 0.25}, index=idx)
    s = LV.tick_stats(t, now)
    assert s["available"] and s["ticks_per_min"] == 61 and s["speed_usd_per_min"] == pytest.approx(3, abs=0.1)
    assert s["spread_now"] == pytest.approx(0.25)
    fb = LV.forming_bar({"time": int((now - pd.Timedelta(seconds=30)).timestamp()), "open": 1, "high": 2,
                         "low": 0.5, "close": 1.8}, 60, now)
    assert fb["status"] == "IN_CORSO" and fb["elapsed_pct"] == 50 and fb["direction"] == "rialzo"


def test_observe_is_informative_only():
    df = closed(list(np.linspace(99, 101, 30)))
    o = LV.observe(df, None, None, {"R": 100.5, "BAD": float("nan")}, df.index[-1] + pd.Timedelta(minutes=1))
    assert "action" not in o and o["rule"].startswith("solo osservazione")
    assert [x["name"] for x in o["levels"]] == ["R"]


# ------------------------------------------------------------------ memory
def test_memory_incremental_equals_full_build():
    df = series(4000)
    a = M.connect(":memory:")
    M.update(a, df, "COMEX_FUTURES", "X", "H1")
    b = M.connect(":memory:")
    for e in (2500, 2501, 3100, 4000):
        M.update(b, df.iloc[:e], "COMEX_FUTURES", "X", "H1")
    ca, cb = M.cases(a, "COMEX_FUTURES", "X", "H1"), M.cases(b, "COMEX_FUTURES", "X", "H1")
    assert len(ca) > 50 and list(ca["id"]) == list(cb["id"])
    assert np.allclose(ca["r"], cb["r"]) and np.allclose(ca["adx"], cb["adx"])
    again = M.update(b, df, "COMEX_FUTURES", "X", "H1")                     # nothing new: nothing added
    assert again["cases"] == 0 and len(M.cases(b, "COMEX_FUTURES", "X", "H1")) == len(cb)


def test_memory_outcome_equals_lab_simulation():
    df = series(3000)
    con = M.connect(":memory:")
    M.update(con, df, "COMEX_FUTURES", "X", "H1")
    c = M.cases(con, "COMEX_FUTURES", "X", "H1").iloc[10]
    f = SE.F(df)
    i = int(np.searchsorted(df.index.as_unit("s").asi8, c["t"]))
    res = lab.simulate(f, i, int(c["dir"]), c["sl"], c["tp"])
    assert res[5] == pytest.approx(c["r"]) and int(df.index[res[1]].timestamp()) == c["exit_t"]


def test_memory_no_overlap_per_family_and_sources_separate():
    df = series(3000)
    con = M.connect(":memory:")
    M.update(con, df, "COMEX_FUTURES", "X", "H1")
    c = M.cases(con, "COMEX_FUTURES", "X", "H1")
    for fam, g in c.groupby("family"):
        assert (g["t"].to_numpy()[1:] > g["exit_t"].to_numpy()[:-1]).all(), fam
    assert M.cases(con, "BROKER_MT5", "X", "H1").empty                       # never mixed
    with pytest.raises(ValueError):
        M.update(con, df, "YAHOO_SPOT", "X", "H1")


def test_memory_asof_hides_future_outcomes():
    df = series(3000)
    con = M.connect(":memory:")
    M.update(con, df, "COMEX_FUTURES", "X", "H1")
    cut = int(df.index[2000].timestamp())
    c = M.cases(con, "COMEX_FUTURES", "X", "H1", before=cut)
    assert len(c) > 0 and (c["exit_t"] < cut).all()


def test_memory_events_stored_once(tmp_path):
    df = series(2500)
    p = tmp_path / "m.db"
    con = M.connect(p)
    M.update(con, df.iloc[:2000], "BROKER_MT5", "XAUUSD", "M15")
    M.update(con, df, "BROKER_MT5", "XAUUSD", "M15")
    con.close()
    con = M.connect(p)                                                        # persistent on disk
    ev = M.events(con, "BROKER_MT5", "XAUUSD", "M15", 0)
    keys = [(e["t"], e["kind"], e["dir"], e["level"]) for e in ev]
    assert len(keys) == len(set(keys)) and {"SWING_HIGH", "SWING_LOW", "BOS"} <= {e["kind"] for e in ev}
    assert M.summary(con)[0]["source"] == "BROKER_MT5"


# ------------------------------------------------------------------ analogs
def test_stats_known_values():
    r = np.array([2.0, -1, -1, 2, -1, 2, -1, -1] * 5)
    s = A.stats(r)
    assert s["n"] == 40 and s["wins"] == 15 and s["expectancy_r"] == pytest.approx(r.mean(), abs=1e-3)
    assert s["profit_factor"] == pytest.approx(30 / 25, abs=0.01)
    assert s["max_dd_r"] == pytest.approx(2.0)            # equity 2,1,0,2,1,3,2,1,3...: worst fall 2 R
    assert s["reliability"] in ("NON_SIGNIFICATIVO", "INDICATIVO")
    assert A.stats(np.array([1.0, -1]))["reliability"] == "INSUFFICIENTE"
    assert A.stats(np.ones(40))["reliability"] == "INDICATIVO"


def test_compare_visual_vs_comparable_and_no_probability():
    df = series(5000)
    con = M.connect(":memory:")
    M.update(con, df, "COMEX_FUTURES", "X", "H1")
    c = M.cases(con, "COMEX_FUTURES", "X", "H1")
    row = c.iloc[-1]
    cur = {k: row[k] for k in M.FEATS} | {"family": row["family"], "dir": int(row["dir"]), "session": row["session"],
                                          "regime": row["regime"], "htf_align": int(row["htf_align"]),
                                          "trend_align": int(row["trend_align"])}
    out = A.compare(con, "COMEX_FUTURES", "X", "H1", cur, int(row["t"]))
    assert out["visual"]["n"] >= out["comparable"]["n"]
    assert "probabil" not in json.dumps(out["visual"]) and "non probabilità" in out["note"]
    assert int(row["t"]) not in [pd.Timestamp(e["t"]).timestamp() for e in out["comparable"].get("examples", [])]


# ------------------------------------------------------------------ context
def test_context_answers_all_questions():
    fr = {"H1": series(2500), "D1": series(600, freq="1D"), "H4": series(1500, freq="4h")}
    end = fr["H1"].index[-1]
    fr = {k: v[v.index <= end] for k, v in fr.items()}
    a = H.analyse(fr, end + pd.Timedelta(hours=1))
    prop = {"action": "BUY", "family": "BREAKOUT", "score": 70, "rr": 2, "sl": 1990, "invalidation": "chiusura sotto"}
    c = CX.build(a, {"bias": 1, "alignment": 0.6, "conflicts": []}, prop, None, None, {"phase": "NONE"}, "LONDON",
                 SS.session_stats(fr["H1"]))
    assert len(c["questions"]) == 11 and all(v for v in c["questions"].values())
    assert c["explanation"].startswith("Propongo BUY") and "1990.00" in c["questions"]["11_invalidazione"]


# ------------------------------------------------------------------ "confronto con il passato" panel data
def test_forward_move_known_and_no_percentages_below_30():
    df = series(3000)
    con = M.connect(":memory:")
    M.update(con, df, "COMEX_FUTURES", "X", "H1")
    c = M.cases(con, "COMEX_FUTURES", "X", "H1")
    f = SE.F(df)
    row = c.iloc[5]
    i = int(np.searchsorted(df.index.as_unit("s").asi8, row["t"]))
    assert row["fwd_atr"] == pytest.approx((f.c[i + M.FWD_BARS] - f.c[i]) / f.atr[i])
    assert row["risk_atr"] == pytest.approx(abs(row["entry"] - row["sl"]) / f.atr[i])
    small = A.forward(c.iloc[:10], 1)
    assert small["n"] == 10 and small["up"] + small["down"] <= 10 and "up_pct" not in small
    assert small["reliability"] == "INSUFFICIENTE"
    big = A.forward(c.iloc[:60], 1)
    assert big["up_pct"] + big["down_pct"] <= 100
    assert A.stats(c["r"].to_numpy()[:10])["win_rate_hist"] is None


def test_forward_hidden_until_known():
    df = series(3000)
    con = M.connect(":memory:")
    M.update(con, df, "COMEX_FUTURES", "X", "H1")
    c = M.cases(con, "COMEX_FUTURES", "X", "H1")
    now = int(c["fwd_t"].iloc[20])
    assert A.forward(c, 1, now)["n"] == int((c["fwd_t"] < now).sum())


def test_compare_similarity_sessions_timeframes():
    df = series(5000)
    con = M.connect(":memory:")
    M.update(con, df, "BROKER_MT5", "XAUUSD", "H1")
    M.update(con, df.resample("4h").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna(),
             "BROKER_MT5", "XAUUSD", "H4")
    c = M.cases(con, "BROKER_MT5", "XAUUSD", "H1")
    row = c.iloc[-1]
    cur = {k: row[k] for k in M.FEATS} | {"family": row["family"], "dir": int(row["dir"]), "session": row["session"],
                                          "regime": row["regime"], "htf_align": int(row["htf_align"]),
                                          "trend_align": int(row["trend_align"])}
    out = A.compare(con, "BROKER_MT5", "XAUUSD", "H1", cur, int(row["t"]) + 3600)
    assert set(out["by_timeframe"]) == {"H1", "H4"} and out["archive"]["tf"] == "H1"
    assert sum(v["n"] for v in out["by_session"].values()) == out["visual"]["n"]
    assert "somiglianza %" in out["similarity_method"]
    if out["comparable"]["n"]:
        lo, hi = out["comparable"]["similarity_range_pct"]
        assert 0 <= lo <= hi <= 100


def test_old_memory_file_is_migrated(tmp_path):
    import sqlite3
    p = tmp_path / "old.db"
    con = sqlite3.connect(p)
    con.executescript(M.SCHEMA.replace(", risk_atr REAL, fwd_t INTEGER, fwd_atr REAL", ""))
    con.close()
    con = M.connect(p)
    assert {"risk_atr", "fwd_t", "fwd_atr"} <= {r["name"] for r in con.execute("PRAGMA table_info(cases)")}
    M.update(con, series(2500), "BROKER_MT5", "XAUUSD", "H1")
    assert M.cases(con, "BROKER_MT5", "XAUUSD", "H1")["fwd_atr"].notna().any()
