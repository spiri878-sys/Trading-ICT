"""M5c - Execution intelligence (reference; MQL5 twin: mql5/Include/XAI/ExecStats.mqh).

- MT5 return codes classified: DONE / PARTIAL / TRANSIENT (retry with a fresh tick, same decision id) /
  UNCERTAIN (never retry blindly: check positions first) / REJECT;
- after the fill: adverse slippage and R:R recomputed at the real price; below threshold -> close (policy);
- statistics of slippage, latency and rejections by session; anomalous broker conditions block new entries.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from statistics import median

from . import sessions as SS

DONE_CODES = {10008, 10009}                    # PLACED, DONE
PARTIAL_CODES = {10010}                        # DONE_PARTIAL
TRANSIENT_CODES = {10004, 10020, 10021}        # REQUOTE, PRICE_CHANGED, PRICE_OFF
UNCERTAIN_CODES = {10012, 10031, 0}            # TIMEOUT, NO_CONNECTION, no answer


def classify(retcode: int) -> str:
    if retcode in DONE_CODES:
        return "DONE"
    if retcode in PARTIAL_CODES:
        return "PARTIAL"
    if retcode in TRANSIENT_CODES:
        return "TRANSIENT"
    if retcode in UNCERTAIN_CODES:
        return "UNCERTAIN"
    return "REJECT"


def next_step(retcode: int, attempts: int, max_retries: int, position_with_id_exists: bool) -> str:
    """What the Executor does after an OrderSend answer."""
    if position_with_id_exists:
        return "DONE"                              # whatever the answer said, the position exists: never resend
    k = classify(retcode)
    if k in ("DONE", "PARTIAL"):
        return k
    if k == "UNCERTAIN":
        return "CHECK_POSITIONS"                   # then STOP: an uncertain order is never repeated
    if k == "TRANSIENT" and attempts < max_retries:
        return "RETRY"
    return "STOP"


def after_fill(side: int, requested: float, filled: float, sl: float, tp: float, point: float,
               min_rr: float, rr_tolerance: float = 0.1):
    """Adverse slippage in points (>0 = worse than requested) and R:R at the fill."""
    slip = (filled - requested) * side / point
    risk = (filled - sl) * side
    reward = (tp - filled) * side
    if risk <= 0:
        return {"slippage_pts": slip, "rr": 0.0, "action": "CLOSE_STOP_CROSSED"}
    rr = reward / risk
    action = "KEEP" if rr >= min_rr - rr_tolerance else "CLOSE_RR_AFTER_FILL"
    return {"slippage_pts": slip, "rr": rr, "action": action}


def session(utc_ts) -> str:
    """Session group of an order (epoch seconds or UTC timestamp): the single definition in sessions.py
    (ASIA / LONDON / OVERLAP / NEW_YORK / OFF, daylight saving included)."""
    return SS.group(utc_ts)


@dataclass
class ExecStats:
    window: int = 20
    max_reject_rate: float = 0.3
    max_median_slip_pts: float = 30
    max_median_latency_ms: float = 1500
    events: deque = field(default_factory=lambda: deque(maxlen=500))

    def record(self, utc_ts, retcode: int, slippage_pts: float, latency_ms: float, spread_pts: float):
        self.events.append({"session": session(utc_ts), "kind": classify(retcode), "slip": slippage_pts,
                            "lat": latency_ms, "spread": spread_pts})

    def by_session(self):
        out = {}
        for e in self.events:
            d = out.setdefault(e["session"], {"n": 0, "rejects": 0, "slip": [], "lat": [], "spread": []})
            d["n"] += 1
            d["rejects"] += e["kind"] in ("REJECT", "UNCERTAIN")
            if e["kind"] in ("DONE", "PARTIAL"):
                d["slip"].append(e["slip"]); d["lat"].append(e["lat"])
            d["spread"].append(e["spread"])
        return {s: {"n": d["n"], "reject_rate": d["rejects"] / d["n"],
                    "median_slip_pts": median(d["slip"]) if d["slip"] else None,
                    "median_latency_ms": median(d["lat"]) if d["lat"] else None,
                    "median_spread_pts": median(d["spread"])} for s, d in out.items()}

    def anomaly(self):
        """Broker conditions anomalous on the last `window` orders -> block new entries (reason returned)."""
        last = list(self.events)[-self.window:]
        if len(last) < 5:
            return None
        rej = sum(e["kind"] in ("REJECT", "UNCERTAIN") for e in last) / len(last)
        if rej > self.max_reject_rate:
            return f"BROKER_REJECTIONS {rej:.0%}"
        fills = [e for e in last if e["kind"] in ("DONE", "PARTIAL")]
        if fills and median(e["slip"] for e in fills) > self.max_median_slip_pts:
            return "BROKER_SLIPPAGE"
        if fills and median(e["lat"] for e in fills) > self.max_median_latency_ms:
            return "BROKER_LATENCY"
        return None
