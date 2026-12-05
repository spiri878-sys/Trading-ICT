"""Brain integration: a replay source and the real files the Executor would read and write."""
import json

import numpy as np
import pandas as pd
import pytest

from xai import ai as A, brain as B, protocol, reconcile, strategies as SE

NOW = 1_796_205_600 - (1_796_205_600 % 3600)          # on an hour boundary


class Replay(B.Source):
    def __init__(self, seed=3, fail=False):
        self.fail = fail
        r = np.random.default_rng(seed)
        self.data = {}
        for tf, sec in B.TF_SEC.items():
            n = 700
            idx = pd.to_datetime(np.arange(NOW - n * sec, NOW, sec), unit="s", utc=True)
            c = 2650 + np.cumsum(r.normal(0.02, 0.6 * np.sqrt(sec / 60), n))
            o = np.r_[c[0], c[:-1]]
            w = np.abs(r.normal(0, 0.3 * np.sqrt(sec / 60), (2, n))) + 0.05
            self.data[tf] = pd.DataFrame({"open": o, "high": np.maximum(o, c) + w[0], "low": np.minimum(o, c) - w[1],
                                          "close": c}, index=idx)

    def bars(self, tf, n):
        if self.fail:
            raise RuntimeError("terminal not connected")
        return self.data[tf].iloc[-n:]

    def quote(self):
        c = self.data["M15"]["close"].iloc[-1]
        return {"bid": c, "ask": c + 0.2, "time": NOW - 1, "last_change": NOW - 1, "point": 0.01,
                "spread_median": 20, "market_open": True}


def exec_state(d, **kw):
    s = {"heartbeat_utc": NOW - 2, "status": "READY", "kill_switch": 0, "pos_present": 0, "is_real": 0,
         "equity": 10000, "trades_today": 0}
    s.update(kw)
    (d / "exec_state.json").write_text(json.dumps(s))


def cfg(**kw):
    c = B.BrainConfig(strategies=[B.StrategyEntry("TEST", "DEMO", quant_only=False)], ai_level=2,
                      d1_trend_filter=False)       # the daily-trend filter has its own tests below
    for k, v in kw.items():
        setattr(c, k, v)
    return c


@pytest.fixture
def fire(monkeypatch):
    def scan(f, i, p):
        e = f.c[i]
        return [SE.Signal("TEST", i, 1, e, e - 1.0 * f.atr[i], e + 2.5 * f.atr[i], "chiusura sotto lo swing", ["test"])]
    monkeypatch.setitem(SE.FAMILIES, "TEST", SE.Family("TEST", scan, ("*",)))
    monkeypatch.setattr(SE, "score", lambda *a, **k: 80.0)


AGREE = {"verdict": "AGREE", "direction": "BUY", "confidence": "MEDIUM", "evidence": ["ok"], "contrary": [],
         "risks": [], "invalidation": "x"}


def ai(answers):
    return A.AIAdapter({"anthropic": A.ScriptedProvider(answers)}, A.CostManager(),
                       A.AIConfig(deadline_s=2, min_interval_s=0))


def test_disconnected_without_executor(tmp_path):
    st = B.Brain(cfg(), Replay(), tmp_path).cycle(NOW)
    assert st["robot"] == "DISCONNECTED" and (tmp_path / "brain_state.json").exists()


def test_data_error_is_error_state(tmp_path):
    exec_state(tmp_path)
    st = B.Brain(cfg(), Replay(fail=True), tmp_path).cycle(NOW)
    assert st["robot"] == "ERROR" and "DATA_ERROR" in st["reasons"][0]


def test_learning_when_no_strategy_allowed(tmp_path):
    exec_state(tmp_path)
    st = B.Brain(cfg(strategies=[B.StrategyEntry("TEST", "BACKTESTED")]), Replay(), tmp_path).cycle(NOW)
    assert st["quality"]["status"] == "VALID", st["quality"]
    assert st["robot"] == "LEARNING"


def test_demo_strategy_not_on_real_account(tmp_path, fire):
    exec_state(tmp_path, is_real=1)
    st = B.Brain(cfg(), Replay(), tmp_path, ai([AGREE, AGREE])).cycle(NOW)
    assert st["robot"] == "LEARNING" and not (tmp_path / "decision.json").exists()


def test_buy_decision_written_and_valid(tmp_path, fire):
    exec_state(tmp_path)
    src = Replay()
    st = B.Brain(cfg(), src, tmp_path, ai([AGREE, AGREE])).cycle(NOW)
    assert st["robot"] == "BUY", st["reasons"]
    code, d = protocol.parse((tmp_path / "decision.json").read_text())
    assert code == "OK" and d["direction"] == "BUY" and d["setup"] == "TEST"
    ask = src.quote()["ask"]
    ctx = protocol.Context(NOW + 3, "XAUUSD", ask, 0.5)
    assert protocol.validate(d, ctx) == "OK"
    assert len(reconcile.make_comment(d["decision_id"], d["sl"])) <= 31
    audit = [json.loads(x) for x in (tmp_path / "decisions.jsonl").read_text().splitlines()]
    assert audit[-1]["decision_id"] == d["decision_id"] and audit[-1]["final"] == "BUY"
    hints = json.loads((tmp_path / "guard_hints.json").read_text())
    assert hints["utc"] == NOW and hints["swing_long"] > 0


def test_same_bar_not_reevaluated(tmp_path, fire):
    exec_state(tmp_path)
    b = B.Brain(cfg(), Replay(), tmp_path, ai([AGREE, AGREE]))
    b.cycle(NOW)
    (tmp_path / "decision.json").unlink()
    b.cycle(NOW + 20)
    assert not (tmp_path / "decision.json").exists()


def test_ai_dissent_no_decision(tmp_path, fire):
    exec_state(tmp_path)
    st = B.Brain(cfg(), Replay(), tmp_path, ai([dict(AGREE, verdict="WAIT"), AGREE])).cycle(NOW)
    assert st["robot"] == "WAIT" and not (tmp_path / "decision.json").exists()


def test_ai_unavailable_quant_only(tmp_path, fire):
    exec_state(tmp_path)
    st = B.Brain(cfg(strategies=[B.StrategyEntry("TEST", "DEMO", quant_only=True)]), Replay(), tmp_path,
                 ai([RuntimeError("down"), RuntimeError("down")])).cycle(NOW)
    assert st["robot"] == "BUY" and "QUANT_ONLY" in st["reasons"][0]
    st2 = B.Brain(cfg(), Replay(), tmp_path / "b", ai([RuntimeError("down")] * 2))
    exec_state(tmp_path / "b")
    assert st2.cycle(NOW)["robot"] == "WAIT"


def test_position_open_monitoring(tmp_path, fire):
    exec_state(tmp_path, pos_present=1)
    st = B.Brain(cfg(), Replay(), tmp_path, ai([AGREE])).cycle(NOW)
    assert st["robot"] == "POSITION_MONITORING" and (tmp_path / "guard_hints.json").exists()
    assert not (tmp_path / "decision.json").exists()


def test_kill_switch_error(tmp_path):
    exec_state(tmp_path, kill_switch=1, kill_reason="MAX_DRAWDOWN")
    assert B.Brain(cfg(), Replay(), tmp_path).cycle(NOW)["robot"] == "ERROR"


def test_news_pre_event(tmp_path, fire):
    exec_state(tmp_path)
    (tmp_path / "calendar.json").write_text(json.dumps({"available": True, "events": [
        {"utc": NOW + 600, "name": "Nonfarm Payrolls", "currency": "USD", "importance": "HIGH"}]}))
    st = B.Brain(cfg(), Replay(), tmp_path, ai([AGREE, AGREE])).cycle(NOW)
    assert st["robot"] == "NEWS_ALERT" and "Nonfarm" in st["reasons"][0]
    h = json.loads((tmp_path / "guard_hints.json").read_text())
    assert h["news_phase"] == "PRE_EVENT"


def test_price_moved_rr_too_low(tmp_path, fire):
    exec_state(tmp_path)
    src = Replay()
    q = src.quote
    src.quote = lambda: dict(q(), bid=q()["bid"] + 50, ask=q()["ask"] + 50)     # price ran far above the setup
    st = B.Brain(cfg(), src, tmp_path, ai([AGREE, AGREE])).cycle(NOW)
    assert st["robot"] == "WAIT" and "R:R" in st["reasons"][0]


def test_brain_market_memory_and_context(tmp_path, fire):
    exec_state(tmp_path)
    c = cfg(ai_level=0, memory_path=str(tmp_path / "mem.db"))
    c.strategies = [B.StrategyEntry("TEST", "DEMO", quant_only=True)]
    st = B.Brain(c, Replay(), tmp_path).cycle(NOW)
    m = st["market"]
    assert "error" not in m and m["memory"]["update"]["new_bars"] == 700
    assert m["memory"]["series"][0]["source"] == "BROKER_MT5" and m["live"]["rule"].startswith("solo osservazione")
    assert st["robot"] == "BUY"
    assert "analogs" in st["proposal"] and st["proposal"]["analogs"]["source"] == "BROKER_MT5"
    assert st["analogs"]["subject"].startswith("proposta") and "by_session" in st["analogs"]
    assert len(st["context"]["questions"]) == 11 and st["context"]["explanation"].startswith("Propongo BUY")
    rec = json.loads((tmp_path / "decisions.jsonl").read_text().splitlines()[-1])
    assert rec["context"]["11_invalidazione"]


def test_brain_analog_gate_blocks_only_when_enabled(tmp_path, fire, monkeypatch):
    exec_state(tmp_path)
    neg = {"comparable": {"n": 40, "ci90": [-0.5, -0.1]}}
    monkeypatch.setattr(B.AN, "compare", lambda *a, **k: neg)
    c = cfg(ai_level=0, memory_path=str(tmp_path / "mem.db"))
    c.strategies = [B.StrategyEntry("TEST", "DEMO", quant_only=True)]
    assert B.Brain(c, Replay(), tmp_path).cycle(NOW)["robot"] == "BUY"           # default: informative only
    c.analog_gate = True
    d2 = tmp_path / "g"
    d2.mkdir()
    exec_state(d2)
    st = B.Brain(c, Replay(), d2).cycle(NOW)
    assert st["robot"] == "WAIT" and "analoghi" in st["reasons"][0]
    assert not (d2 / "decision.json").exists()


def test_brain_market_failure_never_blocks(tmp_path, fire, monkeypatch):
    exec_state(tmp_path)
    monkeypatch.setattr(B.HI, "analyse", lambda *a, **k: 1 / 0)
    c = cfg(ai_level=0)
    c.strategies = [B.StrategyEntry("TEST", "DEMO", quant_only=True)]
    st = B.Brain(c, Replay(), tmp_path).cycle(NOW)
    assert "error" in st["market"] and st["robot"] == "BUY"


def test_d1_direction_needs_both_ema200_and_momentum():
    up = np.linspace(2000, 2600, 400)
    assert SE.d1_direction(up) == 1 and SE.d1_direction(up[::-1]) == -1
    assert SE.d1_direction(up[:150]) == 0                                     # too short: no trend, no trade
    pull = np.r_[up, np.linspace(2600, 2540, 25)]                             # above EMA200 but 20-day return < 0
    assert SE.d1_direction(pull) == 0


@pytest.mark.parametrize("d1,robot", [(1, "BUY"), (-1, "WAIT"), (0, "WAIT")])
def test_brain_trades_only_with_the_daily_trend(tmp_path, fire, monkeypatch, d1, robot):
    exec_state(tmp_path)
    monkeypatch.setattr(SE, "d1_direction", lambda c: d1)
    st = B.Brain(cfg(d1_trend_filter=True), Replay(), tmp_path, ai([AGREE, AGREE])).cycle(NOW)
    assert st["robot"] == robot and st["d1_trend"] == d1
    if robot == "WAIT":
        assert "trend giornaliero" in st["reasons"][0] and not (tmp_path / "decision.json").exists()


class ReplayH4(Replay):
    """Last closed H4 bar breaks the 55-bar high; the executable price is that close."""
    def __init__(self):
        super().__init__()
        h4 = self.data["H4"]
        top = h4["high"].iloc[-56:-1].max()
        h4.iloc[-1, h4.columns.get_loc("close")] = top + 5
        h4.iloc[-1, h4.columns.get_loc("high")] = top + 6

    def quote(self):
        c = self.data["H4"]["close"].iloc[-1]
        return {"bid": c, "ask": c + 0.2, "time": NOW - 1, "last_change": NOW - 1, "point": 0.01,
                "spread_median": 20, "market_open": True}


def test_trend_follow_h4_decision_once_per_h4_bar(tmp_path):
    exec_state(tmp_path)
    c = B.BrainConfig(strategies=[B.StrategyEntry("TREND_FOLLOW_H4", "DEMO", quant_only=True)], ai_level=0,
                      setup_tf="H1")
    b = B.Brain(c, ReplayH4(), tmp_path)
    st = b.cycle(NOW)
    assert st["robot"] == "BUY", st["reasons"]
    d = json.loads((tmp_path / "decision.json").read_text())
    assert d["setup"] == "TREND_FOLLOW_H4" and d["sl"] < d["entry"] < d["tp"]
    atr = SE.F(b.src.data["H4"]).atr[-1]
    assert abs((d["entry"] - d["sl"]) - 3 * atr) < 0.5 + 0.25          # 3 ATR stop (entry = ask, +spread)
    (tmp_path / "decision.json").unlink()
    b.last_setup_bar = None                                              # new setup bar, same H4 bar
    assert b.cycle(NOW + 60)["robot"] != "BUY" and not (tmp_path / "decision.json").exists()


def test_trend_follow_h4_ignores_an_old_h4_bar_after_restart(tmp_path):
    exec_state(tmp_path)
    c = B.BrainConfig(strategies=[B.StrategyEntry("TREND_FOLLOW_H4", "DEMO", quant_only=True)], ai_level=0,
                      setup_tf="H1")
    st = B.Brain(c, ReplayH4(), tmp_path).cycle(NOW + 2 * 3600)          # the H4 bar closed 2 hours ago
    assert st["robot"] != "BUY" and not (tmp_path / "decision.json").exists()


# ---------------------------------------------------------------- intraday M15 entries (intraday.py)
from xai import intraday as ID  # noqa: E402

INTRA = [B.StrategyEntry(n, "DEMO", quant_only=True) for n in ("NY_ORB", "ASIA_BREAK", "PULLBACK_EMA20")]


def test_intraday_entry_written_with_research_geometry(tmp_path, monkeypatch):
    exec_state(tmp_path)
    seen = {}

    def fake_live(m15, h1, d1, enabled):
        seen.update(d1=d1, enabled=list(enabled), last=m15.index[-1])
        return [{"family": "NY_ORB", "direction": 1, "entry": float(m15["close"].iloc[-1]), "stop_dist": 4.0,
                 "reasons": ["NY_ORB a favore del trend"]}]
    monkeypatch.setattr(ID, "live", fake_live)
    monkeypatch.setattr(SE, "d1_direction", lambda c: 1)
    src = Replay()
    st = B.Brain(B.BrainConfig(strategies=INTRA, ai_level=0, setup_tf="M15"), src, tmp_path).cycle(NOW)
    assert st["robot"] == "BUY", st["reasons"]
    assert seen["d1"] == 1 and seen["enabled"] == ["NY_ORB", "ASIA_BREAK", "PULLBACK_EMA20"]
    d = json.loads((tmp_path / "decision.json").read_text())
    ask = src.quote()["ask"]
    assert d["setup"] == "NY_ORB" and d["entry"] == pytest.approx(ask, abs=0.01)
    assert d["sl"] == pytest.approx(ask - 4.0, abs=0.011) and d["tp"] == pytest.approx(ask + 12.0, abs=0.011)


def test_intraday_no_entry_without_signal_or_on_a_stale_bar(tmp_path, monkeypatch):
    exec_state(tmp_path)
    monkeypatch.setattr(ID, "live", lambda *a: [])
    st = B.Brain(B.BrainConfig(strategies=INTRA, ai_level=0), Replay(), tmp_path).cycle(NOW)
    assert st["robot"] == "WAIT" and "nessuna entrata intraday" in st["reasons"][0]
    calls = []
    monkeypatch.setattr(ID, "live", lambda *a: calls.append(1) or [])
    B.Brain(B.BrainConfig(strategies=INTRA, ai_level=0), Replay(), tmp_path).cycle(NOW + 600)   # bar closed 10 min ago
    assert calls == [] and not (tmp_path / "decision.json").exists()
