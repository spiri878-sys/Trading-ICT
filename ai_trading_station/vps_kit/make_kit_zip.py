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


def main():
    OUT.parent.mkdir(exist_ok=True)
    demo()
    files = sorted({p for pat in PATTERNS for p in ROOT.glob(pat) if p.is_file() and "__pycache__" not in p.parts
                    and p.name != "make_kit_zip.py"})
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
        for p in files:
            z.write(p, Path("XAI_FASE2") / "ai_trading_station" / p.relative_to(ROOT))
    print(OUT, len(files), "file")


if __name__ == "__main__":
    main()
