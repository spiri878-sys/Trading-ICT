"""AVVIO DEMO in un solo passaggio (doppio clic su AVVIA_DEMO.bat). Solo conto DEMO.

Cosa fa, nell'ordine:
  1. si collega a MetaTrader 5 aperto e controlla che il conto sia DEMO (su conto reale si ferma);
  2. trova il simbolo dell'oro del broker (XAUUSD o simile);
  3. copia i file del robot nel terminale (con copia di sicurezza di quelli gia' presenti) e li compila;
  4. prepara il file di impostazioni XAI_DEMO.set (lotto 0,01, strategie intraday, solo demo);
  5. aspetta che tu metta XAI_Executor sul grafico (istruzioni a schermo) e che risponda;
  6. avvia il cervello (Brain) e apre la dashboard nel browser.
Per fermare: chiudi questa finestra (il robot in MT5 continua a proteggere la posizione aperta, senza nuovi ingressi).
Lotto e protezioni: quelli dell'Executor (lotto 0,01 fisso, limiti di perdita invariati).
"""
from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import time
import webbrowser
from datetime import datetime
from pathlib import Path

KIT = Path(__file__).resolve().parent
ROOT = KIT.parent
sys.path.insert(0, str(ROOT / "python"))
sys.path.insert(0, str(ROOT / "scripts"))

STRATEGIES = ["NY_ORB", "ASIA_BREAK", "PULLBACK_EMA20"]
LOCAL = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "XAI"
MQL = [("mql5/Experts/XAI_Executor.mq5", "MQL5/Experts/XAI_Executor.mq5"),
       ("mql5/Scripts/XAI_SelfTest.mq5", "MQL5/Scripts/XAI_SelfTest.mq5")]


def say(t=""):
    print(t, flush=True)


def stop(msg):
    say()
    say("STOP: " + msg)
    say("Fai una foto a questa finestra e mandamela se non sai come risolvere.")
    input("Premi INVIO per chiudere ")
    sys.exit(1)


def read_any(p: Path) -> str:
    b = p.read_bytes()
    for enc in ("utf-16", "utf-8", "cp1252"):
        try:
            t = b.decode(enc)
            if "\x00" not in t:
                return t
        except UnicodeDecodeError:
            continue
    return b.decode("latin-1")


def find_symbol(mt5) -> str:
    for name in ("XAUUSD", "XAUUSD.", "XAUUSD+", "XAUUSD.r", "XAUUSDm", "GOLD"):
        if mt5.symbol_info(name) is not None:
            return name
    names = [s.name for s in (mt5.symbols_get() or ())]
    for n in names:
        if n.upper().startswith("XAUUSD"):
            return n
    stop("non trovo il simbolo dell'oro (XAUUSD) nel terminale.")


def install(data: Path, backup: Path) -> list[str]:
    pairs = list(MQL)
    pairs += [(f"mql5/Include/XAI/{p.name}", f"MQL5/Include/XAI/{p.name}")
              for p in sorted((ROOT / "mql5" / "Include" / "XAI").glob("*.mqh"))]
    vec = ROOT / "tests" / "xai_vectors"
    pairs += [(f"tests/xai_vectors/{p.relative_to(vec).as_posix()}", f"MQL5/Files/XAI/tests/{p.relative_to(vec).as_posix()}")
              for p in sorted(vec.rglob("*")) if p.is_file() and p.suffix != ".py"]
    saved = []
    for s, d in pairs + [(None, Path(d).with_suffix(".ex5").as_posix()) for _, d in MQL]:
        dst = data / d
        if dst.exists():
            b = backup / d
            b.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(dst, b)
            saved.append(d)
        if s:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / s, dst)
    return saved


def compile_all(me: Path, data: Path, logs: Path) -> bool:
    ok = True
    for _, rel in MQL:
        src = data / rel
        log = logs / f"compilazione_{src.stem}.log"
        t0 = time.time()
        subprocess.run([str(me), f"/compile:{src}", f"/log:{log}", f"/include:{data / 'MQL5'}"], capture_output=True,
                       timeout=600)
        text = read_any(log) if log.exists() else ""
        m = re.search(r"(\d+)\s+errors?,\s*(\d+)\s+warnings?", text)
        ex5 = src.with_suffix(".ex5")
        fresh = ex5.exists() and ex5.stat().st_mtime >= t0 - 2
        if m and int(m.group(1)) == 0 and fresh:
            say(f"   {src.name}: compilato, {m.group(2)} warning")
        else:
            ok = False
            say(f"   {src.name}: ERRORE di compilazione")
            for ln in text.splitlines():
                if re.search(r"\berror\b", ln, re.I):
                    say("     " + ln.strip()[:160])
    return ok


def write_set(data: Path, alias: str, secret: str) -> Path:
    vals = {"InpEnableTrading": "true", "InpMagic": "26120501", "InpSymbolAlias": alias,
            "InpApprovedStrategies": "", "InpDemoStrategies": ",".join(STRATEGIES), "InpLotMode": "0",
            "InpFixedLot": "0.01", "InpMaxLotCap": "0.10", "InpAllowRealAccount": "false",
            "InpIntradaySetups": ",".join(STRATEGIES), "InpIntradayHoldBars": "48", "InpCommandSecret": secret}
    p = data / "MQL5" / "Presets" / "XAI_DEMO.set"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\r\n".join(f"{k}={v}" for k, v in vals.items()) + "\r\n", encoding="utf-16")
    return p


def write_config(common: Path, symbol: str, digits: int, mt5) -> Path:
    c = json.loads((ROOT / "config" / "service.example.json").read_text())
    c["files_dir"] = str(common / "Files" / "XAI").replace("\\", "/")
    b = c["brain"]
    b.update(symbol=symbol, digits=digits, server_time="NY_CLOSE", setup_tf="M15", d1_trend_filter=True,
             strategies=[{"name": n, "stage": "DEMO", "quant_only": True} for n in STRATEGIES],
             memory_path=str(LOCAL / "market_memory.sqlite").replace("\\", "/"))
    b["drivers"] = {k: v for k, v in b.get("drivers", {}).items() if mt5.symbol_info(v) is not None}
    c["ai"] = {"enabled": False, "daily_budget_usd": 2.0, "monthly_budget_usd": 30.0}
    p = ROOT / "config" / "service.json"
    p.write_text(json.dumps(c, indent=2))
    return p


def wait_executor(folder: Path, symbol: str, minutes=30) -> dict:
    f = folder / "exec_state.json"
    t_end = time.time() + minutes * 60
    last = 0
    while time.time() < t_end:
        try:
            s = json.loads(f.read_text())
            if time.time() - float(s.get("heartbeat_utc", 0)) < 30:
                return s
        except Exception:  # noqa: BLE001
            pass
        if time.time() - last > 60:
            say(f"   ... aspetto XAI_Executor sul grafico {symbol} (fino a {minutes} minuti)")
            last = time.time()
        time.sleep(3)
    stop("XAI_Executor non risponde: e' sul grafico? Il pulsante Algo Trading e' verde?")


def main():
    say("=" * 78)
    say(" AI TRADING STATION XAUUSD - AVVIO DEMO (solo conto demo, lotto 0,01)")
    say("=" * 78)
    try:
        import MetaTrader5 as mt5  # noqa: PLC0415
    except ImportError:
        stop("pacchetto MetaTrader5 non installato (lo installa AVVIA_DEMO.bat).")
    say("1) Collegamento a MetaTrader 5 ...")
    if not mt5.initialize():
        stop(f"MetaTrader 5 non risponde ({mt5.last_error()}). Apri MT5 e fai login sul conto DEMO, poi rilancia.")
    acc, term = mt5.account_info(), mt5.terminal_info()
    if acc is None or term is None:
        stop("MetaTrader 5 aperto ma senza conto collegato: fai login sul conto DEMO.")
    if acc.trade_mode != mt5.ACCOUNT_TRADE_MODE_DEMO:
        stop("il conto collegato NON e' DEMO. Questo avvio funziona solo in demo.")
    say(f"   conto DEMO, server {acc.server}, saldo {acc.balance:.2f} {acc.currency}")
    symbol = find_symbol(mt5)
    mt5.symbol_select(symbol, True)
    info = mt5.symbol_info(symbol)
    say(f"2) Simbolo dell'oro: {symbol} (cifre {info.digits})")
    data, common = Path(term.data_path), Path(term.commondata_path)
    me = Path(term.path) / "metaeditor64.exe"
    run = KIT / "risultati" / f"AVVIO_{datetime.now():%Y%m%d_%H%M%S}"
    (run / "logs").mkdir(parents=True, exist_ok=True)
    say("3) Copio e compilo il robot ...")
    saved = install(data, run / "backup")
    if saved:
        say(f"   copia di sicurezza di {len(saved)} file gia' presenti in {run / 'backup'}")
    if not me.exists():
        stop(f"MetaEditor non trovato in {me}.")
    if not compile_all(me, data, run / "logs"):
        stop(f"compilazione non riuscita: mandami i file in {run / 'logs'}")
    LOCAL.mkdir(parents=True, exist_ok=True)
    cred = LOCAL / "credenziali_dashboard.txt"
    if cred.exists():
        kv = dict(ln.split("=", 1) for ln in cred.read_text().splitlines() if "=" in ln)
        token, secret = kv.get("TOKEN", ""), kv.get("SEGRETO_COMANDI", "")
    else:
        token, secret = secrets.token_urlsafe(24), secrets.token_urlsafe(18)
        cred.write_text(f"TOKEN={token}\nSEGRETO_COMANDI={secret}\n")
    alias = "" if symbol == "XAUUSD" else symbol
    setp = write_set(data, alias, secret)
    cfgp = write_config(common, symbol, info.digits, mt5)
    say(f"4) Impostazioni pronte: {setp.name} (robot) e config/service.json (cervello)")
    say()
    say("5) ORA TOCCA A TE, in MetaTrader 5 (una volta sola):")
    say(f"   a. apri un grafico {symbol} (File > Nuovo grafico) - qualsiasi timeframe")
    say("   b. Navigatore (Ctrl+N) > Expert Advisors > trascina XAI_Executor sul grafico")
    say("   c. scheda 'Comuni': spunta 'Consenti trading algoritmico'")
    say("   d. scheda 'Input': pulsante 'Carica' > scegli XAI_DEMO.set > OK")
    say("   e. pulsante 'Algo Trading' in alto: deve essere VERDE")
    mt5.shutdown()
    es = wait_executor(common / "Files" / "XAI", symbol)
    if int(es.get("is_real", 0)):
        stop("l'Executor dice che il conto e' REALE: mi fermo.")
    say("   XAI_Executor risponde: OK")
    say()
    say("6) Avvio il cervello e la dashboard ...")
    say(f"   dashboard: http://127.0.0.1:8765   token: {token}")
    say(f"   segreto per i comandi (pausa/stop dalla dashboard): {secret}")
    say(f"   (salvati anche in {cred})")
    say("   Per fermare tutto: chiudi questa finestra e togli XAI_Executor dal grafico.")
    say()
    os.environ["XAI_TOKEN"] = token
    webbrowser.open("http://127.0.0.1:8765")
    import xai_service  # noqa: PLC0415
    xai_service.main(str(cfgp))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except SystemExit:
        raise
    except Exception as e:  # noqa: BLE001
        import traceback  # noqa: PLC0415
        traceback.print_exc()
        stop(f"errore imprevisto: {type(e).__name__}: {e}")
