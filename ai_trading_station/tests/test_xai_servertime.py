"""A1 (server time -> UTC), A2 (MT5 session), one time convention for Brain, memory and laboratory."""
import sys

import numpy as np
import pandas as pd
import pytest

import fake_mt5
from xai import brain as B, datafeed as D, memory as M, servertime as ST


def srv(s):
    return int(pd.Timestamp(s).timestamp())        # a server wall-clock time written as if it were UTC


@pytest.mark.parametrize("rule,server_wall,utc", [
    ("NY_CLOSE", "2026-01-14 10:00", "2026-01-14 08:00"),     # winter: GMT+2
    ("NY_CLOSE", "2026-07-14 10:00", "2026-07-14 07:00"),     # summer: GMT+3
    ("NY_CLOSE", "2026-03-10 10:00", "2026-03-10 07:00"),     # US already on DST, EU not yet: still GMT+3
    ("EU_DST", "2026-03-10 10:00", "2026-03-10 08:00"),       # EU rule: still GMT+2 that week
    ("EU_DST", "2026-07-14 10:00", "2026-07-14 07:00"),
    ("FIXED:+7200", "2026-07-14 10:00", "2026-07-14 08:00"),
])
def test_to_utc_known_values(rule, server_wall, utc):
    c = ST.ServerClock(rule)
    assert c.to_utc([srv(server_wall)])[0] == pd.Timestamp(utc, tz="UTC")
    assert c.server_secs(pd.Timestamp(utc, tz="UTC")) == srv(server_wall)


def test_new_york_close_is_server_midnight_all_year():
    c = ST.ServerClock("NY_CLOSE")
    for d in ("2026-01-14", "2026-07-14", "2026-03-10", "2026-11-03"):
        ny17 = pd.Timestamp(f"{d} 17:00", tz="America/New_York").tz_convert("UTC")
        assert pd.Timestamp(c.server_secs(ny17), unit="s").strftime("%H:%M") == "00:00"


@pytest.mark.parametrize("rule,expected", [("NY_CLOSE", "NY_CLOSE"), ("EU_DST", "EU_DST"), ("FIXED:+7200", "FIXED")])
def test_infer_rule_from_history(rule, expected):
    m = fake_mt5.make(rule, start="2025-01-01", end="2026-12-04")
    h1 = m._base["srv"].to_numpy()
    assert ST.infer_rule(h1)["rule"] == expected


def test_live_check():
    c = ST.ServerClock("NY_CLOSE")
    now = pd.Timestamp("2026-07-14 12:00", tz="UTC")
    good = c.server_secs(now) - 3
    assert ST.live_check(c, good, now.timestamp())["status"] == "OK"
    assert ST.live_check(c, good - 3600, now.timestamp())["status"] == "MISMATCH"          # server really GMT+2
    assert ST.live_check(c, good - 3 * 86400, now.timestamp())["status"] == "UNVERIFIABLE"  # weekend, old tick


@pytest.fixture
def mt5(monkeypatch):
    def install(**kw):
        mod = fake_mt5.make(start="2026-09-01", end="2026-12-04", **kw)
        monkeypatch.setitem(sys.modules, "MetaTrader5", mod)
        monkeypatch.setattr(B.time, "time", lambda: mod._now.timestamp())
        return mod
    return install


def test_mt5_bars_utc_and_server_time_kept(mt5):
    mod = mt5()
    with D.mt5_session("XAUUSD"):
        h1 = D.mt5_bars("XAUUSD", "H1", 500)
    assert str(h1.index.tz) == "UTC" and "time_server" in h1 and "spread" in h1
    ref = mod._base.resample("1h").agg({"close": "last"}).dropna()
    assert h1.index[-1] in ref.index                                   # same instants as the UTC source
    assert (h1["time_server"].to_numpy() - h1.index.as_unit("s").asi8 >= 7200).all()   # server is ahead of UTC
    assert mod._state["shutdown_calls"] == 1


def test_mt5_session_errors_and_always_shutdown(mt5):
    mod = mt5(init_ok=False)
    with pytest.raises(RuntimeError, match="initialize fallito"):
        with D.mt5_session("XAUUSD"):
            pass
    mod = mt5()
    with pytest.raises(RuntimeError, match="non disponibile"):
        with D.mt5_session("GOLDX"):
            pass
    assert mod._state["shutdown_calls"] == 1
    with pytest.raises(ZeroDivisionError):
        with D.mt5_session("XAUUSD"):
            1 / 0
    assert mod._state["shutdown_calls"] == 2


def test_brain_source_same_convention_as_lab_and_memory(mt5, tmp_path):
    mt5()
    with D.mt5_session("XAUUSD"):                                     # what the laboratory / memory read
        lab = {tf: D.mt5_bars("XAUUSD", tf, 300) for tf in ("M15", "H1", "D1")}
    src = B.MT5Source("XAUUSD", "NY_CLOSE")                           # what the Brain reads live
    for tf, b in lab.items():
        a = src.bars(tf, 300)
        assert (a.index == b.index).all() and np.allclose(a["close"], b["close"])
    d1 = src.bars("D1", 50)
    assert set(d1.index.tz_convert("America/New_York").hour) == {17}     # daily bar = New York 17:00, all seasons
    q = src.quote()
    assert q["clock"]["status"] == "OK" and q["spread_pts"] == 25
    t = src.ticks(600)
    assert str(t.index.tz) == "UTC" and abs((t.index[0] - (pd.Timestamp(B.time.time(), unit="s", tz="UTC")
                                                         - pd.Timedelta(seconds=600))).total_seconds()) < 2
    fb = src.forming("M15")
    assert fb["time"] > int(src.bars("M15", 1).index[-1].timestamp())


def test_wrong_server_rule_blocks(mt5):
    mt5(tick_rule="FIXED:+7200")                 # broker really GMT+2, configured GMT+3
    src = B.MT5Source("XAUUSD", "FIXED:+10800")
    with pytest.raises(RuntimeError, match="SERVER_CLOCK_MISMATCH"):
        src.quote()


def test_build_memory_broker_path(mt5, tmp_path, monkeypatch):
    mod = mt5()
    sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1] / "scripts"))
    import build_memory
    monkeypatch.setattr(build_memory, "report", lambda con, out: None)
    db = tmp_path / "m.db"
    build_memory.main(["--db", str(db), "--mt5", "XAUUSD", "--tf", "H1", "--bars", "2000"])
    con = M.connect(db)
    s = M.summary(con)[0]
    assert s["source"] == "BROKER_MT5" and s["cases"] > 0 and "UTC" in s["provenance"]
    src = B.MT5Source("XAUUSD")
    h1 = src.bars("H1", 2000)
    assert s["last_t"] == int(h1.index[-2].timestamp())                  # memory times = Brain times (UTC)
    assert mod._state["shutdown_calls"] >= 1


def test_driver_is_causal_on_setup_bars():
    """A4: an H1 driver close becomes visible to an M15 setup bar only after that H1 bar has closed."""
    import pandas as pd
    from xai.brain import _driver_on
    idx = pd.date_range("2026-01-05 10:00", periods=8, freq="15min", tz="UTC")
    df = pd.DataFrame({"close": range(8)}, index=idx)
    h1 = pd.Series([100.0, 101.0], index=pd.DatetimeIndex(["2026-01-05 09:00", "2026-01-05 10:00"], tz="UTC"))
    d = _driver_on(df, h1.set_axis(h1.index + pd.Timedelta(hours=1)))
    assert list(d.iloc[:3]) == [100.0] * 3          # 10:00-10:30 bars (close <= 10:45): only the 09:00 bar is known
    assert d.iloc[3] == 101.0                        # the 10:45 bar closes at 11:00, when H1 10:00 has closed
