"""Start the XAI local service on the Windows VPS (next to MT5):  python scripts/xai_service.py config.json

config.json (example in config/service.example.json):
  files_dir   MT5 common folder + XAI, e.g. C:/Users/<user>/AppData/Roaming/MetaQuotes/Terminal/Common/Files/XAI
  brain       BrainConfig fields (symbol, setup_tf, strategies with lifecycle stage, ai_level, drivers...)
  ai          {"enabled": true, "daily_budget_usd": 2, "monthly_budget_usd": 30}  (ANTHROPIC_API_KEY in the environment)
  port        dashboard port on 127.0.0.1 (default 8765); token from the XAI_TOKEN environment variable
"""
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))

from xai import ai as AI, brain as B, service  # noqa: E402


def main(cfg_path: str):
    c = json.loads(Path(cfg_path).read_text())
    files = Path(c["files_dir"])
    bc = B.BrainConfig(**{**c["brain"], "strategies": [B.StrategyEntry(**s) for s in c["brain"].get("strategies", [])]})
    adapter = None
    if c.get("ai", {}).get("enabled"):
        cost = AI.CostManager(c["ai"].get("daily_budget_usd", 2.0), c["ai"].get("monthly_budget_usd", 30.0),
                              files / "ai_costs.json")
        adapter = AI.AIAdapter({"anthropic": AI.AnthropicProvider()}, cost, log_path=files / "ai_log.jsonl")
    brain = B.Brain(bc, B.MT5Source(bc.symbol, bc.server_time), files, adapter)
    token = os.environ.get("XAI_TOKEN", "")
    dist = ROOT / "dashboard" / "dist"
    service.serve(files, token, c.get("port", 8765), dist if dist.exists() else None)
    print(f"XAI service: dashboard http://127.0.0.1:{c.get('port', 8765)}  files {files}")
    while True:
        t0 = time.time()
        try:
            st = brain.cycle()
            print(time.strftime("%H:%M:%S"), st["robot"], "|", "; ".join(st["reasons"])[:120], flush=True)
        except Exception as e:                       # noqa: BLE001 - the service must keep running
            print("cycle error:", type(e).__name__, e, flush=True)
        time.sleep(max(1.0, c.get("cycle_s", 5) - (time.time() - t0)))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else str(ROOT / "config" / "service.json"))
