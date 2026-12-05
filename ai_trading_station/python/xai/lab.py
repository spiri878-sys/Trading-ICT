"""Research Lab (lifecycle steps 3-8 + drift): backtest with costs, out-of-sample, walk-forward, Monte Carlo,
parameter perturbation, random benchmark, ablation A/B/C, drift monitor, promotion gate.

Execution model (pessimistic on purpose):
- signal on the CLOSE of bar i, entry at the OPEN of bar i+1 plus half spread plus slippage (against us);
- stop and target checked from the entry bar on; if both are touched in the same bar the STOP wins;
- a gap beyond the stop fills at the open (worse than the stop);
- exit after `max_hold` bars at the close; costs = spread + 2 x slippage + commission, all in price units;
- one position at a time, max trades per UTC day, cooldown bars after a loss. The lot never changes:
  results are in R (multiples of the initial risk) and in price units per 1 unit of size.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace

import numpy as np
import pandas as pd

from . import strategies as SE
from . import ta


@dataclass
class Costs:
    spread: float = 0.30        # USD per oz, typical retail XAUUSD; the broker's real value replaces it in demo
    slippage: float = 0.10      # per side
    commission: float = 0.0     # per round turn, price units


@dataclass
class BTConfig:
    max_hold: int = 48
    max_trades_day: int = 5
    cooldown_after_loss: int = 1
    break_even_at_r: float = 0.0          # 0 = off; Guardian-like move of the stop to entry at +x R
    costs: Costs = field(default_factory=Costs)


@dataclass
class Trade:
    family: str
    direction: int
    i_signal: int
    t_entry: pd.Timestamp
    entry: float
    sl: float
    tp: float
    exit: float
    t_exit: pd.Timestamp
    reason: str
    r: float                    # net R multiple after costs
    score: float
    confluence: str


def htf_bias(df: pd.DataFrame) -> np.ndarray:
    """Daily bias known at each bar: from COMPLETED daily bars only (EMA20 vs EMA50 and EMA20 slope)."""
    d = df.resample("1D").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    e20, e50 = ta.ema(d["close"], 20), ta.ema(d["close"], 50)
    b = np.where((e20 > e50) & (e20 > e20.shift(3)), 1, np.where((e20 < e50) & (e20 < e20.shift(3)), -1, 0))
    b = pd.Series(b, index=d.index).shift(1)          # the bias of day d is usable only from day d+1
    day = df.index.normalize()
    return pd.Series(day, index=df.index).map(b).fillna(0).astype(int).to_numpy()


def d1_dir(df: pd.DataFrame) -> np.ndarray:
    """SE.d1_direction known at each bar: daily closes of COMPLETED days only (day d usable from day d+1)."""
    d = df["close"].resample("1D").last().dropna()
    e200 = ta.ema(d, 200)
    r20 = d / d.shift(20) - 1
    v = pd.Series(np.where((d > e200) & (r20 > 0), 1, np.where((d < e200) & (r20 < 0), -1, 0)), index=d.index)
    v.iloc[:220] = 0
    v = v.shift(1)
    return pd.Series(df.index.normalize(), index=df.index).map(v).fillna(0).astype(int).to_numpy()


def intermarket_ctx(f: SE.F, window: int = 120) -> np.ndarray:
    """Causal context from the driver (DXY): gold and DXY are usually inversely correlated. If DXY is falling over
    the last 24 bars and the rolling correlation is negative -> SUPPORTIVE_BUY, rising -> SUPPORTIVE_SELL."""
    out = np.array([""] * f.n, dtype=object)
    if f.driver is None:
        return out
    g = pd.Series(np.log(f.c)).diff()
    d = pd.Series(np.log(f.driver)).diff()
    corr = g.rolling(window, min_periods=60).corr(d).to_numpy()
    mom = pd.Series(f.driver).pct_change(24).to_numpy()
    for i in range(f.n):
        if np.isnan(corr[i]) or np.isnan(mom[i]) or corr[i] > -0.2:
            out[i] = "MIXED" if not np.isnan(corr[i]) else ""
        else:
            out[i] = "SUPPORTIVE_BUY" if mom[i] < 0 else "SUPPORTIVE_SELL"
    return out


def simulate(f: SE.F, i: int, d: int, sl: float, tp: float, bt: BTConfig = BTConfig()):
    """One trade with the pessimistic execution model. Signal at the close of bar i.
    Returns (k_entry, j_exit, entry, exit, reason, r, mfe_r, mae_r) or None if the entry is impossible.
    mfe/mae = best/worst excursion in R reached before the exit (diagnostics for the memory)."""
    c = bt.costs
    k = i + 1
    if k >= f.n:
        return None
    entry = f.o[k] + d * (c.spread / 2 + c.slippage)
    risk = (entry - sl) * d
    if risk <= 0 or (tp - entry) * d <= 0:
        return None
    sl0, exit_px, reason, j, be_done = sl, None, "TIME", k, False
    mfe = mae = 0.0
    while j <= min(k + bt.max_hold - 1, f.n - 1):
        o, h, l, cl = f.o[j], f.h[j], f.l[j], f.c[j]
        if d == 1 and l <= sl:
            exit_px, reason = (min(o, sl) if j > k else sl), ("BE" if be_done else "SL")
        elif d == -1 and h >= sl:
            exit_px, reason = (max(o, sl) if j > k else sl), ("BE" if be_done else "SL")
        elif (d == 1 and h >= tp) or (d == -1 and l <= tp):
            exit_px, reason = tp, "TP"
        mfe = max(mfe, ((h if d == 1 else l) - entry) * d / risk)
        mae = min(mae, ((l if d == 1 else h) - entry) * d / risk)
        if exit_px is not None:
            break
        if bt.break_even_at_r > 0 and not be_done and (cl - entry) * d >= bt.break_even_at_r * risk:
            sl, be_done = entry + d * 0.05 * risk, True        # from the NEXT bar on
        j += 1
    if exit_px is None:
        j = min(j, f.n - 1)
        exit_px = f.c[j]
        if j == f.n - 1 and j < k + bt.max_hold - 1:
            reason = "OPEN"                                    # not resolved yet: the data ends
    exit_px -= d * (c.spread / 2 + c.slippage)
    r = ((exit_px - entry) * d - c.commission) / risk
    return k, j, entry, exit_px, reason, r, mfe, mae


def backtest(f: SE.F, families: list[str], ecfg: SE.EngineConfig = SE.EngineConfig(), bt: BTConfig = BTConfig(),
             bias: np.ndarray | None = None, im: np.ndarray | None = None, start: int = 0, end: int | None = None,
             d1dir: np.ndarray | None = None) -> list[Trade]:
    end = f.n - 1 if end is None else min(end, f.n - 1)
    trades: list[Trade] = []
    i = max(start, 210)
    day_count: dict = {}
    cool_until = -1
    while i < end:
        if i <= cool_until or day_count.get(f.day[i], 0) >= bt.max_trades_day:
            i += 1
            continue
        p = SE.evaluate(f, i, families, ecfg, int(bias[i]) if bias is not None else 0,
                        im[i] if im is not None else "", int(d1dir[i]) if d1dir is not None else None)
        if p.action == "WAIT":
            i += 1
            continue
        s = p.signal
        res = simulate(f, i, s.direction, s.sl, s.tp, bt)
        if res is None:                                    # the open already jumped past stop/target: skip
            i += 1
            continue
        k, j, entry, exit_px, reason, r, _, _ = res
        d = s.direction
        trades.append(Trade(s.family, d, i, f.t[k], entry, s.sl, s.tp, exit_px, f.t[j], reason, r, s.score,
                            ",".join(s.confluence)))
        day_count[f.day[k]] = day_count.get(f.day[k], 0) + 1
        cool_until = j + (bt.cooldown_after_loss if r < 0 else 0)
        i = j + 1
    return trades


# ------------------------------------------------------------------ metrics


def metrics(trades: list[Trade]) -> dict:
    if not trades:
        return {"n": 0}
    r = np.array([t.r for t in trades])
    eq = np.cumsum(r)
    dd = float(np.max(np.maximum.accumulate(np.r_[0, eq]) - np.r_[0, eq]))
    gains, losses = r[r > 0].sum(), -r[r < 0].sum()
    years = pd.Series(r, index=[t.t_entry.year for t in trades]).groupby(level=0).sum()
    days = (trades[-1].t_entry - trades[0].t_entry).days or 1
    return {"n": len(r), "win_rate": float((r > 0).mean()), "expectancy_r": float(r.mean()),
            "pf": float(gains / losses) if losses > 0 else float("inf"), "total_r": float(r.sum()), "max_dd_r": dd,
            "years_positive": float((years > 0).mean()), "by_year": {int(k): round(float(v), 2) for k, v in years.items()},
            "trades_per_week": round(len(r) / days * 7, 2)}


def monte_carlo(trades: list[Trade], n: int = 2000, seed: int = 0) -> dict:
    """Bootstrap of the trade sequence (with replacement): distribution of total R and max drawdown."""
    if len(trades) < 10:
        return {"ok": False}
    r = np.array([t.r for t in trades])
    rng = np.random.default_rng(seed)
    tot, dds = np.empty(n), np.empty(n)
    for k in range(n):
        x = rng.choice(r, len(r), replace=True)
        eq = np.r_[0, np.cumsum(x)]
        tot[k], dds[k] = eq[-1], np.max(np.maximum.accumulate(eq) - eq)
    return {"ok": True, "total_p5": float(np.percentile(tot, 5)), "total_p50": float(np.median(tot)),
            "dd_p95": float(np.percentile(dds, 95)), "prob_loss": float((tot < 0).mean())}


def random_benchmark(f: SE.F, trades: list[Trade], bt: BTConfig = BTConfig(), n: int = 200, seed: int = 1) -> dict:
    """Same number of trades, same stop/target distances in ATR, random bars and random directions.
    p = share of random runs whose expectancy >= the strategy's."""
    if len(trades) < 10:
        return {"ok": False}
    rng = np.random.default_rng(seed)
    real = np.mean([t.r for t in trades])
    geo = [(abs(t.entry - t.sl) / f.atr[t.i_signal], abs(t.tp - t.entry) / f.atr[t.i_signal]) for t in trades]
    c = bt.costs
    exp = []
    for _ in range(n):
        rs = []
        for (sd, td) in geo:
            i = int(rng.integers(210, f.n - bt.max_hold - 2))
            d = 1 if rng.random() < 0.5 else -1
            k = i + 1
            e = f.o[k] + d * (c.spread / 2 + c.slippage)
            sl, tp = f.c[i] - d * sd * f.atr[i], f.c[i] + d * td * f.atr[i]
            risk = (e - sl) * d
            if risk <= 0:
                continue
            x = f.c[min(k + bt.max_hold - 1, f.n - 1)]
            for j in range(k, min(k + bt.max_hold, f.n)):
                if (d == 1 and f.l[j] <= sl) or (d == -1 and f.h[j] >= sl):
                    x = sl
                    break
                if (d == 1 and f.h[j] >= tp) or (d == -1 and f.l[j] <= tp):
                    x = tp
                    break
            x -= d * (c.spread / 2 + c.slippage)
            rs.append((x - e) * d / risk)
        exp.append(np.mean(rs))
    exp = np.array(exp)
    return {"ok": True, "real": float(real), "random_mean": float(exp.mean()), "p_value": float((exp >= real).mean())}


def perturb(f: SE.F, families: list[str], ecfg: SE.EngineConfig, bt: BTConfig, bias, im, start, end,
            rr_values=(1.6, 2.0, 2.4), score_values=(55, 60, 65)) -> dict:
    """Parameter perturbation (+-20% on R:R, +-5 on the score threshold): share of variants still positive."""
    res = []
    for rr in rr_values:
        for ms in score_values:
            params = {k: dict(SE.FAMILIES[k].params, rr=rr) for k in families}
            cfg = replace(ecfg, min_score=ms, params=params)
            m = metrics(backtest(f, families, cfg, bt, bias, im, start, end))
            res.append({"rr": rr, "min_score": ms, "n": m.get("n", 0), "exp": m.get("expectancy_r", float("nan"))})
    ok = [x for x in res if x["n"] >= 20]
    return {"variants": res, "share_positive": float(np.mean([x["exp"] > 0 for x in ok])) if ok else 0.0}


def walk_forward(f: SE.F, families: list[str], bt: BTConfig, bias, im, n_folds: int = 4,
                 rr_grid=(1.5, 2.0, 3.0), min_is_trades: int = 15) -> dict:
    """Anchored walk-forward: the first 40% of bars is the first in-sample; the rest is split in n_folds OOS
    windows. For each fold the R:R with the best in-sample expectancy is chosen and applied, unchanged, to the
    next OOS window. Only the OOS trades are reported."""
    first = 210 + int(0.4 * (f.n - 210))
    edges = np.linspace(first, f.n - 1, n_folds + 1).astype(int)
    oos, chosen = [], []
    for a, b in zip(edges[:-1], edges[1:]):
        best, best_e = None, -np.inf
        for rr in rr_grid:
            cfg = SE.EngineConfig(params={k: dict(SE.FAMILIES[k].params, rr=rr) for k in families})
            m = metrics(backtest(f, families, cfg, bt, bias, im, 210, a))
            if m.get("n", 0) >= min_is_trades and m["expectancy_r"] > best_e:
                best, best_e = rr, m["expectancy_r"]
        if best is None:
            chosen.append(None)
            continue
        chosen.append(best)
        cfg = SE.EngineConfig(params={k: dict(SE.FAMILIES[k].params, rr=best) for k in families})
        oos += backtest(f, families, cfg, bt, bias, im, a, b)
    return {"chosen_rr": chosen, "oos": metrics(oos), "trades": oos}


# ------------------------------------------------------------------ drift and gate


@dataclass
class DriftMonitor:
    """Live/demo degradation check against the validated OOS expectancy.
    SUSPEND if the rolling expectancy of the last `window` trades is below `ratio` x reference,
    or if the CUSUM of (reference - r) exceeds `h` R (persistent under-performance)."""
    reference: float
    window: int = 30
    ratio: float = 0.5
    h: float = 6.0
    rs: list = field(default_factory=list)
    cusum: float = 0.0

    def add(self, r: float) -> str:
        self.rs.append(r)
        self.cusum = max(0.0, self.cusum + (self.reference - r) - 0.25)
        if self.cusum > self.h:
            return "SUSPEND: CUSUM"
        if len(self.rs) >= self.window and np.mean(self.rs[-self.window:]) < self.ratio * self.reference:
            return "SUSPEND: expectancy"
        return "OK"


GATE = {"n_oos": 200, "expectancy_r": 0.10, "pf": 1.25, "years_positive": 0.70, "p_random": 0.05, "mc_p5": 0.0,
        "perturb_share": 0.70}


def gate(oos: dict, mc: dict, rnd: dict, pert: dict) -> dict:
    """Promotion criteria to DEMO (docs/02). Each criterion reported, nothing rounded up."""
    chk = {
        "n_oos": (oos.get("n", 0), oos.get("n", 0) >= GATE["n_oos"]),
        "expectancy_r": (oos.get("expectancy_r"), (oos.get("expectancy_r") or -9) > GATE["expectancy_r"]),
        "pf": (oos.get("pf"), (oos.get("pf") or 0) > GATE["pf"]),
        "years_positive": (oos.get("years_positive"), (oos.get("years_positive") or 0) >= GATE["years_positive"]),
        "p_random": (rnd.get("p_value"), rnd.get("ok", False) and rnd["p_value"] < GATE["p_random"]),
        "mc_p5": (mc.get("total_p5"), mc.get("ok", False) and mc["total_p5"] > GATE["mc_p5"]),
        "perturb_share": (pert.get("share_positive"), pert.get("share_positive", 0) >= GATE["perturb_share"]),
    }
    return {"pass": all(v[1] for v in chk.values()), "checks": chk}
