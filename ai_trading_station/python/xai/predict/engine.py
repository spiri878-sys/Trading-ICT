"""The H24 loop of XAUUSD PREDICT AI. One code path for every broker, demo or live, observation or trading.

Files in <MT5 data folder>/MQL5/Files/PREDICT_AI/ (shared with the chart EA XAUUSD_PREDICT_AI.mq5):
  impostazioni.txt  written by the EA: simbolo, lotto, modalita (OSSERVAZIONE/TRADING), pausa (STOP button)
  calendario.csv    written by the EA: MT5 economic calendar (server time) incl. actual values and history
  grafico.png       written by the EA: chart screenshot (the AI's "eyes")
  stato.txt         written here: what the panel shows
  + journal, lessons, manual, ideas, report card (see trader.Memory)
"""
from __future__ import annotations

import json
import time
import traceback
from pathlib import Path

import numpy as np
import pandas as pd

from .. import mtf, sessions, ta
from . import fascicolo as F
from . import memoria as M
from . import trader as T
from .broker import Broker
from .virtual import VirtualBroker, simulate

VERSION = "1.0"


def read_kv(path: Path) -> dict:
    out = {}
    try:
        for line in Path(path).read_text(encoding="utf-8", errors="ignore").splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                out[k.strip().lower()] = v.strip()
    except OSError:
        pass
    return out


def read_mt5_calendar(path: Path, offset_s: int) -> list:
    """calendario.csv from the EA: time_server;currency;name;importance;actual;forecast;previous"""
    out = []
    try:
        lines = Path(path).read_text(encoding="utf-8", errors="ignore").splitlines()
    except OSError:
        return out
    imp = {"3": "ROSSO", "2": "ARANCIO", "1": "GIALLO"}
    for line in lines[1:]:
        p = line.split(";")
        if len(p) < 7:
            continue
        try:
            t = pd.Timestamp(int(p[0]) - offset_s, unit="s", tz="UTC")
        except ValueError:
            continue
        out.append(F.CalEvent(t, p[1], F.sanitize(p[2], 120).text, imp.get(p[3], "GIALLO"), p[5], p[6], p[4]))
    return out


EVENT_KEYS = {"NFP": ("nonfarm", "non-farm"), "CPI": ("cpi",), "FOMC": ("fomc", "fed interest rate", "federal funds"),
              "PCE": ("pce",), "PIL_USA": ("gdp",), "ISM": ("ism",), "SUSSIDI": ("jobless claims", "initial claims")}


class Engine:
    def __init__(self, mt5, folder: Path, chain, news=None, symbol: str = "", clock=time.time, log=print,
                 positioning=None):
        self.mt5, self.dir, self.chain, self.news, self.clock, self.log = mt5, Path(folder), chain, news, clock, log
        self.positioning = positioning
        self.similar, self.similar_key = {}, ""
        self.dir.mkdir(parents=True, exist_ok=True)
        self.mem = T.Memory(self.dir)
        self.symbol = symbol
        self.broker = None
        self.virtual = None
        self.S = self.mem.state
        self.S.setdefault("aperta", None)
        self.S.setdefault("idea_in_attesa", None)
        self.S.setdefault("racconto", "")
        self.S.setdefault("piani", {})
        self.S.setdefault("ultimo_m15", "")
        self.S.setdefault("ultima_gestione", 0)
        self.S.setdefault("ultima_decisione", {})
        self.S.setdefault("ultime_righe", [])
        self.frames, self.frames_t = {}, 0.0
        self.stats = {"eventi": {}, "orario": {}, "t": 0.0}
        self.errors = []
        self.settings = {}

    # ------------------------------------------------------------------ helpers
    def say(self, msg: str):
        line = f"{time.strftime('%d/%m %H:%M:%S')} {msg}"
        self.log(line)
        self.S["ultime_righe"] = (self.S.get("ultime_righe", []) + [T.ascii_text(line, 160)])[-6:]

    def mode(self) -> str:
        return "TRADING" if str(self.settings.get("modalita", "")).upper().startswith("TRAD") else "OSSERVAZIONE"

    def lot(self) -> float:
        try:
            return float(str(self.settings.get("lotto", "0.01")).replace(",", "."))
        except ValueError:
            return 0.01

    def target(self):
        return self.broker if self.mode() == "TRADING" else self.virtual

    def _setup(self):
        sym = self.settings.get("simbolo") or self.symbol
        if not sym:
            return False
        if not any(x in sym.upper() for x in ("XAU", "GOLD")):     # gold only: never trade another chart's symbol
            return False
        if self.broker is None or self.broker.symbol != sym:
            self.symbol = sym
            self.mt5.symbol_select(sym, True)
            self.broker = Broker(self.mt5, sym, self.dir)
            sp = self.broker.spec()
            self.virtual = VirtualBroker(sp.contract, sp.vol_step, sp.vol_min, sp.digits)
            vp = self.S.get("virtuale")
            if vp:
                self.virtual.pos = vp
            self.broker.update_offset()
            self.broker.resolve_markets()
            self.say(f"Simbolo {sym}; altri mercati trovati: {', '.join(sorted(self.broker.markets)) or 'nessuno'}")
        return True

    # ------------------------------------------------------------------ data
    def load_frames(self, force: bool = False):
        now = self.clock()
        if force or now - self.frames_t > 60 or not self.frames:
            fr = self.broker.frames()
            if fr:
                self.frames, self.frames_t = fr, now

    def daily_stats(self, cal_hist: list):
        if self.clock() - self.stats["t"] < 6 * 3600:
            return
        try:
            h1 = self.broker.bars(self.symbol, "H1", 20000)
            m15 = self.broker.bars(self.symbol, "M15", 100000)
            self.stats["orario"] = F.hour_stats(h1) if h1 is not None and len(h1) > 2000 else {}
            ev = {}
            if m15 is not None and len(m15) > 1000:
                for k, keys in EVENT_KEYS.items():
                    times = [e.t for e in cal_hist if e.currency == "USD" and e.impact == "ROSSO"
                             and any(x in e.title.lower() for x in keys) and e.t < pd.Timestamp.now(tz="UTC")]
                    if times:
                        ev[k] = F.event_reaction_stats(m15, sorted(set(times))[-60:])
            self.stats["eventi"] = ev
            try:
                self.stats["memoria_mercato"] = M.market_memory(m15, h1, self.broker.market_frames("H1", 6000))
            except Exception as e:  # noqa: BLE001
                self.stats["memoria_mercato"] = {"errore": type(e).__name__}
            self.stats["t"] = self.clock()
        except Exception as e:  # noqa: BLE001
            self.errors.append(f"statistiche: {e}")

    def calendar(self) -> tuple[list, list]:
        ff = F.parse_ff(F.fetch_ff(self.dir / "ff_cache.json"))
        mt5_ev = read_mt5_calendar(self.dir / "calendario.csv", self.broker.offset or 0)
        now = pd.Timestamp.now(tz="UTC")
        near = [e for e in mt5_ev if e.t > now - pd.Timedelta(days=8)]
        return F.merge_calendars(ff, near), mt5_ev

    def dossier(self, now: pd.Timestamp, cal: list, pos: dict | None, tick: dict) -> dict:
        mk = self.broker.market_frames("M5", 400)
        h1m = {k: v for k, v in self.broker.market_frames("H1", 200).items()}
        acc = self.broker.account()
        extra = {
            "prezzo": tick, "modalita": self.mode(),
            "racconto": self.S.get("racconto", ""),
            "piano": self.S.get("piani", {}).get(now.strftime("%Y-%m-%d"), {}),
            "scenari_eventi": {k: v for k, v in self.mem.events().items() if v.get("giusta") is None},
            "statistiche_eventi": self.stats["eventi"], "statistiche_orario": self.stats["orario"],
            "lezioni": T.lessons_summary(self.mem.lessons(), self.mem.manual(), self.mem.trades()),
            "pagellino": T.report_card(self.mem.trades(), self.mem.ideas(), self.mem.events()),
            "tipo_conto": acc.get("tipo_conto"), "broker": acc.get("broker"),
            "casi_simili": self._similar(),
            "posizionamento": self.positioning.get() if self.positioning else "non disponibile",
            "memoria_di_mercato": self.stats.get("memoria_mercato", {}),
            "situazione_attuale": self.S.get("condizioni_ora", {}),
            "mie_statistiche_per_condizione": M.own_stats(self.mem.trades(), self.mem.ideas()),
            "riapertura_e_spread": self._reopen(now, tick),
        }
        if h1m:
            extra["altri_mercati_h1"] = F.intermarket_check(h1m, now, 0)
        account = F.account_block(acc["saldo"], self.lot(), acc["valuta"], self.broker.spec().contract, pos)
        return F.build(now, self.frames, mk, cal, self.news.get() if self.news else None, account, extra)

    def _similar(self) -> dict:
        h1 = self.frames.get("H1")
        if h1 is None or not len(h1):
            return {"casi": 0}
        key = str(h1.index[-1])
        if key != self.similar_key:
            try:
                self.similar = F.similar_cases(h1)
            except Exception as e:  # noqa: BLE001
                self.similar = {"casi": 0, "errore": type(e).__name__}
            self.similar_key = key
        return self.similar

    # ------------------------------------------------------------------ AI calls
    def _image(self):
        p = self.dir / "grafico.png"
        try:
            if p.exists() and time.time() - p.stat().st_mtime < 1800:
                return p.read_bytes()
        except OSError:
            pass
        return None

    def decide_entry(self, now, cal, tick, why: str):
        price = (tick["bid"] + tick["ask"]) / 2
        try:
            self.S["condizioni_ora"] = M.conditions_now(self.frames, self.broker.market_frames("M15", 120), now, cal)
        except Exception as e:  # noqa: BLE001
            self.S["condizioni_ora"] = {}
            self.errors.append(f"condizioni: {type(e).__name__}")
        f = self.dossier(now, cal, None, tick)
        text = F.to_text(f)
        a15 = f["timeframe"]["letture"].get("M15", {}).get("atr")
        r1 = self.chain.ask(T.SYSTEM, f"Risveglio: {why}.\n{T.ENTRY_SCHEMA}\n\nFASCICOLO:\n{text}", self._image(),
                            prefer_vision=False)
        if not r1.get("ok"):
            self.say("Nessuna AI disponibile: non apro niente")
            return
        d, msg = T.check_entry(r1["json"], price, a15)
        if d is None and not msg.startswith("allucinazione"):   # fixable mistake (stop side, field names): one retry
            fix = (f"\n\nLA TUA RISPOSTA PRECEDENTE E' STATA SCARTATA: {msg}. Prezzo attuale {price:.2f}: per BUY lo "
                   f"stop va SOTTO il prezzo e l'obiettivo SOPRA, per SELL il contrario. Rispondi di nuovo con il JSON "
                   f"completo e il campo \"decisione\" = BUY, SELL o ATTENDI.")
            r1b = self.chain.ask(T.SYSTEM, f"Risveglio: {why}.\n{T.ENTRY_SCHEMA}{fix}\n\nFASCICOLO:\n{text}", None,
                                 prefer_vision=False)
            if r1b.get("ok"):
                d2, msg2 = T.check_entry(r1b["json"], price, a15)
                if d2 is not None:
                    r1, d, msg = r1b, d2, msg2
        row = {"ora": str(now), "versione": VERSION, "risveglio": why, "ai": f"{r1['ai']}/{r1['model']}",
               "prezzo": round(price, 2)}
        if d is None:
            self.mem.decision({**row, "decisione": "SCARTATA", "motivo": msg})
            self.say(f"Decisione scartata: {msg}")
            return
        if d["racconto"]:
            self.S["racconto"] = d["racconto"]
        self.S["ultima_decisione"] = {**d, "ora": str(now), "ai": row["ai"]}
        if d["decisione"] == "ATTENDI":
            self.mem.decision({**row, "decisione": "ATTENDI", "fiducia": d["fiducia"], "motivo": d["motivo"]})
            self.say(f"ATTENDI ({d['fiducia']}/10): {d['motivo'][:120]}")
            pref = d.get("preferita")
            j = r1["json"]
            if pref in ("BUY", "SELL") and T._num(j.get("stop")) and T._num(j.get("obiettivo")):
                self._idea(now, 1 if pref == "BUY" else -1, price, T._num(j["stop"]), T._num(j["obiettivo"]),
                           "ATTENDI (direzione preferita)", d)
            return
        direction = 1 if d["decisione"] == "BUY" else -1
        # second trader: devil's advocate + independent decision (a different AI when possible)
        r2 = self.chain.ask(T.SYSTEM, f"{T.SECOND}\n\nPROPOSTA DEL COLLEGA:\n{json.dumps(r1['json'], ensure_ascii=False)[:3000]}"
                                      f"\n\nFASCICOLO:\n{text}", self._image(), avoid=r1["ai"], max_tokens=900,
                            prefer_vision=False)
        second = r2.get("json") if r2.get("ok") and isinstance(r2.get("json"), dict) else None
        agree = bool(second) and str(second.get("decisione", "")).upper() == d["decisione"]
        fid = d["fiducia"]
        if second and not agree:            # devil's advocate: opposite side -2, only "wait" -1
            opposite = str(second.get("decisione", "")).upper() in ("BUY", "SELL")
            fid = max(1, fid - (2 if opposite else 1))
        d["fiducia_finale"] = fid
        ob = (second or {}).get("obiezioni") if isinstance(second, dict) else None
        ob = [ob] if isinstance(ob, str) else ob if isinstance(ob, list) else []
        d["obiezioni"] = [str(x)[:200] for x in ob][:4] if second else ["secondo parere non disponibile"]
        self.S["ultima_decisione"] = {**d, "ora": str(now), "ai": row["ai"],
                                      "secondo": f"{r2.get('ai', '-')}/{r2.get('model', '-')}" if second else "-"}
        self.mem.decision({**row, "decisione": d["decisione"], "fiducia": d["fiducia"], "fiducia_finale": fid,
                           "secondo_d_accordo": agree, "stop": d["stop"], "obiettivo": d["obiettivo"],
                           "ingresso": d["ingresso"], "motivo": d["motivo"]})
        if fid < 6:
            self.say(f"{d['decisione']} non eseguito: fiducia finale {fid}/10 (secondo parere {'d accordo' if agree else 'contrario'})")
            self._idea(now, direction, price, d["stop"], d["obiettivo"], "fiducia sotto 6 / secondo parere contrario", d)
            return
        if d["ingresso"] == "CONFERMA_M1_M5":
            self.S["idea_in_attesa"] = {**d, "dir": direction, "creata": str(now), "scade": str(now + pd.Timedelta(minutes=60))}
            self.say(f"{d['decisione']} deciso ({fid}/10): aspetto la conferma su M1 per entrare a mercato")
            return
        self.enter(now, direction, d, tick)

    def _reopen(self, now, tick) -> dict:
        try:
            point = float(self.broker.spec().point)
        except Exception:  # noqa: BLE001
            point = 0.01
        try:
            return F.reopen_info(self.frames.get("M1"), now, tick, point)
        except Exception as e:  # noqa: BLE001
            return {"nota": f"non disponibile ({type(e).__name__})"}

    def enter(self, now, direction, d, tick):
        if self.settings.get("pausa", "0") == "1":
            self.say("Pausa attiva (tasto STOP): nessuna nuova entrata")
            return
        ll = self.S.get("ultima_perdita") or {}
        if ll and ll.get("dir") == direction and now - pd.Timestamp(ll["ora"]) < pd.Timedelta(hours=4):
            if ll.get("rientri", 0) >= 1:
                self.say("Niente vendetta: gia' fatto 1 rientro nella stessa direzione dopo la perdita (4 ore)")
                self._idea(now, direction, (tick["bid"] + tick["ask"]) / 2, d["stop"], d["obiettivo"], "regola anti-vendetta", d)
                return
            ll["rientri"] = ll.get("rientri", 0) + 1
            self.S["ultima_perdita"] = ll
        tgt = self.target()
        if tgt is self.virtual:
            self.virtual.set_price(tick["bid"], tick["ask"], now)
            r = self.virtual.open_market(direction, self.lot(), d["stop"], d["obiettivo"], d["motivo"], t=now)
        else:
            r = self.broker.open_market(direction, self.lot(), d["stop"], d["obiettivo"], d["motivo"])
        if not r.get("ok"):
            self.say(f"Entrata rifiutata: {r.get('errore') or r.get('commento')}")
            if r.get("retcode") == 10027:
                self.errors.append(r["errore"])
            self._idea(now, direction, (tick["bid"] + tick["ask"]) / 2, d["stop"], d["obiettivo"], "entrata rifiutata", d)
            return
        entry = r.get("prezzo") or (tick["ask"] if direction > 0 else tick["bid"])
        self.S["aperta"] = {"ora": str(now), "dir": direction, "entrata": entry, "stop_iniziale": d["stop"],
                            "obiettivo": d["obiettivo"], "fiducia": d.get("fiducia_finale", d["fiducia"]),
                            "regime": d["regime"], "controllo": d["controllo"], "motivo": d["motivo"],
                            "lotti": self.lot(), "virtuale": tgt is self.virtual,
                            "condizioni": M.tags_text(self.S.get("condizioni_ora") or {})}
        if tgt is not self.virtual:
            try:
                bp = self.broker.position()
                if bp:
                    self.S["aperta"].update(ticket=bp["ticket"], entrata=bp["entrata"] or entry, lotti=bp["lotti"])
            except Exception:  # noqa: BLE001
                pass
        self.S["idea_in_attesa"] = None
        self.S["ultima_gestione_dati"] = {"t": self.clock(), "prezzo": entry}     # first check after 5 minutes, not at once
        self.say(f"ENTRATO {'BUY' if direction > 0 else 'SELL'} a mercato {entry} stop {d['stop']} obiettivo {d['obiettivo']}"
                 f" ({'virtuale' if tgt is self.virtual else 'REALE'})")

    def _idea(self, now, direction, price, stop, target, why, d):
        if stop is None or target is None or (stop - price) * direction >= 0:
            return
        ideas = self.mem.ideas()
        ideas.append({"ora": str(now), "dir": direction, "entrata": price, "stop": stop, "obiettivo": target,
                      "perche_scartata": why, "fiducia": d.get("fiducia"), "regime": d.get("regime"), "R": None,
                      "condizioni": M.tags_text(self.S.get("condizioni_ora") or {})})
        self.mem.save_ideas(ideas)

    def manage(self, now, cal, tick, pos, why):
        price = (tick["bid"] + tick["ask"]) / 2
        f = self.dossier(now, cal, pos, tick)
        r = self.chain.ask(T.SYSTEM, f"{T.MANAGE}\nRisveglio: {why}.\nPOSIZIONE: {json.dumps(pos, default=str)}\n"
                                     f"DECISIONE DI ENTRATA: {json.dumps(self.S.get('aperta'), default=str)}\n\n"
                                     f"FASCICOLO:\n{F.to_text(f, 11000)}", None, max_tokens=700)
        if not r.get("ok"):
            return
        m, msg = T.check_manage(r["json"], pos, price)
        if m is None:
            self.say(f"Gestione scartata: {msg}")
            return
        tgt = self.target()
        res = {"ok": True}
        a = m["azione"]
        op = self.S.get("aperta") or {}
        if a in ("PAREGGIO", "TRAILING") and op.get("entrata") and op.get("stop_iniziale"):
            risk = abs(float(op["entrata"]) - float(op["stop_iniziale"]))
            gain = (price - float(op["entrata"])) * (1 if op.get("dir", 1) > 0 else -1)
            if risk > 0 and gain < risk:          # fixed rule: the stop moves only after +1R, never earlier
                self.S["ultima_gestione_txt"] = f"TIENI (stop invariato: guadagno {gain / risk:.1f}R, si sposta da +1R)"
                return
        if a in ("CHIUDI", "PARZIALE") and op.get("entrata") and op.get("stop_iniziale") and op.get("ora"):
            risk = abs(float(op["entrata"]) - float(op["stop_iniziale"]))
            gain = (price - float(op["entrata"])) * (1 if op.get("dir", 1) > 0 else -1)
            young = now - pd.Timestamp(op["ora"]) < pd.Timedelta(minutes=30)
            red_soon = any(e.impact == "ROSSO" and pd.Timedelta(0) <= e.t - now <= pd.Timedelta(minutes=30) for e in (cal or []))
            if young and risk > 0 and gain < risk and not red_soon:   # fixed rule: no panic exits in the first 30 minutes
                self.S["ultima_gestione_txt"] = (f"TIENI (chiusura rifiutata: trade aperto da meno di 30 minuti, "
                                                 f"{gain / risk:.1f}R; lo stop protegge)")
                return
        if a == "CHIUDI":
            res = tgt.close(1.0, t=now) if tgt is self.virtual else tgt.close(1.0)
        elif a == "PARZIALE":
            res = tgt.close(m["percentuale"] / 100.0, t=now) if tgt is self.virtual else tgt.close(m["percentuale"] / 100.0)
        elif a in ("PAREGGIO", "TRAILING") and m["nuovo_stop"]:
            res = tgt.modify_sl_tp(m["nuovo_stop"], m["nuovo_obiettivo"])
        elif a == "SPOSTA_OBIETTIVO" and m["nuovo_obiettivo"]:
            res = tgt.modify_sl_tp(None, m["nuovo_obiettivo"])
        self.mem.decision({"ora": str(now), "risveglio": why, "ai": f"{r['ai']}/{r['model']}", "prezzo": round(price, 2),
                           "decisione": f"GESTIONE {a}", "motivo": m["motivo"], "esito": "ok" if res.get("ok") else res.get("errore")})
        if a != "TIENI":
            self.say(f"Gestione: {a} - {m['motivo'][:100]} -> {'fatto' if res.get('ok') else res.get('errore')}")
        self.S["ultima_gestione_txt"] = f"{a}: {m['motivo']}"

    # ------------------------------------------------------------------ trade end, lessons, ideas
    def check_closed(self, now):
        op = self.S.get("aperta")
        if not op:
            return
        pos = self.virtual.position() if op["virtuale"] else self.broker.position()
        if pos is not None:
            return
        if op["virtuale"]:
            done = self.virtual.closed[-1] if self.virtual.closed else {}
            exit_p, profit = done.get("prezzo_uscita"), done.get("profitto")
        else:
            done = None
            if op.get("ticket"):                              # only THIS position's deals (not the whole day)
                try:
                    done = self.broker.last_closed_deal(int(op["ticket"]))
                except Exception:  # noqa: BLE001
                    done = None
            if done:
                exit_p, profit = done["prezzo_uscita"], done["profitto"]
            else:
                t0 = pd.Timestamp(op["ora"]).to_pydatetime().replace(tzinfo=None)
                hist = self.mt5.history_deals_get(t0 - pd.Timedelta(days=1),
                                                  pd.Timestamp.now(tz="UTC").to_pydatetime().replace(tzinfo=None)
                                                  + pd.Timedelta(days=2)) or []
                mine = [x for x in hist if int(getattr(x, "magic", 0)) == self.broker.magic
                        and int(getattr(x, "entry", 0)) in (1, 3)]
                last = mine[-1:]                              # the most recent exit only
                profit = round(sum(float(x.profit) + float(getattr(x, "swap", 0)) + float(getattr(x, "commission", 0))
                                   for x in last), 2) if last else None
                exit_p = float(last[-1].price) if last else None
        risk_usd = abs(op["entrata"] - op["stop_iniziale"]) * op["lotti"] * self.broker.spec().contract
        R = round(profit / risk_usd, 3) if profit is not None and risk_usd else None
        row = {"aperta": op["ora"], "chiusa": str(now), "verso": "BUY" if op["dir"] > 0 else "SELL",
               "entrata": op["entrata"], "stop_iniziale": op["stop_iniziale"], "obiettivo": op["obiettivo"],
               "uscita": exit_p, "lotti": op["lotti"], "profitto": profit, "R": R, "fiducia": op["fiducia"],
               "regime": op["regime"], "controllo": op["controllo"], "virtuale": op["virtuale"], "motivo": op["motivo"],
               "condizioni": op.get("condizioni", ""),
               "R_fissa_4R72h": "", "R_solo_stop_obiettivo": ""}
        self.mem.trade(row)
        self.S["aperta"] = None
        if R is not None and R < 0:
            self.S["ultima_perdita"] = {"dir": op["dir"], "ora": str(now), "rientri": 0}
        self.say(f"Trade chiuso: profitto {profit} ({R} R)")
        r = self.chain.ask(T.SYSTEM, f"{T.LESSON}\nTRADE: {json.dumps(row, default=str)}\n"
                                     f"RACCONTO DEL MERCATO: {self.S.get('racconto', '')}", None, max_tokens=500)
        if r.get("ok"):
            self.mem.add_lesson({**r["json"], "ora": str(now), "R": R, "regime": op["regime"]})

    def evaluate_offline(self, now):
        """Hourly: missed opportunities and alternative management of closed trades (on M5 bars)."""
        if self.clock() - self.S.get("ultima_valutazione", 0) < 3600:
            return
        self.S["ultima_valutazione"] = self.clock()
        m5 = self.broker.bars(self.symbol, "M5", 30000)
        if m5 is None or m5.empty:
            return
        ideas = self.mem.ideas()
        changed = False
        for i in ideas:
            if i.get("R") is None:
                s = simulate(m5, pd.Timestamp(i["ora"]), i["dir"], i["entrata"], i["stop"], i["obiettivo"], 72)
                if s["stato"] == "CHIUSO":
                    i["R"], changed = s["R"], True
        if changed:
            self.mem.save_ideas(ideas)
        t = self.mem.trades()
        if t.empty:
            return
        upd = False
        for k, r in t.iterrows():
            if str(r.get("R_fissa_4R72h", "")) in ("", "nan"):
                d = 1 if r["verso"] == "BUY" else -1
                risk = abs(float(r["entrata"]) - float(r["stop_iniziale"]))
                a = simulate(m5, pd.Timestamp(r["aperta"]), d, float(r["entrata"]), float(r["stop_iniziale"]),
                             float(r["entrata"]) + d * 4 * risk, 72)
                b = simulate(m5, pd.Timestamp(r["aperta"]), d, float(r["entrata"]), float(r["stop_iniziale"]),
                             float(r["obiettivo"]) if str(r["obiettivo"]) not in ("", "nan", "None") else None, 72)
                if a["stato"] == "CHIUSO":
                    t.at[k, "R_fissa_4R72h"], upd = a["R"], True
                if b["stato"] == "CHIUSO":
                    t.at[k, "R_solo_stop_obiettivo"], upd = b["R"], True
        if upd:
            t.to_csv(self.mem.f_trades, index=False)

    # ------------------------------------------------------------------ events, plan, weekly review
    def events_and_plan(self, now, cal, tick):
        evs = self.mem.events()
        red = [e for e in cal if e.impact == "ROSSO" and now < e.t <= now + pd.Timedelta(minutes=120)]
        for e in red[:2]:
            key = f"{e.t:%Y%m%d%H%M}_{e.currency}_{e.title[:30]}"
            if key in evs:
                continue
            f = self.dossier(now, cal, None, tick)
            r = self.chain.ask(T.SYSTEM, f"{T.SCENARIO}\nEVENTO: {e.currency} {e.title} alle {e.t:%H:%M} UTC, previsto "
                                         f"{e.forecast or '?'}, precedente {e.previous or '?'}.\n\nFASCICOLO:\n{F.to_text(f, 11000)}",
                               None, max_tokens=700)
            if r.get("ok"):
                evs[key] = {**r["json"], "ora_evento": str(e.t), "prezzo_prima": tick["bid"], "giusta": None}
                self.say(f"Scenario {e.currency} {e.title[:40]}: oro {r['json'].get('direzione_oro_attesa')} "
                         f"-> {r['json'].get('scelta')}")
        for k, v in evs.items():
            if v.get("giusta") is None and pd.Timestamp(v["ora_evento"]) + pd.Timedelta(minutes=60) <= now:
                exp = str(v.get("direzione_oro_attesa", "")).upper()
                mv = tick["bid"] - float(v.get("prezzo_prima") or tick["bid"])
                v["mossa_1h"] = round(mv, 2)
                v["giusta"] = bool((mv > 0) == (exp == "SU")) if exp in ("SU", "GIU") else "INCERTA"
        self.mem.save_events(evs)
        sess = sessions.primary(now)
        day = now.strftime("%Y-%m-%d")
        plans = self.S.setdefault("piani", {})
        if sess in ("LONDON_OPEN", "NY_OPEN") and sess not in plans.get(day, {}):
            f = self.dossier(now, cal, None, tick)
            r = self.chain.ask(T.SYSTEM, f"{T.PLAN}\nSessione: {sess}.\n\nFASCICOLO:\n{F.to_text(f, 11000)}", None, max_tokens=700)
            if r.get("ok"):
                plans.setdefault(day, {})[sess] = r["json"]
                self.S["piani"] = {k: v for k, v in plans.items() if k >= (now - pd.Timedelta(days=3)).strftime("%Y-%m-%d")}
                self.say(f"Piano {sess} pronto")
        wk = now.strftime("%G-%V")
        if now.weekday() == 4 and now.hour >= 21 and self.S.get("riunione") != wk:
            r = self.chain.ask(T.SYSTEM, f"{T.REVIEW}\nPAGELLINO: {json.dumps(T.report_card(self.mem.trades(), self.mem.ideas(), evs), default=str)}\n"
                                         f"LEZIONI: {json.dumps(self.mem.lessons(60), ensure_ascii=False)[:9000]}\n"
                                         f"MANUALE ATTUALE: {json.dumps(self.mem.manual(), ensure_ascii=False)}", None, max_tokens=1500)
            if r.get("ok") and isinstance(r["json"].get("manuale"), list):
                hist = self.mem._read(self.dir / "manuale_versioni.json", [])
                man, hist, note = M.manual_guard(hist, self.mem.trades(), r["json"]["manuale"][:25], wk)
                self.mem._write(self.dir / "manuale_versioni.json", hist)
                self.mem._write(self.mem.f_manual, {"manuale": man, "settimana": wk, "versione": len(hist),
                                                    "cambio": note or r["json"].get("cosa_cambio_la_prossima_settimana", "")})
                if note:
                    self.say(note)
                self.S["riunione"] = wk
                self.say("Riunione del venerdi': manuale riscritto")

    # ------------------------------------------------------------------ wake-up triggers
    def wake_reason(self, now, cal=None, tick=None) -> str:
        for e in (cal or []):
            if e.impact != "ROSSO":
                continue
            key = f"{e.t:%Y%m%d%H%M}{e.currency}"
            if pd.Timedelta(minutes=1) <= now - e.t <= pd.Timedelta(minutes=4) and self.S.get("ev_dopo") != key:
                self.S["ev_dopo"] = key
                return f"dato appena uscito: {e.currency} {e.title} (uscito {e.actual or '?'}, previsto {e.forecast or '?'})"
            if pd.Timedelta(minutes=15) <= e.t - now <= pd.Timedelta(minutes=25) and self.S.get("ev_prima") != key:
                self.S["ev_prima"] = key
                return f"tra 20 minuti {e.currency} {e.title}: decidi se entrare prima, dopo o stare fuori"
        d1 = self.frames.get("D1")
        if tick and d1 is not None and len(d1) > 2:
            pdh, pdl = float(d1["high"].iloc[-1]), float(d1["low"].iloc[-1])
            px = tick["bid"]
            side = "sopra" if px > pdh else "sotto" if px < pdl else "dentro"
            prev = self.S.get("lato_ieri")
            self.S["lato_ieri"] = side
            if prev and side != prev and side != "dentro":
                return f"rottura del {'massimo' if side == 'sopra' else 'minimo'} di ieri"
        m15 = self.frames.get("M15")
        if m15 is not None and len(m15) and str(m15.index[-1]) != self.S.get("ultimo_m15"):
            self.S["ultimo_m15"] = str(m15.index[-1])
            if self.chain.budget_left() >= 0.35:
                return "chiusura candela M15"
            reason = "chiusura M15 (modalita' compatta)"
            if m15.index[-1].minute != 0:
                return ""
            return reason
        m1 = self.frames.get("M1")
        if m1 is not None and len(m1) > 60:
            rng = (m1["high"] - m1["low"]).iloc[-60:]
            if rng.iloc[-1] > 3 * rng.iloc[:-1].median() and str(m1.index[-1]) != self.S.get("ultimo_scatto"):
                self.S["ultimo_scatto"] = str(m1.index[-1])
                return "scatto anomalo su M1"
        return ""

    # ------------------------------------------------------------------ main step
    def step(self):
        new = read_kv(self.dir / "impostazioni.txt")
        # the EA rewrites this file every 5 s: a read caught mid-write is empty or partial -> keep the last good one
        if new.get("simbolo") and new.get("modalita") and new.get("lotto"):
            self.settings = new
        elif not getattr(self, "settings", None):
            self.settings = new
        if not self._setup():
            if not any(x in str(self.settings.get("simbolo", "")).upper() for x in ("XAU", "GOLD")) and self.settings.get("simbolo"):
                self._msg_status(f"L'EA e' sul grafico di {self.settings.get('simbolo')}: mettilo sul grafico dell'ORO (XAUUSD)")
            else:
                self._msg_status("Carica l'EA XAUUSD_PREDICT_AI sul grafico dell'oro")
            return
        self.broker.update_offset()
        tick = self.broker.tick()
        now = pd.Timestamp.now(tz="UTC").floor("s")
        if tick is None:
            self.write_status({"messaggio": "nessun prezzo dal broker"})
            return
        tick_utc = tick["time_server"] - (self.broker.offset or 0)
        # market open = fresh tick. Also robust to a PC clock a few minutes wrong: a tick time that keeps changing
        # means quotes are flowing, whatever the PC clock says.
        lt = self.S.get("_ultimo_tick") or [None, 0]
        if tick["time_server"] != lt[0]:
            lt = [tick["time_server"], self.clock() if lt[0] is not None else 0]
            self.S["_ultimo_tick"] = lt
        market_open = abs(self.clock() - tick_utc) < 900 or (lt[1] and self.clock() - lt[1] < 600)
        self.load_frames()
        m1 = self.frames.get("M1")
        hi = lo = None
        if m1 is not None and len(m1):
            hi, lo = float(m1["high"].iloc[-1]), float(m1["low"].iloc[-1])
        self.virtual.set_price(tick["bid"], tick["ask"], now, hi, lo)
        self.S["virtuale"] = self.virtual.pos
        self.check_closed(now)
        cal, cal_hist = self.calendar()
        self.daily_stats(cal_hist)
        if market_open:
            pos = self.target().position()
            idea = self.S.get("idea_in_attesa")
            if idea and pos is None:
                if now > pd.Timestamp(idea["scade"]):
                    self._idea(now, idea["dir"], (tick["bid"] + tick["ask"]) / 2, idea["stop"], idea["obiettivo"],
                               "conferma M1 non arrivata in 60 minuti", idea)
                    self.S["idea_in_attesa"] = None
                    self.say("Conferma non arrivata: idea annullata (seguita per finta)")
                elif T.m1_confirmation(m1, idea["dir"]):
                    p = tick["ask"] if idea["dir"] > 0 else tick["bid"]
                    if (idea["stop"] - p) * idea["dir"] < 0:
                        self.enter(now, idea["dir"], idea, tick)
                    else:
                        self.S["idea_in_attesa"] = None
            why = self.wake_reason(now, cal, tick)
            pos = self.target().position()
            if pos is None and not self.S.get("idea_in_attesa") and why and self.settings.get("pausa", "0") != "1":
                self.decide_entry(now, cal, tick, why)
            elif pos is not None:
                a15 = None
                try:
                    a15 = float(ta.atr(self.frames["M15"]).iloc[-1])
                except Exception:  # noqa: BLE001
                    pass
                last = self.S.get("ultima_gestione_dati") or {}
                moved = a15 and abs(tick["bid"] - float(last.get("prezzo", tick["bid"]))) > 0.3 * a15
                every = 300 if self.chain.budget_left() >= 0.35 else 900
                op = self.S.get("aperta") or {}
                stale = ""
                if op and a15 and now - pd.Timestamp(op["ora"]) > pd.Timedelta(hours=4) and \
                        abs(tick["bid"] - float(op["entrata"])) < 0.3 * a15 and not self.S.get("fermo_avvisato") == op["ora"]:
                    stale = "trade fermo da 4 ore vicino all'entrata: rivalutalo"
                    self.S["fermo_avvisato"] = op["ora"]
                why = why or stale
                if why or moved or self.clock() - float(last.get("t", 0)) >= every:
                    self.manage(now, cal, tick, pos, why or ("movimento" if moved else "controllo periodico"))
                    self.S["ultima_gestione_dati"] = {"t": self.clock(), "prezzo": tick["bid"]}
            self.events_and_plan(now, cal, tick)
        self.evaluate_offline(now)
        self.S["virtuale"] = self.virtual.pos
        self.mem.save_state()
        extra = {"mercato": "APERTO" if market_open else "CHIUSO",
                 "sessione": {"OFF": "fuori sessione"}.get(sessions.primary(now), sessions.primary(now).replace("_", " ")) if market_open else "mercato chiuso",
                 "spread": round(tick["ask"] - tick["bid"], 2)}
        try:
            extra.update(self.radar(now, cal, tick))
        except Exception as e:  # noqa: BLE001
            self.errors.append(f"radar: {type(e).__name__}")
        self.write_status(extra, cal, tick)

    # ------------------------------------------------------------------ panel
    def radar(self, now, cal, tick) -> dict:
        """Short lines for the RADAR box of the panel (refreshed every 2 minutes; each part may fail alone)."""
        if self.S.get("_radar") and self.clock() - self.S.get("_radar_t", 0) < 120:
            return self.S["_radar"]
        r = {}
        arrow = {1: "SU", -1: "GIU", 0: "="}
        try:
            r["radar_tf"] = " ".join(f"{tf}:{arrow[mtf.read_tf(tf, self.frames[tf]).direction] if tf in self.frames else '?'}"
                                     for tf in F.TF_ORDER)
        except Exception as e:  # noqa: BLE001
            r["radar_tf"] = f"non disponibile ({type(e).__name__})"
        try:
            im = F.intermarket_check(self.broker.market_frames("M15", 120), now, 0)
            parts = []
            for k, v in (im.get("mercati") or im).items():
                if not isinstance(v, dict) or "H1" not in v:
                    continue
                ch, sig = v["H1"].get("var_pct"), v["H1"].get("per_oro", 0)
                if ch is None:
                    continue
                parts.append(f"{k} {ch:+.2f}%{' pro-oro' if sig > 0 else ' contro-oro' if sig < 0 else ''}")
            r["radar_mercati"] = "ultime 4 ore: " + (" | ".join(parts[:9]) if parts else "nessun altro mercato trovato dal broker")
        except Exception as e:  # noqa: BLE001
            r["radar_mercati"] = f"non disponibile ({type(e).__name__})"
        try:
            nxt = [e for e in (cal or []) if e.t > now and e.impact in ("ROSSO", "ARANCIO")][:5]
            off = int(self.broker.offset or 0)
            r["linee_eventi"] = ";".join(f"{int(e.t.timestamp()) + off},{e.currency} {e.title[:24]}"
                                         for e in nxt if e.impact == "ROSSO")
            r["radar_calendario"] = " | ".join(f"{e.t:%a %H:%M}UTC {e.currency} {e.title[:28]} ({e.impact})" for e in nxt) or "nessun evento importante"
        except Exception:  # noqa: BLE001
            r["radar_calendario"] = "-"
        try:
            news = (self.news.get() if self.news else []) or []
            r["radar_notizie"] = " | ".join(x["headline"][:90] for x in news[:3]) or "nessuna notizia letta"
        except Exception:  # noqa: BLE001
            r["radar_notizie"] = "-"
        try:
            day = self.S.get("piani", {}).get(now.strftime("%Y-%m-%d"), {})
            if day:
                sess, pl = list(day.items())[-1]
                r["radar_piano"] = f"{sess}: " + "; ".join(str(x) for x in (pl.get("scenari") or [])[:2]) + \
                                   (f" | evitare: {pl.get('da_evitare')}" if pl.get("da_evitare") else "")
            else:
                r["radar_piano"] = "si prepara all'apertura di Londra e di New York"
        except Exception:  # noqa: BLE001
            r["radar_piano"] = "-"
        try:
            open_ev = [(k, v) for k, v in self.mem.events().items() if v.get("giusta") is None]
            if open_ev:
                k, v = sorted(open_ev, key=lambda kv: kv[1].get("ora_evento", ""))[-1]
                r["radar_scenario"] = (f"{v.get('evento', k)}: oro {v.get('direzione_oro_attesa')} "
                                       f"{v.get('probabilita_pct', '?')}% -> entra {v.get('scelta')}. {v.get('spiegazione', '')}")
            else:
                r["radar_scenario"] = "nessun dato rosso nelle prossime 2 ore"
        except Exception:  # noqa: BLE001
            r["radar_scenario"] = "-"
        try:
            a = self.broker.account()
            r["radar_conto"] = (f"{a['broker']} {a['tipo_conto']} | saldo {a['saldo']:.2f} {a['valuta']} | equity "
                                f"{a['equity']:.2f} | leva 1:{a['leva']}")
            if self.mode() != "TRADING":
                vt = [t for t in self.virtual.closed if str(t.get("chiusa", ""))[:10] == now.strftime("%Y-%m-%d")]
                r["radar_conto"] += f" | virtuale oggi {sum(float(t.get('profitto', 0) or 0) for t in vt):+.2f}"
        except Exception:  # noqa: BLE001
            r["radar_conto"] = "-"
        try:
            cot = (self.positioning.get() if self.positioning else {}).get("cot_oro", {})
            r["radar_cot"] = (f"speculatori netti {cot['ultimo']['netto_speculatori']:,} ({cot['variazione_settimana']:+,} in "
                              f"settimana), livello {cot['posizione_nelle_ultime_12_settimane_pct']}% delle ultime 12 settimane"
                              if cot.get("disponibile") else "non disponibile ora")
        except Exception:  # noqa: BLE001
            r["radar_cot"] = "-"
        try:
            r["zone"] = self.zones(now)
        except Exception as e:  # noqa: BLE001
            r["zone"] = ""
            self.errors.append(f"zone: {type(e).__name__}")
        try:
            own = M.own_stats(self.mem.trades(), self.mem.ideas())
            best = (own.get("migliori") or [None])[0]
            worst = (own.get("peggiori") or [None])[0]
            mm = self.stats.get("memoria_mercato") or {}
            hint = []
            for key, label in (("rompe_massimo_asia", "Londra rompe max Asia"), ("sweep_poi_inversione", "sweep->inversione"),
                               ("ny_apre_con_alta_volatilita", "NY molto volatile")):
                x = mm.get(key) or {}
                if x.get("riuscita_pct") is not None:
                    hint.append(f"{label}: riesce {x['riuscita_pct']}% ({x['casi']} casi)")
            r["radar_memoria"] = ((f"meglio: {best['condizione']} {best['vinti_pct']}% vinti | " if best else "") +
                                  (f"peggio: {worst['condizione']} {worst['R_medio']}R | " if worst else "") +
                                  (" | ".join(hint) or "memoria di mercato in calcolo (una volta al giorno)") +
                                  f" | manuale v{len(self.mem._read(self.dir / 'manuale_versioni.json', [])) or 1}")
        except Exception:  # noqa: BLE001
            r["radar_memoria"] = "-"
        try:
            r["radar_decisioni"] = self.last_decisions()
        except Exception:  # noqa: BLE001
            r["radar_decisioni"] = "-"
        try:
            r["radar_risultati"] = self.results(now)
        except Exception:  # noqa: BLE001
            r["radar_risultati"] = "-"
        r = {k: T.ascii_text(v, 300).replace("|", " / ") if k == "linee_eventi" else T.ascii_text(v, 300) for k, v in r.items()}
        self.S["_radar"], self.S["_radar_t"] = r, self.clock()
        return r

    def zones(self, now) -> str:
        """Levels the AI is looking at, drawn on the chart: yesterday high/low, today's Asia range, nearest open FVG
        and order block on H1 and M15. Format: name,low,high,kind;..."""
        out = []
        d1 = self.frames.get("D1")
        if d1 is not None and len(d1):
            out.append(f"Massimo di ieri,{d1['high'].iloc[-1]:.2f},{d1['high'].iloc[-1]:.2f},LIV")
            out.append(f"Minimo di ieri,{d1['low'].iloc[-1]:.2f},{d1['low'].iloc[-1]:.2f},LIV")
        m15 = self.frames.get("M15")
        if m15 is not None and len(m15):
            day0 = now.normalize()
            asia = m15[(m15.index >= day0) & (m15.index < day0 + pd.Timedelta(hours=7))]
            if len(asia) >= 8:
                out.append(f"Range Asia,{asia['low'].min():.2f},{asia['high'].max():.2f},RANGE")
        for tf in ("H1", "M15"):
            if tf not in self.frames:
                continue
            b = F.tf_block(tf, self.frames[tf])
            for key, kind in (("fvg_aperto_vicino", "FVG"), ("order_block_vicino", "OB")):
                z = b.get(key)
                if z and z.get("da") is not None and z.get("a") is not None:
                    verso = "SU" if z.get("dir") == "rialzista" else "GIU"
                    out.append(f"{kind} {tf} {'rialzista' if verso == 'SU' else 'ribassista'},{min(z['da'], z['a'])},"
                               f"{max(z['da'], z['a'])},{kind}_{verso}")
        return ";".join(out)

    def last_decisions(self) -> str:
        """Last 5 decisions with the outcome of the trades they opened."""
        dec = [d for d in (self.S.get("ultime_decisioni") or []) if d.get("decisione") not in ("", "SCARTATA")][-5:]
        if not dec:
            return "nessuna decisione ancora"
        t = self.mem.trades()
        parts = []
        for d in reversed(dec):
            txt = f"{str(d['ora'])[11:16]} {d['decisione']} {d.get('fiducia', '')}/10"
            if d["decisione"] in ("BUY", "SELL") and not t.empty and "aperta" in t:
                try:
                    t0 = pd.Timestamp(d["ora"])
                    m = t[(pd.to_datetime(t["aperta"], utc=True) >= t0) &
                          (pd.to_datetime(t["aperta"], utc=True) <= t0 + pd.Timedelta(hours=2))]
                    if len(m):
                        R = float(m["R"].iloc[0])
                        txt += f" -> {'vinto' if R > 0 else 'perso' if R < 0 else 'pari'} {R:+.1f}R"
                except Exception:  # noqa: BLE001
                    pass
            parts.append(txt)
        return " | ".join(parts)

    def results(self, now) -> str:
        t = self.mem.trades()
        out = []
        if not t.empty and "chiusa" in t:
            ch = pd.to_datetime(t["chiusa"], utc=True, errors="coerce")
            for name, since in (("oggi", now.normalize()), ("settimana", now.normalize() - pd.Timedelta(days=now.weekday()))):
                x = t[ch >= since]
                pr = pd.to_numeric(x.get("profitto"), errors="coerce").fillna(0).sum() if len(x) else 0.0
                R = pd.to_numeric(x.get("R"), errors="coerce").fillna(0).sum() if len(x) else 0.0
                out.append(f"{name}: {len(x)} trade {pr:+.2f} ({R:+.1f}R)")
        else:
            out.append("nessun trade chiuso ancora")
        done = [v for v in self.mem.events().values() if v.get("giusta") is not None]
        if done:
            v = sorted(done, key=lambda e: e.get("ora_evento", ""))[-1]
            ok = {True: "GIUSTA", False: "SBAGLIATA"}.get(v["giusta"], "INCERTA")
            out.append(f"ultimo dato {v.get('evento', '')}: aveva detto {v.get('direzione_oro_attesa')}, "
                       f"oro {v.get('mossa_1h', 0):+} in 1h -> {ok}")
        return " | ".join(out)

    def write_status(self, extra: dict, cal=None, tick=None):
        d = self.S.get("ultima_decisione") or {}
        pos = self.target().position() if self.broker else None
        nxt = None
        if cal:
            now = pd.Timestamp.now(tz="UTC")
            reds = [e for e in cal if e.impact == "ROSSO" and e.t > now]
            if reds:
                e = reds[0]
                nxt = f"{e.currency} {e.title} tra {int((e.t - now).total_seconds() // 60)} min"
        card = T.report_card(self.mem.trades(), self.mem.ideas(), self.mem.events())
        chain_st = self.chain.status() if self.chain else []
        kv = {
            "versione": VERSION, "aggiornato": int(time.time()), "simbolo": self.symbol, "modalita": self.mode(),
            "lotto": self.lot(), "pausa": self.settings.get("pausa", "0"),
            "decisione": d.get("decisione", "-"), "fiducia": d.get("fiducia_finale", d.get("fiducia", "-")),
            "motivo": T.ascii_text(d.get("motivo", ""), 300), "obiezioni": T.ascii_text("; ".join(d.get("obiezioni", [])), 220),
            "stop": d.get("stop", ""), "obiettivo": d.get("obiettivo", ""), "ora_decisione": d.get("ora", ""),
            "racconto": T.ascii_text(self.S.get("racconto", ""), 420),
            "analisti": T.ascii_text(" | ".join(f"{k[:5].upper()} {str((v or {}).get('voto', '-')).upper()}"
                                                for k, v in (d.get("analisti") or {}).items() if isinstance(v, dict))
                                     + (f" | fase {d.get('fase_mercato')}" if d.get("fase_mercato") else ""), 160),
            "pos_entrata": pos["entrata"] if pos else "", "pos_stop": pos["stop"] if pos else "",
            "pos_obiettivo": pos["obiettivo"] if pos else "",
            "decisione_server": int(pd.Timestamp(d["ora"]).timestamp()) + int(self.broker.offset or 0)
            if d.get("ora") and self.broker else "",
            "prezzo_decisione": tick["bid"] if tick and d.get("ora") else "",
            "prossimo_evento": T.ascii_text(nxt or "-", 120),
            "posizione": T.ascii_text(f"{pos['verso']} {pos['lotti']} da {pos['entrata']} SL {pos['stop']} TP {pos['obiettivo']} P/L {pos['profitto']}"
                                      if pos else "nessuna", 160),
            "idea_in_attesa": T.ascii_text(f"{self.S['idea_in_attesa'].get('decisione')} in attesa conferma M1"
                                           if self.S.get("idea_in_attesa") else "-", 80),
            "gestione": T.ascii_text(self.S.get("ultima_gestione_txt", "-"), 160),
            "pagellino": T.ascii_text(f"trade {card.get('trade', 0)} | vinti {card.get('vinti_pct', '-')}% | R medio "
                                      f"{card.get('R_medio', '-')} | profitto {card.get('profitto', '-')} | occasioni perse "
                                      f"{(card.get('occasioni_perse') or {}).get('R_medio', '-')} R", 200),
            "lezione": T.ascii_text((self.mem.lessons(1) or [{}])[-1].get("lezione", "-"), 200),
            "ai": T.ascii_text(" | ".join(f"{s['ai']} {s['stato']} {s['usate_oggi']}" for s in chain_st), 200),
            "ai_usata": self.chain.last_used if self.chain else "", "budget_ai": round(self.chain.budget_left(), 2) if self.chain else 0,
            "log": " || ".join(self.S.get("ultime_righe", [])[-4:]),
            "errori": T.ascii_text(" ; ".join(self._recent_errors()), 200),
        }
        kv.update(extra)
        lines = [f"{k}={str(v).replace(chr(10), ' ')}" for k, v in kv.items()]
        tmp = self.dir / "stato.tmp"
        tmp.write_text("\n".join(lines), encoding="utf-8")
        for i in range(5):                       # on Windows the EA may be reading the file this instant
            try:
                tmp.replace(self.dir / "stato.txt")
                return
            except PermissionError:
                time.sleep(0.2)
        (self.dir / "stato.txt").write_text("\n".join(lines), encoding="utf-8")

    def _msg_status(self, msg: str):
        """Minimal status (no broker yet): the EA shows the message and sees the brain alive."""
        lines = [f"aggiornato={int(time.time())}", f"messaggio={msg}", "mercato=-", "decisione=-"]
        tmp = self.dir / "stato.tmp"
        tmp.write_text("\n".join(lines), encoding="utf-8")
        try:
            tmp.replace(self.dir / "stato.txt")
        except PermissionError:
            pass

    def _recent_errors(self) -> list:
        """Errors of the last 30 minutes only: a passing problem must not stay on the panel forever."""
        now = self.clock()
        seen = self.__dict__.setdefault("_err_t", {})
        for e in self.errors[-20:]:
            seen.setdefault(e, now)
        self.errors = self.errors[-20:]
        recent = [e for e in self.errors if now - seen.get(e, now) < 1800]
        if not recent:
            self.errors.clear()
            seen.clear()
        return list(dict.fromkeys(recent))[-2:]


def run_forever(engine: Engine, every_s: float = 15.0):
    while True:
        t0 = time.time()
        try:
            engine.step()
        except Exception as e:  # noqa: BLE001 - never stop: log and continue
            engine.errors.append(f"{type(e).__name__}: {e}")
            try:
                if engine.mt5.terminal_info() is None:
                    engine.mt5.shutdown()
                    engine.mt5.initialize()
                    engine.log("MT5 ricollegato")
            except Exception:  # noqa: BLE001
                pass
            engine.log(traceback.format_exc())
            try:
                engine.write_status({"messaggio": f"errore temporaneo: {type(e).__name__}"})
            except Exception:  # noqa: BLE001
                pass
        time.sleep(max(1.0, every_s - (time.time() - t0)))
