"""Generic MetaTrader 5 adapter for XAUUSD PREDICT AI: any broker, demo or live, through the official MetaTrader5
Python package attached to the terminal the user has open.

Broker-agnostic by construction:
- symbols are resolved by name pattern among the broker's own symbols (suffixes like "+", ".a", "m", "-ECN"...);
- the server clock offset is MEASURED from a fresh tick (server time - UTC, rounded to 30 min), saved, and used to
  convert bar times to UTC; when the market is closed the saved value (or the history-based rule) is used;
- filling mode, volume step/min/max and minimum stop distance come from the symbol's own specification.
Hard rules enforced HERE (not in the AI): only the chart symbol, only market orders, stop loss mandatory and sent
with the order, stop only moved closer, never adding/averaging (one position), partial closes on the volume step.
"""
from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

MAGIC = 909090
COMMENT = "PREDICT_AI"

ALIASES = {
    "DXY": ["DXY", "USDX", "USDINDEX", "DOLLARINDEX", "DX"], "EURUSD": ["EURUSD"], "GBPUSD": ["GBPUSD"],
    "USDJPY": ["USDJPY"], "USDCHF": ["USDCHF"], "AUDUSD": ["AUDUSD"], "NZDUSD": ["NZDUSD"], "USDCAD": ["USDCAD"],
    "USDCNH": ["USDCNH"], "XAGUSD": ["XAGUSD", "SILVER"], "XAUEUR": ["XAUEUR"], "XAUJPY": ["XAUJPY"],
    "XAUAUD": ["XAUAUD"], "US10Y": ["US10Y", "UST10Y", "USTNOTE", "TNOTE", "US10YR", "UST10"],
    "SPX": ["US500", "SPX500", "SP500", "USA500", "SPX"], "NDX": ["NAS100", "USTEC", "US100", "NDX100", "NQ100"],
    "VIX": ["VIX", "VOLX"], "WTI": ["USOIL", "XTIUSD", "WTI", "USOUSD", "CRUDE", "OILUSD"],
    "BTC": ["BTCUSD", "BITCOIN", "BTCUSDT"],
}
TFS = {"M1": "TIMEFRAME_M1", "M5": "TIMEFRAME_M5", "M15": "TIMEFRAME_M15", "M30": "TIMEFRAME_M30",
       "H1": "TIMEFRAME_H1", "H4": "TIMEFRAME_H4", "D1": "TIMEFRAME_D1"}


def _norm(s: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", s.upper())


def resolve_symbols(names: list[str], wanted: dict = ALIASES, max_suffix: int = 5) -> dict:
    """Broker symbol for each market: exact normalised match first, then alias + short suffix/prefix."""
    norm = {n: _norm(n) for n in names}
    out = {}
    for key, aliases in wanted.items():
        best = None
        for a in aliases:
            for n, nn in norm.items():
                if nn == a:
                    best = (0, len(n), n)
                elif nn.startswith(a) and len(nn) - len(a) <= max_suffix and not nn[len(a):len(a) + 1].isdigit():
                    cand = (1 + len(nn) - len(a), len(n), n)
                    best = cand if best is None or cand < best else best
            if best and best[0] == 0:
                break
        if best:
            out[key] = best[2]
    return out


def measured_offset(tick_server_secs: int, utc_now: float, max_age_s: int = 180) -> int | None:
    """server - UTC rounded to 30 min, only if the tick is fresh (market open)."""
    d = tick_server_secs - utc_now
    g = round(d / 1800.0) * 1800
    if -12 * 3600 <= g <= 14 * 3600 and abs(d - g) <= max_age_s:
        return int(g)
    return None


@dataclass
class Spec:
    digits: int
    point: float
    vol_min: float
    vol_max: float
    vol_step: float
    stops_level: int
    filling: int
    contract: float


class Broker:
    def __init__(self, mt5, symbol: str, state_dir: Path, magic: int = MAGIC):
        self.mt5, self.symbol, self.magic = mt5, symbol, magic
        self.state_file = Path(state_dir) / "offset_server.json"
        self.offset = self._load_offset()
        self.markets = {}

    # -------------------------------------------------------------- setup
    def _load_offset(self):
        try:
            return int(json.loads(self.state_file.read_text())["offset_s"])
        except Exception:  # noqa: BLE001
            return None

    def update_offset(self) -> int | None:
        t = self.mt5.symbol_info_tick(self.symbol)
        if t is not None:
            off = measured_offset(int(t.time), time.time())
            if off is not None and off != self.offset:
                self.offset = off
                self.state_file.parent.mkdir(parents=True, exist_ok=True)
                self.state_file.write_text(json.dumps({"offset_s": off, "misurato": time.time()}))
        if self.offset is None:                       # market closed at first start: estimate from history
            self.offset = self._offset_from_history()
        return self.offset

    def _offset_from_history(self) -> int:
        from ..servertime import ServerClock, infer_rule   # noqa: PLC0415
        r = self.mt5.copy_rates_from_pos(self.symbol, getattr(self.mt5, TFS["H1"]), 1, 6000)
        if r is None or len(r) < 200:
            return 7200
        rule = infer_rule(np.asarray(r["time"], dtype="int64")).get("rule")
        rule = rule if rule in ("NY_CLOSE", "EU_DST") or str(rule).startswith("FIXED") else "NY_CLOSE"
        return ServerClock(rule).offset_at(pd.Timestamp.now(tz="UTC"))

    def resolve_markets(self) -> dict:
        syms = self.mt5.symbols_get() or []
        names = [s.name for s in syms]
        found = resolve_symbols(names)
        gold_n = _norm(self.symbol)
        self.markets = {k: v for k, v in found.items() if _norm(v) != gold_n}
        for v in self.markets.values():
            self.mt5.symbol_select(v, True)
        return self.markets

    def spec(self) -> Spec:
        i = self.mt5.symbol_info(self.symbol)
        return Spec(int(i.digits), float(i.point), float(i.volume_min), float(i.volume_max), float(i.volume_step),
                    int(getattr(i, "trade_stops_level", 0) or 0), int(getattr(i, "filling_mode", 0) or 0),
                    float(getattr(i, "trade_contract_size", 100.0) or 100.0))

    # -------------------------------------------------------------- data
    def bars(self, symbol: str, tf: str, count: int) -> pd.DataFrame | None:
        """CLOSED bars (position 1 = last closed) with UTC index."""
        r = self.mt5.copy_rates_from_pos(symbol, getattr(self.mt5, TFS[tf]), 1, count)
        if r is None or len(r) == 0:
            return None
        df = pd.DataFrame(r)
        off = self.offset if self.offset is not None else 7200
        df.index = pd.to_datetime(df["time"].astype("int64") - off, unit="s", utc=True)
        df.index.name = "utc"
        return df[["open", "high", "low", "close", "tick_volume", "spread"]]

    def frames(self, counts: dict | None = None) -> dict:
        counts = counts or {"M1": 1500, "M5": 1500, "M15": 3000, "M30": 2000, "H1": 6000, "H4": 2000, "D1": 1500}
        out = {}
        for tf, n in counts.items():
            df = self.bars(self.symbol, tf, n)
            if df is not None and len(df):
                out[tf] = df
        return out

    def market_frames(self, tf: str = "M5", count: int = 400) -> dict:
        out = {}
        for k, s in self.markets.items():
            df = self.bars(s, tf, count)
            if df is not None and len(df) > 20:
                out[k] = df
        return out

    def tick(self) -> dict | None:
        t = self.mt5.symbol_info_tick(self.symbol)
        if t is None:
            return None
        sp = self.spec()
        return {"bid": float(t.bid), "ask": float(t.ask), "spread_$": round(float(t.ask - t.bid), sp.digits),
                "time_server": int(t.time)}

    def account(self) -> dict:
        a = self.mt5.account_info()
        mode = {0: "DEMO", 1: "CONTEST", 2: "REALE"}.get(int(getattr(a, "trade_mode", 0)), "?")
        return {"saldo": float(a.balance), "equity": float(a.equity), "valuta": str(a.currency), "tipo_conto": mode,
                "broker": str(getattr(a, "company", "")), "leva": int(getattr(a, "leverage", 0) or 0),
                "trading_consentito": bool(getattr(a, "trade_allowed", True))}

    def position(self) -> dict | None:
        ps = self.mt5.positions_get(symbol=self.symbol) or []
        ps = [p for p in ps if int(p.magic) == self.magic]
        if not ps:
            return None
        p = ps[0]
        return {"ticket": int(p.ticket), "verso": "BUY" if int(p.type) == 0 else "SELL", "lotti": float(p.volume),
                "entrata": float(p.price_open), "stop": float(p.sl), "obiettivo": float(p.tp),
                "prezzo": float(p.price_current), "profitto": float(p.profit), "swap": float(getattr(p, "swap", 0.0)),
                "aperta_server": int(p.time)}

    def last_closed_deal(self, ticket: int) -> dict | None:
        now = time.time() + 86400 * 2
        deals = self.mt5.history_deals_get(position=ticket) or []
        if not deals:
            return None
        out = [d for d in deals if int(getattr(d, "entry", 0)) in (1, 3)]
        if not out:
            return None
        prof = sum(float(d.profit) + float(getattr(d, "swap", 0)) + float(getattr(d, "commission", 0)) for d in deals)
        return {"prezzo_uscita": float(out[-1].price), "profitto": round(prof, 2), "ora_server": int(out[-1].time),
                "_now": now}

    # -------------------------------------------------------------- orders (hard rules live here)
    def norm_volume(self, v: float, sp: Spec | None = None) -> float:
        sp = sp or self.spec()
        steps = np.floor(v / sp.vol_step + 1e-9)
        return round(float(min(max(steps * sp.vol_step, 0.0), sp.vol_max)), 8)

    def _filling(self, sp: Spec):
        m = self.mt5
        if sp.filling & 1:
            return m.ORDER_FILLING_FOK
        if sp.filling & 2:
            return m.ORDER_FILLING_IOC
        return m.ORDER_FILLING_RETURN

    def _min_stop(self, sp: Spec) -> float:
        return sp.stops_level * sp.point

    def open_market(self, direction: int, lot: float, sl: float, tp: float | None, why: str = "") -> dict:
        if self.position() is not None:
            return {"ok": False, "errore": "posizione gia' aperta: niente aggiunte o mediazioni"}
        sp = self.spec()
        vol = self.norm_volume(lot, sp)
        if vol < sp.vol_min:
            return {"ok": False, "errore": f"lotto {lot} sotto il minimo del broker {sp.vol_min}"}
        t = self.mt5.symbol_info_tick(self.symbol)
        price = float(t.ask if direction > 0 else t.bid)
        if sl is None or (direction > 0 and sl >= price) or (direction < 0 and sl <= price):
            return {"ok": False, "errore": "stop mancante o dal lato sbagliato"}
        if abs(price - sl) < self._min_stop(sp):
            return {"ok": False, "errore": "stop piu' vicino della distanza minima del broker"}
        if tp is not None and ((direction > 0 and tp <= price) or (direction < 0 and tp >= price)):
            tp = None
        req = {"action": self.mt5.TRADE_ACTION_DEAL, "symbol": self.symbol, "volume": vol,
               "type": self.mt5.ORDER_TYPE_BUY if direction > 0 else self.mt5.ORDER_TYPE_SELL, "price": price,
               "sl": round(sl, sp.digits), "tp": round(tp, sp.digits) if tp else 0.0, "deviation": 30,
               "magic": self.magic, "comment": COMMENT, "type_time": self.mt5.ORDER_TIME_GTC,
               "type_filling": self._filling(sp)}
        return self._send(req)

    def modify_sl_tp(self, new_sl: float | None = None, new_tp: float | None = None) -> dict:
        p = self.position()
        if p is None:
            return {"ok": False, "errore": "nessuna posizione"}
        sp = self.spec()
        d = 1 if p["verso"] == "BUY" else -1
        sl = p["stop"]
        if new_sl is not None:
            closer = (new_sl - sl) * d > 0 if sl else True
            if not closer:
                return {"ok": False, "errore": "lo stop si puo' solo avvicinare"}
            if (d > 0 and new_sl >= p["prezzo"]) or (d < 0 and new_sl <= p["prezzo"]):
                return {"ok": False, "errore": "stop oltre il prezzo attuale"}
            if abs(p["prezzo"] - new_sl) < self._min_stop(sp):
                return {"ok": False, "errore": "stop piu' vicino della distanza minima del broker"}
            sl = new_sl
        tp = p["obiettivo"] if new_tp is None else new_tp
        req = {"action": self.mt5.TRADE_ACTION_SLTP, "symbol": self.symbol, "position": p["ticket"],
               "sl": round(sl, sp.digits), "tp": round(tp, sp.digits) if tp else 0.0, "magic": self.magic}
        return self._send(req)

    def close(self, fraction: float = 1.0) -> dict:
        p = self.position()
        if p is None:
            return {"ok": False, "errore": "nessuna posizione"}
        sp = self.spec()
        vol = p["lotti"] if fraction >= 0.999 else self.norm_volume(p["lotti"] * fraction, sp)
        if vol < sp.vol_min:
            return {"ok": False, "errore": f"parziale troppo piccolo per il passo del broker ({sp.vol_step})"}
        if p["lotti"] - vol < sp.vol_min - 1e-9 and vol < p["lotti"]:
            vol = p["lotti"]
        t = self.mt5.symbol_info_tick(self.symbol)
        buy = p["verso"] == "BUY"
        req = {"action": self.mt5.TRADE_ACTION_DEAL, "symbol": self.symbol, "volume": vol, "position": p["ticket"],
               "type": self.mt5.ORDER_TYPE_SELL if buy else self.mt5.ORDER_TYPE_BUY,
               "price": float(t.bid if buy else t.ask), "deviation": 30, "magic": self.magic, "comment": COMMENT,
               "type_time": self.mt5.ORDER_TIME_GTC, "type_filling": self._filling(sp)}
        return self._send(req)

    def _send(self, req: dict) -> dict:
        """Send with the fixes a real broker may need: another filling mode (10030), a fresh price after a
        requote / price change / no quotes (10004, 10020, 10021). Clear message when Algo Trading is off (10027)."""
        m = self.mt5
        fillings = [req.get("type_filling")] + [f for f in (m.ORDER_FILLING_FOK, m.ORDER_FILLING_IOC,
                                                             m.ORDER_FILLING_RETURN) if f != req.get("type_filling")]
        r, tries = None, 0
        while tries < 6:
            tries += 1
            r = m.order_send(req)
            if r is None:
                return {"ok": False, "errore": f"order_send: {m.last_error()}"}
            rc = int(r.retcode)
            if rc == 10030 and "type_filling" in req and len(fillings) > 1:
                fillings.pop(0)
                req = {**req, "type_filling": fillings[0]}
                continue
            if rc in (10004, 10020, 10021) and req.get("action") == m.TRADE_ACTION_DEAL and tries <= 3:
                time.sleep(0.5)
                t = m.symbol_info_tick(self.symbol)
                if t is not None:
                    buy = req.get("type") == m.ORDER_TYPE_BUY
                    req = {**req, "price": float(t.ask if buy else t.bid)}
                continue
            break
        rc = int(r.retcode)
        ok = rc in (10008, 10009, 10010)          # placed / done / done partially
        out = {"ok": ok, "retcode": rc, "commento": str(getattr(r, "comment", "")),
               "prezzo": float(getattr(r, "price", 0.0) or 0.0), "volume": float(getattr(r, "volume", 0.0) or 0.0)}
        if rc == 10027:
            out["errore"] = "Algo Trading SPENTO in MetaTrader: premi il pulsante Algo Trading (deve essere verde)"
        elif not ok:
            out["errore"] = f"broker ha rifiutato (codice {rc}: {out['commento']})"
        return out
