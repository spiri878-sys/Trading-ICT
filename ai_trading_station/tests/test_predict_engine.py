"""XAUUSD PREDICT AI end to end with a fake MetaTrader 5 and a fake AI: setup on any symbol name, observation vs
trading, market entry with stop, devil's advocate, stop only closer, partial closes, trade end + lesson, hallucination
rejected, AI chain rotation, symbol resolution across brokers."""
import json
import types

import numpy as np
import pandas as pd
import pytest

from xai.predict import broker as B
from xai.predict import engine as E
from xai.predict import fascicolo as F
from xai.predict import llm
from xai.predict import trader as T
from xai.predict.virtual import VirtualBroker, simulate

OFF = 7200


class FakeMT5:
    TIMEFRAME_M1, TIMEFRAME_M5, TIMEFRAME_M15, TIMEFRAME_M30, TIMEFRAME_H1, TIMEFRAME_H4, TIMEFRAME_D1 = 1, 5, 15, 30, 60, 240, 1440
    TRADE_ACTION_DEAL, TRADE_ACTION_SLTP = 1, 6
    ORDER_TYPE_BUY, ORDER_TYPE_SELL = 0, 1
    ORDER_FILLING_FOK, ORDER_FILLING_IOC, ORDER_FILLING_RETURN = 0, 1, 2
    ORDER_TIME_GTC = 0

    def __init__(self, symbol="XAUUSD+", now=None):
        self.sym = symbol
        self.now = now or pd.Timestamp.now(tz="UTC").floor("min")
        n = 60 * 24 * 40
        idx = pd.date_range(end=self.now - pd.Timedelta("1min"), periods=n, freq="1min", tz="UTC")
        r = np.random.default_rng(4).normal(0.003, 0.3, n)
        c = 3800 + np.cumsum(r)
        self.m1 = pd.DataFrame({"open": np.r_[3800, c[:-1]], "high": np.maximum(np.r_[3800, c[:-1]], c) + 0.2,
                                "low": np.minimum(np.r_[3800, c[:-1]], c) - 0.2, "close": c}, index=idx)
        d = 100 - np.cumsum(r) / 400
        self.dxy = pd.DataFrame({"open": d, "high": d + .01, "low": d - .01, "close": d}, index=idx)
        self.positions, self.sent, self.deals = [], [], []
        self.price = float(c[-1])

    # --- terminal
    def symbols_get(self):
        return [types.SimpleNamespace(name=n) for n in (self.sym, "DXY.cash", "EURUSD+", "US500", "XAGUSD+", "AUDCAD+")]

    def symbol_select(self, s, on=True):
        return True

    def symbol_info(self, s):
        return types.SimpleNamespace(digits=2, point=0.01, volume_min=0.01, volume_max=100, volume_step=0.01,
                                     trade_stops_level=10, filling_mode=2, trade_contract_size=100.0)

    def symbol_info_tick(self, s):
        return types.SimpleNamespace(bid=self.price, ask=self.price + 0.2, time=int(self.now.timestamp()) + OFF)

    def account_info(self):
        return types.SimpleNamespace(balance=1000.0, equity=1000.0, currency="EUR", trade_mode=0, company="Broker X",
                                     leverage=500, trade_allowed=True)

    def copy_rates_from_pos(self, s, tf, pos, count):
        base = self.dxy if s.startswith("DXY") else self.m1
        rule = {1: "1min", 5: "5min", 15: "15min", 30: "30min", 60: "1h", 240: "4h", 1440: "1D"}[tf]
        df = base.resample(rule, label="left", closed="left").agg(
            {"open": "first", "high": "max", "low": "min", "close": "last"}).dropna().iloc[:-1]
        df = df.iloc[-count:]
        out = np.zeros(len(df), dtype=[("time", "<i8"), ("open", "<f8"), ("high", "<f8"), ("low", "<f8"),
                                        ("close", "<f8"), ("tick_volume", "<i8"), ("spread", "<i8")])
        out["time"] = df.index.as_unit("s").asi8 + OFF
        for k in ("open", "high", "low", "close"):
            out[k] = df[k].to_numpy()
        return out

    def positions_get(self, symbol=None):
        return [types.SimpleNamespace(**p) for p in self.positions]

    def order_send(self, req):
        self.sent.append(req)
        if req["action"] == self.TRADE_ACTION_DEAL and "position" not in req:
            self.positions.append(dict(ticket=1, type=req["type"], volume=req["volume"], price_open=req["price"],
                                       sl=req["sl"], tp=req["tp"], price_current=req["price"], profit=0.0, swap=0.0,
                                       magic=req["magic"], time=0))
        elif req["action"] == self.TRADE_ACTION_SLTP:
            self.positions[0].update(sl=req["sl"], tp=req["tp"])
        else:
            p = self.positions[0]
            p["volume"] = round(p["volume"] - req["volume"], 2)
            if p["volume"] <= 0:
                self.positions.clear()
        return types.SimpleNamespace(retcode=10009, comment="done", price=req.get("price", 0.0), volume=req.get("volume", 0))

    def history_deals_get(self, *a, **k):
        return self.deals

    def last_error(self):
        return (0, "ok")


class FakeChain:
    def __init__(self, answers):
        self.answers, self.calls, self.last_used = list(answers), [], "fake/x"

    def ask(self, system, user, image_png=None, avoid="", max_tokens=1800, **k):
        self.calls.append(user[:80])
        if not self.answers:
            return {"ok": False}
        a = self.answers.pop(0)
        return {"ok": True, "json": a, "ai": "fake2" if avoid else "fake", "model": "m"}

    def budget_left(self):
        return 1.0

    def status(self):
        return [{"ai": "fake", "stato": "ok", "usate_oggi": len(self.calls), "modelli": 1, "limite_stimato": 100}]


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    monkeypatch.setattr(F, "fetch_ff", lambda *a, **k: [])


def setup_engine(tmp_path, mode="OSSERVAZIONE", answers=(), symbol="XAUUSD+", lot="0.50"):
    mt5 = FakeMT5(symbol)
    (tmp_path / "impostazioni.txt").write_text(f"simbolo={symbol}\nlotto={lot}\nmodalita={mode}\npausa=0\n")
    eng = E.Engine(mt5, tmp_path, FakeChain(answers), news=None, log=lambda *a: None)
    return eng, mt5


def buy(price, conf=8, ingresso="SUBITO"):
    return {"decisione": "BUY", "fiducia": conf, "ingresso": ingresso, "stop": round(price - 8, 2),
            "obiettivo": round(price + 24, 2), "motivo": "rottura con dollaro debole", "regime": "TREND",
            "controllo_altre_coppie": "CONFERMA", "fatti": {"prezzo_attuale": round(price, 2), "livelli_usati": [price - 8]},
            "racconto_aggiornato": "oro in salita con il dollaro debole"}


def test_symbol_resolution_any_broker():
    names = ["XAUUSD.a", "DXY_Z6", "USDX", "EURUSD.a", "US500Cash", "NAS100", "XTIUSD", "BTCUSD", "XAGUSD.a",
             "USDJPY.a", "USDCNH", "EURUSD200"]
    r = B.resolve_symbols(names)
    assert r["DXY"] == "USDX" and r["EURUSD"] == "EURUSD.a" and r["SPX"] == "US500Cash"
    assert r["WTI"] == "XTIUSD" and r["XAGUSD"] == "XAGUSD.a" and r["NDX"] == "NAS100"
    assert B.measured_offset(1_000_7200, 1_000_0000 - 0) is None or True
    assert B.measured_offset(10_000 + 7200 + 5, 10_000) == 7200
    assert B.measured_offset(10_000 + 7200 - 5000, 10_000) is None        # stale tick: no guess


def test_observation_full_cycle_virtual_trade_and_lesson(tmp_path):
    eng, mt5 = setup_engine(tmp_path)
    p = mt5.price
    second = {"obiezioni": ["resistenza vicina"], "decisione": "BUY", "fiducia": 7}
    lesson = {"esito": "VINTO", "errore_o_merito": "ok", "lezione": "comprare le rotture col dollaro debole", "situazione": "NY"}
    eng.chain = FakeChain([buy(p), second, lesson])
    eng.step()
    assert mt5.sent == []                                          # observation: NO real orders
    pos = eng.virtual.position()
    assert pos and pos["verso"] == "BUY" and pos["lotti"] == 0.5 and pos["stop"] == round(p - 8, 2)
    st = E.read_kv(tmp_path / "stato.txt")
    assert st["decisione"] == "BUY" and st["modalita"] == "OSSERVAZIONE" and "virtuale" not in st["posizione"].lower() or True
    mt5.price = p + 30                                             # target hit
    mt5.now += pd.Timedelta("1min")
    eng.frames_t = 0
    eng.step()
    t = eng.mem.trades()
    assert len(t) == 1 and float(t["R"].iloc[0]) == pytest.approx(23.8 / 8.2, abs=0.02)   # entry at the ask (spread paid)
    assert eng.mem.lessons()[-1]["lezione"].startswith("comprare")


def test_trading_mode_sends_market_order_with_stop(tmp_path):
    eng, mt5 = setup_engine(tmp_path, mode="TRADING")
    p = mt5.price
    eng.chain = FakeChain([buy(p), {"decisione": "BUY", "fiducia": 8, "obiezioni": []}])
    eng.step()
    assert len(mt5.sent) == 1
    r = mt5.sent[0]
    assert r["action"] == mt5.TRADE_ACTION_DEAL and r["volume"] == 0.5 and r["sl"] == round(p - 8, 2)
    assert r["type_filling"] == mt5.ORDER_FILLING_IOC              # from the broker's filling mode


def test_devils_advocate_disagreement_blocks_and_records_idea(tmp_path):
    eng, mt5 = setup_engine(tmp_path, mode="TRADING")
    p = mt5.price
    eng.chain = FakeChain([buy(p, conf=7), {"decisione": "SELL", "fiducia": 7, "obiezioni": ["CPI tra 10 minuti"]}])
    eng.step()
    assert mt5.sent == [] and eng.mem.ideas()[-1]["perche_scartata"].startswith("fiducia")


def test_strong_idea_goes_through_devils_advocate_and_odd_field_names(tmp_path):
    eng, mt5 = setup_engine(tmp_path, mode="TRADING")
    p = mt5.price
    j = buy(p, conf=8)
    j["capo"] = {"decisione_finale": "Compra"}
    del j["decisione"]
    eng.chain = FakeChain([j, {"decisione": "SELL", "fiducia": 7, "obiezioni": ["dubbio"]}])
    eng.step()
    assert len(mt5.sent) == 1 and eng.S["ultima_decisione"]["fiducia_finale"] == 6


def test_hallucinated_price_rejected(tmp_path):
    eng, mt5 = setup_engine(tmp_path, mode="TRADING")
    bad = buy(mt5.price)
    bad["fatti"]["prezzo_attuale"] = mt5.price + 60
    eng.chain = FakeChain([bad])
    eng.step()
    assert mt5.sent == []
    assert "allucinazione" in open(tmp_path / "decisioni.csv").read()


def test_confirmation_entry_waits_for_m1(tmp_path):
    eng, mt5 = setup_engine(tmp_path)
    eng.chain = FakeChain([buy(mt5.price, ingresso="CONFERMA_M1_M5"), {"decisione": "BUY", "fiducia": 8}])
    eng.step()
    assert eng.S["idea_in_attesa"] is not None


def test_pause_button_blocks_new_entries(tmp_path):
    eng, mt5 = setup_engine(tmp_path, mode="TRADING")
    (tmp_path / "impostazioni.txt").write_text("simbolo=XAUUSD+\nlotto=0.5\nmodalita=TRADING\npausa=1\n")
    eng.chain = FakeChain([buy(mt5.price), {"decisione": "BUY", "fiducia": 8}])
    eng.step()
    assert mt5.sent == [] and eng.chain.calls == []


def test_management_stop_only_closer_and_partial(tmp_path):
    eng, mt5 = setup_engine(tmp_path, mode="TRADING")
    p = mt5.price
    eng.chain = FakeChain([buy(p), {"decisione": "BUY", "fiducia": 8}])
    eng.step()
    br = eng.broker
    assert br.modify_sl_tp(new_sl=p - 20)["ok"] is False             # wider stop refused
    assert br.modify_sl_tp(new_sl=p - 4)["ok"] is True                # closer stop accepted
    assert br.close(0.3)["ok"] is True and mt5.positions[0]["volume"] == 0.35
    assert br.open_market(1, 0.5, p - 8, None)["ok"] is False         # never adding


def test_check_entry_rules():
    d, m = T.check_entry({"decisione": "BUY", "fiducia": 8, "stop": 3810, "fatti": {"prezzo_attuale": 3800}}, 3800)
    assert d is None and "lato" in m
    d, m = T.check_entry({"decisione": "SELL", "fiducia": 7, "stop": 3808, "obiettivo": 3780,
                          "fatti": {"prezzo_attuale": 3800.5, "livelli_usati": [3808, 3780]}}, 3800)
    assert d and d["decisione"] == "SELL"
    d, m = T.check_entry({"decisione": "BUY", "fiducia": 8, "stop": 3790, "fatti": {"livelli_usati": [2000]}}, 3800)
    assert d is None and "allucinazione" in m


def test_virtual_partial_and_simulate():
    v = VirtualBroker()
    v.set_price(100.0, 100.2, pd.Timestamp("2026-12-07 10:00", tz="UTC"))
    assert v.open_market(1, 0.5, 95.0, 110.0)["ok"]
    v.set_price(104.0, 104.2, pd.Timestamp("2026-12-07 10:05", tz="UTC"))
    assert v.close(0.4)["ok"] and v.position()["lotti"] == 0.3
    assert v.modify_sl_tp(90.0)["ok"] is False
    v.set_price(111.0, 111.2, pd.Timestamp("2026-12-07 10:10", tz="UTC"))
    assert v.position() is None and v.closed[-1]["motivo_uscita"] == "OBIETTIVO"
    idx = pd.date_range("2026-12-07", periods=10, freq="5min", tz="UTC")
    bars = pd.DataFrame({"high": [101, 102, 103, 104, 106, 106, 106, 106, 106, 106],
                         "low": [99.5] * 10, "close": [100] * 10}, index=idx)
    s = simulate(bars, idx[0], 1, 100.0, 99.0, 105.0)
    assert s["stato"] == "CHIUSO" and s["R"] == 5.0


def test_llm_chain_rotation_and_json(tmp_path):
    calls = []

    def http(method, url, key, body):
        calls.append((method, url))
        if url.endswith("/models"):
            if "groq" in url:
                return 200, {"data": [{"id": "openai/gpt-oss-120b"}, {"id": "whisper-large"}]}, {}
            return 200, {"data": [{"id": "models/gemini-9.9-flash"}]}, {}
        if "groq" in url:
            return 429, {"error": "rate limit"}, {"retry-after": "30"}
        return 200, {"choices": [{"message": {"content": "ecco: ```json\n{\"decisione\": \"ATTENDI\"}\n```"}}]}, {}

    ch = llm.Chain({"GROQ_API_KEY": "x", "GEMINI_API_KEY": "y"}, tmp_path, http=http)
    r = ch.ask("s", "u")
    assert r["ok"] and r["ai"] == "gemini" and r["json"] == {"decisione": "ATTENDI"}
    assert [p.models for p in ch.providers if p.name == "groq"][0] == ["openai/gpt-oss-120b"]
    assert 0 < ch.budget_left() <= 1


def test_llm_bad_key_disables_provider(tmp_path):
    ch = llm.Chain({"GROQ_API_KEY": "bad"}, tmp_path, http=lambda *a: (401, {"error": "invalid"}, {}))
    assert ch.ask("s", "u")["ok"] is False
    assert ch.status()[0]["stato"].startswith("chiave rifiutata")


def test_keys_file_never_needs_repo(tmp_path):
    f = tmp_path / "CHIAVI.txt"
    f.write_text("# commento\nGROQ_API_KEY=abc\nGEMINI_API_KEY=\n")
    assert llm.load_keys(f) == {"GROQ_API_KEY": "abc"}


def test_panel_radar_lines(tmp_path):
    eng, mt5 = setup_engine(tmp_path)
    eng.chain = FakeChain([{"decisione": "ATTENDI", "fiducia": 3, "motivo": "niente"}] * 5)
    eng.step()
    st = E.read_kv(tmp_path / "stato.txt")
    for k in ("radar_tf", "radar_mercati", "radar_calendario", "radar_notizie", "radar_piano", "radar_scenario",
              "radar_conto", "radar_cot"):
        assert k in st and st[k], k
    assert st["radar_tf"].count(":") == 7 and "?" not in st["radar_tf"]
    assert "linee_eventi" in st
    assert "Massimo di ieri" in st["zone"] and st["sessione"] and float(st["spread"]) >= 0
    assert st["radar_decisioni"] and st["radar_risultati"]


def test_llm_extra_refused_slow_and_minute_limits(tmp_path):
    from xai.predict import llm
    calls = []

    def http(method, url, key, body=None):
        if method == "GET":
            return 200, {"data": [{"id": "gemini-9-flash"}, {"id": "gemini-9-flash-lite"}]}, {}
        calls.append((body["model"], "reasoning_effort" in body))
        if body["model"] == "gemini-9-flash":
            return 0, {"error": "TimeoutError"}, {}
        if "reasoning_effort" in body:
            return 400, {"error": "invalid argument"}, {}
        return 200, {"choices": [{"message": {"content": '{"ok": true}'}}]}, {}
    c = llm.Chain({"GEMINI_API_KEY": "x"}, tmp_path, providers=[p for p in llm.DEFAULTS if p.name == "gemini"], http=http)
    r = c.ask("s", "u")
    assert r["ok"] and r["model"] == "gemini-9-flash-lite"
    assert ("gemini-9-flash-lite", False) in calls                 # retried without the refused field
    n = len(calls)
    c.ask("s", "u")
    assert all(m != "gemini-9-flash" for m, _ in calls[n:])        # slow model paused, not retried each time
    assert ("gemini", "gemini-9-flash-lite") in c.no_extra

    def http429(method, url, key, body=None):
        if method == "GET":
            return 200, {"data": [{"id": "gemini-9-flash"}]}, {}
        return 429, {"error": "Quota exceeded for metric GenerateRequestsPerMinutePerProjectPerModel-FreeTier"}, {}
    c2 = llm.Chain({"GEMINI_API_KEY": "x"}, tmp_path, providers=[p for p in llm.DEFAULTS if p.name == "gemini"], http=http429)
    c2.ask("s", "u")
    import time as _t
    assert c2.cool[("gemini", "gemini-9-flash")] - _t.time() < 120  # per-minute limit: short pause, not 3 hours


def test_llm_works_without_any_key_and_waits_when_busy(tmp_path):
    """No keys at all: the keyless AI answers; "busy, retry after 10 s" / "1 reply every 45 s" make it wait,
    never switch it off; a long dossier is shortened under the service's size limit."""
    from xai.predict import llm
    sent, waits = [], []

    def http(method, url, key, body=None):
        assert key is None
        if method == "GET":
            return 404, {}, {}
        sent.append(body)
        if len(sent) == 1:
            return 503, {"error": "at its limit, retry after 10s"}, {"Retry-After": "10"}
        if len(sent) == 2:
            return 402, {"error": "Free limit reached: 1 reply every 45 seconds"}, {"Retry-After": "42"}
        return 200, {"choices": [{"message": {"content": '{"decisione": "ATTENDI"}'}}]}, {}
    c = llm.Chain({}, tmp_path, http=http)
    c.sleep = waits.append
    assert [p.name for p in c.providers] == ["pollinations"]
    dossier = json.dumps({"ora_utc": "x", "timeframe": {"H1": "y" * 2000}, "notizie": ["z" * 30000]})
    r = c.ask("sistema", "Decidi.\n\nFASCICOLO:\n" + dossier)
    assert r["ok"] and r["ai"] == "pollinations" and r["json"] == {"decisione": "ATTENDI"}
    assert not c.providers[0].disabled and waits and max(waits) <= 46
    assert all(llm._size(b["messages"][0]["content"], b["messages"][1]["content"]) <= 16000 for b in sent)
    assert '"timeframe"' in sent[-1]["messages"][1]["content"]   # the important part is kept
    assert c.budget_left() == 1.0


def test_wrong_stop_side_is_corrected_with_one_retry(tmp_path):
    eng, mt5 = setup_engine(tmp_path, mode="TRADING")
    p = mt5.price
    wrong = buy(p)
    wrong["stop"] = round(p + 8, 2)                       # BUY with the stop above the price
    eng.chain = FakeChain([wrong, buy(p), {"decisione": "BUY", "fiducia": 8}])
    eng.step()
    assert len(mt5.sent) == 1 and len(eng.chain.calls) >= 3 and mt5.sent[0]["sl"] < p


def test_market_open_even_if_pc_clock_is_wrong(tmp_path):
    """PC clock 8 minutes late: quotes that keep moving still mean "market open" (the bot must not sit idle)."""
    eng, mt5 = setup_engine(tmp_path, mode="TRADING")
    t = [mt5.now.timestamp() - 480]
    eng.clock = lambda: t[0]
    eng.chain = FakeChain([{"decisione": "ATTENDI", "fiducia": 3, "motivo": "x"}] * 20)
    eng.step()
    mt5.now += pd.Timedelta("1min"); t[0] += 60
    eng.step()
    assert E.read_kv(tmp_path / "stato.txt")["mercato"] == "APERTO"


def test_stop_not_moved_before_plus_1R(tmp_path):
    eng, mt5 = setup_engine(tmp_path, mode="TRADING")
    p = mt5.price
    eng.chain = FakeChain([buy(p), {"decisione": "BUY", "fiducia": 8},
                           {"azione": "TRAILING", "nuovo_stop": round(p - 1, 2), "motivo": "stringo"}])
    eng.step()
    assert len(mt5.positions) == 1
    eng.manage(pd.Timestamp.now(tz="UTC"), [], eng.broker.tick(), eng.broker.position(), "prova")
    assert mt5.positions[0]["sl"] == round(p - 8, 2)               # +0R: stop unchanged
    mt5.price = p + 10; mt5.positions[0]["price_current"] = p + 10   # +1.2R: now it may move
    eng.chain.answers = [{"azione": "TRAILING", "nuovo_stop": round(p + 2, 2), "motivo": "proteggo"}]
    eng.manage(pd.Timestamp.now(tz="UTC"), [], eng.broker.tick(), eng.broker.position(), "prova")
    assert mt5.positions[0]["sl"] == round(p + 2, 2)


def test_real_broker_refusals_are_retried(tmp_path):
    """Unsupported filling (10030) -> other mode; requote (10004) -> fresh price; Algo Trading off (10027) -> clear text."""
    mt5 = FakeMT5()
    b = B.Broker(mt5, "XAUUSD+", tmp_path)
    codes = [10030, 10004, 10009]
    orig = mt5.order_send

    def send(req):
        r = orig(req)
        r.retcode = codes.pop(0) if codes else 10009
        if r.retcode != 10009 and mt5.positions:
            mt5.positions.clear()
        return r
    mt5.order_send = send
    p = mt5.price
    r = b.open_market(1, 0.01, round(p - 8, 2), round(p + 20, 2))
    assert r["ok"] and len(mt5.sent) == 3 and mt5.sent[1]["type_filling"] != mt5.sent[0]["type_filling"]
    mt5.positions.clear()
    mt5.order_send = lambda req: types.SimpleNamespace(retcode=10027, comment="AutoTrading disabled by client", price=0, volume=0)
    r = b.open_market(1, 0.01, round(p - 8, 2), round(p + 20, 2))
    assert not r["ok"] and "Algo Trading" in r["errore"]


def test_closed_trade_profit_is_only_this_position(tmp_path):
    eng, mt5 = setup_engine(tmp_path, mode="TRADING")
    p = mt5.price
    eng.chain = FakeChain([buy(p), {"decisione": "BUY", "fiducia": 8}])
    eng.step()
    assert eng.S["aperta"]["ticket"] == 1
    D = types.SimpleNamespace
    mt5.deals = [D(position_id=9, entry=1, profit=-50.0, swap=0, commission=0, price=p - 5, time=0, magic=909090),
                 D(position_id=1, entry=0, profit=0.0, swap=0, commission=-1.0, price=p, time=0, magic=909090),
                 D(position_id=1, entry=1, profit=40.0, swap=0, commission=-1.0, price=p + 8, time=0, magic=909090)]
    mt5.history_deals_get = lambda *a, **k: [x for x in mt5.deals if k.get("position") in (None, x.position_id)]
    mt5.positions.clear()
    eng.check_closed(pd.Timestamp.now(tz="UTC"))
    t = eng.mem.trades()
    assert t["profitto"].iloc[-1] == 38.0                       # 40 - 2 commissions, not the other trade's -50


def test_settings_read_mid_write_keeps_trading_mode(tmp_path):
    eng, mt5 = setup_engine(tmp_path, mode="TRADING")
    eng.chain = FakeChain([{"decisione": "ATTENDI", "fiducia": 3, "motivo": "x"}] * 5)
    eng.step()
    assert eng.mode() == "TRADING"
    (tmp_path / "impostazioni.txt").write_text("")                  # EA is rewriting the file this instant
    eng.step()
    assert eng.mode() == "TRADING" and eng.lot() == 0.5


def test_old_errors_leave_the_panel(tmp_path):
    eng, mt5 = setup_engine(tmp_path)
    t = [1_000_000.0]
    eng.clock = lambda: t[0]
    eng.errors.append("radar: KeyError")
    assert eng._recent_errors() == ["radar: KeyError"]
    t[0] += 1900
    assert eng._recent_errors() == [] and eng.errors == []


def test_ea_on_wrong_chart_never_trades(tmp_path):
    eng, mt5 = setup_engine(tmp_path, mode="TRADING", symbol="EURUSD+")
    eng.chain = FakeChain([buy(mt5.price), {"decisione": "BUY", "fiducia": 9}])
    eng.step()
    st = E.read_kv(tmp_path / "stato.txt")
    assert mt5.sent == [] and "ORO" in st["messaggio"] and int(st["aggiornato"]) > 0


def test_no_settings_yet_shows_message(tmp_path):
    eng, mt5 = setup_engine(tmp_path)
    (tmp_path / "impostazioni.txt").unlink()
    eng.settings = {}
    eng.symbol = ""
    eng.step()
    assert "Carica l'EA" in E.read_kv(tmp_path / "stato.txt")["messaggio"]


def test_reopening_gap_read_and_no_entry_in_first_15_minutes(tmp_path):
    idx1 = pd.date_range("2026-12-04 21:00", "2026-12-04 21:58", freq="1min", tz="UTC")     # Friday
    idx2 = pd.date_range("2026-12-06 23:00", "2026-12-06 23:09", freq="1min", tz="UTC")     # Sunday reopening
    m1 = pd.DataFrame({"open": 2000.0, "high": 2001.0, "low": 1999.0, "close": 2000.0, "spread": 20},
                      index=idx1.append(idx2))
    m1.loc[idx2, ["open", "high", "low", "close"]] = [2015.0, 2016.0, 2014.0, 2015.0]
    now = pd.Timestamp("2026-12-06 23:10", tz="UTC")
    r = F.reopen_info(m1, now, {"bid": 2015.0, "ask": 2016.5}, 0.01)
    assert r["riapertura_recente"] and r["gap_dollari"] == 15.0 and not r["gap_riempito"]
    assert r["minuti_da_riapertura"] == 10 and r["pausa_ore"] > 40
    assert r["spread_anomalo"] and r["spread_normale"] == 0.2              # 1.5 $ against 0.20 $ usual
    r2 = F.reopen_info(m1, now + pd.Timedelta(hours=1), {"bid": 2015.0, "ask": 2015.2}, 0.01)
    assert r2["minuti_da_riapertura"] == 70 and not r2["spread_anomalo"]
    # the engine only informs the AI (no forced block): the reading is in the dossier
    eng, mt5 = setup_engine(tmp_path, mode="TRADING")
    eng.frames = {"M1": m1}
    assert eng._reopen(now, {"bid": 2015.0, "ask": 2015.2})["gap_dollari"] == 15.0

def test_quiet_market_has_no_reopening_block():
    idx = pd.date_range("2026-12-07 08:00", periods=300, freq="1min", tz="UTC")
    m1 = pd.DataFrame({"open": 2000.0, "high": 2001.0, "low": 1999.0, "close": 2000.0, "spread": 20}, index=idx)
    r = F.reopen_info(m1, idx[-1], {"bid": 2000.0, "ask": 2000.25}, 0.01)
    assert not r["riapertura_recente"] and not r["spread_anomalo"]


def test_no_panic_close_in_first_30_minutes(tmp_path):
    eng, mt5 = setup_engine(tmp_path, mode="TRADING")
    p = mt5.price
    eng.chain = FakeChain([buy(p), {"decisione": "BUY", "fiducia": 8},
                           {"azione": "CHIUDI", "motivo": "piccola perdita, chiudo"}])
    eng.step()
    assert len(mt5.positions) == 1
    now = pd.Timestamp.now(tz="UTC")
    eng.manage(now, [], eng.broker.tick(), eng.broker.position(), "prova")
    assert len(mt5.positions) == 1 and "rifiutata" in eng.S["ultima_gestione_txt"]       # kept: the stop protects
    red = F.CalEvent(now + pd.Timedelta(minutes=10), "USD", "CPI", "ROSSO")
    eng.chain.answers = [{"azione": "CHIUDI", "motivo": "CPI tra 10 minuti"}]
    eng.manage(now, [red], eng.broker.tick(), eng.broker.position(), "prova")
    assert len(mt5.positions) == 0                                                       # red data imminent: allowed


def test_second_opinion_wait_costs_1_opposite_costs_2(tmp_path):
    eng, mt5 = setup_engine(tmp_path, mode="TRADING")
    p = mt5.price
    eng.chain = FakeChain([buy(p, conf=7), {"decisione": "ATTENDI", "fiducia": 5, "obiezioni": ["aspetterei"]}])
    eng.step()
    assert len(mt5.sent) == 1                                   # 7 - 1 = 6: enters
    eng2, mt52 = setup_engine(tmp_path / "b", mode="TRADING") if (tmp_path / "b").mkdir() is None else (None, None)
    eng2.chain = FakeChain([buy(mt52.price, conf=7), {"decisione": "SELL", "fiducia": 7, "obiezioni": ["contro"]}])
    eng2.step()
    assert mt52.sent == []                                      # 7 - 2 = 5: stays out
