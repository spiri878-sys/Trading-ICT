"""M5 Position Guardian, Reconciler, execution intelligence."""
import csv
from pathlib import Path

import pytest

from xai import execution as E
from xai import guardian as G
from xai import reconcile as R

V = Path(__file__).parent / "xai_vectors"
GROWS = list(csv.DictReader(open(V / "guardian_cases.csv"), delimiter=";"))
RROWS = list(csv.DictReader(open(V / "reconcile_cases.csv"), delimiter=";"))


def fmt(acts):
    out = []
    for a in acts:
        if a["type"] == "MODIFY_SL":
            out.append(f"MODIFY_SL:{a['sl']:.2f}")
        elif a["type"] == "PARTIAL":
            out.append(f"PARTIAL:{a['volume']:.2f}")
        else:
            out.append(f"{a['type']}:{a['reason']}")
    return ",".join(out)


@pytest.mark.parametrize("row", GROWS, ids=[r["name"] for r in GROWS])
def test_guardian_vectors(row):
    f = lambda k: float(row[k])
    i = lambda k: int(float(row[k]))
    p = G.Position(i("side"), f("entry"), f("sl"), f("tp"), f("volume"), f("initial_sl"), i("bars_open"),
                   row["partial_done"] == "1", row["be_done"] == "1")
    m = G.Market(f("bid"), f("ask"), f("point"), f("atr"), i("stops_level_points"), i("freeze_level_points"),
                 f("vol_min"), f("vol_step"), f("swing"), row["invalidated"] == "1", row["news_phase"])
    c = G.GuardConfig(news_policy=row["news_policy"])
    if row["profile"] == "TREND_H4":
        c = G.trend_profile(c, 3.0)
    elif row["profile"] == "INTRADAY_3R":
        c = G.intraday_profile(c, 48)
    acts = G.manage(c, p, m)
    assert fmt(acts) == row["expected"]
    for a in acts:                                   # invariant: the stop never moves against the position
        if a["type"] == "MODIFY_SL" and p.sl > 0:
            assert (a["sl"] - p.sl) * p.side > 0


@pytest.mark.parametrize("row", RROWS, ids=[r["name"] for r in RROWS])
def test_reconcile_vectors(row):
    f = lambda k: float(row[k])
    b = R.BrokerPos(1, 77, "XAUUSD", int(f("b_side")), f("b_volume"), f("b_entry"), f("b_sl"), f("b_tp"),
                    row["b_comment"]) if row["b_present"] == "1" else None
    s = R.PosState(1, "D1A2B3", f("s_initial_sl"), f("s_sl"), f("s_tp"), f("s_volume")) if row["s_present"] == "1" else None
    acts, st, protect, ev = R.reconcile_one(b, s, row["policy"])
    assert f"{fmt(acts)}|{int(protect)}|{','.join(ev)}" == row["expected"]


def test_foreign_untouched_and_duplicate_closed():
    pos = [R.BrokerPos(10, 77, "XAUUSD", 1, 0.1, 2650, 2640, 2680, "X|A|2640.00"),
           R.BrokerPos(11, 77, "XAUUSD", 1, 0.1, 2651, 2641, 2681, "X|B|2641.00"),
           R.BrokerPos(12, 0, "XAUUSD", -1, 1.0, 2650, 0, 0, "manual"),
           R.BrokerPos(13, 99, "EURUSD", 1, 1.0, 1.08, 0, 0, "")]
    acts, states, protect, ev = R.reconcile(pos, {}, 77, "XAUUSD")
    assert acts == [{"type": "CLOSE", "ticket": 11, "reason": "DUPLICATE_POSITION"}]
    assert set(states) == {10}
    assert "FOREIGN_POSITION:12" in ev and "FOREIGN_POSITION:13" in ev
    assert all(a["ticket"] not in (12, 13) for a in acts)


def test_intents_never_resent():
    journal = [{"decision_id": "A", "status": "SENT"}, {"decision_id": "B", "status": "SENT"},
               {"decision_id": "C", "status": "SENT"}, {"decision_id": "D", "status": "DONE"}]
    pos = [R.BrokerPos(1, 77, "XAUUSD", 1, 0.1, 2650, 2640, 2680, "X|A|2640.00")]
    res = R.resolve_intents(journal, pos, ["X|B|2630.00"])
    assert res == {"A": "FILLED_OPEN", "B": "FILLED_CLOSED", "C": "NOT_FILLED"}


def test_comment_fits_mt5_limit():
    assert len(R.make_comment("D1ABCDEFGH12", 2640.0)) <= 31
    with pytest.raises(ValueError):
        R.make_comment("B-20261202-100000-0001-LONG", 2640.0)


@pytest.mark.parametrize("code,attempts,exists,expected", [
    (10009, 1, False, "DONE"), (10010, 1, False, "PARTIAL"), (10004, 1, False, "RETRY"),
    (10004, 3, False, "STOP"), (10012, 1, False, "CHECK_POSITIONS"), (10012, 1, True, "DONE"),
    (10006, 1, False, "STOP"), (10019, 1, False, "STOP"), (10016, 1, False, "STOP")])
def test_retry_policy(code, attempts, exists, expected):
    assert E.next_step(code, attempts, 3, exists) == expected


def test_after_fill():
    ok = E.after_fill(1, 2650.20, 2650.25, 2640.20, 2665.20, 0.01, 1.5)
    assert ok["slippage_pts"] == pytest.approx(5) and ok["action"] == "KEEP"
    bad = E.after_fill(1, 2650.20, 2653.20, 2640.20, 2665.20, 0.01, 1.5)
    assert bad["action"] == "CLOSE_RR_AFTER_FILL"
    sell = E.after_fill(-1, 2650.0, 2649.9, 2660.0, 2635.0, 0.01, 1.5)
    assert sell["slippage_pts"] == pytest.approx(10) and sell["action"] == "KEEP"


def test_exec_stats_and_anomaly():
    s = E.ExecStats()
    for h in range(10):
        s.record(1767967200, 10009, 3, 120, 20)  # 2026-01-09 14:00 UTC: London+NY
    assert s.anomaly() is None
    assert s.by_session()["OVERLAP"]["median_slip_pts"] == 3
    for _ in range(8):
        s.record(1767967200, 10006, 0, 0, 80)
    assert s.anomaly().startswith("BROKER_REJECTIONS")
