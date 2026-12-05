"""AI TRADING STATION XAUUSD - FASE 2: verifica tecnica sul VPS Windows con MetaTrader 5 (Vantage, conto DEMO).

Avvio: doppio clic su ESEGUI_FASE2.bat (crea l'ambiente Python e lancia questo file).
Risultato: vps_kit/risultati/FASE2_<data>/FASE2_REPORT_VANTAGE_MT5.pdf + log + dati, e uno ZIP da restituire.

SICUREZZA (verificata dal programma, non solo dichiarata):
  - nessun ordine: il kit non chiama mai order_send / order_check / position functions di scrittura;
  - le prove di comunicazione con l'Executor partono SOLO se: conto DEMO, pulsante AutoTrading SPENTO,
    Executor con InpEnableTrading=false (letto dal suo exec_state.json); altrimenti restano NOT TESTED;
  - le decisioni di prova usano la strategia FASE2_TEST, che non e' in nessuna lista dell'Executor;
  - file MQL5 gia' presenti nel terminale: copiati in backup prima di essere sostituiti;
  - nel rapporto e nei log il numero di conto e il nome del titolare sono mascherati; password e chiavi non vengono
    mai lette.
Ogni controllo termina con PASS, FAIL, WARNING oppure NOT TESTED. Un controllo non eseguito non e' mai PASS.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import threading
import time
import traceback
import urllib.request
import zipfile
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

KIT = Path(__file__).resolve().parent
ROOT = KIT.parent
sys.path.insert(0, str(ROOT / "python"))
sys.path.insert(0, str(KIT))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

KIT_VERSION = "2.0"
PASS, FAIL, WARN, NT = "PASS", "FAIL", "WARNING", "NOT TESTED"
ORDER = {FAIL: 3, NT: 2, WARN: 1, PASS: 0}
TITLES = {
    1: "Installazione e versione di MetaTrader 5 e MetaEditor",
    2: "Compilazione di XAI_Executor.mq5",
    3: "Compilazione di XAI_SelfTest.mq5",
    4: "Errori e warning di compilazione",
    5: "Connessione al terminale Vantage DEMO",
    6: "Simbolo XAUUSD e proprieta' del contratto",
    7: "Orario del server MT5, offset UTC e cambi dell'ora legale",
    8: "Tick MT5 contro orologio UTC e orologio locale del VPS",
    9: "Regola oraria usata da Brain, memoria e laboratorio",
    10: "Disponibilita' e qualita' dello storico XAUUSD",
    11: "Comunicazione Brain Python <-> Executor MQL5",
    12: "Lettura e scrittura dei messaggi nella cartella Common",
    13: "Heartbeat, timeout, messaggi duplicati e scaduti",
    14: "Riconnessione dopo interruzione",
    15: "Autotest MT5 (XAI_SelfTest) prova per prova",
}
MQL_FILES = [("mql5/Experts/XAI_Executor.mq5", "MQL5/Experts/XAI_Executor.mq5"),
             ("mql5/Scripts/XAI_SelfTest.mq5", "MQL5/Scripts/XAI_SelfTest.mq5")]
TF_LIMIT = {"M1": 1_000_000, "M5": 1_000_000, "M15": 1_000_000, "M30": 600_000, "H1": 400_000, "H4": 100_000,
            "D1": 30_000}
TF_MIN = {"M1": 1, "M5": 5, "M15": 15, "M30": 30, "H1": 60, "H4": 240, "D1": 1440}


def worst(sts):
    sts = list(sts)
    if not sts:
        return NT
    if FAIL in sts:
        return FAIL
    if NT in sts:                      # a check with a part not executed is never passed
        return NT
    if WARN in sts:
        return WARN
    return PASS


# =====================================================================================================================
class Run:
    def __init__(self, args):
        self.args = args
        self.t0 = time.time()
        self.stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.out = Path(args.out) if args.out else KIT / "risultati" / f"FASE2_{self.stamp}"
        (self.out / "logs").mkdir(parents=True, exist_ok=True)
        (self.out / "backup").mkdir(exist_ok=True)
        self.console = open(self.out / "logs" / "fase2_console.log", "w", encoding="utf-8")
        self.items: dict[int, dict] = {}
        self.secrets: list[str] = []
        self.mt5 = None
        self.sim_exec = None
        self.sym = None
        self.info = {}
        self.selftest = []
        self.compile_msgs = []
        self.history = {}
        self.dst_tables = {}
        self.backups = []
        self.installed = []
        self.decision_tests = []
        self.disconnects = 0

    # ----------------------------------------------------------------- output
    def mask(self, s) -> str:
        s = str(s)
        for x in self.secrets:
            if x:
                s = s.replace(x, "***" + (x[-2:] if x.isdigit() else ""))
        return s

    def say(self, msg=""):
        msg = self.mask(msg)
        try:
            print(msg, flush=True)
        except UnicodeEncodeError:
            print(msg.encode("ascii", "replace").decode(), flush=True)
        self.console.write(f"[{datetime.now():%H:%M:%S}] {msg}\n")
        self.console.flush()

    def add(self, cid, status, summary, details=None, fix=None, subs=None):
        if subs:
            if status is None:
                status = worst(s for _, s, _ in subs)
            n = {k: sum(1 for _, s, _ in subs if s == k) for k in ORDER}
            summary += f" ({n[PASS]}/{len(subs)} prove PASS" + "".join(
                f", {n[k]} {k}" for k in (FAIL, WARN, NT) if n[k]) + ")"
        self.items[cid] = {"id": cid, "title": TITLES[cid], "status": status, "summary": self.mask(summary),
                           "details": [self.mask(d) for d in (details or [])], "fix": [self.mask(f) for f in (fix or [])],
                           "subs": [(self.mask(a), b, self.mask(c)) for a, b, c in (subs or [])]}
        self.say(f"  -> [{status}] {cid}. {TITLES[cid]}: {self.mask(summary)}")

    def guard(self, cid, fn, *a):
        """A check that crashes is NOT TESTED (it did not run to the end), with the error documented."""
        try:
            return fn(*a)
        except Exception as e:  # noqa: BLE001
            tb = traceback.format_exc()
            (self.out / "logs" / f"errore_controllo_{cid}.log").write_text(self.mask(tb), encoding="utf-8")
            self.add(cid, NT, f"il controllo si e' interrotto per un errore del kit o del terminale: {e}",
                     ["traccia completa in logs/errore_controllo_%d.log" % cid],
                     ["mandami il file di log: correggo il kit o il problema che ha fatto emergere"])
            return None

    # ----------------------------------------------------------------- guided step
    def guided(self, title, lines, cond, timeout_s=900, sim_action=None):
        self.say("")
        self.say("=" * 78)
        self.say(f"AZIONE RICHIESTA: {title}")
        for ln in lines:
            self.say("   " + ln)
        self.say(f"Il kit controlla da solo ogni secondo (massimo {timeout_s // 60} minuti). "
                 "Per saltare questo passo premi il tasto S (risultera' NOT TESTED).")
        self.say("=" * 78)
        if sim_action:
            threading.Timer(2.0, sim_action).start()
        t0 = time.time()
        while time.time() - t0 < timeout_s:
            try:
                r = cond()
            except Exception:  # noqa: BLE001
                r = None
            if r:
                self.say("   ...rilevato, proseguo.")
                return r
            if key_pressed():
                self.say("   ...passo saltato dall'utente.")
                return None
            time.sleep(1)
        self.say("   ...tempo scaduto.")
        return None


def key_pressed() -> bool:
    try:
        import msvcrt  # noqa: PLC0415
    except ImportError:
        return False
    hit = False
    while msvcrt.kbhit():
        hit = msvcrt.getwch().lower() == "s" or hit
    return hit


def read_any(p: Path) -> str:
    b = p.read_bytes()
    if b[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return b.decode("utf-16", errors="replace")
    if len(b) > 3 and b[1:2] == b"\x00":
        return b.decode("utf-16-le", errors="replace")
    return b.decode("utf-8-sig", errors="replace")


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def file_version(p: Path) -> str:
    if os.name != "nt" or not p.exists():
        return "-"
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", f"(Get-Item '{p}').VersionInfo.FileVersion"],
                           capture_output=True, text=True, timeout=30)
        return r.stdout.strip() or "-"
    except Exception:  # noqa: BLE001
        return "-"


def run_cmd(cmd, timeout=30) -> str:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return (r.stdout + r.stderr).strip()
    except Exception as e:  # noqa: BLE001
        return f"(non eseguibile: {e})"


# =====================================================================================================================
# 1 + 5: terminal, account
def connect(R: Run):
    if R.args.simulate:
        import sim_mt5  # noqa: PLC0415
        mt5, R.sim_exec = sim_mt5.build(R.out / "sim")
        sys.modules["MetaTrader5"] = mt5
    else:
        import MetaTrader5 as mt5  # noqa: PLC0415
    R.mt5 = mt5
    ok = mt5.initialize(R.args.terminal) if R.args.terminal else mt5.initialize()
    if not ok:
        return mt5.last_error()
    return None


def find_installs():
    out = []
    base = Path(os.environ.get("APPDATA", "")) / "MetaQuotes" / "Terminal"
    if base.exists():
        for d in base.iterdir():
            o = d / "origin.txt"
            if o.exists():
                out.append(f"{read_any(o).strip()}  (dati: {d})")
    return out


def check_1(R: Run, err):
    mt5 = R.mt5
    det = [f"Python {platform.python_version()} {platform.architecture()[0]} su {platform.platform()}",
           f"pacchetto MetaTrader5 {getattr(mt5, '__version__', '?')}"]
    if err is not None:
        inst = find_installs()
        R.add(1, FAIL, f"il pacchetto MetaTrader5 non riesce a collegarsi al terminale: {err}",
              det + ["installazioni trovate: " + ("; ".join(inst) if inst else "nessuna")],
              ["apri MetaTrader 5 (Vantage) ed entra nel conto DEMO, poi rilancia il kit",
               "se hai piu' terminali: ESEGUI_FASE2.bat --terminal \"C:\\percorso\\terminal64.exe\""])
        return False
    ti = mt5.terminal_info()
    ver = mt5.version()
    R.info["terminal"] = ti
    tpath = Path(ti.path)
    me = Path(R.args.metaeditor) if R.args.metaeditor else tpath / "metaeditor64.exe"
    R.info["metaeditor"] = me
    det += [f"terminale: {ti.name} - societa' {ti.company}", f"build terminale {ti.build}, versione API {ver}",
            f"cartella programma: {tpath}", f"cartella dati: {ti.data_path}", f"cartella Common: {ti.commondata_path}",
            f"terminal64.exe versione file {file_version(tpath / 'terminal64.exe')}",
            f"metaeditor64.exe {'trovato' if me.exists() else 'NON TROVATO'}: {me} (versione file {file_version(me)})",
            f"'Max barre nel grafico' = {ti.maxbars}"]
    fix, st = [], PASS
    if not me.exists():
        st = FAIL
        fix.append("MetaEditor non trovato accanto al terminale: indicane il percorso con --metaeditor")
    if "vantage" not in str(ti.company).lower():
        st = worst([st, WARN]) if st != FAIL else FAIL
        fix.append(f"il terminale collegato e' di '{ti.company}', non Vantage: se hai piu' terminali usa --terminal")
    R.add(1, st, f"MT5 build {ti.build} ({ti.company}); MetaEditor {'presente' if me.exists() else 'ASSENTE'}", det, fix)
    return True


def check_5(R: Run):
    mt5 = R.mt5
    ti = mt5.terminal_info()
    ai = mt5.account_info()
    if ai is None:
        R.add(5, FAIL, f"nessun conto collegato: {mt5.last_error()}", [], ["entra nel conto DEMO Vantage nel terminale"])
        return
    R.secrets += [str(ai.login), str(getattr(ai, "name", "") or "")]
    R.info["account"] = ai
    mode = {0: "DEMO", 1: "CONTEST", 2: "REALE"}.get(ai.trade_mode, str(ai.trade_mode))
    R.info["is_demo"] = ai.trade_mode == 0
    pos = mt5.positions_get() or ()
    ords = mt5.orders_get() or ()
    R.info["positions"] = len(pos)
    det = [f"conto {ai.login} (mascherato) sul server {ai.server}, societa' {ai.company}",
           f"tipo di conto: {mode}; valuta {ai.currency}; leva 1:{ai.leverage}; "
           f"modalita' margine {'HEDGING' if getattr(ai, 'margin_mode', 2) == 2 else 'NETTING'}",
           f"terminale collegato al server: {ti.connected}; ping {getattr(ti, 'ping_last', 0) / 1000:.1f} ms",
           f"pulsante AutoTrading (Algo Trading) del terminale: {'ACCESO' if ti.trade_allowed else 'spento'}",
           f"posizioni aperte sul conto: {len(pos)}; ordini pendenti: {len(ords)} (il kit non li tocca)"]
    fix = []
    if ai.trade_mode == 2:
        st = FAIL
        fix.append("il kit e' collegato a un conto REALE: la Fase 2 va fatta SOLO sul conto DEMO. Le prove con "
                   "l'Executor non vengono eseguite.")
    elif not ti.connected:
        st = FAIL
        fix.append("il terminale non e' collegato al server del broker: controlla la connessione in basso a destra")
    elif ai.trade_mode != 0:
        st = WARN
        fix.append("conto CONTEST: usa un conto DEMO standard")
    else:
        st = PASS
    if ti.trade_allowed:
        st = worst([st, WARN]) if st != FAIL else FAIL
        fix.append("spegni il pulsante 'Algo Trading' nella barra del terminale: con il pulsante acceso il kit NON "
                   "esegue le prove con l'Executor")
    if "demo" not in str(ai.server).lower() and ai.trade_mode == 0:
        det.append("nota: il nome del server non contiene 'Demo' (il tipo di conto dichiarato dal broker e' DEMO)")
    R.add(5, st, f"conto {mode} su {ai.server}, collegato={ti.connected}, AutoTrading "
                 f"{'ACCESO' if ti.trade_allowed else 'spento'}", det, fix)


# 6: symbol
def check_6(R: Run):
    mt5 = R.mt5
    want = R.args.symbol
    cands = [s.name for s in (mt5.symbols_get("*XAU*") or ()) if "USD" in s.name.upper()]
    sym = want if want else ("XAUUSD" if "XAUUSD" in cands else (cands[0] if cands else None))
    if not sym or not mt5.symbol_select(sym, True):
        R.add(6, FAIL, f"simbolo dell'oro non trovato (candidati: {cands})", [],
              ["mostra il simbolo nella finestra 'Market Watch' e rilancia con --symbol NOME"])
        return
    R.sym = sym
    si = mt5.symbol_info(sym)
    tk = mt5.symbol_info_tick(sym)
    R.info["symbol_info"] = si
    g = lambda k, d="-": getattr(si, k, d)  # noqa: E731
    point = g("point", 0.01)
    spread_usd = (tk.ask - tk.bid) if tk else None
    det = [f"simbolo scelto: {sym}; candidati con XAU: {', '.join(cands) or '-'}",
           f"descrizione: {g('description')}; percorso {g('path')}",
           f"cifre {g('digits')}, point {point}, contratto {g('trade_contract_size')} once per lotto",
           f"lotto minimo {g('volume_min')}, massimo {g('volume_max')}, passo {g('volume_step')}",
           f"tick value {g('trade_tick_value')} per tick size {g('trade_tick_size')}; valuta margine "
           f"{g('currency_margin')}, profitto {g('currency_profit')}",
           f"modalita' di trading {g('trade_mode')} (4 = completo); stops level {g('trade_stops_level')} punti, "
           f"freeze level {g('trade_freeze_level')} punti; filling {g('filling_mode')}",
           f"swap long {g('swap_long')}, short {g('swap_short')}",
           f"spread attuale: {g('spread')} punti" + (f" = {spread_usd:.2f} $" if spread_usd is not None else "") +
           f" (variabile: {g('spread_float')})"]
    fix, sts = [], []
    if sym != "XAUUSD":
        sts.append(WARN)
        fix.append(f"il broker chiama l'oro '{sym}': nell'Executor imposta InpSymbolAlias={sym} e nel Brain "
                   f"\"symbol\": \"{sym}\"")
    if abs(float(g("trade_contract_size", 100)) - 100) > 1e-9:
        sts.append(WARN)
        fix.append("contratto diverso da 100 once: il Risk Manager usa tick value, ma i costi del laboratorio vanno "
                   "rivisti")
    if g("digits") not in (2, 3):
        sts.append(WARN)
    if g("digits") == 3:
        sts.append(WARN)
        fix.append("prezzi a 3 decimali: gli input in PUNTI dell'Executor (MaxSpread 50, slippage 30, distanza 50) "
                   "valgono 10 volte meno in dollari. Proposta: moltiplicarli per 10 prima della demo")
    if g("trade_mode") != 4:
        sts.append(WARN)
        fix.append("il simbolo non e' in modalita' di trading completa (potrebbe essere solo chiusura o mercato chiuso)")
    if float(g("volume_min", 0.01)) > 0.01 + 1e-12:
        sts.append(WARN)
        fix.append(f"lotto minimo {g('volume_min')} > 0,01: il lotto scelto da te deve rispettarlo (non lo cambio io)")
    st = worst(sts) if sts else PASS
    R.add(6, st, f"{sym}: {g('digits')} decimali, contratto {g('trade_contract_size')}, lotto min {g('volume_min')}",
          det, fix)


# =====================================================================================================================
# 2-4: install sources (with backup) and compile
def install_sources(R: Run, data: Path):
    pairs = list(MQL_FILES)
    for p in sorted((ROOT / "mql5" / "Include" / "XAI").glob("*.mqh")):
        pairs.append((f"mql5/Include/XAI/{p.name}", f"MQL5/Include/XAI/{p.name}"))
    vec = ROOT / "tests" / "xai_vectors"
    for p in sorted(vec.rglob("*")):
        if p.is_file() and p.suffix != ".py":
            rel = p.relative_to(vec).as_posix()
            pairs.append((f"tests/xai_vectors/{rel}", f"MQL5/Files/XAI/tests/{rel}"))
    for src_rel, dst_rel in pairs:
        src, dst = ROOT / src_rel, data / dst_rel
        if dst.exists() and sha(dst) != sha(src):
            b = R.out / "backup" / "terminale" / dst_rel
            b.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(dst, b)
            R.backups.append(dst_rel)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        R.installed.append(dst_rel)
    for src_rel, dst_rel in MQL_FILES:                       # old compiled files too
        ex5 = (data / dst_rel).with_suffix(".ex5")
        if ex5.exists():
            b = R.out / "backup" / "terminale" / Path(dst_rel).with_suffix(".ex5")
            b.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ex5, b)
            R.backups.append(str(Path(dst_rel).with_suffix(".ex5")))


def compile_one(R: Run, me: Path, data: Path, rel: str):
    src = data / rel
    log = R.out / "logs" / f"compilazione_{src.stem}.log"
    ex5 = src.with_suffix(".ex5")
    t0 = time.time()
    cmd = [str(me), f"/compile:{src}", f"/log:{log}", f"/include:{data / 'MQL5'}"]
    rc = subprocess.run(cmd, capture_output=True, timeout=600).returncode
    text = read_any(log) if log.exists() else ""
    log.write_text(text, encoding="utf-8")                  # UTF-8 copy for reading
    m = re.search(r"(\d+)\s+errors?,\s*(\d+)\s+warnings?", text)
    errs = [ln.strip() for ln in text.splitlines() if re.search(r"\berror\b", ln, re.I) and not re.search(r"\d+\s+errors?,", ln)]
    warns = [ln.strip() for ln in text.splitlines() if re.search(r"\bwarning\b", ln, re.I) and not re.search(r"\d+\s+warnings?", ln)]
    fresh = ex5.exists() and ex5.stat().st_mtime >= t0 - 2
    n_e, n_w = (int(m.group(1)), int(m.group(2))) if m else (None, None)
    return {"file": rel, "rc": rc, "errors": n_e, "warnings": n_w, "error_lines": errs, "warning_lines": warns,
            "ex5_fresh": fresh, "log": log.name, "found_result": bool(m)}


def check_compile(R: Run):
    if "terminal" not in R.info:
        for c in (2, 3, 4):
            R.add(c, NT, "terminale non collegato: compilazione non eseguita", [], [])
        return
    data = Path(R.info["terminal"].data_path)
    me = R.info["metaeditor"]
    install_sources(R, data)
    R.say(f"  sorgenti copiati nel terminale: {len(R.installed)} file; backup di {len(R.backups)} file gia' presenti")
    if not me.exists():
        for c in (2, 3, 4):
            R.add(c, NT, "MetaEditor non trovato: compilazione non eseguita", [],
                  ["indica il percorso di metaeditor64.exe con --metaeditor"])
        return
    res = {}
    for cid, (_, rel) in zip((2, 3), MQL_FILES):
        r = compile_one(R, me, data, rel)
        res[cid] = r
        R.compile_msgs.append(r)
        det = [f"comando: metaeditor64.exe /compile:{rel} /log /include:MQL5 (codice di uscita {r['rc']})",
               f"risultato letto dal log: {r['errors']} errori, {r['warnings']} warning" if r["found_result"]
               else "riga 'Result' NON trovata nel log di compilazione",
               f"file .ex5 nuovo creato: {'si' if r['ex5_fresh'] else 'NO'}", f"log: logs/{r['log']}"]
        if not r["found_result"]:
            st, fix = FAIL, ["il log non contiene il risultato: mandami logs/" + r["log"]]
        elif r["errors"]:
            st, fix = FAIL, ["errori di compilazione: mandami il log, li correggo io (nessuna correzione automatica)"]
        elif not r["ex5_fresh"]:
            st, fix = FAIL, ["0 errori ma nessun .ex5 nuovo: compila a mano con F7 in MetaEditor e mandami l'esito"]
        elif r["warnings"]:
            st, fix = WARN, ["compilato con warning: li valuto io uno per uno"]
        else:
            st, fix = PASS, []
        R.add(cid, st, f"{r['errors']} errori, {r['warnings']} warning, .ex5 {'creato' if r['ex5_fresh'] else 'NON creato'}",
              det, fix)
    lines, sts = [], []
    for cid, r in res.items():
        lines += [f"{Path(r['file']).name}: ERRORE {x}" for x in r["error_lines"]]
        lines += [f"{Path(r['file']).name}: WARNING {x}" for x in r["warning_lines"]]
        sts.append(FAIL if (r["errors"] or not r["found_result"]) else WARN if r["warnings"] else PASS)
    tot_e = sum((r["errors"] or 0) for r in res.values())
    tot_w = sum((r["warnings"] or 0) for r in res.values())
    R.add(4, worst(sts), f"totale {tot_e} errori e {tot_w} warning", lines or ["nessun messaggio di errore o warning"],
          ["nessun errore viene aggirato: ogni messaggio va corretto nel sorgente e ricompilato"] if lines else [])


# =====================================================================================================================
# 15: selftest (guided)
def check_15(R: Run):
    if "terminal" not in R.info or R.items.get(3, {}).get("status") in (FAIL, NT, None):
        R.add(15, NT, "autotest non eseguito: XAI_SelfTest non compilato", [], [])
        return
    data = Path(R.info["terminal"].data_path)
    res = data / "MQL5" / "Files" / "XAI" / "tests" / "selftest_result.txt"
    t0 = time.time()
    ok = R.guided("eseguire l'autotest XAI_SelfTest",
                  ["1. In MetaTrader 5 apri un grafico qualsiasi (va bene XAUUSD).",
                   "2. Finestra 'Navigatore' (Ctrl+N) -> Script -> XAI_SelfTest: trascinalo sul grafico.",
                   "3. Nella finestra che si apre premi OK senza cambiare nulla.",
                   "Lo script NON fa operazioni: confronta i calcoli MT5 con quelli Python."],
                  lambda: res.exists() and res.stat().st_mtime > t0 - 1, 900)
    if not ok:
        R.add(15, NT, "autotest non eseguito (passo saltato o tempo scaduto)", [],
              ["rilancia il kit e trascina XAI_SelfTest sul grafico quando richiesto"])
        return
    time.sleep(1)
    txt = read_any(res)
    shutil.copy2(res, R.out / "logs" / "selftest_result.txt")
    lines = [ln for ln in txt.splitlines() if ln.strip()]
    summary = lines[0] if lines else ""
    for ln in lines[1:]:
        m = re.match(r"(PASS|FAIL)\s+(\S+)\s*(.*)", ln)
        if m:
            R.selftest.append((m.group(2), m.group(1), m.group(3)))
    n_p = sum(1 for x in R.selftest if x[1] == "PASS")
    n_f = sum(1 for x in R.selftest if x[1] == "FAIL")
    m = re.search(r"(\d+) PASS, (\d+) FAIL", summary)
    det = [f"riepilogo dello script: {summary}", f"prove lette: {len(R.selftest)} ({n_p} PASS, {n_f} FAIL)",
           "elenco completo nell'appendice A e in logs/selftest_result.txt"]
    det += [f"FALLITA: {a} {c}" for a, b, c in R.selftest if b == "FAIL"]
    if not m or not R.selftest:
        st, fix = FAIL, ["file del risultato illeggibile: mandami logs/selftest_result.txt"]
    elif n_f:
        st, fix = FAIL, ["MT5 e Python danno risultati diversi: il modulo MQL5 coinvolto NON e' valido finche' non lo "
                         "correggo (mandami il rapporto)"]
    else:
        st, fix = PASS, []
    R.add(15, st, f"{n_p} PASS, {n_f} FAIL su {len(R.selftest)} prove", det, fix)


# =====================================================================================================================
# 7, 8, 9: time
def raw_h1_server_secs(R: Run):
    mt5 = R.mt5
    r = mt5.copy_rates_from_pos(R.sym, mt5.TIMEFRAME_H1, 0, 30000)
    if r is None or len(r) == 0:
        raise RuntimeError(f"nessuna barra H1: {mt5.last_error()}")
    return np.asarray(r["time"], dtype="int64")


def weekly_opens(secs, gap_h=30):
    s = np.sort(secs)
    return s[1:][np.diff(s) > gap_h * 3600]


def dst_transitions(rule, years):
    from xai.servertime import ServerClock  # noqa: PLC0415
    c = ServerClock(rule)
    out = []
    for y in years:
        hrs = pd.date_range(f"{y}-01-01", f"{y}-12-31 23:00", freq="h", tz="UTC")
        off = np.array([c.offset_at(t) for t in hrs[::1]])
        ch = np.nonzero(np.diff(off))[0]
        for k in ch:
            out.append((str(hrs[k + 1])[:16] + " UTC", f"GMT{off[k] / 3600:+.0f} -> GMT{off[k + 1] / 3600:+.0f}"))
    return out


def check_7(R: Run):
    from xai import servertime as ST  # noqa: PLC0415
    mt5 = R.mt5
    secs = raw_h1_server_secs(R)
    inf = ST.infer_rule(secs)
    R.info["infer"] = inf
    opens = weekly_opens(secs)
    rows = []
    for o in opens:
        wall = pd.Timestamp(int(o), unit="s")
        if wall.month in (3, 4, 10, 11):
            rows.append(f"settimana del {wall:%Y-%m-%d}: prima barra H1 alle {wall:%H:%M} ora server")
    tk = mt5.symbol_info_tick(R.sym)
    now = time.time()
    live = {}
    for rule in ("NY_CLOSE", "EU_DST"):
        live[rule] = ST.live_check(ST.ServerClock(rule), int(tk.time), now) if tk else {"status": "UNVERIFIABLE"}
    diff = (int(tk.time) - now) if tk else None
    measured = None
    if tk and any(v["status"] in ("OK", "MISMATCH") for v in live.values()):
        measured = int(round(diff / 1800.0) * 1800)
    R.info["live"] = live
    R.info["measured_offset"] = measured
    years = sorted({datetime.now().year - 1, datetime.now().year, datetime.now().year + 1})
    R.dst_tables = {r: dst_transitions(r, years) for r in ("NY_CLOSE", "EU_DST")}
    det = [f"storico H1 letto: {len(secs)} barre; riaperture settimanali trovate: {inf.get('weekly_opens', len(opens))}",
           f"ora server della riapertura: estate USA {inf.get('open_hour_us_summer')}, inverno USA "
           f"{inf.get('open_hour_us_winter')}, settimane in cui USA e UE hanno ora legale diversa "
           f"{inf.get('weeks_us_eu_differ')} (ora {inf.get('open_hour_split_weeks')})",
           f"regola dedotta dallo storico: {inf['rule']} - {inf.get('why', '')}",
           f"ultimo tick: ora server {pd.Timestamp(int(tk.time), unit='s') if tk else '-'}, "
           f"ora UTC del PC {datetime.fromtimestamp(now, timezone.utc):%Y-%m-%d %H:%M:%S}",
           "offset server-UTC misurato sul tick vivo: " +
           (f"GMT{measured / 3600:+.1f}" if measured is not None else "non misurabile (mercato chiuso o tick vecchio)"),
           f"verifica dal vivo regola NY_CLOSE: {live['NY_CLOSE']['status']}; regola EU_DST: {live['EU_DST']['status']}"]
    det += ["riaperture di marzo/aprile/ottobre/novembre (dove le regole si distinguono):"] + rows[-16:]
    fix = []
    rule = inf["rule"]
    lv = live["NY_CLOSE"]["status"]
    if rule == "NY_CLOSE" and lv in ("OK", "UNVERIFIABLE"):
        st = PASS if lv == "OK" else WARN
        if lv != "OK":
            fix.append("mercato chiuso durante la prova: la regola e' confermata dallo storico; il controllo sul tick "
                       "vivo va ripetuto a mercato aperto (lun-ven) rilanciando il kit")
    elif rule == "NY_CLOSE_OR_EU_DST" and lv == "OK":
        st = WARN
        fix.append("lo storico non contiene settimane di marzo/novembre: NY_CLOSE ed EU_DST non sono distinguibili "
                   "(aumenta 'Max barre nel grafico' e rilancia)")
    elif rule in ("EU_DST",) or (rule.startswith("FIXED")):
        st = WARN
        fix.append(f"il broker NON segue NY_CLOSE ma {rule}: va impostato server_time={rule if rule != 'FIXED' else 'FIXED:+' + str(measured)} "
                   "in Brain (config), build_memory.py e research_run.py (--server-time). Non lo cambio senza il "
                   "tuo via libera")
    elif lv == "MISMATCH" and live["EU_DST"]["status"] == "MISMATCH":
        st = FAIL
        fix.append("l'offset misurato non corrisponde a nessuna regola: controlla che l'orologio del VPS sia "
                   "sincronizzato (controllo 8)")
    else:
        st = WARN
        fix.append("regola non determinata con certezza: rilancia il kit a mercato aperto con piu' storico")
    R.add(7, st, f"regola dedotta {rule}; verifica sul tick vivo (NY_CLOSE) {lv}; offset misurato "
                 f"{'GMT%+.1f' % (measured / 3600) if measured is not None else 'n.d.'}", det, fix)


def http_time_skew():
    for url in ("https://www.microsoft.com", "https://www.google.com"):
        try:
            req = urllib.request.Request(url, method="HEAD")
            t0 = time.time()
            with urllib.request.urlopen(req, timeout=8) as r:
                t1 = time.time()
                d = parsedate_to_datetime(r.headers["Date"]).timestamp()
            return round((t0 + t1) / 2 - d, 1), url
        except Exception:  # noqa: BLE001
            continue
    return None, None


def check_8(R: Run):
    from xai.servertime import ServerClock  # noqa: PLC0415
    mt5 = R.mt5
    clock = ServerClock(R.info.get("rule_cfg", "NY_CLOSE"))
    samples = []
    for _ in range(20):
        tk = mt5.symbol_info_tick(R.sym)
        now = time.time()
        if tk:
            tick_utc = int(clock.to_utc([int(tk.time)])[0].timestamp()) + (int(tk.time_msc) % 1000) / 1000
            samples.append((now - tick_utc, tk.ask - tk.bid, int(tk.time_msc)))
        ti = mt5.terminal_info()
        if ti and not ti.connected:
            R.disconnects += 1
        time.sleep(1)
    skew, url = http_time_skew()
    local = datetime.now().astimezone()
    w32 = run_cmd(["w32tm", "/query", "/status"]) if os.name == "nt" else "(non Windows)"
    tz = run_cmd(["tzutil", "/g"]) if os.name == "nt" else str(local.tzinfo)
    (R.out / "logs" / "orologio_windows.txt").write_text(f"w32tm /query /status\n{w32}\n\ntzutil /g\n{tz}\n",
                                                          encoding="utf-8")
    ages = np.array([s[0] for s in samples]) if samples else np.array([])
    changes = len({s[2] for s in samples})
    det = [f"ora locale del VPS {local:%Y-%m-%d %H:%M:%S %Z} (fuso Windows: {tz}); UTC "
           f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M:%S}",
           f"scarto dell'orologio del PC rispetto a {url}: {skew} s" if skew is not None else
           "scarto dell'orologio del PC: non misurabile (nessun sito raggiungibile)",
           "sincronizzazione Windows (w32tm): " + " | ".join(w32.splitlines()[:6]),
           f"tick letti in 20 s: {len(samples)}, tick diversi {changes}; eta' del tick (UTC PC - ora tick convertita) "
           + (f"mediana {np.median(ages):.1f} s, massimo {ages.max():.1f} s" if len(ages) else "-"),
           "spread nei campioni: " + (f"mediana {np.median([s[1] for s in samples]):.2f} $, massimo "
                                      f"{max(s[1] for s in samples):.2f} $" if samples else "-")]
    fix, sts = [], []
    if skew is None:
        sts.append(WARN)
        fix.append("impossibile confrontare l'orologio del PC con un riferimento esterno: verifica w32tm")
    elif abs(skew) > 10:
        sts.append(FAIL)
        fix.append("orologio del VPS sbagliato di oltre 10 s: attiva la sincronizzazione automatica dell'ora di "
                   "Windows (Impostazioni -> Ora -> Sincronizza ora). Le decisioni scadono in base all'orologio")
    elif abs(skew) > 2:
        sts.append(WARN)
        fix.append("orologio del VPS sfasato di qualche secondo: sincronizzalo")
    else:
        sts.append(PASS)
    if len(ages) and np.median(ages) <= 10 and changes > 1:
        sts.append(PASS)
    elif len(ages) and np.median(ages) < -5:
        sts.append(FAIL)
        fix.append("tick 'nel futuro' rispetto al PC: regola oraria o orologio errati")
    else:
        sts.append(WARN)
        fix.append("tick fermi o vecchi (mercato chiuso?): ripeti a mercato aperto per misurare l'eta' dei tick")
    age_txt = f"{np.median(ages):.1f} s" if len(ages) else "n.d. (nessun tick)"
    R.add(8, worst(sts), f"scarto orologio PC {skew if skew is not None else 'n.d.'} s; eta' mediana tick {age_txt}",
          det, fix)


def configured_rule():
    for p in (ROOT / "config" / "service.json", ROOT / "config" / "service.example.json"):
        if p.exists():
            try:
                c = json.loads(p.read_text(encoding="utf-8"))
                return c.get("brain", {}).get("server_time", "NY_CLOSE"), p.name
            except Exception:  # noqa: BLE001
                pass
    return "NY_CLOSE", "predefinito"


def check_9(R: Run):
    from xai import brain as B, datafeed as D  # noqa: PLC0415
    from xai.servertime import ServerClock  # noqa: PLC0415
    rule, src = R.info["rule_cfg"], R.info["rule_src"]
    clock = ServerClock(rule)
    subs = []
    inf = R.info.get("infer", {}).get("rule", "AMBIGUOUS")
    compatible = (inf == rule or (inf == "NY_CLOSE_OR_EU_DST" and rule in ("NY_CLOSE", "EU_DST"))
                  or (inf == "FIXED" and rule.startswith("FIXED")))
    subs.append(("regola configurata = regola del broker dedotta dallo storico",
                 PASS if compatible and inf != "NY_CLOSE_OR_EU_DST" else WARN if compatible or inf == "AMBIGUOUS" else FAIL,
                 f"configurata {rule} ({src}); dedotta {inf}"))
    d1 = D.mt5_bars(R.sym, "D1", 400, clock)
    ny = d1.index.tz_convert("America/New_York")
    share = float(np.mean((ny.hour == 17) & (ny.minute == 0)))
    subs.append(("le barre giornaliere iniziano alle 17:00 di New York (chiusura NY) dopo la conversione",
                 PASS if share >= 0.9 else FAIL, f"{share:.0%} di {len(d1)} barre D1"))
    lab = D.mt5_bars(R.sym, "H1", 500, clock)
    src_b = B.MT5Source(R.sym, rule, R.args.terminal)
    brn = src_b.bars("H1", 500)
    same = len(lab) == len(brn) and bool((lab.index == brn.index).all())
    subs.append(("Brain e laboratorio/memoria leggono le stesse barre con gli stessi orari UTC",
                 PASS if same else FAIL, f"{len(lab)} barre H1 confrontate; build_memory.py e research_run.py usano "
                                         "la stessa funzione datafeed.mt5_bars"))
    q = None
    try:
        q = src_b.quote()
        subs.append(("controllo dell'orologio dentro il Brain (live_check a ogni quotazione)",
                     PASS if q["clock"]["status"] == "OK" else WARN, f"stato {q['clock']['status']}"))
    except RuntimeError as e:
        subs.append(("controllo dell'orologio dentro il Brain (live_check a ogni quotazione)", FAIL, str(e)))
    R.info["c9_subs"] = subs
    R.info["c9_clock"] = clock


def finish_9(R: Run):
    if "c9_subs" not in R.info:
        return
    subs = list(R.info["c9_subs"])
    es = R.info.get("exec_state")
    if es:
        off = int(es["server_time"]) - int(es["heartbeat_utc"])
        exp = R.info["c9_clock"].offset_at(pd.Timestamp(int(es["heartbeat_utc"]), unit="s", tz="UTC"))
        subs.append(("offset misurato dall'Executor MQL5 (TimeTradeServer - TimeGMT) = regola del Brain",
                     PASS if abs(off - exp) <= 120 else FAIL, f"Executor {off / 3600:+.2f} h, regola {exp / 3600:+.2f} h"))
    else:
        subs.append(("offset misurato dall'Executor MQL5 = regola del Brain", NT, "Executor non attivo durante il kit"))
    fix = []
    if any(s == FAIL for _, s, _ in subs):
        fix.append("Brain, memoria e laboratorio non userebbero l'ora giusta: va cambiata la regola server_time "
                   "(propongo il valore dopo aver visto il rapporto) e ripetuta la Fase 2 sui punti 7 e 9")
    R.add(9, None, f"regola {R.info['rule_cfg']}: " + ", ".join(f"{s}" for _, s, _ in subs),
          [f"{a}: {s} ({c})" for a, s, c in subs], fix, subs)


# =====================================================================================================================
# 10: history
HOL_CACHE = {}


def us_holidays(y):
    if y in HOL_CACHE:
        return HOL_CACHE[y]
    import datetime as dtm  # noqa: PLC0415

    def nth(month, wd, n):
        d = dtm.date(y, month, 1)
        d += dtm.timedelta(days=(wd - d.weekday()) % 7)
        return d + dtm.timedelta(weeks=n - 1)

    def last(month, wd):
        d = dtm.date(y, month + 1, 1) - dtm.timedelta(days=1)
        return d - dtm.timedelta(days=(d.weekday() - wd) % 7)
    a, b = y % 19, y // 100
    c = y % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    L = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * L) // 451
    mo, dy = (h + L - 7 * m + 114) // 31, (h + L - 7 * m + 114) % 31 + 1
    easter = dtm.date(y, mo, dy)
    s = {dtm.date(y, 1, 1), dtm.date(y, 12, 25), dtm.date(y, 12, 24), dtm.date(y, 12, 31), dtm.date(y, 7, 4),
         dtm.date(y, 6, 19), easter - dtm.timedelta(days=2), easter + dtm.timedelta(days=1), nth(1, 0, 3),
         nth(2, 0, 3), last(5, 0), nth(9, 0, 1), nth(11, 3, 4), nth(11, 3, 4) + dtm.timedelta(days=1),
         dtm.date(y, 12, 26)}
    HOL_CACHE[y] = s
    return s


def quality(df: pd.DataFrame, tf: str, point: float) -> dict:
    n = len(df)
    q = {"tf": tf, "bars": n, "first": str(df.index[0])[:16], "last": str(df.index[-1])[:16],
         "years": round((df.index[-1] - df.index[0]).days / 365.25, 2)}
    q["duplicates"] = int(df.index.duplicated().sum())
    q["non_monotonic"] = int((np.diff(df["time_server"].to_numpy()) <= 0).sum())
    o, h, lo, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    bad = (h < np.maximum(o, c) - 1e-9) | (lo > np.minimum(o, c) + 1e-9) | (h < lo) | (c <= 0) | (lo <= 0)
    q["ohlc_invalid"] = int(bad.sum())
    q["flat_bars_pct"] = round(100 * float(np.mean(h == lo)), 3)
    r = np.abs(np.diff(np.log(c)))
    med = pd.Series(r).rolling(500, min_periods=100).median().shift(1).to_numpy()
    spike = r > 15 * np.where(np.isfinite(med) & (med > 0), med, np.inf)
    idx = np.nonzero(spike)[0]
    q["spikes"] = int(spike.sum())
    q["spike_list"] = [f"{df.index[k + 1]:%Y-%m-%d %H:%M} UTC {100 * r[k]:.2f}%" for k in idx[np.argsort(-r[idx])][:5]]
    sp = df["spread"].to_numpy(float) if "spread" in df else np.array([])
    if len(sp):
        q["spread_usd"] = {"mediana": round(float(np.median(sp)) * point, 3), "p95": round(float(np.percentile(sp, 95)) * point, 3),
                           "p99": round(float(np.percentile(sp, 99)) * point, 3), "max": round(float(sp.max()) * point, 2),
                           "zero_pct": round(100 * float(np.mean(sp == 0)), 2)}
    q["zero_volume_pct"] = round(100 * float(np.mean(df["tick_volume"].to_numpy() == 0)), 3)
    if TF_MIN[tf] <= 240:
        step = pd.Timedelta(minutes=TF_MIN[tf])
        t = df.index
        dt_ = t[1:] - t[:-1]
        gi = np.nonzero(dt_ > step)[0]
        normal = hol = short = 0
        abn = []
        for k in gi:
            s, e = (t[k] + step).tz_convert("America/New_York"), t[k + 1].tz_convert("America/New_York")
            dur = (e - s).total_seconds() / 3600
            if dur < 0.5:                                    # a few minutes without ticks: not a data hole
                short += 1
                continue
            ws, we = s.weekday(), e.weekday()
            weekend = dur <= 60 and ((ws == 4 and s.hour >= 15) or ws == 5 or (ws == 6 and s.hour < 18)) and \
                (we == 6 or (we == 0 and e.hour < 6))
            daily = dur <= 2.6 and 15 <= s.hour <= 18
            if weekend or daily:
                normal += 1
                continue
            days = pd.date_range(s.normalize(), e.normalize(), freq="D")
            if any(d.date() in us_holidays(d.year) for d in days) and dur <= 80:
                hol += 1
                continue
            abn.append((dur, f"{t[k] + step:%Y-%m-%d %H:%M} -> {t[k + 1]:%Y-%m-%d %H:%M} UTC ({dur:.1f} h)"))
        q["gaps_expected"] = normal
        q["gaps_short"] = short
        q["gaps_holiday"] = hol
        q["gaps_abnormal"] = len(abn)
        q["gaps_abnormal_pct"] = round(100 * len(abn) / max(n, 1), 3)
        q["gap_list"] = [x for _, x in sorted(abn, reverse=True)[:10]]
    return q


def h1_vs_m15(m15: pd.DataFrame, h1: pd.DataFrame, point: float):
    k = (m15["time_server"] // 3600) * 3600
    g = m15.groupby(k.to_numpy()).agg(high=("high", "max"), low=("low", "min"), close=("close", "last"))
    h = h1.set_index("time_server")[["high", "low", "close"]]
    j = g.join(h, how="inner", rsuffix="_h1")
    if not len(j):
        return None, 0
    ok = ((j.high - j.high_h1).abs() <= 2 * point) & ((j.low - j.low_h1).abs() <= 2 * point) & \
         ((j.close - j.close_h1).abs() <= 2 * point)
    return float(ok.mean()), len(j)


def check_10(R: Run):
    from xai import datafeed as D  # noqa: PLC0415
    from xai.servertime import ServerClock  # noqa: PLC0415
    clock = ServerClock(R.info["rule_cfg"])
    point = float(getattr(R.info.get("symbol_info"), "point", 0.01))
    maxbars = getattr(R.info.get("terminal"), "maxbars", 0)
    ddir = R.out / "dati"
    ddir.mkdir(exist_ok=True)
    frames = {}
    for tf in TF_MIN:
        R.say(f"  storico {tf}...")
        try:
            df = D.mt5_bars_max(R.sym, tf, clock, TF_LIMIT[tf])
        except RuntimeError as e:
            R.history[tf] = {"tf": tf, "error": str(e)}
            continue
        frames[tf] = df
        R.history[tf] = quality(df, tf, point)
        R.history[tf]["limit_hit"] = bool(maxbars and len(df) >= maxbars - 2)
        if tf in ("M15", "H1", "H4", "D1") and not R.args.no_data:
            p = ddir / f"{R.sym}_{tf}.csv.gz"
            out = df.copy()
            out.insert(0, "utc", out.index.strftime("%Y-%m-%d %H:%M:%S"))
            with gzip.open(p, "wt", encoding="utf-8", newline="") as f:
                out.to_csv(f, index=False)
    ai = R.info.get("account")
    (ddir / "LEGGIMI.txt").write_text(
        f"Storico {R.sym} esportato dal kit Fase 2 il {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC.\n"
        f"Fonte: BROKER_MT5, societa' {getattr(ai, 'company', '?')}, server {getattr(ai, 'server', '?')}.\n"
        f"Colonna utc = ora server convertita con la regola {clock.rule}; time_server = ora originale del server.\n"
        "Barre chiuse soltanto (la barra in formazione e' esclusa). Non mescolare con dati COMEX.\n", encoding="utf-8")
    cons = None
    if "M15" in frames and "H1" in frames:
        cons = h1_vs_m15(frames["M15"], frames["H1"], point)
    R.info["h1_m15"] = cons
    det, fix, sts = [], [], []
    det.append(f"impostazione del terminale 'Max barre nel grafico': {maxbars}")
    for tf, q in R.history.items():
        if "error" in q:
            det.append(f"{tf}: ERRORE {q['error']}")
            continue
        s = (f"{tf}: {q['bars']} barre, {q['first']} -> {q['last']} ({q['years']} anni); duplicati {q['duplicates']}, "
             f"OHLC incoerenti {q['ohlc_invalid']}, buchi anomali {q.get('gaps_abnormal', '-')} "
             f"({q.get('gaps_abnormal_pct', '-')}%), festivita' {q.get('gaps_holiday', '-')}, picchi {q['spikes']}")
        if "spread_usd" in q:
            s += f"; spread mediano {q['spread_usd']['mediana']} $, p95 {q['spread_usd']['p95']} $, max {q['spread_usd']['max']} $"
        if q["limit_hit"]:
            s += " [LIMITE 'Max barre' RAGGIUNTO]"
        det.append(s)
    if cons and cons[0] is not None:
        det.append(f"coerenza H1 del broker con le M15 aggregate: {cons[0]:.1%} di {cons[1]} ore identiche (+-2 punti)")
    for tf in ("M15", "H1"):
        q = R.history.get(tf, {})
        if "error" in q or not q:
            sts.append(FAIL)
            fix.append(f"nessuno storico {tf}: apri un grafico {R.sym} {tf}, scorri indietro per scaricare lo storico e "
                       "rilancia")
            continue
        if q["duplicates"] or q["non_monotonic"] or q["ohlc_invalid"] > 0.001 * q["bars"]:
            sts.append(FAIL)
            fix.append(f"{tf}: barre duplicate o incoerenti: dati da non usare finche' non chiarito")
        need = 2 if tf == "M15" else 3
        if q["years"] < need:
            sts.append(WARN)
            fix.append(f"{tf}: solo {q['years']} anni (servono almeno {need}): aumenta 'Max barre nel grafico' a "
                       "Illimitato (Strumenti -> Opzioni -> Grafici), riavvia MT5, apri il grafico e rilancia")
        if q.get("gaps_abnormal_pct", 0) > 0.5:
            sts.append(WARN)
            fix.append(f"{tf}: molti buchi anomali ({q['gaps_abnormal_pct']}%): elenco nell'appendice")
        if q["limit_hit"]:
            sts.append(WARN)
        sts.append(PASS)
    if cons and cons[0] is not None and cons[0] < 0.98:
        sts.append(WARN)
        fix.append("le barre H1 non coincidono con le M15 aggregate: possibile storico ricostruito diversamente")
    summ = ", ".join(f"{tf} {R.history[tf].get('years', '?')} anni" for tf in ("M15", "H1", "D1") if tf in R.history)
    R.add(10, worst(sts), summ, det, fix)


# =====================================================================================================================
# 11-14: Executor
def common_dir(R: Run) -> Path:
    return Path(R.info["terminal"].commondata_path) / "Files" / "XAI"


def read_json(p: Path):
    try:
        return json.loads(p.read_text(encoding="utf-8-sig"))
    except Exception:  # noqa: BLE001
        return None


def exec_state(R: Run):
    return read_json(common_dir(R) / "exec_state.json")


def hb_age(es):
    return time.time() - int(es.get("heartbeat_utc", 0)) if es else None


def make_dec(R: Run, n, created=None, ttl=60, symbol=None, entry=None):
    from xai import protocol as P  # noqa: PLC0415
    tk = R.mt5.symbol_info_tick(R.sym)
    dg = int(getattr(R.info.get("symbol_info"), "digits", 2))
    e = float(entry if entry is not None else tk.ask)
    c = int(created if created is not None else time.time())
    return P.make_decision(decision_id=f"F2T{R.stamp[-6:]}{n:02d}", created_at=c, expires_at=c + ttl,
                           symbol=symbol or R.sym, direction="BUY", setup="FASE2_TEST", digits=dg, entry=e,
                           sl=e - 8.0, tp=e + 16.0, score=0, quality="VALID")


def wait_result(R: Run, did, t_wait=10.0):
    p = common_dir(R) / "result.json"
    t0 = time.time()
    while time.time() - t0 < t_wait:
        r = read_json(p) if p.exists() else None
        if r and r.get("decision_id") == did:
            return r, time.time() - t0
        time.sleep(0.2)
    return None, None


def safety_ok(R: Run, es):
    why = []
    if not R.info.get("is_demo"):
        why.append("il conto non e' DEMO")
    ti = R.mt5.terminal_info()
    if ti.trade_allowed:
        why.append("il pulsante Algo Trading del terminale e' ACCESO")
    if not es:
        why.append("exec_state.json dell'Executor non leggibile")
    else:
        if "enable_trading" not in es:
            why.append("l'Executor in esecuzione e' una versione vecchia (manca enable_trading): ricompila e rimetti l'EA")
        elif int(es["enable_trading"]) != 0:
            why.append("l'Executor ha InpEnableTrading=true: rimettilo con InpEnableTrading=false")
        if int(es.get("is_real", 1)) != 0:
            why.append("l'Executor dichiara conto REALE")
    return why


def check_executor(R: Run):
    from xai import brain as B, protocol as P  # noqa: PLC0415
    if "terminal" not in R.info or not R.sym:
        for c in (11, 12, 13, 14):
            R.add(c, NT, "terminale o simbolo non disponibili", [], [])
        return
    cd = common_dir(R)
    sub12, sub13, sub14 = [], [], []
    # ---- 12a: Python atomic write/read in Common, concurrent reader never sees a partial file
    cd.mkdir(parents=True, exist_ok=True)
    tp = cd / "fase2_atomic_test.json"
    bad = [0]
    stop = [False]

    def reader():
        while not stop[0]:
            if tp.exists():
                try:
                    code, _ = P.parse(tp.read_text())
                    if code != P.OK:
                        bad[0] += 1
                except (PermissionError, FileNotFoundError, OSError):
                    pass
    th = threading.Thread(target=reader, daemon=True)
    th.start()
    for k in range(300):
        P.write_atomic(tp, P.to_json(make_dec(R, 90, created=int(time.time()) + k)))
    stop[0] = True
    th.join(5)
    leftover = list(cd.glob("fase2_atomic_test.json.tmp"))
    tp.unlink(missing_ok=True)
    sub12.append(("scrittura atomica Python nella cartella Common (300 scritture con lettore in parallelo)",
                  PASS if bad[0] == 0 and not leftover else FAIL,
                  f"letture parziali {bad[0]}, file temporanei rimasti {len(leftover)}; cartella {cd}"))
    # ---- backup of existing decision/result
    for name in ("decision.json", "result.json"):
        if (cd / name).exists():
            (R.out / "backup" / "common").mkdir(parents=True, exist_ok=True)
            shutil.copy2(cd / name, R.out / "backup" / "common" / name)
    # ---- 11: executor heartbeat (guided)
    es = exec_state(R)
    if not (es and hb_age(es) is not None and hb_age(es) <= 5):
        es = R.guided("avviare l'Executor in modalita' SOLO VERIFICA (nessuna operazione possibile)",
                      [f"1. Apri un grafico {R.sym} (timeframe M15).",
                       "2. Controlla che il pulsante 'Algo Trading' nella barra in alto sia SPENTO (non verde).",
                       "3. Navigatore -> Expert Advisors -> XAI_Executor: trascinalo sul grafico.",
                       "4. Scheda 'Comune': lascia DISATTIVATO 'Consenti trading algoritmico'.",
                       "5. Scheda 'Input': InpEnableTrading = false. Non cambiare nient'altro (lotto e protezioni "
                       "restano i tuoi). Premi OK.",
                       "L'EA si limitera' a scrivere il suo stato (heartbeat) nella cartella Common."],
                      lambda: (lambda s: s if s and hb_age(s) is not None and hb_age(s) <= 5 else None)(exec_state(R)),
                      900, R.sim_exec.start if R.sim_exec else None)
    if not es:
        for c, s in ((11, "Executor non avviato (passo saltato o tempo scaduto)"),):
            R.add(c, NT, s, [], ["rilancia il kit e avvia l'Executor quando richiesto"])
        R.add(12, None, "solo la parte Python e' stata provata", [a + f": {s} ({c})" for a, s, c in sub12] +
              ["lettura/scrittura con l'Executor: NOT TESTED"], [], sub12 + [("scambio file con l'Executor", NT, "")])
        R.add(13, NT, "Executor non avviato", [], [])
        R.add(14, NT, "Executor non avviato", [], [])
        return
    R.info["exec_state"] = es
    # heartbeat sampling
    beats = []
    for _ in range(12):
        s = exec_state(R)
        if s:
            beats.append(int(s["heartbeat_utc"]))
        time.sleep(1)
    ub = sorted(set(beats))
    step = float(np.median(np.diff(ub))) if len(ub) > 2 else None
    cfg = B.BrainConfig()
    age = hb_age(exec_state(R))
    sub11 = [("heartbeat dell'Executor presente e aggiornato", PASS if age is not None and age <= 5 else FAIL,
              f"eta' {age:.1f} s" if age is not None else "assente"),
             ("frequenza del heartbeat (atteso 1 s, timer dell'EA)",
              PASS if step is not None and step <= 2 else FAIL if step is None else WARN, f"passo mediano {step} s"),
             ("il Brain vede l'Executor collegato (regola del Brain: heartbeat <= %d s)" % cfg.heartbeat_max_s,
              PASS if age is not None and age <= cfg.heartbeat_max_s else FAIL, "")]
    es = exec_state(R)
    sub11.append(("Executor in modalita' sicura: conto non reale, InpEnableTrading=false",
                  PASS if es.get("is_real") == 0 and es.get("enable_trading") == 0 else FAIL,
                  f"is_real={es.get('is_real')}, enable_trading={es.get('enable_trading', 'ASSENTE')}, "
                  f"AutoTrading terminale={es.get('terminal_trade_allowed', '?')}, trading consentito all'EA="
                  f"{es.get('ea_trade_allowed', '?')}"))
    sub11.append(("dati dell'Executor (sola lettura, nessuna modifica)", PASS,
                  f"versione {es.get('ea_version')}, stato {es.get('status')}, ultimo veto '{es.get('last_veto')}', "
                  f"kill switch {es.get('kill_switch')}, lotto effettivo {es.get('eff_fixed_lot')} "
                  f"({es.get('eff_lot_mode')}), tetto {es.get('max_lot_cap')}"))
    cal = read_json(cd / "calendar.json") if (cd / "calendar.json").exists() else None
    sub12.append(("lettura dei file scritti dall'Executor (exec_state.json, calendar.json)",
                  PASS if es and (cal is not None or not (cd / "calendar.json").exists()) else FAIL,
                  f"exec_state con {len(es)} campi; calendar.json {'letto' if cal is not None else 'assente (calendario MT5 non disponibile o non ancora scritto)'}"))
    # ---- decision tests (only with every safety condition true)
    why = safety_ok(R, es)
    if why:
        msg = "prove con le decisioni NON eseguite per sicurezza: " + "; ".join(why)
        R.say("  " + msg)
        sub12.append(("decisione Python -> Executor -> risultato", NT, msg))
        sub13 += [(x, NT, msg) for x in ("decisione duplicata", "decisione scaduta", "decisione dal futuro",
                                         "durata eccessiva", "simbolo sbagliato", "file parziale", "firma alterata")]
    else:
        dec_tests(R, sub12, sub13)
    sub13.insert(0, ("heartbeat ogni secondo", PASS if step is not None and step <= 2 else FAIL, f"passo {step} s"))
    # ---- 14: reconnection
    reconnect_tests(R, sub13, sub14, cfg)
    cleanup_common(R)
    R.add(11, None, f"Executor {es.get('ea_version')} collegato, heartbeat ogni {step} s",
          [f"{a}: {s} ({c})" for a, s, c in sub11], [], sub11)
    R.add(12, None, "scambio di file nella cartella Common", [f"{a}: {s} ({c})" for a, s, c in sub12], [], sub12)
    R.add(13, None, "heartbeat, timeout, duplicati, scaduti", [f"{a}: {s} ({c})" for a, s, c in sub13], [], sub13)
    R.add(14, None, "riconnessione", [f"{a}: {s} ({c})" for a, s, c in sub14],
          ["l'interruzione della rete verso il broker va provata nella Fase 9 (staccare la rete su un VPS chiude "
           "anche il desktop remoto)"], sub14)


def put_decision(R: Run, d):
    from xai import protocol as P  # noqa: PLC0415
    P.write_atomic(common_dir(R) / "decision.json", P.to_json(d))


def dec_tests(R: Run, sub12, sub13):
    from xai import protocol as P  # noqa: PLC0415
    cd = common_dir(R)
    # T1 valid -> must be refused with TRADING_DISABLED_INPUT
    d1 = make_dec(R, 1)
    put_decision(R, d1)
    r, lat = wait_result(R, d1["decision_id"])
    code = r.get("code") if r else None
    R.decision_tests.append(("valida (strategia FASE2_TEST)", d1["decision_id"], "TRADING_DISABLED_INPUT", code, lat))
    if code == "PRICE_TOO_FAR":                                  # market moved between tick and read: retry once
        d1 = make_dec(R, 11)
        put_decision(R, d1)
        r, lat = wait_result(R, d1["decision_id"])
        code = r.get("code") if r else None
    st = PASS if code == "TRADING_DISABLED_INPUT" else FAIL
    sub12.append(("decisione Python -> Executor -> risultato (andata e ritorno)", st,
                  f"risposta {code} in {lat:.1f} s" if lat else "nessuna risposta in 10 s"))
    if code not in (None, "TRADING_DISABLED_INPUT"):
        sub12.append(("l'Executor rifiuta per InpEnableTrading=false PRIMA di ogni altro controllo", FAIL,
                      f"codice {code}: va capito prima di qualsiasi demo"))
    R.info["t1"] = d1
    # T2 duplicate: same file again -> no new result
    p = cd / "result.json"
    m0 = p.stat().st_mtime if p.exists() else 0
    put_decision(R, d1)
    time.sleep(6)
    r2 = read_json(p)
    same = (p.stat().st_mtime if p.exists() else 0) == m0 and r2 and r2.get("decision_id") == d1["decision_id"]
    sub13.append(("decisione duplicata (stesso id riscritto) ignorata", PASS if same else FAIL,
                  "nessun nuovo risultato in 6 s" if same else "l'Executor ha risposto di nuovo"))
    R.decision_tests.append(("duplicata", d1["decision_id"], "(ignorata)", "(ignorata)" if same else "RISPOSTA", None))
    now = int(time.time())
    cases = [("decisione scaduta", make_dec(R, 3, created=now - 300, ttl=120), "EXPIRED"),
             ("decisione dal futuro", make_dec(R, 4, created=now + 120), "CREATED_IN_FUTURE"),
             ("durata eccessiva (1 ora)", make_dec(R, 5, ttl=3600), "TTL_TOO_LONG"),
             ("simbolo sbagliato (EURUSD)", make_dec(R, 6, symbol="EURUSD"), "SYMBOL_MISMATCH")]
    for name, d, exp in cases:
        put_decision(R, d)
        r, lat = wait_result(R, d["decision_id"])
        got = r.get("code") if r else None
        R.decision_tests.append((name, d["decision_id"], exp, got, lat))
        sub13.append((name, PASS if got == exp else FAIL, f"atteso {exp}, ricevuto {got}"))
    # partial file (written NOT atomically, truncated) -> ignored, no result
    m0 = p.stat().st_mtime if p.exists() else 0
    (cd / "decision.json").write_text(P.to_json(make_dec(R, 7))[:60], encoding="ascii")
    time.sleep(4)
    ok = (p.stat().st_mtime if p.exists() else 0) == m0
    sub13.append(("file parziale (troncato) ignorato senza risposta", PASS if ok else FAIL, ""))
    R.decision_tests.append(("file parziale", "-", "(ignorato)", "(ignorato)" if ok else "RISPOSTA", None))
    # tampered hash -> last_veto HASH_MISMATCH, no result
    d8 = make_dec(R, 8)
    d8["sl"] = round(d8["sl"] - 1.0, 2)
    m0 = p.stat().st_mtime if p.exists() else 0
    put_decision(R, d8)
    seen = False
    for _ in range(16):
        s = exec_state(R)
        if s and "HASH_MISMATCH" in str(s.get("last_veto", "")):
            seen = True
            break
        time.sleep(0.5)
    no_res = (p.stat().st_mtime if p.exists() else 0) == m0
    sub13.append(("decisione alterata (hash sbagliato) rifiutata", PASS if seen and no_res else FAIL,
                  f"veto HASH_MISMATCH {'visto' if seen else 'NON visto'}, nessun risultato={no_res}"))
    R.decision_tests.append(("firma alterata", d8["decision_id"], "veto HASH_MISMATCH",
                             "veto HASH_MISMATCH" if seen else "-", None))


def reconnect_tests(R: Run, sub13, sub14, cfg):
    mt5 = R.mt5
    # Python <-> terminal
    mt5.shutdown()
    time.sleep(2)
    ok = mt5.initialize(R.args.terminal) if R.args.terminal else mt5.initialize()
    tk = mt5.symbol_info_tick(R.sym) if ok else None
    r = mt5.copy_rates_from_pos(R.sym, mt5.TIMEFRAME_M15, 1, 10) if ok else None
    sub14.append(("Python: chiusura e riapertura della connessione al terminale", PASS if ok and tk and r is not None and len(r) else FAIL,
                  "dati letti di nuovo dopo la riconnessione" if ok else f"errore {mt5.last_error()}"))
    # Executor stop / restart (guided)
    es0 = exec_state(R)
    stopped = R.guided("fermare l'Executor (prova di interruzione)",
                       ["Togli XAI_Executor dal grafico: tasto destro sul grafico -> Lista Expert -> seleziona "
                        "XAI_Executor -> Rimuovi (oppure chiudi il grafico).",
                        "Poi NON fare nulla: il kit aspetta circa 35 secondi."],
                       lambda: (lambda s: s if s and hb_age(s) is not None and hb_age(s) > 4 else None)(exec_state(R)),
                       600, R.sim_exec.stop if R.sim_exec else None)
    if not stopped:
        sub13.append(("timeout del heartbeat visto dal Brain", NT, "passo saltato"))
        sub14.append(("Executor fermato e riavviato", NT, "passo saltato"))
        return
    t_stop = time.time()
    while time.time() - t_stop < cfg.heartbeat_max_s + 3:
        time.sleep(1)
    age = hb_age(exec_state(R))
    sub13.append(("timeout: senza heartbeat il Brain dichiara l'Executor scollegato (> %d s)" % cfg.heartbeat_max_s,
                  PASS if age is not None and age > cfg.heartbeat_max_s else FAIL, f"eta' heartbeat {age:.0f} s"))
    t_back = time.time()
    back = R.guided("rimettere l'Executor (stessi input: InpEnableTrading = false)",
                    [f"Trascina di nuovo XAI_Executor sul grafico {R.sym}: 'Consenti trading algoritmico' disattivato, "
                     "InpEnableTrading = false, il resto invariato. Premi OK."],
                    lambda: (lambda s: s if s and int(s.get("heartbeat_utc", 0)) > t_back and hb_age(s) <= 5 else None)(exec_state(R)),
                    600, R.sim_exec.start if R.sim_exec else None)
    if not back:
        sub14.append(("Executor riavviato", NT, "passo saltato o tempo scaduto"))
        return
    sub14.append(("Executor riavviato: heartbeat ripreso", PASS, f"dopo {time.time() - t_back:.0f} s"))
    t1 = R.info.get("t1")
    if t1:
        kept = t1["decision_id"] in str(back.get("executed", ""))
        sub14.append(("stato ricaricato dopo il riavvio (decisioni gia' trattate ricordate)", PASS if kept else FAIL,
                      f"id {t1['decision_id']} {'presente' if kept else 'ASSENTE'} nell'elenco"))
        if not safety_ok(R, back):
            p = common_dir(R) / "result.json"
            m0 = p.stat().st_mtime if p.exists() else 0
            put_decision(R, t1)
            time.sleep(6)
            ok = (p.stat().st_mtime if p.exists() else 0) == m0
            sub14.append(("dopo il riavvio la stessa decisione non viene ritrattata (nessun ordine doppio)",
                          PASS if ok else FAIL, ""))
        else:
            sub14.append(("decisione ripetuta dopo il riavvio", NT, "condizioni di sicurezza non piu' vere: "
                          + "; ".join(safety_ok(R, back))))
    R.info["exec_state"] = exec_state(R)


def cleanup_common(R: Run):
    cd = common_dir(R)
    b = R.out / "backup" / "common"
    for name in ("decision.json", "result.json"):
        if (b / name).exists():
            shutil.copy2(b / name, cd / name)
        elif (cd / name).exists() and name == "decision.json":
            (cd / name).unlink()
        elif (cd / name).exists():
            d = read_json(cd / name) or {}
            if str(d.get("decision_id", "")).startswith("F2T"):
                (cd / name).unlink()


# =====================================================================================================================
def collect_logs(R: Run):
    if "terminal" not in R.info:
        return
    ti = R.info["terminal"]
    data = Path(ti.data_path)
    lg = R.out / "logs"
    days = {datetime.now().strftime("%Y%m%d"), datetime.fromtimestamp(R.t0).strftime("%Y%m%d")}
    for d in sorted(days):
        p = data / "MQL5" / "Logs" / f"{d}.log"
        if p.exists():
            lines = [ln for ln in read_any(p).splitlines() if "XAI" in ln]
            (lg / f"mt5_esperti_{d}_XAI.log").write_text(R.mask("\n".join(lines)), encoding="utf-8")
        p = data / "Logs" / f"{d}.log"
        if p.exists():
            (lg / f"mt5_giornale_{d}.log").write_text(R.mask(read_any(p)), encoding="utf-8")
    cd = common_dir(R)
    for name in ("exec_state.json", "calendar.json", "XAI_events.csv", "XAI_rejected.csv"):
        p = cd / name
        if p.exists():
            t = read_any(p)
            if name.endswith(".csv"):
                t = "\n".join(t.splitlines()[-300:])
            (lg / f"common_{name}").write_text(R.mask(t), encoding="utf-8")


def verdict(R: Run):
    sts = {k: v["status"] for k, v in R.items.items()}
    for k in TITLES:
        sts.setdefault(k, NT)
    blocks = [k for k, s in sts.items() if s in (FAIL, NT)]
    warns = [k for k, s in sts.items() if s == WARN]
    if R.args.simulate:
        return "NON VALIDO (SIMULAZIONE)", "Rapporto prodotto con dati e terminale simulati: serve solo a provare il kit.", blocks, warns
    if blocks:
        return ("NON PRONTO PER LA FASE 3",
                "Ci sono controlli FALLITI o NON ESEGUITI: vanno risolti e ripetuti prima di passare alla Fase 3.",
                blocks, warns)
    if warns:
        return ("PRONTO CON RISERVE",
                "Nessun controllo fallito o saltato; ci sono avvisi che devo esaminare prima di proporti la Fase 3.",
                blocks, warns)
    return ("TECNICAMENTE PRONTO PER LA FASE 3",
            "Tutti i 15 controlli sono PASS. Il passaggio resta subordinato alla tua approvazione esplicita.", blocks, warns)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Kit Fase 2 - verifica tecnica MT5 (nessun ordine)")
    ap.add_argument("--terminal", help="percorso di terminal64.exe se ci sono piu' terminali")
    ap.add_argument("--metaeditor", help="percorso di metaeditor64.exe")
    ap.add_argument("--symbol", help="nome del simbolo dell'oro (predefinito: XAUUSD o il primo XAU*USD)")
    ap.add_argument("--out", help="cartella dei risultati")
    ap.add_argument("--no-data", action="store_true", help="non esportare lo storico in CSV")
    ap.add_argument("--solo-dati", action="store_true",
                    help="solo esportazione dello storico (niente compilazione, niente Executor, nessun passo a mano)")
    ap.add_argument("--simulate", action="store_true", help="SOLO per provare il kit senza MT5 (rapporto NON valido)")
    args = ap.parse_args(argv)
    R = Run(args)
    R.say(f"AI TRADING STATION XAUUSD - kit FASE 2 v{KIT_VERSION} - {datetime.now():%Y-%m-%d %H:%M:%S}")
    R.say("Nessun ordine verra' inviato. Nessuna posizione verra' toccata. Il lotto e le protezioni non vengono modificati.")
    if args.simulate:
        R.say("*** SIMULAZIONE: terminale finto, il rapporto NON vale come prova ***")
    R.info["rule_cfg"], R.info["rule_src"] = configured_rule()
    try:
        err = connect(R)
    except ImportError as e:
        err = f"pacchetto MetaTrader5 non installato ({e})"
        R.mt5 = type("X", (), {"__version__": "assente"})
    R.say("\n[1] Installazione"); ok = R.guard(1, check_1, R, err)
    if ok:
        R.say("\n[5] Conto"); R.guard(5, check_5, R)
        R.say("\n[6] Simbolo"); R.guard(6, check_6, R)
        if not args.solo_dati:
            R.say("\n[2-4] Copia dei sorgenti (con backup) e compilazione"); R.guard(2, check_compile, R)
            R.say("\n[15] Autotest MT5"); R.guard(15, check_15, R)
        if R.sym and args.solo_dati:
            R.say("\n[7] Ora del server"); R.guard(7, check_7, R)
            R.say("\n[10] Storico (alcuni minuti)"); R.guard(10, check_10, R)
        elif R.sym:
            R.say("\n[7] Ora del server"); R.guard(7, check_7, R)
            R.say("\n[8] Tick e orologi"); R.guard(8, check_8, R)
            R.say("\n[9] Regola oraria del sistema"); R.guard(9, check_9, R)
            R.say("\n[11-14] Executor"); R.guard(11, check_executor, R)
            R.guard(9, finish_9, R)
            R.say("\n[10] Storico (puo' richiedere alcuni minuti; non serve la tua presenza)"); R.guard(10, check_10, R)
        collect_logs_safe(R)
        try:
            R.mt5.shutdown()
        except Exception:  # noqa: BLE001
            pass
    for k in TITLES:
        if k not in R.items:
            R.add(k, NT, "non eseguito in modalita' solo dati" if args.solo_dati else
                  "non eseguito (prerequisiti mancanti: vedi i controlli precedenti)", [], [])
    v = verdict(R)
    R.say("\n" + "#" * 78)
    R.say(f"VERDETTO: {v[0]}")
    R.say(v[1])
    for k in sorted(R.items):
        R.say(f"  {k:>2}. [{R.items[k]['status']:<10}] {TITLES[k]}")
    R.say("#" * 78)
    res = {"kit_version": KIT_VERSION, "simulate": args.simulate, "created_local": datetime.now().isoformat(),
           "created_utc": datetime.now(timezone.utc).isoformat(), "verdict": v[0], "verdict_text": v[1],
           "blocks": v[2], "warnings": v[3], "items": [R.items[k] for k in sorted(R.items)],
           "selftest": R.selftest, "compile": R.compile_msgs, "history": R.history, "dst": R.dst_tables,
           "decision_tests": R.decision_tests, "installed": R.installed, "backups": R.backups,
           "duration_s": round(time.time() - R.t0)}
    (R.out / "fase2_risultati.json").write_text(R.mask(json.dumps(res, indent=1, default=str)), encoding="utf-8")
    try:
        import report_pdf  # noqa: PLC0415
        pdf = report_pdf.build(res, R.out / "FASE2_REPORT_VANTAGE_MT5.pdf")
        R.say(f"PDF: {pdf}")
    except Exception:  # noqa: BLE001
        (R.out / "logs" / "errore_pdf.log").write_text(traceback.format_exc(), encoding="utf-8")
        R.say("ERRORE nella creazione del PDF: vedi logs/errore_pdf.log (i risultati sono in fase2_risultati.json)")
    R.console.close()
    z = R.out.parent / f"FASE2_RISULTATI_{R.stamp}.zip"
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in R.out.rglob("*"):
            if p.is_file() and "sim" not in p.relative_to(R.out).parts[:1]:
                zf.write(p, p.relative_to(R.out.parent))
    print(f"\nFile da restituire: {z}\n(contiene il PDF, i log e lo storico esportato)")
    return 0


def collect_logs_safe(R: Run):
    try:
        collect_logs(R)
    except Exception:  # noqa: BLE001
        (R.out / "logs" / "errore_raccolta_log.log").write_text(traceback.format_exc(), encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
