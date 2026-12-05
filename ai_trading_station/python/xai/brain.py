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

from . import intraday as ID, mtf, news, protocol, quality, strategies as SE
from . import intermarket as IM
from . import ai as AI
from . import servertime as ST
from . import analogs as AN, context as CX, history as HI, live as LV, memory as MEM, sessions as SS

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
    server_time: str = "NY_CLOSE"    # MT5 server clock rule (servertime.py): VERIFY on the VPS (scripts/vps_check.py)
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
    # price action intelligence + market memory (informative; gates OFF until validated in the lab, C17)
    market_context: bool = True
    history_bars: dict = field(default_factory=lambda: {"D1": 2000, "H4": 3000, "H1": 6000})
    memory_path: str = ""            # SQLite file of the market memory ("" = no memory)
    memory_source: str = "BROKER_MT5"    # live memory = the broker's XAUUSD, never mixed with futures
    memory_bars: int = 20000         # setup-TF bars read for the memory (incremental after the first build)
    analog_gate: bool = False        # True: WAIT when comparable cases are significantly NEGATIVE (CI90 < 0)
    # validated on 2008-2026 gold history (research/trades_1h.csv.gz, research/trend_following.json)
    d1_trend_filter: bool = True     # setup-TF entries only in the direction of the daily trend (SE.d1_direction)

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
    def ticks(self, seconds: int) -> pd.DataFrame | None: return None      # real-time: recent ticks (bid/ask)
    def forming(self, tf: str) -> dict | None: return None                 # real-time: the bar still open


class MT5Source(Source):
    """Live source through the official MetaTrader5 package (Windows). MT5 times are the SERVER wall clock: they are
    converted to UTC with the server rule (servertime.ServerClock, the same used by the laboratory and the memory).
    The rule is checked against the live tick at every quote(): a mismatch raises -> ERROR state, no new entries."""

    def __init__(self, symbol: str, server_time: str = "NY_CLOSE", path: str | None = None):
        import MetaTrader5 as mt5                     # noqa: PLC0415 - Windows only
        ok = mt5.initialize(path) if path else mt5.initialize()
        if not ok:
            raise RuntimeError(f"MT5 initialize fallito: {mt5.last_error()}")
        if not mt5.symbol_select(symbol, True):
            err = mt5.last_error()
            mt5.shutdown()
            raise RuntimeError(f"MT5: simbolo {symbol} non disponibile: {err}")
        self.mt5, self.symbol, self.clock = mt5, symbol, ST.ServerClock(server_time)
        self._last_bid, self._last_change = None, 0
        self.last_clock_check = {"status": "NOT_RUN"}

    def close(self):
        self.mt5.shutdown()

    def _df(self, r) -> pd.DataFrame:
        df = pd.DataFrame(r)
        df.index = self.clock.to_utc(df["time"].to_numpy())
        return df

    def bars(self, tf, n):
        r = self.mt5.copy_rates_from_pos(self.symbol, getattr(self.mt5, f"TIMEFRAME_{tf}"), 1, n)
        if r is None or len(r) == 0:
            raise RuntimeError(f"nessuna barra {tf}: {self.mt5.last_error()}")
        df = self._df(r)
        out = df[["open", "high", "low", "close", "tick_volume"]].rename(columns={"tick_volume": "volume"})
        if "spread" in df:
            out["spread_pts"] = df["spread"].to_numpy()
        return out

    def quote(self):
        t = self.mt5.symbol_info_tick(self.symbol)
        i = self.mt5.symbol_info(self.symbol)
        if t is None or i is None:
            raise RuntimeError(f"nessuna quotazione: {self.mt5.last_error()}")
        now = time.time()
        chk = ST.live_check(self.clock, int(t.time), now)
        self.last_clock_check = chk
        if chk["status"] == "MISMATCH":
            raise RuntimeError(f"SERVER_CLOCK_MISMATCH regola {self.clock.rule}: atteso {chk['expected_s']} s, "
                               f"misurato {chk['measured_s']} s")
        if t.bid != self._last_bid:
            self._last_bid, self._last_change = t.bid, int(now)
        utc_t = int(self.clock.to_utc([int(t.time)])[0].timestamp())
        return {"bid": t.bid, "ask": t.ask, "time": utc_t, "last_change": self._last_change,
                "point": i.point, "spread_median": i.spread, "market_open": i.trade_mode != 0,
                "spread_pts": round((t.ask - t.bid) / i.point) if i.point else None,
                "tick_volume_real": getattr(t, "volume_real", 0.0), "clock": chk}

    def ticks(self, seconds=900):
        """Ticks of the last `seconds` (bid/ask, UTC index), COPY_TICKS_ALL. MT5 takes the start as server time."""
        start = self.clock.server_secs(pd.Timestamp(time.time() - seconds, unit="s", tz="UTC"))
        r = self.mt5.copy_ticks_from(self.symbol, start, 100000, self.mt5.COPY_TICKS_ALL)
        if r is None or len(r) == 0:
            return None
        df = pd.DataFrame(r)
        ms = df["time_msc"].to_numpy("int64")
        df.index = self.clock.to_utc(ms // 1000) + pd.to_timedelta(ms % 1000, unit="ms")
        return df[["bid", "ask"]]

    def forming(self, tf):
        """The bar still open (position 0): IN CORSO, never used for entries."""
        r = self.mt5.copy_rates_from_pos(self.symbol, getattr(self.mt5, f"TIMEFRAME_{tf}"), 0, 1)
        if r is None or len(r) == 0:
            return None
        b = r[0]
        return {"time": int(self.clock.to_utc([int(b["time"])])[0].timestamp()), "open": float(b["open"]),
                "high": float(b["high"]), "low": float(b["low"]), "close": float(b["close"]),
                "tick_volume": int(b["tick_volume"])}

    def driver(self, symbol, n):
        r = self.mt5.copy_rates_from_pos(symbol, self.mt5.TIMEFRAME_H1, 1, n)
        if r is None or len(r) == 0:
            return None
        df = self._df(r)
        return pd.Series(df["close"].to_numpy(), index=df.index)


def _driver_on(df: pd.DataFrame, drv: pd.Series | None) -> pd.Series | None:
    """Driver closes as known at each setup bar's CLOSE (causal), indexed like df (bar open times)."""
    if drv is None or len(df) < 2:
        return None
    step = pd.Series(df.index).diff().median()
    v = drv.sort_index().reindex(df.index + step, method="ffill")
    return pd.Series(v.to_numpy(), index=df.index)


def _analogs_negative(an: dict | None) -> bool:
    """True only when the comparable cases are enough (>= 30) and their 90% interval is entirely below zero."""
    c = (an or {}).get("comparable", {})
    return c.get("n", 0) >= AN.MIN_N and "ci90" in c and c["ci90"][1] < 0


def short_id(now: int, sig) -> str:
    """12 hex chars: fits the MT5 comment X|<id>|<sl> within 31 characters."""
    h = hashlib.sha256(f"{now}|{sig.family}|{sig.direction}|{sig.sl}|{sig.i}".encode()).hexdigest()
    return h[:12]


class Brain:
    def __init__(self, cfg: BrainConfig, source: Source, files: Path, adapter: AI.AIAdapter | None = None):
        self.cfg, self.src, self.dir, self.ai = cfg, source, Path(files), adapter
        self.dir.mkdir(parents=True, exist_ok=True)
        self.last_setup_bar = None
        self.last_h4_bar = None
        self.last = {}
        self.mem = MEM.connect(cfg.memory_path) if cfg.memory_path else None
        self._hist = {"key": None}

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
            # quality on SERVER time (as MT5 builds the bars): D1/H4 follow the server calendar, so in UTC their
            # spacing changes at the DST switch, and the daily break is recognised around server midnight
            clk = getattr(self.src, "clock", None)
            now_q = now + (clk.offset_at(pd.Timestamp(now, unit="s", tz="UTC")) if clk is not None else 0)
            for tf in mtf.TFS:
                df = frames[tf].iloc[-200:]
                ts_ = clk.server_secs_index(df.index) if clk is not None else df.index.as_unit("s").asi8
                bars = [(int(t), o, h, l, c) for t, o, h, l, c in
                        zip(ts_, df["open"], df["high"], df["low"], df["close"])]
                per_tf[tf] = quality.check_bars(bars, TF_SEC[tf], now_q, q["market_open"])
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
        self._drv = None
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
                # A4: the INTERMARKET family reads the first driver (DXY if configured). H1 closes are known only
                # at bar close: index moved to the close time, so a setup bar never sees a later driver close.
                k0 = "DXY" if "DXY" in ds else next(iter(ds))
                self._drv = ds[k0].set_axis(ds[k0].index + pd.Timedelta(hours=1))
                st["intermarket"] = {"context": im_ctx, "bias": r["bias"], "excluded": r["excluded"]}
        self._market(frames, now, st)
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
        f = SE.F(df, _driver_on(df, self._drv))
        i = f.n - 1
        d1 = SE.d1_direction(frames["D1"]["close"].to_numpy()) if self.cfg.d1_trend_filter else None
        st["d1_trend"] = d1
        std = [n for n in enabled if SE.FAMILIES[n].management == "STANDARD"]
        p = SE.evaluate(f, i, std, SE.EngineConfig(min_score=self.cfg.min_score), S.bias,
                        im_ctx if self.cfg.intermarket_in_score else "", d1) if std else \
            SE.Proposal("WAIT", None, ["nessuna strategia sul timeframe di setup"], [])
        # trend following on H4: evaluated once, right after each H4 close (never on an old bar after a restart)
        h4 = frames["H4"]
        if "TREND_FOLLOW_H4" in enabled and p.action == "WAIT" and h4.index[-1] != self.last_h4_bar:
            self.last_h4_bar = h4.index[-1]
            if (h4.index[-1] + pd.Timedelta(hours=4)).timestamp() >= now - 900:
                f4 = SE.F(h4)
                p4 = SE.evaluate(f4, f4.n - 1, ["TREND_FOLLOW_H4"],
                                 SE.EngineConfig(min_score=0, use_regime_filter=False, use_htf_filter=False))
                if p4.action != "WAIT":
                    p, f, i, bar_t = p4, f4, f4.n - 1, h4.index[-1]
        # intraday M15 entries (intraday.py, identical to the research): only with the D1 and H4 trend
        intra = [n for n in enabled if SE.FAMILIES[n].management == "INTRADAY_3R"]
        m15 = frames["M15"]
        if intra and p.action == "WAIT" and (m15.index[-1] + pd.Timedelta(minutes=15)).timestamp() >= now - 120:
            d1v = d1 if d1 is not None else SE.d1_direction(frames["D1"]["close"].to_numpy())
            cands = ID.live(m15, frames["H1"], d1v, intra)
            if cands:
                c0 = cands[0]
                fm = f if self.cfg.setup_tf == "M15" else SE.F(m15, _driver_on(m15, self._drv))
                e, dd, sd = c0["entry"], c0["direction"], c0["stop_dist"]
                sg = SE.Signal(c0["family"], fm.n - 1, dd, e, e - dd * sd, e + dd * ID.TP_R * sd,
                               f"chiusura dopo {ID.HOLD_BARS} barre M15 o stop strutturale", c0["reasons"], score=100.0)
                p, f, i, bar_t = SE.Proposal("BUY" if dd == 1 else "SELL", sg, c0["reasons"], []), fm, fm.n - 1, m15.index[-1]
            elif not std:
                p = SE.Proposal("WAIT", None, [f"nessuna entrata intraday valida (trend D1 {d1v:+d})"], [])
        rec = {"utc": now, "bar": str(bar_t), "action": p.action, "reasons": p.reasons,
               "candidates": [{"family": c.family, "dir": c.direction, "score": c.score} for c in p.candidates]}
        if p.action == "WAIT":
            self._watch_analogs(f, i, p, S, st, now)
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
        self._setup_context(f, i, sig, S, st, now)
        rec["context"] = st.get("context", {}).get("questions")
        if self.cfg.analog_gate and _analogs_negative(st["proposal"].get("analogs")):
            why = "casi storici comparabili significativamente negativi (filtro analoghi attivo)"
            st.update(robot="WAIT", reasons=[why])
            self._audit({**rec, "final": "WAIT", "why": why})
            return self._finish(st, now)
        entry = self._allowed(sig.family, st["executor"]["is_real"])
        level = self.cfg.ai_level
        if level >= 2 and (S.conflicts or sig.score < 70 or phase in ("STABILIZING", "READABLE")):
            level = 3                                            # borderline: independent second opinion
        if self.ai is not None and level > 0:
            txt = AI.proposal_text(sig, S, f.regime[i], im_ctx, phase)
            if st.get("context"):
                txt += "\n\nCONTESTO STORICO (fatti calcolati dal sistema):\n" + st["context"]["explanation"]
            res = self.ai.review(txt, level, now)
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
        if SE.FAMILIES[sig.family].management == "INTRADAY_3R":        # same geometry as the research, at the fill
            sd = abs(sig.entry - sig.sl)
            sig.sl, sig.tp = px - d_ * sd, px + d_ * ID.TP_R * sd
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

    # ---------------------------------------------------------------- price action intelligence + memory
    def _market(self, frames, now, st):
        """Historical price action (deep history, recomputed only on a new H1 bar), session intelligence,
        real-time observation and the incremental update of the market memory. Informative: any failure is
        reported in the state and never blocks the protections or creates a trade."""
        if not self.cfg.market_context:
            return
        tnow = pd.Timestamp(now, unit="s", tz="UTC")
        try:
            key = frames["H1"].index[-1]
            if self._hist["key"] != key:
                deep = {}
                for tf in ("D1", "H4", "H1"):
                    try:
                        deep[tf] = self.src.bars(tf, self.cfg.history_bars.get(tf, 700))
                    except Exception:                        # noqa: BLE001 - fall back to the cycle's bars
                        deep[tf] = frames[tf]
                a = HI.analyse(deep, tnow)
                mem = None
                if self.mem is not None:
                    try:
                        dfm = self.src.bars(self.cfg.setup_tf, self.cfg.memory_bars)
                        mem = MEM.update(self.mem, dfm, self.cfg.memory_source, self.cfg.symbol, self.cfg.setup_tf)
                        MEM.store_zones(self.mem, self.cfg.memory_source, self.cfg.symbol, deep, tnow)
                    except Exception as e:                   # noqa: BLE001
                        mem = {"error": f"{type(e).__name__}: {e}"}
                self._hist = {"key": key, "analysis": a, "sstats": SS.session_stats(deep["H1"]), "memory": mem,
                              "data": {tf: {"bars": len(d), "from": str(d.index[0]), "to": str(d.index[-1])}
                                       for tf, d in deep.items()}}
            a = self._hist["analysis"]
            levels = {k: v["price"] for k, v in a["liquidity"].get("levels", {}).items()}
            for s_, r in a["liquidity"].get("sessions_today", {}).items():
                levels[f"{s_}_HIGH"], levels[f"{s_}_LOW"] = r["high"], r["low"]
            for z in sorted(a["zones"], key=lambda z: abs(z["dist_atr"]))[:3]:
                levels[f"ZONA_{z['role']}_{z['low']:.0f}"] = (z["low"] + z["high"]) / 2
            lv = LV.observe(frames["M1"], self.src.ticks(900), self.src.forming("M1"), levels, tnow)
            mem_info = MEM.summary(self.mem) if self.mem is not None else []
            st["market"] = {
                "source": "broker MT5 (bid OHLC, tick volume = numero di tick, non volume reale)",
                "history_data": self._hist["data"], "session": SS.primary(tnow), "session_flags": sorted(SS.flags(tnow)),
                "session_stats": self._hist["sstats"], "origin": a["origin"], "horizons": a["horizons"],
                "zones": a["zones"][:8], "liquidity": a["liquidity"], "breakouts": a["breakouts_h1"][-6:],
                "volatility": a["volatility"], "phase_h4": a["phase_h4"], "phase_d1": a["phase_d1"],
                "imbalances": a["imbalances"], "swings_h4": a["swings_h4"][-6:], "live": lv,
                "memory": {"update": self._hist.get("memory"), "series": mem_info}}
            ctx = CX.build(a, st.get("mtf"), None, lv, None, st.get("news"), st["market"]["session"],
                           self._hist["sstats"])
            st["context"] = ctx
        except Exception as e:                               # noqa: BLE001
            st["market"] = {"error": f"{type(e).__name__}: {e}"}

    def _watch_analogs(self, f, i, p, S, st, now):
        """WAIT with candidates below the threshold: show anyway how the best candidate compares with the past
        (dashboard only; it changes nothing in the decision)."""
        if self.mem is None or not p.candidates:
            return
        c = max(p.candidates, key=lambda x: x.score)
        try:
            cur = {**HI.case_features(f, i, c.direction, S.bias), "family": c.family, "dir": c.direction,
                   "session": SS.group(f.t[i])}
            an = AN.compare(self.mem, self.cfg.memory_source, self.cfg.symbol, self.cfg.setup_tf, cur, now)
            st["analogs"] = {**an, "subject": f"candidato scartato {c.family} punteggio {c.score:.0f}"}
        except Exception as e:                               # noqa: BLE001
            st["analogs"] = {"error": f"{type(e).__name__}: {e}"}

    def _setup_context(self, f, i, sig, S, st, now):
        """Before a BUY/SELL: comparable historical cases (memory of the broker data) + the 11 context answers."""
        an = None
        try:
            if self.mem is not None:
                cur = {**HI.case_features(f, i, sig.direction, S.bias), "family": sig.family, "dir": sig.direction,
                       "session": SS.group(f.t[i])}
                an = AN.compare(self.mem, self.cfg.memory_source, self.cfg.symbol, self.cfg.setup_tf, cur, now)
                st["proposal"]["analogs"] = an
                st["analogs"] = {**an, "subject": f"proposta {sig.family}"}
        except Exception as e:                               # noqa: BLE001
            st["proposal"]["analogs"] = {"error": f"{type(e).__name__}: {e}"}
        if self._hist.get("analysis") is not None:
            mk = st.get("market", {})
            st["context"] = CX.build(self._hist["analysis"], st.get("mtf"), st["proposal"], mk.get("live"), an,
                                     st.get("news"), mk.get("session", ""), self._hist.get("sstats"))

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
