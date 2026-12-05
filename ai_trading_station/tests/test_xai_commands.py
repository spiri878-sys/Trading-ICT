"""Control Room commands: the dashboard can request settings changes but can never bypass the Executor."""
import pytest

from xai import commands as C

SECRET = b"local-user-secret"
NOW = 1_796_205_600


def ctx(**kw):
    base = dict(now=NOW, vol_min=0.01, vol_max=100, vol_step=0.01, max_lot_cap=0.10, fixed_lot=0.02,
                risk={"daily_loss_pct": 1.0, "weekly_loss_pct": 3.0, "max_drawdown_pct": 5.0, "max_risk_per_trade_pct": 0.5},
                strategy_status={"BREAKOUT": "APPROVED", "FVG": "SHADOW"})
    base.update(kw)
    return C.ExecContext(**base)


def cmd(action, params=None, **kw):
    return C.make(action, params or {}, kw.pop("cid", "c1"), kw.pop("now", NOW), kw.pop("secret", SECRET), **kw)


@pytest.mark.parametrize("c,expected", [
    (cmd("PAUSE"), "OK"),
    (cmd("SET_FIXED_LOT", {"lot": 0.01}), "OK"),                              # lowering: no confirmation needed
    (cmd("SET_FIXED_LOT", {"lot": 0.05}), "CONFIRMATION_REQUIRED"),           # raising needs confirmation
    (cmd("SET_FIXED_LOT", {"lot": 0.05}, confirm=True), "OK"),
    (cmd("SET_FIXED_LOT", {"lot": 0.20}, confirm=True), "LOT_ABOVE_CAP"),     # cap is an MT5 input
    (cmd("SET_FIXED_LOT", {"lot": 0.015}, confirm=True), "LOT_INVALID"),
    (cmd("SET_FIXED_LOT", {"lot": "0.05"}, confirm=True), "PARAM_INVALID"),
    (cmd("BUY", {"lot": 1}), "ACTION_NOT_ALLOWED"),                           # orders cannot be sent
    (cmd("CLOSE_ALL"), "ACTION_NOT_ALLOWED"),
    (cmd("SET_LIVE_MODE", confirm=True), "ACTION_NOT_ALLOWED"),               # LIVE only from MT5 inputs
    (cmd("SET_FIXED_LOT", {"lot": 0.05}, confirm=True, source="ai_brain"), "SOURCE_NOT_ALLOWED"),
    (cmd("PAUSE", secret=b"forged"), "BAD_SIGNATURE"),
    (cmd("PAUSE", now=NOW - 100), "EXPIRED"),
    (cmd("PAUSE", ttl=600), "TTL_TOO_LONG"),
    (cmd("PAUSE", now=NOW + 60), "CREATED_IN_FUTURE"),
    (cmd("STOP"), "CONFIRMATION_REQUIRED"),
    (cmd("KILL_SWITCH", confirm=True), "OK"),
    (cmd("REARM", {"word": "ok"}, confirm=True), "CONFIRMATION_REQUIRED"),
    (cmd("REARM", {"word": "RIARMA"}, confirm=True), "OK"),
    (cmd("TIGHTEN_RISK", {"daily_loss_pct": 0.5}), "OK"),
    (cmd("TIGHTEN_RISK", {"daily_loss_pct": 2.0}), "LOOSENING_NOT_ALLOWED"),
    (cmd("TIGHTEN_RISK", {"leverage": 1}), "PARAM_INVALID"),
    (cmd("ENABLE_STRATEGY", {"name": "FVG"}, confirm=True), "STRATEGY_NOT_APPROVED"),
    (cmd("ENABLE_STRATEGY", {"name": "BREAKOUT"}, confirm=True), "OK"),
    (cmd("SET_LOT_MODE", {"mode": "RISK_PERCENT"}, confirm=True), "OK"),
    (cmd("SET_MAX_TRADES_DAY", {"value": 50}), "PARAM_INVALID"),
])
def test_commands(c, expected):
    assert C.validate(c, SECRET, ctx()) == expected


def test_tampering_after_signature_is_detected():
    c = cmd("SET_FIXED_LOT", {"lot": 0.01})
    c["params"]["lot"] = 0.10
    assert C.validate(c, SECRET, ctx()) == "BAD_SIGNATURE"


def test_replay_rejected():
    c = cmd("PAUSE")
    assert C.validate(c, SECRET, ctx(seen={"c1"})) == "DUPLICATE_ID"
