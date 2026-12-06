"""Crea dist/FASE2_KIT_XAI.zip (verifica tecnica) e dist/AVVIA_DEMO_XAI.zip (robot in demo, un doppio clic)."""
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "vps_kit" / "dist" / "FASE2_KIT_XAI.zip"
PATTERNS = ["python/xai/*.py", "mql5/**/*.mq5", "mql5/**/*.mqh", "tests/xai_vectors/**/*", "tests/fake_mt5.py",
            "config/service.example.json", "vps_kit/*.py", "vps_kit/*.bat", "vps_kit/*.txt", "vps_kit/*.md"]


DEMO = ROOT / "vps_kit" / "dist" / "AVVIA_DEMO_XAI.zip"
DEMO_PATTERNS = ["python/xai/*.py", "mql5/**/*.mq5", "mql5/**/*.mqh", "tests/xai_vectors/**/*", "config/service.example.json",
                 "scripts/xai_service.py", "dashboard/dist/**/*", "vps_kit/avvia_demo.py", "vps_kit/AVVIA_DEMO.bat",
                 "vps_kit/requirements_demo.txt", "vps_kit/LEGGIMI_DEMO.md"]


def demo():
    assert (ROOT / "dashboard" / "dist" / "index.html").exists(), "costruisci prima la dashboard (npm run build)"
    files = sorted({p for pat in DEMO_PATTERNS for p in ROOT.glob(pat) if p.is_file() and "__pycache__" not in p.parts})
    with zipfile.ZipFile(DEMO, "w", zipfile.ZIP_DEFLATED) as z:
        for p in files:
            z.write(p, Path("XAI_DEMO") / "ai_trading_station" / p.relative_to(ROOT))
    print(DEMO, len(files), "file")


PREDICT = ROOT / "vps_kit" / "dist" / "XAUUSD_PREDICT_AI.zip"
PREDICT_CODE = ["python/xai/*.py", "python/xai/predict/*.py", "scripts/predict_ai.py", "scripts/predict_ai_robot.py",
                "mql5/Experts/XAUUSD_PREDICT_AI.mq5", "mql5/Images/pai_*.bmp"]
PREDICT_TOP = ["vps_kit/AVVIA_PREDICT_AI.bat", "vps_kit/requirements_predict_ai.txt", "vps_kit/LEGGIMI_PREDICT_AI.md",
               "vps_kit/CHIAVI_esempio.txt"]


def predict(out=PREDICT, extra=()):
    """XAUUSD PREDICT AI: the .bat, guide and key template at the top, the code in ai_trading_station/."""
    files = sorted({p for pat in PREDICT_CODE for p in ROOT.glob(pat) if p.is_file() and "__pycache__" not in p.parts})
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for p in files:
            z.write(p, Path("XAUUSD_PREDICT_AI") / "ai_trading_station" / p.relative_to(ROOT))
        for pat in PREDICT_TOP:
            p = ROOT / pat
            z.write(p, Path("XAUUSD_PREDICT_AI") / p.name)
        for p in extra:
            z.write(p, Path("XAUUSD_PREDICT_AI") / Path(p).name)
    print(out, len(files) + len(PREDICT_TOP) + len(extra), "file")


def main():
    OUT.parent.mkdir(exist_ok=True)
    predict()
    demo()
    files = sorted({p for pat in PATTERNS for p in ROOT.glob(pat) if p.is_file() and "__pycache__" not in p.parts
                    and p.name != "make_kit_zip.py"})
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
        for p in files:
            z.write(p, Path("XAI_FASE2") / "ai_trading_station" / p.relative_to(ROOT))
    print(OUT, len(files), "file")


if __name__ == "__main__":
    import sys
    if sys.argv[1:2] == ["predict"]:
        predict()
    else:
        main()
