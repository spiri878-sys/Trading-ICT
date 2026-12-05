"""M3 data quality: shared bar vectors + quote and feed checks."""
import csv
from pathlib import Path

import pytest

from xai import quality as Q

V = Path(__file__).parent / "xai_vectors"
ROWS = list(csv.DictReader(open(V / "quality_cases.csv"), delimiter=";"))


def dec(s):
    return [(int(p[0]),) + tuple(float(x) for x in p[1:]) for p in (b.split(":") for b in s.split("|"))]


@pytest.mark.parametrize("row", ROWS, ids=[r["name"] for r in ROWS])
def test_bar_vectors(row):
    st, rs = Q.check_bars(dec(row["bars"]), int(row["tf_sec"]), int(row["now"]), row["market_open"] == "1")
    assert Q.NAMES[st] == row["expected"]
    assert ",".join(rs) == row["reasons"]


def test_quote_checks():
    ok = Q.check_quote(2650.0, 2650.2, 100, 95, 101, 0.01, 20, True)
    assert ok == (Q.VALID, [])
    assert Q.check_quote(2650.0, 2649.9, 100, 95, 101, 0.01, 20, True)[1] == ["CROSSED_QUOTE"]
    assert Q.check_quote(2650.0, 2650.2, 80, 80, 101, 0.01, 20, True)[1] == ["STALE_TICK"]
    assert Q.check_quote(2650.0, 2650.2, 100, -50, 101, 0.01, 20, True)[1] == ["FROZEN_QUOTE"]
    assert Q.check_quote(2650.0, 2651.0, 100, 95, 101, 0.01, 20, True)[1] == ["SPREAD_ANOMALY"]
    assert Q.check_quote(2650.0, 2650.2, 0, 0, 10_000, 0.01, 20, False) == (Q.VALID, [])   # market closed
    assert Q.check_quote(0, 2650.2, 100, 95, 101, 0.01, 20, True)[0] == Q.INVALID


def test_feed_sync_and_aggregate():
    lag = Q.check_sync({"XAUUSD": 1000, "EURUSD": 995, "USDJPY": 900}, "XAUUSD")
    assert lag == {"USDJPY": 100}
    st, det = Q.aggregate({"M1": (Q.VALID, []), "H4": (Q.STALE, ["LAST_BAR_OLD"])}, (Q.DEGRADED, ["SPREAD_ANOMALY"]))
    assert st == Q.STALE and "H4:LAST_BAR_OLD" in det and "QUOTE:SPREAD_ANOMALY" in det
