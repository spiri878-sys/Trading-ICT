"""Dashboard -> Executor commands (Control Room). The dashboard never sends orders: it can only REQUEST settings
changes, and the Executor validates every request with the rules below.

- Signed with HMAC-SHA256 using a local secret that only the user's dashboard session holds (the AI service has no
  access to it): an AI or a news text cannot forge a command.
- Expires after at most 60 s; every command_id is accepted once (no replay).
- Order actions (BUY/SELL/CLOSE...) do not exist. DEMO->LIVE is not a command: it stays an MT5 input.
- Lot: the user may set the fixed lot from the dashboard, but only within the broker rules and the MaxLotCap set in
  the MT5 inputs. Risk limits can be TIGHTENED from the dashboard, loosened only in MT5 inputs.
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


def canonical(c: dict) -> str:
    body = {k: v for k, v in c.items() if k != "hmac"}
    return json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def sign(c: dict, secret: bytes) -> dict:
    c = dict(c)
    c["hmac"] = hmac.new(secret, canonical(c).encode(), hashlib.sha256).hexdigest()
    return c


def make(action: str, params: dict, command_id: str, now: int, secret: bytes, confirm=False, ttl=30,
         source="dashboard_user") -> dict:
    return sign({"schema": SCHEMA, "version": VERSION, "command_id": command_id, "issued_at": now,
                 "expires_at": now + ttl, "source": source, "action": action, "params": params,
                 "confirm": confirm}, secret)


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


def validate(c: dict, secret: bytes, ctx: ExecContext) -> str:
    if not isinstance(c, dict) or c.get("schema") != SCHEMA or c.get("version") != VERSION:
        return "SCHEMA_INVALID"
    if not hmac.compare_digest(str(c.get("hmac", "")),
                               hmac.new(secret, canonical(c).encode(), hashlib.sha256).hexdigest()):
        return "BAD_SIGNATURE"
    if c.get("source") != "dashboard_user":
        return "SOURCE_NOT_ALLOWED"
    if c["command_id"] in ctx.seen:
        return "DUPLICATE_ID"
    if c["issued_at"] > ctx.now + 5:
        return "CREATED_IN_FUTURE"
    if ctx.now > c["expires_at"]:
        return "EXPIRED"
    if c["expires_at"] - c["issued_at"] > MAX_TTL:
        return "TTL_TOO_LONG"
    a, p = c["action"], c.get("params", {})
    if a not in ACTIONS:
        return "ACTION_NOT_ALLOWED"
    if a in DANGEROUS and c.get("confirm") is not True:
        return "CONFIRMATION_REQUIRED"
    if a == "REARM" and p.get("word") != "RIARMA":
        return "CONFIRMATION_REQUIRED"
    if a == "SET_FIXED_LOT":
        lot = p.get("lot")
        if not isinstance(lot, (int, float)) or isinstance(lot, bool):
            return "PARAM_INVALID"
        k = lot / ctx.vol_step
        if lot < ctx.vol_min - 1e-9 or lot > ctx.vol_max + 1e-9 or abs(k - round(k)) > 1e-6:
            return "LOT_INVALID"
        if lot > ctx.max_lot_cap + 1e-9:
            return "LOT_ABOVE_CAP"
        if lot > ctx.fixed_lot + 1e-9 and c.get("confirm") is not True:
            return "CONFIRMATION_REQUIRED"
    if a == "SET_LOT_MODE" and p.get("mode") not in ("FIXED_LOT", "RISK_PERCENT"):
        return "PARAM_INVALID"
    if a == "SET_MAX_TRADES_DAY" and not (isinstance(p.get("value"), int) and 1 <= p["value"] <= 20):
        return "PARAM_INVALID"
    if a == "TIGHTEN_RISK":
        for key, v in p.items():
            if key not in RISK_KEYS or not isinstance(v, (int, float)) or v <= 0:
                return "PARAM_INVALID"
            if v > ctx.risk[key] + 1e-12:
                return "LOOSENING_NOT_ALLOWED"
    if a == "ENABLE_STRATEGY" and ctx.strategy_status.get(p.get("name")) != "APPROVED":
        return "STRATEGY_NOT_APPROVED"
    return "OK"
