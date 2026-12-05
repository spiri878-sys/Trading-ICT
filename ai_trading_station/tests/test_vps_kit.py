"""Kit Fase 2: parti di calcolo verificabili senza MT5 (il kit completo si prova con --simulate)."""
import datetime as dtm
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "vps_kit"))
import fase2_check as K  # noqa: E402
import json  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def test_worst_never_passes_untested_parts():
    assert K.worst([K.PASS, K.PASS]) == K.PASS
    assert K.worst([K.PASS, K.NT]) == K.NT
    assert K.worst([K.PASS, K.WARN]) == K.WARN
    assert K.worst([K.NT, K.FAIL]) == K.FAIL
    assert K.worst([]) == K.NT


def test_us_holidays_known_dates():
    h = K.us_holidays(2026)
    assert dtm.date(2026, 4, 3) in h          # Good Friday 2026
    assert dtm.date(2026, 11, 26) in h        # Thanksgiving 2026
    assert dtm.date(2026, 12, 25) in h


def _bars(idx):
    n = len(idx)
    c = 2600 + np.arange(n) * 0.01
    srv = idx.tz_convert("America/New_York").tz_localize(None).as_unit("s").asi8 + 7 * 3600
    return pd.DataFrame({"open": c, "high": c + 0.5, "low": c - 0.5, "close": c, "tick_volume": 100,
                         "spread": 20, "time_server": srv}, index=idx)


def test_quality_classifies_gaps_and_finds_defects():
    idx = pd.date_range("2026-01-05 00:00", "2026-01-16 21:45", freq="15min", tz="UTC")
    ny = idx.tz_convert("America/New_York")
    keep = ~((ny.weekday == 4) & (ny.hour >= 17)) & ~(ny.weekday == 5) & ~((ny.weekday == 6) & (ny.hour < 18))
    keep &= ~(ny.hour == 17)                                          # daily break 17-18 NY
    idx = idx[keep]
    idx = idx[(idx < pd.Timestamp("2026-01-07 10:00", tz="UTC")) | (idx >= pd.Timestamp("2026-01-07 14:00", tz="UTC"))]
    df = _bars(idx)
    q = K.quality(df, "M15", 0.01)
    assert q["duplicates"] == 0 and q["ohlc_invalid"] == 0
    assert q["gaps_abnormal"] == 1 and "2026-01-07 10:00" in q["gap_list"][0]
    assert q["gaps_expected"] >= 9                                    # daily breaks + weekend
    assert q["spread_usd"]["mediana"] == 0.2
    bad = df.copy()
    bad.iloc[5, bad.columns.get_loc("high")] = bad.iloc[5]["low"] - 1
    assert K.quality(bad, "M15", 0.01)["ohlc_invalid"] == 1


def test_h1_consistency_with_m15():
    idx = pd.date_range("2026-01-05 00:00", periods=400, freq="15min", tz="UTC")
    m15 = _bars(idx)
    k = (m15["time_server"] // 3600) * 3600
    h1 = m15.groupby(k.to_numpy()).agg(open=("open", "first"), high=("high", "max"), low=("low", "min"),
                                       close=("close", "last"))
    h1["time_server"] = h1.index
    share, n = K.h1_vs_m15(m15, h1.reset_index(drop=True), 0.01)
    assert share == 1.0 and n == 100


def test_avvia_demo_files(tmp_path):
    """AVVIA_DEMO: preset of the Executor (demo, lot 0.01, intraday strategies), Brain config and source copy."""
    import types
    import avvia_demo as AD
    data = tmp_path / "data"
    (data / "MQL5" / "Experts").mkdir(parents=True)
    (data / "MQL5" / "Experts" / "XAI_Executor.mq5").write_text("old")
    saved = AD.install(data, tmp_path / "bk")
    assert "MQL5/Experts/XAI_Executor.mq5" in saved and (tmp_path / "bk" / "MQL5/Experts/XAI_Executor.mq5").read_text() == "old"
    assert (data / "MQL5/Include/XAI/PositionGuardian.mqh").exists()
    assert (data / "MQL5/Files/XAI/tests/guardian_cases.csv").exists()
    s = AD.write_set(data, "", "sec").read_text(encoding="utf-16")
    assert "InpFixedLot=0.01" in s and "InpAllowRealAccount=false" in s
    assert "InpDemoStrategies=NY_ORB,ASIA_BREAK,PULLBACK_EMA20" in s and "InpApprovedStrategies=\n" in s
    mt5 = types.SimpleNamespace(symbol_info=lambda n: None if n == "XAGUSD" else object())
    cfg_bak = (ROOT / "config" / "service.json").read_text() if (ROOT / "config" / "service.json").exists() else None
    try:
        c = json.loads(AD.write_config(tmp_path / "common", "XAUUSD", 2, mt5).read_text())
    finally:
        if cfg_bak is None:
            (ROOT / "config" / "service.json").unlink()
        else:
            (ROOT / "config" / "service.json").write_text(cfg_bak)
    assert c["brain"]["setup_tf"] == "M15" and c["brain"]["server_time"] == "NY_CLOSE"
    assert [x["name"] for x in c["brain"]["strategies"]] == ["NY_ORB", "ASIA_BREAK", "PULLBACK_EMA20"]
    assert all(x["stage"] == "DEMO" for x in c["brain"]["strategies"]) and not c["ai"]["enabled"]
    assert "XAGUSD" not in c["brain"]["drivers"].values()
