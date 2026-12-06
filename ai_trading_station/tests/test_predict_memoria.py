import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))
from xai.predict import memoria as M  # noqa: E402


def bars(n, freq, seed=1):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2025-01-06", periods=n, freq=freq, tz="UTC")
    c = 2600 + np.cumsum(rng.normal(0, 1.5, n))
    o = np.r_[c[0], c[:-1]]
    h = np.maximum(o, c) + rng.random(n)
    lo = np.minimum(o, c) - rng.random(n)
    return pd.DataFrame({"open": o, "high": h, "low": lo, "close": c, "tick_volume": rng.integers(50, 500, n)}, index=idx)


def test_market_memory_counts_and_no_crash():
    m15, h1 = bars(96 * 120, "15min"), bars(24 * 300, "1h")
    mm = M.market_memory(m15, h1, {})
    assert mm["rompe_massimo_asia"]["casi"] > 20 and "riuscita_pct" in mm["rompe_massimo_asia"]
    assert mm["sweep_poi_inversione"]["casi"] > 5
    assert mm["dollaro_su_rendimenti_giu"]["casi"] == 0            # broker without DXY/US10Y: declared, not invented


def test_conditions_and_own_stats():
    fr = {"H1": bars(600, "1h"), "M15": bars(400, "15min")}
    c = M.conditions_now(fr, {}, fr["M15"].index[-1], [])
    assert c["sessione"] and c["fase"] and c["sweep_recente"] in ("si", "no")
    t = pd.DataFrame([{"R": 2.0, "verso": "BUY", "condizioni": "sessione=LONDON;sweep_recente=si"}] * 5 +
                     [{"R": -1.0, "verso": "SELL", "condizioni": "sessione=ASIA;sweep_recente=no"}] * 5)
    s = M.own_stats(t, [])
    assert s["migliori"][0]["R_medio"] == 2.0 and any(x["condizione"] == "sessione=ASIA" for x in s["peggiori"])


def test_manual_guard_keeps_stable_version():
    now = pd.Timestamp.now(tz="UTC")
    hist = [{"settimana": "A", "manuale": ["vecchio"], "dal": str(now - pd.Timedelta(days=14))},
            {"settimana": "B", "manuale": ["nuovo"], "dal": str(now - pd.Timedelta(days=7))}]
    t = pd.DataFrame({"chiusa": [str(now - pd.Timedelta(days=10))] * 8 + [str(now - pd.Timedelta(days=2))] * 8,
                      "R": [1.0] * 8 + [-1.0] * 8})
    man, h, note = M.manual_guard(hist, t, ["proposta"], "C")
    assert man == ["vecchio"] and "stabile" in note                 # worse version: back to the stable one
    t2 = t.assign(R=[-1.0] * 8 + [1.0] * 8)
    man2, _, note2 = M.manual_guard(hist, t2, ["proposta"], "C")
    assert man2 == ["proposta"] and note2 == ""
