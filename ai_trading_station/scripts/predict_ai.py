"""Avvio di XAUUSD PREDICT AI sul PC dell'utente (Windows, MetaTrader 5 aperto, qualsiasi broker, demo o reale).

Cosa fa:
1. si collega al MetaTrader 5 aperto (pacchetto ufficiale MetaTrader5);
2. copia l'EA XAUUSD_PREDICT_AI.mq5 nella cartella Experts del terminale e prova a compilarlo da solo;
3. legge le chiavi delle AI gratuite (variabili d'ambiente o file CHIAVI.txt accanto al .bat: mai stampate);
4. lavora H24: fascicolo, decisioni, gestione, lezioni. Gli ordini veri partono SOLO se sul grafico l'EA e' in
   modalita' TRADING; in OSSERVAZIONE i trade sono virtuali.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))

from xai.predict import llm  # noqa: E402
from xai.predict.engine import Engine, run_forever  # noqa: E402
from xai.predict.feeds import News, Positioning  # noqa: E402

KEY_NAMES = ("GROQ_API_KEY", "GEMINI_API_KEY", "OPENROUTER_API_KEY", "CEREBRAS_API_KEY")


def install_ea(mt5) -> str:
    ti = mt5.terminal_info()
    src = ROOT / "mql5" / "Experts" / "XAUUSD_PREDICT_AI.mq5"
    dst_dir = Path(ti.data_path) / "MQL5" / "Experts"
    dst = dst_dir / src.name
    try:
        dst_dir.mkdir(parents=True, exist_ok=True)
        if not dst.exists() or dst.read_bytes() != src.read_bytes():
            shutil.copy2(src, dst)
        ex5 = dst.with_suffix(".ex5")
        if ex5.exists() and ex5.stat().st_mtime >= dst.stat().st_mtime:
            return "EA gia' compilato"
        me = Path(ti.path) / "metaeditor64.exe"
        if me.exists():
            log = dst_dir / "XAUUSD_PREDICT_AI_compile.log"
            subprocess.run([str(me), f"/compile:{dst}", f"/log:{log}"], timeout=180, check=False)
            if ex5.exists():
                return "EA copiato e compilato: nel Navigatore di MT5 tasto destro > Aggiorna"
            return f"EA copiato ma la compilazione non e' riuscita: vedi {log}"
        return "EA copiato: aprilo in MetaEditor e premi Compila (F7)"
    except Exception as e:  # noqa: BLE001
        return f"EA non copiato ({e}): copia a mano mql5/Experts/XAUUSD_PREDICT_AI.mq5"


def install_robot(mt5) -> str:
    """Robot animato del pannello: se accanto al .bat c'e' ROBOT.jpg/png (una foto tua) lo ritaglia e lo anima,
    altrimenti usa il robot XAUUSD PREDICT AI incluso."""
    dst = Path(mt5.terminal_info().data_path) / "MQL5" / "Images"
    try:
        dst.mkdir(parents=True, exist_ok=True)
        for name in ("ROBOT.jpg", "ROBOT.jpeg", "ROBOT.png", "robot.jpg", "robot.png"):
            foto = ROOT.parent / name
            if foto.exists():
                sys.path.insert(0, str(ROOT / "scripts"))
                import predict_ai_robot  # noqa: PLC0415
                predict_ai_robot.from_photo(foto, dst)
                return f"Robot del pannello: la tua foto {name}, animata"
        for f in (ROOT / "mql5" / "Images").glob("pai_*.bmp"):
            shutil.copy2(f, dst / f.name)
        return "Robot del pannello: XAUUSD PREDICT AI animato"
    except Exception as e:  # noqa: BLE001
        return f"Robot del pannello non installato ({e}): il bot funziona lo stesso"


def ollama_up() -> bool:
    try:
        with urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=2):
            return True
    except Exception:  # noqa: BLE001
        return False


def main():
    import MetaTrader5 as mt5  # noqa: PLC0415
    print("=" * 78)
    print(" XAUUSD PREDICT AI - trader AI H24 sull'oro (qualsiasi broker, demo o reale)")
    print("=" * 78)
    for i in range(30):
        if mt5.initialize():
            break
        print("MetaTrader 5 non risponde: aprilo e fai il login al conto. Riprovo tra 10 secondi...")
        time.sleep(10)
    else:
        sys.exit("MetaTrader 5 non raggiungibile.")
    acc = mt5.account_info()
    print(f"Collegato: {getattr(acc, 'company', '?')} | conto {'DEMO' if acc.trade_mode == 0 else 'REALE'} | "
          f"saldo {acc.balance} {acc.currency}")
    print(install_ea(mt5))
    print(install_robot(mt5))
    folder = Path(mt5.terminal_info().data_path) / "MQL5" / "Files" / "PREDICT_AI"
    folder.mkdir(parents=True, exist_ok=True)
    keys = {k: os.environ[k] for k in KEY_NAMES if os.environ.get(k)}
    keys.update({k: v for k, v in llm.load_keys(Path(os.environ.get("PREDICT_AI_KEYS", ROOT.parent / "CHIAVI.txt"))).items()
                 if k not in keys})
    print("Chiavi AI trovate: " + (", ".join(sorted(k.split("_")[0].lower() for k in keys if k in KEY_NAMES)) or "NESSUNA"))
    use_ollama = ollama_up()
    if use_ollama:
        print("Ollama trovato sul PC: usato come ultima riserva")
    if not any(k in keys for k in KEY_NAMES) and not use_ollama:
        print("ATTENZIONE: nessuna chiave AI. Scrivila in CHIAVI.txt (vedi LEGGIMI). Senza AI il bot non entra mai.")
    chain = llm.Chain(keys, folder, use_ollama=use_ollama)
    chain.discover()
    for s in chain.status():
        print(f"  AI {s['ai']}: {s['stato']}, modelli {s['modelli']}")
    eng = Engine(mt5, folder, chain, News(), positioning=Positioning())
    print(f"Cartella di lavoro: {folder}")
    print("Ora metti l'EA XAUUSD_PREDICT_AI sul grafico dell'oro (qualsiasi timeframe).")
    print("Lascia aperta questa finestra: e' il cervello. Per fermare tutto chiudila.")
    run_forever(eng, 15.0)


if __name__ == "__main__":
    main()
