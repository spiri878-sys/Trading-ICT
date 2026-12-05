"""commands/*.json + command_cases.csv (expected codes written BY HAND), shared with XAI_SelfTest.mq5.
Fixed context: now=1796205600, broker lot 0.01..100 step 0.01, MaxLotCap 0.10, current fixed lot 0.02,
risk limits daily 1 / weekly 3 / dd 5 / per-trade 0.5, strategies BREAKOUT=APPROVED, FVG=SHADOW,
secret = b"local-user-secret" (TEST ONLY)."""
import csv, json, sys
from pathlib import Path

H = Path(__file__).parent
sys.path.insert(0, str(H.parents[1] / "python"))
from xai import commands as C  # noqa: E402

SECRET, NOW = b"local-user-secret", 1796205600
D = H / "commands"
D.mkdir(exist_ok=True)


def cmd(action, params=None, **kw):
    return C.make(action, params or {}, kw.pop("cid", "c1"), kw.pop("now", NOW), kw.pop("secret", SECRET), **kw)


tamper = json.loads(cmd("SET_FIXED_LOT", {"lot": 0.01}))
tamper["payload"] = tamper["payload"].replace('"p_lot":0.01', '"p_lot":0.1')
CASES = [
    ("pause", cmd("PAUSE"), "", "OK"),
    ("lot_lower_no_confirm", cmd("SET_FIXED_LOT", {"lot": 0.01}), "", "OK"),
    ("lot_raise_needs_confirm", cmd("SET_FIXED_LOT", {"lot": 0.05}), "", "CONFIRMATION_REQUIRED"),
    ("lot_raise_confirmed", cmd("SET_FIXED_LOT", {"lot": 0.05}, confirm=True), "", "OK"),
    ("lot_above_mt5_cap", cmd("SET_FIXED_LOT", {"lot": 0.2}, confirm=True), "", "LOT_ABOVE_CAP"),
    ("lot_bad_step", cmd("SET_FIXED_LOT", {"lot": 0.015}, confirm=True), "", "LOT_INVALID"),
    ("lot_as_text", cmd("SET_FIXED_LOT", {"lot": "0.05"}, confirm=True), "", "PARAM_INVALID"),
    ("buy_does_not_exist", cmd("BUY", {"lot": 1}), "", "ACTION_NOT_ALLOWED"),
    ("close_all_does_not_exist", cmd("CLOSE_ALL"), "", "ACTION_NOT_ALLOWED"),
    ("live_mode_not_a_command", cmd("SET_LIVE_MODE", confirm=True), "", "ACTION_NOT_ALLOWED"),
    ("ai_source_rejected", cmd("SET_FIXED_LOT", {"lot": 0.05}, confirm=True, source="ai_brain"), "", "SOURCE_NOT_ALLOWED"),
    ("forged_signature", cmd("PAUSE", secret=b"forged"), "", "BAD_SIGNATURE"),
    ("tampered_payload", json.dumps(tamper), "", "BAD_SIGNATURE"),
    ("expired", cmd("PAUSE", now=NOW - 100), "", "EXPIRED"),
    ("ttl_too_long", cmd("PAUSE", ttl=600), "", "TTL_TOO_LONG"),
    ("from_future", cmd("PAUSE", now=NOW + 60), "", "CREATED_IN_FUTURE"),
    ("replay", cmd("PAUSE", cid="old1"), "old1", "DUPLICATE_ID"),
    ("stop_needs_confirm", cmd("STOP"), "", "CONFIRMATION_REQUIRED"),
    ("kill_switch", cmd("KILL_SWITCH", confirm=True), "", "OK"),
    ("rearm_wrong_word", cmd("REARM", {"word": "ok"}, confirm=True), "", "CONFIRMATION_REQUIRED"),
    ("rearm_ok", cmd("REARM", {"word": "RIARMA"}, confirm=True), "", "OK"),
    ("tighten_daily", cmd("TIGHTEN_RISK", {"daily_loss_pct": 0.5}), "", "OK"),
    ("loosen_daily_refused", cmd("TIGHTEN_RISK", {"daily_loss_pct": 2.0}), "", "LOOSENING_NOT_ALLOWED"),
    ("unknown_risk_key", cmd("TIGHTEN_RISK", {"leverage": 1}), "", "PARAM_INVALID"),
    ("enable_unapproved", cmd("ENABLE_STRATEGY", {"name": "FVG"}, confirm=True), "", "STRATEGY_NOT_APPROVED"),
    ("enable_approved", cmd("ENABLE_STRATEGY", {"name": "BREAKOUT"}, confirm=True), "", "OK"),
    ("lot_mode_risk", cmd("SET_LOT_MODE", {"mode": "RISK_PERCENT"}, confirm=True), "", "OK"),
    ("max_trades_50", cmd("SET_MAX_TRADES_DAY", {"value": 50}), "", "PARAM_INVALID"),
    ("news_filter_off", cmd("SET_NEWS_FILTER", {"on": 0}), "", "OK"),
    ("not_json", "garbage{", "", "SCHEMA_INVALID"),
]
with open(H / "command_cases.csv", "w", newline="") as f:
    w = csv.writer(f, delimiter=";", lineterminator="\r\n")
    w.writerow(["name", "file", "seen_ids", "expected"])
    for name, wire, seen, exp in CASES:
        (D / f"{name}.json").write_text(wire, encoding="ascii")
        w.writerow([name, f"{name}.json", seen, exp])
print(len(CASES), "command cases")
