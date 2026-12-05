"""M1 protocol: shared vectors + atomic write."""
import csv
from pathlib import Path

import pytest

from xai import protocol as P

V = Path(__file__).parent / "xai_vectors"
ROWS = list(csv.DictReader(open(V / "decision_cases.csv"), delimiter=";"))


@pytest.mark.parametrize("row", ROWS, ids=[r["name"] for r in ROWS])
def test_decision_vectors(row):
    ctx = P.Context(now_utc=int(row["now_utc"]), symbol=row["symbol"], market_price=float(row["market_price"]),
                    max_entry_dist=float(row["max_entry_dist"]), max_ttl_sec=int(row["max_ttl"]),
                    seen_ids={s for s in row["seen_ids"].split(",") if s})
    code, d = P.read_decision(V / "decisions" / row["file"], ctx)
    assert code == row["expected"]
    assert (d is not None) == (code == "OK")


def test_hash_vector_is_stable():
    canon, h = (V / "hash_vector.txt").read_text().splitlines()
    assert P.sha256_hex(canon) == h


def test_atomic_write_never_leaves_partial(tmp_path):
    d = P.make_decision(decision_id="X", created_at=100, expires_at=200, symbol="XAUUSD", direction="BUY",
                        setup="A", entry=1.0, sl=0.5, tp=2.0)
    f = tmp_path / "XAI_decision.json"
    P.write_atomic(f, P.to_json(d))
    assert not (tmp_path / "XAI_decision.json.tmp").exists()
    code, back = P.parse(f.read_text())
    assert code == "OK" and back["hash"] == d["hash"]


def test_every_field_is_covered_by_hash():
    d = P.make_decision(decision_id="X", created_at=100, expires_at=200, symbol="XAUUSD", direction="BUY",
                        setup="A", entry=1.0, sl=0.5, tp=2.0)
    for k in P.FIELDS:
        t = dict(d)
        t[k] = t[k] + 1 if isinstance(t[k], (int, float)) else t[k] + "x"
        if k in ("schema", "version"):
            continue  # rejected earlier as SCHEMA_INVALID
        assert P.parse(P.to_json(t))[0] == "HASH_MISMATCH", k
