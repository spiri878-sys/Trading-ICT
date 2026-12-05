"""Dashboard -> Executor commands (Control Room). The dashboard never sends orders: it can only REQUEST settings
changes, and the Executor (MQL5 twin: mql5/Include/XAI/Commands.mqh) validates every request.

Wire format (file XAI/command_<id>.json): {"hmac": "<hex>", "payload": "<flat JSON text>"}.
The HMAC-SHA256 is computed on the exact payload text with a local secret held only by the user's dashboard session
(the AI service has no access): an AI or a news text cannot forge a command. Parameters are flat keys "p_<name>".

- Expires after at most 60 s; every command_id is accepted once (no replay).
- Order actions (BUY/SELL/CLOSE...) do not exist. DEMO->LIVE is not a command: it stays an MT5 input.
- Lot: settable from the dashboard only within broker rules and the MaxLotCap MT5 input; raising needs confirm.
- Risk limits can only be TIGHTENED from the dashboard, loosened only in MT5 inputs.
- Dangerous actions require confirm=true (the dashboard shows a confirmation dialog first).
"""
from __future__ import annotations

import hashlib
import hmac
import json
from dataclasses import dataclass, field

SCHEMA = "xai.command"
VERSION = 1
MAX_TTL = 60

ACTIONS = {"PAUSE", "RESUME", "STOP", "KILL_SWITCH", "REARM", "SET_FIXED_LOT", "SET_LOT_MODE",
           "SET_MAX_TRADES_DAY", "ENABLE_STRATEGY", "DISABLE_STRATEGY", "SET_NEWS_FILTER", "SET_INTERMARKET",
           "SET_AI", "TIGHTEN_RISK"}
DANGEROUS = {"STOP", "KILL_SWITCH", "REARM", "ENABLE_STRATEGY", "SET_LOT_MODE"}
RISK_KEYS = {"daily_loss_pct", "weekly_loss_pct", "max_drawdown_pct", "max_risk_per_trade_pct"}


def hmac_hex(secret: bytes, text: str) -> str:
    return hmac.new(secret, text.encode("ascii"), hashlib.sha256).hexdigest()


def make(action: str, params: dict, command_id: str, now: int, secret: bytes, confirm=False, ttl=30,
         source="dashboard_user") -> str:
    body = {"schema": SCHEMA, "version": VERSION, "command_id": command_id, "issued_at": now,
            "expires_at": now + ttl, "source": source, "action": action, "confirm": 1 if confirm else 0}
    body.update({f"p_{k}": v for k, v in params.items()})
    payload = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return json.dumps({"hmac": hmac_hex(secret, payload), "payload": payload}, ensure_ascii=True)


@dataclass
class ExecContext:
    now: int
    vol_min: float
    vol_max: float
    vol_step: float
    max_lot_cap: float                      # MT5 input, cannot be changed from the dashboard
    fixed_lot: float
    risk: dict                              # current limits, e.g. {"daily_loss_pct": 1.0, ...}
    strategy_status: dict                   # name -> RESEARCH/SHADOW/DEMO/APPROVED/SUSPENDED
    seen: set = field(default_factory=set)


def parse(wire: str, secret: bytes):
    """Returns (code, body)."""
    try:
        w = json.loads(wire)
        payload, sig = w["payload"], w["hmac"]
        if not isinstance(payload, str) or not isinstance(sig, str):
            return "SCHEMA_INVALID", None
    except (ValueError, KeyError, TypeError):
        return "SCHEMA_INVALID", None
    try:
        payload.encode("ascii")
    except UnicodeEncodeError:
        return "SCHEMA_INVALID", None
    if not hmac.compare_digest(sig, hmac_hex(secret, payload)):
        return "BAD_SIGNATURE", None
    try:
        c = json.loads(payload)
    except ValueError:
        return "SCHEMA_INVALID", None
    if not isinstance(c, dict) or any(isinstance(v, (dict, list)) for v in c.values()):
        return "SCHEMA_INVALID", None
    if c.get("schema") != SCHEMA or c.get("version") != VERSION:
        return "SCHEMA_INVALID", None
    for k in ("command_id", "issued_at", "expires_at", "source", "action", "confirm"):
        if k not in c:
            return "SCHEMA_INVALID", None
    return "OK", c


def num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def validate(wire: str, secret: bytes, ctx: ExecContext) -> str:
    code, c = parse(wire, secret)
    if code != "OK":
        return code
    if c["source"] != "dashboard_user":
        return "SOURCE_NOT_ALLOWED"
    if c["command_id"] in ctx.seen:
        return "DUPLICATE_ID"
    if c["issued_at"] > ctx.now + 5:
        return "CREATED_IN_FUTURE"
    if ctx.now > c["expires_at"]:
        return "EXPIRED"
    if c["expires_at"] - c["issued_at"] > MAX_TTL:
        return "TTL_TOO_LONG"
    a = c["action"]
    confirm = c["confirm"] == 1
    if a not in ACTIONS:
        return "ACTION_NOT_ALLOWED"
    if a in DANGEROUS and not confirm:
        return "CONFIRMATION_REQUIRED"
    if a == "REARM" and c.get("p_word") != "RIARMA":
        return "CONFIRMATION_REQUIRED"
    if a == "SET_FIXED_LOT":
        lot = c.get("p_lot")
        if not num(lot):
            return "PARAM_INVALID"
        k = lot / ctx.vol_step
        if lot < ctx.vol_min - 1e-9 or lot > ctx.vol_max + 1e-9 or abs(k - round(k)) > 1e-6:
            return "LOT_INVALID"
        if lot > ctx.max_lot_cap + 1e-9:
            return "LOT_ABOVE_CAP"
        if lot > ctx.fixed_lot + 1e-9 and not confirm:
            return "CONFIRMATION_REQUIRED"
    if a == "SET_LOT_MODE" and c.get("p_mode") not in ("FIXED_LOT", "RISK_PERCENT"):
        return "PARAM_INVALID"
    if a == "SET_MAX_TRADES_DAY":
        v = c.get("p_value")
        if not (num(v) and float(v).is_integer() and 1 <= v <= 20):
            return "PARAM_INVALID"
    if a == "TIGHTEN_RISK":
        keys = [k for k in c if k.startswith("p_")]
        if not keys:
            return "PARAM_INVALID"
        for k in keys:
            key, v = k[2:], c[k]
            if key not in RISK_KEYS or not num(v) or v <= 0:
                return "PARAM_INVALID"
            if v > ctx.risk[key] + 1e-12:
                return "LOOSENING_NOT_ALLOWED"
    if a in ("ENABLE_STRATEGY", "DISABLE_STRATEGY") and not isinstance(c.get("p_name"), str):
        return "PARAM_INVALID"
    if a == "ENABLE_STRATEGY" and ctx.strategy_status.get(c["p_name"]) != "APPROVED":
        return "STRATEGY_NOT_APPROVED"
    if a in ("SET_NEWS_FILTER", "SET_INTERMARKET", "SET_AI") and c.get("p_on") not in (0, 1):
        return "PARAM_INVALID"
    return "OK"
