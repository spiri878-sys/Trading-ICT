"""Virtual position for OBSERVATION mode, and path simulation for the report card (alternative management,
missed opportunities). Same interface as broker.Broker for the order functions, so the trader code is identical
in observation and in trading. Conservative: if stop and target are both inside one bar, the stop counts first."""
from __future__ import annotations

import numpy as np
import pandas as pd


class VirtualBroker:
    def __init__(self, contract: float = 100.0, vol_step: float = 0.01, vol_min: float = 0.01, digits: int = 2):
        self.contract, self.vol_step, self.vol_min, self.digits = contract, vol_step, vol_min, digits
        self.pos = None
        self.closed = []                     # finished virtual trades (dicts)
        self.bid = self.ask = None
        self._ticket = 0

    def set_price(self, bid: float, ask: float, t: pd.Timestamp, bar_high: float | None = None,
                  bar_low: float | None = None):
        """New prices. bar_high/low = extremes since the last call (M1 bar) to catch stops/targets between calls."""
        self.bid, self.ask = bid, ask
        p = self.pos
        if p is None:
            return
        buy = p["verso"] == "BUY"
        hi = max(bar_high if bar_high is not None else bid, bid)
        lo = min(bar_low if bar_low is not None else bid, bid)
        hit_sl = (lo <= p["stop"]) if buy else (hi + (ask - bid) >= p["stop"])
        hit_tp = bool(p["obiettivo"]) and ((hi >= p["obiettivo"]) if buy else (lo + (ask - bid) <= p["obiettivo"]))
        if hit_sl:
            self._finish(p["stop"], t, "STOP")
        elif hit_tp:
            self._finish(p["obiettivo"], t, "OBIETTIVO")
        else:
            p["prezzo"] = bid if buy else ask
            p["profitto"] = round(((p["prezzo"] - p["entrata"]) if buy else (p["entrata"] - p["prezzo"]))
                                  * p["lotti"] * self.contract + p["realizzato"], 2)

    def _finish(self, price, t, why, vol=None):
        p = self.pos
        buy = p["verso"] == "BUY"
        v = p["lotti"] if vol is None else vol
        pl = ((price - p["entrata"]) if buy else (p["entrata"] - price)) * v * self.contract
        p["realizzato"] += pl
        p["uscite"].append({"ora": str(t), "prezzo": round(price, self.digits), "lotti": v, "motivo": why})
        if vol is None or v >= p["lotti"] - 1e-9:
            p.update(chiusa=str(t), prezzo_uscita=round(price, self.digits), profitto=round(p["realizzato"], 2),
                     motivo_uscita=why)
            self.closed.append(p)
            self.pos = None
        else:
            p["lotti"] = round(p["lotti"] - v, 8)

    # ---- same interface as Broker
    def position(self):
        return None if self.pos is None else dict(self.pos)

    def open_market(self, direction, lot, sl, tp, why="", t=None):
        if self.pos is not None:
            return {"ok": False, "errore": "posizione gia' aperta: niente aggiunte o mediazioni"}
        price = self.ask if direction > 0 else self.bid
        if sl is None or (direction > 0 and sl >= price) or (direction < 0 and sl <= price):
            return {"ok": False, "errore": "stop mancante o dal lato sbagliato"}
        vol = round(np.floor(lot / self.vol_step + 1e-9) * self.vol_step, 8)
        if vol < self.vol_min:
            return {"ok": False, "errore": "lotto sotto il minimo"}
        self._ticket += 1
        self.pos = {"ticket": self._ticket, "verso": "BUY" if direction > 0 else "SELL", "lotti": vol,
                    "lotti_iniziali": vol, "entrata": price, "stop": sl, "stop_iniziale": sl,
                    "obiettivo": tp or 0.0, "prezzo": price, "profitto": 0.0, "realizzato": 0.0, "aperta": str(t),
                    "uscite": [], "virtuale": True}
        return {"ok": True, "prezzo": price, "volume": vol}

    def modify_sl_tp(self, new_sl=None, new_tp=None):
        p = self.pos
        if p is None:
            return {"ok": False, "errore": "nessuna posizione"}
        d = 1 if p["verso"] == "BUY" else -1
        if new_sl is not None:
            if (new_sl - p["stop"]) * d <= 0:
                return {"ok": False, "errore": "lo stop si puo' solo avvicinare"}
            cur = self.bid if d > 0 else self.ask
            if (new_sl - cur) * d >= 0:
                return {"ok": False, "errore": "stop oltre il prezzo attuale"}
            p["stop"] = new_sl
        if new_tp is not None:
            p["obiettivo"] = new_tp
        return {"ok": True}

    def close(self, fraction=1.0, t=None):
        p = self.pos
        if p is None:
            return {"ok": False, "errore": "nessuna posizione"}
        price = self.bid if p["verso"] == "BUY" else self.ask
        if fraction >= 0.999:
            self._finish(price, t, "CHIUSURA AI")
            return {"ok": True, "prezzo": price}
        v = round(np.floor(p["lotti"] * fraction / self.vol_step + 1e-9) * self.vol_step, 8)
        if v < self.vol_min:
            return {"ok": False, "errore": f"parziale troppo piccolo per il passo ({self.vol_step})"}
        if p["lotti"] - v < self.vol_min - 1e-9:
            self._finish(price, t, "CHIUSURA AI")
        else:
            self._finish(price, t, "PARZIALE AI", vol=v)
        return {"ok": True, "prezzo": price}


def simulate(bars: pd.DataFrame, t0: pd.Timestamp, direction: int, entry: float, stop: float, target: float | None,
             max_hours: float | None = None, spread: float = 0.0) -> dict:
    """Outcome in R of a trade entered at t0 with fixed stop/target on later bars (stop first when both in a bar).
    Returns {"stato": "CHIUSO"/"IN_CORSO", "R": ..., "uscita": ...}."""
    risk = abs(entry - stop)
    if risk <= 0:
        return {"stato": "ERRORE", "R": None}
    b = bars[bars.index >= t0]
    if max_hours is not None:
        end = t0 + pd.Timedelta(hours=max_hours)
        b_lim = b[b.index < end]
    else:
        b_lim, end = b, None
    for ts, r in b_lim.iterrows():
        hi, lo = float(r["high"]), float(r["low"])
        if direction > 0:
            if lo <= stop:
                return {"stato": "CHIUSO", "R": -1.0, "uscita": str(ts), "motivo": "STOP"}
            if target and hi >= target:
                return {"stato": "CHIUSO", "R": round((target - entry) / risk, 3), "uscita": str(ts), "motivo": "OBIETTIVO"}
        else:
            if hi + spread >= stop:
                return {"stato": "CHIUSO", "R": -1.0, "uscita": str(ts), "motivo": "STOP"}
            if target and lo + spread <= target:
                return {"stato": "CHIUSO", "R": round((entry - target) / risk, 3), "uscita": str(ts), "motivo": "OBIETTIVO"}
    if end is not None and len(b) and b.index[-1] >= end and len(b_lim):
        last = float(b_lim["close"].iloc[-1])
        return {"stato": "CHIUSO", "R": round((last - entry) * direction / risk, 3), "uscita": str(b_lim.index[-1]),
                "motivo": "TEMPO"}
    return {"stato": "IN_CORSO", "R": None}
