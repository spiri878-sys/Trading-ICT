"""Crea dist/FASE2_KIT_XAI.zip: solo i file necessari al kit sul VPS."""
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "vps_kit" / "dist" / "FASE2_KIT_XAI.zip"
PATTERNS = ["python/xai/*.py", "mql5/**/*.mq5", "mql5/**/*.mqh", "tests/xai_vectors/**/*", "tests/fake_mt5.py",
            "config/service.example.json", "vps_kit/*.py", "vps_kit/*.bat", "vps_kit/*.txt", "vps_kit/*.md"]


def main():
    OUT.parent.mkdir(exist_ok=True)
    files = sorted({p for pat in PATTERNS for p in ROOT.glob(pat) if p.is_file() and "__pycache__" not in p.parts
                    and p.name != "make_kit_zip.py"})
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
        for p in files:
            z.write(p, Path("XAI_FASE2") / "ai_trading_station" / p.relative_to(ROOT))
    print(OUT, len(files), "file")


if __name__ == "__main__":
    main()
