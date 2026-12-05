"""Control Room commands: shared wire vectors. The dashboard can request settings but never bypass the Executor."""
import csv
from pathlib import Path

import pytest

from xai import commands as C

V = Path(__file__).parent / "xai_vectors"
ROWS = list(csv.DictReader(open(V / "command_cases.csv"), delimiter=";"))


def ctx(seen):
    return C.ExecContext(now=1796205600, vol_min=0.01, vol_max=100, vol_step=0.01, max_lot_cap=0.10, fixed_lot=0.02,
                         risk={"daily_loss_pct": 1.0, "weekly_loss_pct": 3.0, "max_drawdown_pct": 5.0,
                               "max_risk_per_trade_pct": 0.5},
                         strategy_status={"BREAKOUT": "APPROVED", "FVG": "SHADOW"},
                         seen={s for s in seen.split(",") if s})


@pytest.mark.parametrize("row", ROWS, ids=[r["name"] for r in ROWS])
def test_command_vectors(row):
    wire = (V / "commands" / row["file"]).read_text()
    assert C.validate(wire, b"local-user-secret", ctx(row["seen_ids"])) == row["expected"]
