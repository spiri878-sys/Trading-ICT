"""Brain: the quantitative decision service (decision C19). Runs on the Windows VPS next to MT5.

One cycle (`Brain.cycle(now)`):
 1. bars of the 7 TFs + quote from the data source (MT5 package live, cached files in replay) -> Data Quality;
 2. Executor heartbeat and state (exec_state.json), economic calendar (calendar.json written by the Executor);
 3. multi-timeframe reading, regime, structure; intermarket context from the drivers the broker offers;
 4. on a NEW closed bar of the setup TF only: Strategy Engine -> one proposal (or WAIT with the reason);
 5. lifecycle filter (strategy must be allowed on this account type), news gate, AI review (if configured),
    final gate (C8) -> signed decision.json (protocol M1) for the Executor;
 6. guard_hints.json for the Position Guardian; brain_state.json for the dashboard; decisions.jsonl audit trail.
The Brain never sizes positions and never sends orders: the Executor + Risk Manager decide.
"""
from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass, field, asdict
from pathlib import Path

import numpy as np
import pandas as pd

from . import mtf, news, protocol, quality, strategies as SE
from . import intermarket as IM
from . import ai as AI

TF_SEC = {"M1": 60, "M5": 300, "M15": 900, "M30": 1800, "H1": 3600, "H4": 14400, "D1": 86400}
ROBOT = ["ANALYZING", "SCANNING", "WAIT", "BUY", "SELL", "NEWS_ALERT", "POSITION_MONITORING", "LEARNING", "ERROR",
         "DISCONNECTED"]


@dataclass
class StrategyEntry:
    name: str
    stage: str = "RESEARCH"          # lifecycle stage (strategies.STAGES)
    quant_only: bool = False         # approved to trade without the AI (C8)


@dataclass
class BrainConfig:
    symbol: str = "XAUUSD"
    digits: int = 2
    setup_tf: str = "M15"
    strategies: list = field(default_factory=list)          # [StrategyEntry]
    min_score: float = 60.0
    min_rr_now: float = 1.5          # same default as the Executor's InpMinRR
    ttl_s: int = 120
    ai_level: int = 2                # 0 = quant only
    heartbeat_max_s: int = 30
    news_block_stabilizing: bool = False
    drivers: dict = field(default_factory=dict)              # system name -> broker symbol (H1 closes)
    intermarket_in_score: bool = False   # C17: off until the lab shows it improves out of sample (it did not)

    @staticmethod
    def load(path: Path) -> "BrainConfig":
        d = json.loads(Path(path).read_text())
        d["strategies"] = [StrategyEntry(**s) for s in d.get("strategies", [])]
        return BrainConfig(**d)


class Source:
    """Data source interface. bars(tf, n) -> DataFrame (UTC index, open/high/low/close) of CLOSED bars;
    quote() -> dict(bid, ask, time, last_change, point, spread_median, market_open); driver(name, n) -> Series."""

    def bars(self, tf: str, n: int) -> pd.DataFrame: ...
    def quote(self) -> dict: ...
    def driver(self, symbol: str, n: int) -> pd.Series | None: return None


class MT5Source(Source):
    """Live source through the official MetaTrader5 package (Windows). Times from MT5 are server times: they are
    converted to UTC with the offset measured from the last tick (server) vs the PC clock (UTC)."""

    def __init__(self, symbol: str):
        import MetaTrader5 as mt5                     # noqa: PLC0415 - Windows only
        if not mt5.initialize():
            raise RuntimeError(f"MT5 initialize failed: {mt5.last_error()}")
        self.mt5, self.symbol = mt5, symbol
        self._last_bid, self._last_change = None, 0

    def _offset(self) -> int:
        t = self.mt5.symbol_info_tick(self.symbol)
        return int(round((t.time - time.time()) / 1800.0)) * 1800 if t else 0    # half-hour granularity

    def bars(self, tf, n):
        r = self.mt5.copy_rates_from_pos(self.symbol, getattr(self.mt5, f"TIMEFRAME_{tf}"), 1, n)
        if r is None or len(r) == 0:
            raise RuntimeError(f"no bars {tf}: {self.mt5.last_error()}")
        df = pd.DataFrame(r)
        df.index = pd.to_datetime(df["time"] - self._offset(), unit="s", utc=True)
        return df[["open", "high", "low", "close", "tick_volume"]].rename(columns={"tick_volume": "volume"})

    def quote(self):
        t = self.mt5.symbol_info_tick(self.symbol)
        i = self.mt5.symbol_info(self.symbol)
        now = int(time.time())
        if t.bid != self._last_bid:
            self._last_bid, self._last_change = t.bid, now
        return {"bid": t.bid, "ask": t.ask, "time": int(t.time) - self._offset(), "last_change": self._last_change,
                "point": i.point, "spread_median": i.spread, "market_open": i.trade_mode != 0}

    def driver(self, symbol, n):
        r = self.mt5.copy_rates_from_pos(symbol, self.mt5.TIMEFRAME_H1, 1, n)
        if r is None or len(r) == 0:
            return None
        df = pd.DataFrame(r)
        return pd.Series(df["close"].values, index=pd.to_datetime(df["time"] - self._offset(), unit="s", utc=True))


def short_id(now: int, sig) -> str:
    """12 hex chars: fits the MT5 comment X|<id>|<sl> within 31 characters."""
    h = hashlib.sha256(f"{now}|{sig.family}|{sig.direction}|{sig.sl}|{sig.i}".encode()).hexdigest()
    return h[:12]


class Brain:
    def __init__(self, cfg: BrainConfig, source: Source, files: Path, adapter: AI.AIAdapter | None = None):
        self.cfg, self.src, self.dir, self.ai = cfg, source, Path(files), adapter
        self.dir.mkdir(parents=True, exist_ok=True)
        self.last_setup_bar = None
        self.last = {}

    # ---------------------------------------------------------------- helpers
    def _read_json(self, name):
        p = self.dir / name
        try:
            return json.loads(p.read_text())
        except (OSError, json.JSONDecodeError):
            return None

    def _audit(self, rec: dict):
        with open(self.dir / "decisions.jsonl", "a") as f:
            f.write(json.dumps(rec, default=str) + "\n")

    def _allowed(self, name: str, is_real: bool) -> StrategyEntry | None:
        for s in self.cfg.strategies:
            if s.name == name:
                lc = SE.Lifecycle(name, s.stage)
                return s if (lc.may_trade_real if is_real else lc.may_trade_demo) else None
        return None

    # ---------------------------------------------------------------- cycle
    def cycle(self, now: int | None = None) -> dict:
        now = int(time.time()) if now is None else now
        st = {"utc": now, "symbol": self.cfg.symbol, "robot": "ANALYZING", "reasons": [], "proposal": None,
              "ai": None, "decision_id": None}
        exe = self._read_json("exec_state.json")
        hb_age = now - int(exe.get("heartbeat_utc", 0)) if exe else None
        st["executor"] = {"connected": hb_age is not None and hb_age <= self.cfg.heartbeat_max_s, "heartbeat_age_s": hb_age,
                          "status": (exe or {}).get("status", ""), "kill_switch": (exe or {}).get("kill_switch", 0),
                          "position": bool((exe or {}).get("pos_present", 0)), "is_real": bool((exe or {}).get("is_real", 0)),
                          "equity": (exe or {}).get("equity"), "trades_today": (exe or {}).get("trades_today")}
        # 1. data + quality
        frames, per_tf = {}, {}
        try:
            for tf in mtf.TFS:
                df = self.src.bars(tf, 700)
                frames[tf] = df
            q = self.src.quote()
            for tf in mtf.TFS:
                df = frames[tf]
                bars = [(int(t.timestamp()), o, h, l, c) for t, o, h, l, c in
                        zip(df.index, df["open"], df["high"], df["low"], df["close"])][-200:]
                per_tf[tf] = quality.check_bars(bars, TF_SEC[tf], now, q["market_open"])
            qs = quality.check_quote(q["bid"], q["ask"], q["time"], q["last_change"], now, q["point"],
                                     q["spread_median"], q["market_open"])
        except Exception as e:                                   # noqa: BLE001 - becomes ERROR state, never a trade
            st.update(robot="ERROR", reasons=[f"DATA_ERROR {type(e).__name__}: {e}"])
            return self._finish(st, now)
        status, details = quality.aggregate(per_tf, qs)
        st["quality"] = {"status": ["VALID", "DEGRADED", "STALE", "INVALID"][status], "details": details[:20]}
        # 2. calendar
        cal = self._read_json("calendar.json") or {}
        events = [news.Event(e["name"], int(e["utc"]), e.get("currency", "USD"), e.get("importance", "HIGH"),
                             e.get("actual"), e.get("forecast"), e.get("previous"), e.get("revised_previous"))
                  for e in cal.get("events", [])]
        phase, ev = news.current_phase(now, events)
        st["news"] = {"calendar_available": bool(cal.get("available")), "phase": phase, "event": ev.name if ev else ""}
        # 3. multi-timeframe, setup features, intermarket
        S = mtf.summarise(frames)
        st["mtf"] = {"score": round(S.score, 3), "bias": S.bias, "alignment": round(S.alignment, 3),
                     "conflicts": S.conflicts, "missing": S.missing,
                     "tf": {k: {"dir": r.direction, "regime": r.regime, "adx": None if np.isnan(r.adx) else round(r.adx, 1),
                                "rsi": None if np.isnan(r.rsi) else round(r.rsi, 1), "event": r.last_event}
                            for k, r in S.readings.items() if r.ok}}
        im_ctx = ""
        if self.cfg.drivers:
            ds = {}
            for name, sym in self.cfg.drivers.items():
                s = self.src.driver(sym, 1100)
                if s is not None:
                    ds[name] = s
            if ds:
                g = frames["H1"]["close"]
                r = IM.analyse(g, ds, {k: IM.FeedMeta("MT5 broker", max_age_sec=7200) for k in ds},
                               g.index[-1])
                im_ctx = r["context"]
                st["intermarket"] = {"context": im_ctx, "bias": r["bias"], "excluded": r["excluded"]}
        # 4. position / safety states first
        if exe and exe.get("kill_switch"):
            st.update(robot="ERROR", reasons=["KILL_SWITCH " + exe.get("kill_reason", "")])
            return self._finish(st, now)
        if st["executor"]["position"]:
            st.update(robot="POSITION_MONITORING", reasons=["posizione aperta: una alla volta"])
            self._hints(frames, now, phase)
            return self._finish(st, now)
        if status >= quality.STALE:
            st.update(robot="ERROR", reasons=["dati " + st["quality"]["status"]])
            return self._finish(st, now)
        if status == quality.DEGRADED:
            st.update(robot="WAIT", reasons=["dati DEGRADED: nessun nuovo ingresso"])
            self._hints(frames, now, phase)
            return self._finish(st, now)
        if phase in ("PRE_EVENT", "SHOCK"):
            st.update(robot="NEWS_ALERT", reasons=[f"{phase} {st['news']['event']}"])
            self._hints(frames, now, phase)
            return self._finish(st, now)
        # 5. strategy engine on a new closed setup bar only
        df = frames[self.cfg.setup_tf]
        bar_t = df.index[-1]
        self._hints(frames, now, phase)
        if bar_t == self.last_setup_bar:
            st.update(robot="SCANNING" if self.last.get("robot") != "WAIT" else "WAIT",
                      reasons=self.last.get("reasons", ["in attesa della prossima chiusura"]))
            return self._finish(st, now)
        self.last_setup_bar = bar_t
        enabled = [s.name for s in self.cfg.strategies
                   if s.name in SE.FAMILIES and self._allowed(s.name, st["executor"]["is_real"])]
        if not enabled:
            st.update(robot="LEARNING", reasons=["nessuna strategia ammessa su questo conto: solo osservazione"])
            return self._finish(st, now)
        f = SE.F(df)
        i = f.n - 1
        p = SE.evaluate(f, i, enabled, SE.EngineConfig(min_score=self.cfg.min_score), S.bias,
                        im_ctx if self.cfg.intermarket_in_score else "")
        rec = {"utc": now, "bar": str(bar_t), "action": p.action, "reasons": p.reasons,
               "candidates": [{"family": c.family, "dir": c.direction, "score": c.score} for c in p.candidates]}
        if p.action == "WAIT":
            st.update(robot="WAIT", reasons=p.reasons)
            self._audit(rec)
            return self._finish(st, now)
        sig = p.signal
        ok, why = news.entry_allowed(now, events, block_stabilizing=self.cfg.news_block_stabilizing)
        if not ok:
            st.update(robot="NEWS_ALERT", reasons=[why])
            self._audit({**rec, "final": "WAIT", "why": why})
            return self._finish(st, now)
        st["proposal"] = {"action": p.action, "family": sig.family, "entry": sig.entry, "sl": sig.sl, "tp": sig.tp,
                          "rr": round(sig.rr, 2), "score": sig.score, "confluence": sig.confluence,
                          "reasons": sig.reasons, "invalidation": sig.invalidation}
        entry = self._allowed(sig.family, st["executor"]["is_real"])
        level = self.cfg.ai_level
        if level >= 2 and (S.conflicts or sig.score < 70 or phase in ("STABILIZING", "READABLE")):
            level = 3                                            # borderline: independent second opinion
        if self.ai is not None and level > 0:
            res = self.ai.review(AI.proposal_text(sig, S, f.regime[i], im_ctx, phase), level, now)
        else:
            res = {"decision": "SKIPPED", "opinions": [], "why": "AI non configurata"}
        st["ai"] = {"decision": res["decision"], "why": res["why"],
                    "opinions": [{k: v for k, v in asdict(o).items() if k in ("model", "verdict", "direction",
                                  "confidence", "evidence", "contrary", "risks", "cost_usd", "error")}
                                 for o in res["opinions"]]}
        final, why = AI.final_gate(p.action, bool(entry and entry.quant_only), res)
        rec.update(final=final, why=why, ai=st["ai"], proposal=st["proposal"])
        if final not in ("BUY", "SELL"):
            st.update(robot="WAIT", reasons=[why])
            self._audit(rec)
            return self._finish(st, now)
        # the Executor fills at market: re-check geometry at the CURRENT executable price
        px = q["ask"] if final == "BUY" else q["bid"]
        d_ = 1 if final == "BUY" else -1
        risk = (px - sig.sl) * d_
        if risk <= 0 or (sig.tp - px) * d_ / risk < self.cfg.min_rr_now:
            why = f"al prezzo attuale {px:.2f} R:R insufficiente o stop superato"
            st.update(robot="WAIT", reasons=[why])
            self._audit({**rec, "final": "WAIT", "why": why})
            return self._finish(st, now)
        did = short_id(now, sig)
        d = protocol.make_decision(decision_id=did, created_at=now, expires_at=now + self.cfg.ttl_s,
                                   symbol=self.cfg.symbol, direction=final, setup=sig.family, digits=self.cfg.digits,
                                   entry=px, sl=sig.sl, tp=sig.tp, score=int(round(sig.score)),
                                   quality=st["quality"]["status"])
        protocol.write_atomic(self.dir / "decision.json", protocol.to_json(d))
        st.update(robot=final, reasons=[why] + sig.reasons, decision_id=did)
        rec.update(decision_id=did)
        self._audit(rec)
        return self._finish(st, now)

    def _hints(self, frames, now, phase):
        """Guardian hints from M15 structure: last confirmed swing low/high and invalidation (CHoCH against)."""
        S = SE.F(frames["M15"]).S if len(frames["M15"]) >= 60 else None
        if S is None:
            return
        n = len(frames["M15"])
        recent = [e for e in S.events if e["i"] >= n - 3]
        h = {"utc": now, "swing_long": S.swings_low[-1][2] if S.swings_low else 0,
             "swing_short": S.swings_high[-1][2] if S.swings_high else 0,
             "invalid_long": int(any(e["type"] == "CHOCH" and e["dir"] == -1 for e in recent)),
             "invalid_short": int(any(e["type"] == "CHOCH" and e["dir"] == 1 for e in recent)),
             "news_phase": phase if phase in ("PRE_EVENT", "SHOCK", "STABILIZING") else "NONE"}
        protocol.write_atomic(self.dir / "guard_hints.json", json.dumps(h, separators=(",", ":")))

    def _finish(self, st, now):
        if not st["executor"]["connected"] and st["robot"] not in ("ERROR",):
            st["reasons"] = ["Executor MT5 non risponde (heartbeat)"] + st["reasons"]
            st["robot"] = "DISCONNECTED"
        if self.ai is not None:
            day = time.strftime("%Y-%m-%d", time.gmtime(now))
            d, m = self.ai.cost.spent(day)
            st["ai_cost"] = {"today_usd": round(d, 4), "month_usd": round(m, 4),
                             "daily_budget": self.ai.cost.daily_budget_usd}
        self.last = st
        protocol.write_atomic(self.dir / "brain_state.json", json.dumps(st, default=str, ensure_ascii=True))
        return st
