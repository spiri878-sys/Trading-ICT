"""SIMULAZIONE, solo per collaudare il kit su un PC senza MetaTrader 5 (python fase2_check.py --simulate).

Contiene un finto terminale MT5 (dati sintetici, orologio server NY_CLOSE) e un finto Executor scritto in Python
che imita le regole del file decision.json. Un rapporto prodotto con --simulate NON vale come prova: il PDF porta la
scritta SIMULAZIONE su ogni pagina e il verdetto e' sempre NON VALIDO.
"""
from __future__ import annotations

import json
import sys
import threading
import time
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))
sys.path.insert(0, str(ROOT / "tests"))

import fake_mt5  # noqa: E402
from xai import protocol as P  # noqa: E402
from xai.servertime import ServerClock  # noqa: E402


def build(work: Path, rule="NY_CLOSE"):
    import pandas as pd  # noqa: PLC0415
    now = pd.Timestamp.now(tz="UTC").floor("s")
    m = fake_mt5.make(rule, start=str((now - pd.Timedelta(days=500)).date()), end=str(now.date()), now=now.tz_localize(None),
                      symbols=("XAUUSD",))
    data = work / "sim_data"
    common = work / "sim_common"
    (data / "MQL5").mkdir(parents=True, exist_ok=True)
    (common / "Files" / "XAI").mkdir(parents=True, exist_ok=True)
    m.__version__ = "SIM"
    m.ACCOUNT_TRADE_MODE_DEMO = 0
    m.terminal_info = lambda: types.SimpleNamespace(
        company="SIMULAZIONE (nessun broker)", name="SIM", path=str(work / "sim_terminal"), data_path=str(data),
        commondata_path=str(common), build=0, maxbars=100000, connected=True, trade_allowed=False,
        tradeapi_disabled=False, dlls_allowed=False, ping_last=0, retransmission=0.0)
    m.version = lambda: (500, 0, "SIM")
    m.account_info = lambda: types.SimpleNamespace(
        login=12345678, trade_mode=0, server="SIM-Demo", company="SIMULAZIONE", currency="USD", leverage=500,
        margin_mode=2, balance=10000.0, equity=10000.0, trade_allowed=True, trade_expert=True, name="Nome Finto")
    m.positions_get = lambda **k: ()
    m.orders_get = lambda **k: ()
    m.symbols_get = lambda group="*": (types.SimpleNamespace(name="XAUUSD"),)
    last = float(m._base.close.iloc[-1])
    m.symbol_info = lambda s: types.SimpleNamespace(
        name=s, point=0.01, digits=2, spread=25, spread_float=True, trade_contract_size=100.0, volume_min=0.01,
        volume_max=100.0, volume_step=0.01, trade_mode=4, trade_stops_level=0, trade_freeze_level=0,
        swap_long=-50.0, swap_short=20.0, trade_tick_value=1.0, trade_tick_size=0.01, currency_margin="XAU",
        currency_profit="USD", filling_mode=2, trade_calc_mode=0, description="Gold (SIM)", path="SIM\\XAUUSD",
        visible=True, bid=last, ask=last + 0.25)
    clock = ServerClock(rule)

    def tick(sym):                                   # live tick 1 s old, server clock
        t = clock.server_secs(pd.Timestamp.now(tz="UTC") - pd.Timedelta(seconds=1))
        return types.SimpleNamespace(time=t, bid=last, ask=last + 0.25, time_msc=t * 1000, volume_real=0.0)
    m.symbol_info_tick = tick
    m._initialize = m.initialize
    m.initialize = lambda *a, **k: m._initialize()
    return m, SimExecutor(common / "Files" / "XAI", clock, "XAUUSD")


class SimExecutor:
    """Finto Executor (stesse regole di HandleDecision in XAI_Executor.mq5, ma in Python)."""

    def __init__(self, folder: Path, clock, symbol):
        self.dir, self.clock, self.symbol = folder, clock, symbol
        self.executed, self.last_veto, self.running = [], "", False
        self._th = None

    def start(self):
        if self.running:
            return
        self.running = True
        self._th = threading.Thread(target=self._loop, daemon=True)
        self._th.start()

    def stop(self):
        self.running = False

    def _state(self):
        now = int(time.time())
        s = {"schema": "xai.exec_state", "version": 1, "ea_version": "0.4.0-SIM", "heartbeat_utc": now,
             "server_time": now + self.clock.offset_at(__import__("pandas").Timestamp(now, unit="s", tz="UTC")),
             "status": "SIM", "last_veto": self.last_veto, "kill_switch": 0, "is_real": 0, "enable_trading": 0,
             "terminal_trade_allowed": 0, "ea_trade_allowed": 0, "executed": ",".join(self.executed),
             "eff_fixed_lot": 0.01, "eff_lot_mode": "FIXED_LOT", "max_lot_cap": 0.1, "pos_present": 0}
        P.write_atomic(self.dir / "exec_state.json", json.dumps(s))

    def _decision(self):
        f = self.dir / "decision.json"
        if not f.exists():
            return
        code, d = P.parse(f.read_text())
        if code != P.OK:
            if code != P.FILE_PARTIAL:
                self.last_veto = "decision " + code
            return
        if d["decision_id"] in self.executed:
            return
        ctx = P.Context(now_utc=int(time.time()), symbol=self.symbol, market_price=d["entry"], max_entry_dist=0.5,
                        max_ttl_sec=180)
        code = P.validate(d, ctx)
        if code == P.OK:
            code = "TRADING_DISABLED_INPUT"
        self.executed.append(d["decision_id"])
        P.write_atomic(self.dir / "result.json", json.dumps({"schema": "xai.result", "version": 1,
                                                              "decision_id": d["decision_id"], "code": code}))

    def _loop(self):
        while self.running:
            self._decision()
            self._state()
            time.sleep(1)
