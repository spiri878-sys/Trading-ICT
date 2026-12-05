"""Static checks of the MQL5 sources of the AI Trading Station (NOT a compiler: MetaEditor is needed for that).
Balanced (), [], {} outside strings/comments; included files exist; every input is used; no MQL4-only constructs;
no unfinished markers; no direct trading calls outside the Executor modules."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "mql5"
TOKEN = re.compile(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])\'|//[^\n]*|/\*.*?\*/', re.S)
EXECUTOR_FILES = {"RiskManager.mqh", "Executor.mqh", "XAI_Executor.mq5"}   # only these may touch orders
errors = []
files = sorted(ROOT.rglob("*.mq*"))
for f in files:
    raw = f.read_text()
    code = TOKEN.sub(lambda m: '""' if m.group(0)[0] in "\"'" else "", raw)
    for o, c in ["()", "[]", "{}"]:
        if code.count(o) != code.count(c):
            errors.append(f"{f.name}: unbalanced {o}{c}")
    for inc in re.findall(r"#include\s+<XAI\\(\w+\.mqh)>", raw):
        if not (ROOT / "Include" / "XAI" / inc).exists():
            errors.append(f"{f.name}: missing include {inc}")
    for bad in ["#property strict", "MarketInfo(", "extern ", "TODO", "FIXME", "placeholder"]:
        if bad in raw:
            errors.append(f"{f.name}: forbidden construct '{bad}'")
    if f.name not in EXECUTOR_FILES and re.search(r"\b(OrderSend|OrderSendAsync|PositionClose|PositionModify)\s*\(", code):
        errors.append(f"{f.name}: trading call outside the Executor")
    for name in re.findall(r"^\s*input\s+[\w:]+\s+(\w+)\s*=", raw, flags=re.M):
        if len(re.findall(r"\b" + name + r"\b", code)) < 2:
            errors.append(f"{f.name}: input {name} never used")
print(f"checked {len(files)} files")
print("\n".join(errors) if errors else "OK: no static issues found")
sys.exit(1 if errors else 0)
