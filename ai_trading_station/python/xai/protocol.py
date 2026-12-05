"""M1 - common protocol between Brain, Executor, AI service and dashboard.

Decision file: flat JSON object (no nesting, only strings and numbers) so that the MQL5 side can parse it with a
small, fully tested parser. Integrity: SHA-256 of a canonical pipe-joined string (fields in fixed order, prices
with `digits` decimals). Files are written atomically (temporary file, then rename) and a reader rejects partial,
duplicated, expired or tampered files with a reason code.
"""
from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass, field
from pathlib import Path

SCHEMA = "xai.decision"
VERSION = 1
FUTURE_TOLERANCE_SEC = 5          # clock skew tolerated between writer and reader
DEFAULT_TTL_SEC = 180             # Definitivo 13: decision expires after 180 s by default

# order matters: it defines the canonical string and therefore the hash
FIELDS = ["schema", "version", "decision_id", "created_at", "expires_at", "symbol", "direction", "setup",
          "digits", "entry", "sl", "tp", "score", "quality"]
INT_FIELDS = {"version", "created_at", "expires_at", "digits", "score"}
PRICE_FIELDS = {"entry", "sl", "tp"}
STR_FIELDS = {"schema", "decision_id", "symbol", "direction", "setup", "quality"}
DIRECTIONS = {"BUY", "SELL"}
QUALITIES = {"VALID", "DEGRADED", "STALE", "INVALID"}

# reason codes (shared with mql5/Include/XAI/Common.mqh)
OK = "OK"
FILE_MISSING = "FILE_MISSING"
FILE_PARTIAL = "FILE_PARTIAL"
SCHEMA_INVALID = "SCHEMA_INVALID"
HASH_MISMATCH = "HASH_MISMATCH"
DUPLICATE_ID = "DUPLICATE_ID"
CREATED_IN_FUTURE = "CREATED_IN_FUTURE"
EXPIRED = "EXPIRED"
TTL_TOO_LONG = "TTL_TOO_LONG"
SYMBOL_MISMATCH = "SYMBOL_MISMATCH"
DIRECTION_INVALID = "DIRECTION_INVALID"
PRICE_TOO_FAR = "PRICE_TOO_FAR"
DATA_QUALITY_BAD = "DATA_QUALITY_BAD"


def fmt_price(x: float, digits: int) -> str:
    return f"{x:.{digits}f}"


def canonical(d: dict) -> str:
    parts = []
    for k in FIELDS:
        v = d[k]
        if k in PRICE_FIELDS:
            parts.append(fmt_price(float(v), int(d["digits"])))
        elif k in INT_FIELDS:
            parts.append(str(int(v)))
        else:
            parts.append(str(v))
    return "|".join(parts)


def sha256_hex(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def make_decision(**kw) -> dict:
    d = {"schema": SCHEMA, "version": VERSION, "score": 0, "quality": "VALID", "digits": 2}
    d.update(kw)
    for k in PRICE_FIELDS:
        d[k] = round(float(d[k]), int(d["digits"]))
    d["hash"] = sha256_hex(canonical(d))
    return d


def to_json(d: dict) -> str:
    """Flat JSON, ASCII only (non-ASCII escaped) so any reader gets identical bytes."""
    return json.dumps(d, ensure_ascii=True, separators=(",", ":"), sort_keys=True)


def write_atomic(path: Path | str, text: str) -> None:
    path = Path(path)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="ascii", newline="") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def parse(text: str) -> tuple[str, dict | None]:
    """Parse and check structure + hash (no time/context checks)."""
    t = text.strip()
    if not t.startswith("{") or not t.endswith("}"):
        return FILE_PARTIAL, None
    try:
        d = json.loads(t)
    except json.JSONDecodeError:
        return FILE_PARTIAL, None
    if not isinstance(d, dict):
        return SCHEMA_INVALID, None
    for k in FIELDS + ["hash"]:
        if k not in d:
            return SCHEMA_INVALID, None
    for k, v in d.items():
        if isinstance(v, (dict, list)):
            return SCHEMA_INVALID, None
    if d["schema"] != SCHEMA or d["version"] != VERSION:
        return SCHEMA_INVALID, None
    for k in STR_FIELDS:
        if not isinstance(d[k], str) or "|" in d[k] or d[k] == "":
            return SCHEMA_INVALID, None
    for k in INT_FIELDS:
        if isinstance(d[k], bool) or not isinstance(d[k], int):
            return SCHEMA_INVALID, None
    for k in PRICE_FIELDS:
        if isinstance(d[k], bool) or not isinstance(d[k], (int, float)):
            return SCHEMA_INVALID, None
    if not 0 <= int(d["digits"]) <= 8:
        return SCHEMA_INVALID, None
    if sha256_hex(canonical(d)) != d["hash"]:
        return HASH_MISMATCH, None
    return OK, d


@dataclass
class Context:
    now_utc: int
    symbol: str
    market_price: float          # ask for BUY, bid for SELL
    max_entry_dist: float        # price units
    max_ttl_sec: int = DEFAULT_TTL_SEC
    seen_ids: set = field(default_factory=set)


def validate(d: dict, ctx: Context) -> str:
    """Executor-side checks of an already parsed decision. Order is part of the specification."""
    if d["decision_id"] in ctx.seen_ids:
        return DUPLICATE_ID
    if d["created_at"] > ctx.now_utc + FUTURE_TOLERANCE_SEC:
        return CREATED_IN_FUTURE
    if ctx.now_utc > d["expires_at"]:
        return EXPIRED
    if d["expires_at"] - d["created_at"] > ctx.max_ttl_sec or d["expires_at"] <= d["created_at"]:
        return TTL_TOO_LONG
    if d["symbol"] != ctx.symbol:
        return SYMBOL_MISMATCH
    if d["direction"] not in DIRECTIONS:
        return DIRECTION_INVALID
    if d["quality"] != "VALID":
        return DATA_QUALITY_BAD
    if abs(ctx.market_price - d["entry"]) > ctx.max_entry_dist + 1e-9:
        return PRICE_TOO_FAR
    return OK


def read_decision(path: Path | str, ctx: Context) -> tuple[str, dict | None]:
    path = Path(path)
    if not path.exists():
        return FILE_MISSING, None
    code, d = parse(path.read_text(encoding="ascii", errors="replace"))
    if code != OK:
        return code, None
    code = validate(d, ctx)
    return code, (d if code == OK else None)
