"""Writes decisions/*.json and decision_cases.csv. Expected codes are written by hand. Shared by pytest and the
MT5 script XAI_SelfTest.mq5. Run: python tests/xai_vectors/make_decision_cases.py"""
import calendar, csv, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "python"))
from xai import protocol as P  # noqa: E402

HERE = Path(__file__).parent
D = HERE / "decisions"
D.mkdir(exist_ok=True)
T = calendar.timegm((2026, 12, 2, 10, 0, 0))
base = dict(decision_id="B-20261202-100000-0001", created_at=T, expires_at=T + 180, symbol="XAUUSD",
            direction="BUY", setup="A_BREAKOUT", digits=2, entry=2650.20, sl=2640.20, tp=2665.20, score=82,
            quality="VALID")
EXTRA = {"rationale": "Rottura H1 confermata, \"spread\" normale è ok\nriga 2", "tf_bias": "D1:+1 H4:+1"}


def dump(name, d, raw=None):
    (D / name).write_text(raw if raw is not None else P.to_json(d), encoding="ascii")


good = P.make_decision(**base); good.update(EXTRA); dump("good.json", good)
dump("good_sell.json", P.make_decision(**dict(base, decision_id="B-2", direction="SELL", entry=2650.00, sl=2660.00, tp=2635.00)))
t = dict(good); t["entry"] = 2655.20; dump("tampered.json", t)
dump("partial.json", None, P.to_json(good)[:-25])
dump("empty.json", None, "")
dump("long_ttl.json", P.make_decision(**dict(base, decision_id="B-3", expires_at=T + 3600)))
dump("degraded.json", P.make_decision(**dict(base, decision_id="B-4", quality="DEGRADED")))
dump("hold.json", P.make_decision(**dict(base, decision_id="B-5", direction="HOLD")))
v2 = P.make_decision(**base); v2["version"] = 2; dump("version2.json", v2)
m = P.make_decision(**base); del m["tp"]; dump("missing_tp.json", m)
n = dict(good); n["setup"] = {"x": 1}; dump("nested.json", None, json.dumps(n))
dump("pipe_in_id.json", P.make_decision(**dict(base, decision_id="B|6")))

CASES = [  # name, file, now, symbol, market, max_dist, ttl, seen ids, expected
    ("valid_buy", "good.json", T + 5, "XAUUSD", 2650.30, 0.50, 180, "", "OK"),
    ("valid_sell", "good_sell.json", T + 5, "XAUUSD", 2650.00, 0.50, 180, "", "OK"),
    ("tampered_entry", "tampered.json", T + 5, "XAUUSD", 2650.30, 0.50, 180, "", "HASH_MISMATCH"),
    ("partial_file", "partial.json", T + 5, "XAUUSD", 2650.30, 0.50, 180, "", "FILE_PARTIAL"),
    ("empty_file", "empty.json", T + 5, "XAUUSD", 2650.30, 0.50, 180, "", "FILE_PARTIAL"),
    ("missing_file", "does_not_exist.json", T + 5, "XAUUSD", 2650.30, 0.50, 180, "", "FILE_MISSING"),
    ("duplicate_id", "good.json", T + 5, "XAUUSD", 2650.30, 0.50, 180, "B-20261202-100000-0001", "DUPLICATE_ID"),
    ("created_in_future", "good.json", T - 60, "XAUUSD", 2650.30, 0.50, 180, "", "CREATED_IN_FUTURE"),
    ("future_within_tolerance", "good.json", T - 5, "XAUUSD", 2650.30, 0.50, 180, "", "OK"),
    ("expired", "good.json", T + 181, "XAUUSD", 2650.30, 0.50, 180, "", "EXPIRED"),
    ("last_valid_second", "good.json", T + 180, "XAUUSD", 2650.30, 0.50, 180, "", "OK"),
    ("ttl_too_long", "long_ttl.json", T + 5, "XAUUSD", 2650.30, 0.50, 180, "", "TTL_TOO_LONG"),
    ("wrong_symbol", "good.json", T + 5, "XAUUSD.m", 2650.30, 0.50, 180, "", "SYMBOL_MISMATCH"),
    ("direction_hold", "hold.json", T + 5, "XAUUSD", 2650.30, 0.50, 180, "", "DIRECTION_INVALID"),
    ("quality_degraded", "degraded.json", T + 5, "XAUUSD", 2650.30, 0.50, 180, "", "DATA_QUALITY_BAD"),
    ("price_moved_away", "good.json", T + 5, "XAUUSD", 2651.00, 0.50, 180, "", "PRICE_TOO_FAR"),
    ("schema_version_2", "version2.json", T + 5, "XAUUSD", 2650.30, 0.50, 180, "", "SCHEMA_INVALID"),
    ("missing_field", "missing_tp.json", T + 5, "XAUUSD", 2650.30, 0.50, 180, "", "SCHEMA_INVALID"),
    ("nested_object", "nested.json", T + 5, "XAUUSD", 2650.30, 0.50, 180, "", "SCHEMA_INVALID"),
    ("pipe_in_string", "pipe_in_id.json", T + 5, "XAUUSD", 2650.30, 0.50, 180, "", "SCHEMA_INVALID"),
]
with open(HERE / "decision_cases.csv", "w", newline="") as f:
    w = csv.writer(f, delimiter=";", lineterminator="\r\n")
    w.writerow(["name", "file", "now_utc", "symbol", "market_price", "max_entry_dist", "max_ttl", "seen_ids", "expected"])
    w.writerows(CASES)
# canonical string + hash of the good decision: MT5 must produce exactly these
(HERE / "hash_vector.txt").write_text(P.canonical(good) + "\n" + good["hash"] + "\n", encoding="ascii")
print(f"{len(CASES)} decision cases")
