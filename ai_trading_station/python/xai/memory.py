"""Persistent MARKET MEMORY (addendum §3, point 8). One SQLite file, searchable, updated incrementally: each
update processes only the bars after the last one stored (with a warm-up window for the indicators), so the whole
history is never re-analysed. Cases still open when the data ended are stored as unresolved and completed later.

What is stored, per data SOURCE (never mixed):
  cases   every raw signal of every strategy family (score, R:R, session, regime, causal features at the signal bar)
          and its outcome with the pessimistic execution model of the lab (lab.simulate: costs, stop first);
          one case at a time per family (no overlapping trades of the same family);
  events  structure: confirmed swings, BOS, CHOCH, FVG, order blocks, sweeps;
  zones   the support/resistance zones and liquidity of the last update (history.analyse), with their date.
Sources: BROKER_MT5 (the XAUUSD of YOUR broker: the reference for the final validation) and COMEX_FUTURES (gold
futures from Yahoo: additional research only, a different instrument with different prices, hours and volume).
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

from . import history as H, lab, sessions as SS, strategies as SE

SOURCES = {"BROKER_MT5": "XAUUSD spot del broker MT5 (prezzo bid, tick volume)",
           "COMEX_FUTURES": "futures oro COMEX GC=F da Yahoo (strumento diverso: solo ricerca aggiuntiva)"}
FEATS = ["vol_pct", "atr_ratio", "adx", "rsi", "dist_level_atr", "range_pos", "leg_atr", "er"]
SCHEMA = f"""
CREATE TABLE IF NOT EXISTS series(source TEXT, symbol TEXT, tf TEXT, first_t INTEGER, last_t INTEGER,
    n_bars INTEGER, provenance TEXT, updated_utc INTEGER, PRIMARY KEY(source, symbol, tf));
CREATE TABLE IF NOT EXISTS cases(id TEXT PRIMARY KEY, source TEXT, symbol TEXT, tf TEXT, t INTEGER, family TEXT,
    dir INTEGER, score REAL, rr REAL, session TEXT, regime TEXT, htf_align INTEGER, trend_align INTEGER,
    {", ".join(f"{k} REAL" for k in FEATS)}, entry REAL, sl REAL, tp REAL, resolved INTEGER, exit_t INTEGER,
    reason TEXT, r REAL, mfe REAL, mae REAL, risk_atr REAL, fwd_t INTEGER, fwd_atr REAL);
CREATE INDEX IF NOT EXISTS ix_cases ON cases(source, symbol, tf, family, dir, t);
CREATE TABLE IF NOT EXISTS events(source TEXT, symbol TEXT, tf TEXT, t INTEGER, kind TEXT, dir INTEGER, level REAL,
    extra TEXT, PRIMARY KEY(source, symbol, tf, t, kind, dir, level));
CREATE TABLE IF NOT EXISTS zones(source TEXT, symbol TEXT, asof INTEGER, data TEXT, PRIMARY KEY(source, symbol));
"""


FWD_BARS = 12        # forward move measured 12 bars after the signal close (direction-free description)
EXTRA_COLS = {"risk_atr": "REAL", "fwd_t": "INTEGER", "fwd_atr": "REAL"}


def connect(path: str | Path) -> sqlite3.Connection:
    con = sqlite3.connect(str(path))
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    have = {r["name"] for r in con.execute("PRAGMA table_info(cases)")}
    for k, t in EXTRA_COLS.items():                      # memory files created by an older version
        if k not in have:
            con.execute(f"ALTER TABLE cases ADD COLUMN {k} {t}")
    con.commit()
    return con


def _forward(f, i: int):
    """(fwd_t, fwd_atr): close FWD_BARS bars after the signal close minus the signal close, in ATR at the signal
    (positive = price went up). None until those bars exist."""
    j = i + FWD_BARS
    if j >= f.n or not f.atr[i] > 0:
        return None, None
    return _ts(f.t[j]), float((f.c[j] - f.c[i]) / f.atr[i])


def _ts(t) -> int:
    return int(pd.Timestamp(t).timestamp())


def _secs(idx: pd.DatetimeIndex) -> np.ndarray:
    return idx.as_unit("s").asi8               # whatever the stored resolution (ns, us, s)


def _check_source(source: str):
    if source not in SOURCES:
        raise ValueError(f"fonte sconosciuta {source}: usare {list(SOURCES)}")


def last_time(con, source, symbol, tf) -> int | None:
    r = con.execute("SELECT last_t FROM series WHERE source=? AND symbol=? AND tf=?", (source, symbol, tf)).fetchone()
    return r["last_t"] if r else None


def update(con, df: pd.DataFrame, source: str, symbol: str, tf: str, families: list[str] | None = None,
           warmup: int = 1500, bt: lab.BTConfig = lab.BTConfig(), provenance: str = "") -> dict:
    """Add the bars of df newer than the last stored one. df: CLOSED bars, UTC index. Returns counts."""
    _check_source(source)
    if df.empty:
        return {"new_bars": 0, "cases": 0, "events": 0, "resolved_later": 0}
    families = families or [k for k in SE.STANDARD if not SE.FAMILIES[k].needs]
    lt = last_time(con, source, symbol, tf)
    first_new = 0 if lt is None else int(np.searchsorted(_secs(df.index), lt, side="right"))
    # unresolved cases inside df: their bars must be in the window
    open_rows = con.execute("SELECT * FROM cases WHERE source=? AND symbol=? AND tf=? AND resolved=0",
                            (source, symbol, tf)).fetchall()
    fwd_rows = con.execute("SELECT id, t FROM cases WHERE source=? AND symbol=? AND tf=? AND (fwd_atr IS NULL OR "
                           "risk_atr IS NULL)", (source, symbol, tf)).fetchall()
    start_need = first_new
    if open_rows or fwd_rows:
        t_open = min(r["t"] for r in list(open_rows) + list(fwd_rows))
        start_need = min(start_need, int(np.searchsorted(_secs(df.index), t_open)))
    base = max(0, start_need - warmup)
    w = df.iloc[base:]
    f = SE.F(w)
    bias = lab.htf_bias(w)
    sess = SS.group_index(w.index)       # ASIA / LONDON / OVERLAP / NEW_YORK / OFF
    off = base
    # 1. complete the cases left open
    resolved_later = 0
    for r in open_rows:
        i = int(np.searchsorted(_secs(w.index), r["t"]))
        if i >= f.n or _ts(w.index[i]) != r["t"]:
            continue
        res = lab.simulate(f, i, r["dir"], r["sl"], r["tp"], bt)
        if res and res[4] != "OPEN":
            k, j, entry, xp, reason, rr, mfe, mae = res
            con.execute("UPDATE cases SET resolved=1, exit_t=?, reason=?, r=?, mfe=?, mae=? WHERE id=?",
                        (_ts(w.index[j]), reason, rr, mfe, mae, r["id"]))
            resolved_later += 1
    for r in fwd_rows:                                   # forward move / risk in ATR not known yet
        i = int(np.searchsorted(_secs(w.index), r["t"]))
        if i >= f.n or _ts(w.index[i]) != r["t"]:
            continue
        ft, fa = _forward(f, i)
        row = con.execute("SELECT entry, sl FROM cases WHERE id=?", (r["id"],)).fetchone()
        ra = abs(row["entry"] - row["sl"]) / f.atr[i] if f.atr[i] > 0 else None
        con.execute("UPDATE cases SET fwd_t=?, fwd_atr=?, risk_atr=? WHERE id=?", (ft, fa, ra, r["id"]))
    # 2. new cases (one open case per family at a time)
    busy = {}
    for row in con.execute("SELECT family, MAX(COALESCE(exit_t, 9e18)) AS e FROM cases WHERE source=? AND symbol=? "
                           "AND tf=? GROUP BY family", (source, symbol, tf)):
        busy[row["family"]] = row["e"]
    n_cases = 0
    cfg = SE.EngineConfig()
    for i in range(max(first_new - off, 210), f.n - 1):     # the last bar: next update (entry needs bar i+1)
        if not f.ok(i):
            continue
        ti = _ts(w.index[i])
        for name in families:
            fam = SE.FAMILIES[name]
            if busy.get(name, -1) >= ti:
                continue
            if cfg.use_regime_filter and "*" not in fam.regimes and f.regime[i] not in fam.regimes:
                continue
            for sg in fam.scan(f, i, cfg.params.get(name, fam.params)):
                if sg is None:
                    continue
                sg.score = SE.score(sg, f, int(bias[i]))
                res = lab.simulate(f, i, sg.direction, sg.sl, sg.tp, bt)
                if res is None:
                    continue
                k, j, entry, xp, reason, rr, mfe, mae = res
                cf = H.case_features(f, i, sg.direction, int(bias[i]))
                cid = f"{source}|{symbol}|{tf}|{ti}|{name}|{sg.direction}"
                resolved = int(reason != "OPEN")
                ft, fa = _forward(f, i)
                con.execute(f"INSERT OR IGNORE INTO cases VALUES ({','.join('?' * (25 + len(FEATS)))})",
                            (cid, source, symbol, tf, ti, name, sg.direction, sg.score, sg.rr, sess[i], cf["regime"],
                             cf["htf_align"], cf["trend_align"], *[cf[k] for k in FEATS], entry, sg.sl, sg.tp,
                             resolved, _ts(w.index[j]) if resolved else None, reason, rr if resolved else None,
                             mfe, mae, abs(entry - sg.sl) / f.atr[i] if f.atr[i] > 0 else None, ft, fa))
                busy[name] = _ts(w.index[j]) if resolved else 9e18
                n_cases += 1
                break
    # 3. structure events of the new bars
    rows = []
    lo_i = max(first_new - off, 0)
    for (cf, p, v) in f.S.swings_high:
        if cf >= lo_i:
            rows.append((_ts(w.index[cf]), "SWING_HIGH", 1, v, json.dumps({"pivot": str(w.index[p])})))
    for (cf, p, v) in f.S.swings_low:
        if cf >= lo_i:
            rows.append((_ts(w.index[cf]), "SWING_LOW", -1, v, json.dumps({"pivot": str(w.index[p])})))
    for e in f.S.events:
        if e["i"] >= lo_i:
            rows.append((_ts(w.index[e["i"]]), e["type"], e["dir"], e["level"], "{}"))
    for kind, items in (("FVG", f.S.fvgs), ("OB", f.S.order_blocks), ("SWEEP", f.S.sweeps)):
        for e in items:
            if e.get("i", -1) >= lo_i:
                lvl = e.get("level", e.get("ce", e.get("low", 0.0)))
                rows.append((_ts(w.index[e["i"]]), kind, int(e.get("dir", 0)), float(lvl),
                             json.dumps({k: v for k, v in e.items() if k not in ("i", "state")}, default=float)))
    con.executemany("INSERT OR IGNORE INTO events VALUES (?,?,?,?,?,?,?,?)",
                    [(source, symbol, tf, *r) for r in rows])
    con.execute("INSERT INTO series VALUES (?,?,?,?,?,?,?,strftime('%s','now')) ON CONFLICT(source,symbol,tf) DO "
                "UPDATE SET last_t=excluded.last_t, n_bars=MAX(series.n_bars, excluded.n_bars), "
                "updated_utc=excluded.updated_utc",
                (source, symbol, tf, _ts(df.index[0]), _ts(df.index[-2]) if len(df) > 1 else _ts(df.index[-1]),
                 len(df), provenance or SOURCES[source]))
    con.commit()
    return {"new_bars": len(df) - first_new, "cases": n_cases, "events": len(rows), "resolved_later": resolved_later}


def store_zones(con, source: str, symbol: str, frames: dict, now: pd.Timestamp) -> dict:
    """Snapshot of zones + liquidity + breakouts computed from the frames (history.analyse), dated `now`."""
    _check_source(source)
    a = H.analyse(frames, now)
    keep = {k: a[k] for k in ("zones", "liquidity", "breakouts_h1", "origin", "phase_h4") if k in a}
    con.execute("INSERT OR REPLACE INTO zones VALUES (?,?,?,?)", (source, symbol, _ts(now), json.dumps(keep, default=str)))
    con.commit()
    return keep


def cases(con, source: str, symbol: str, tf: str, family: str | None = None, direction: int | None = None,
          before: int | None = None) -> pd.DataFrame:
    """Resolved cases only, and (if `before` is given) only those whose outcome was KNOWN before that time:
    a search at time t never sees an outcome from its future."""
    _check_source(source)
    q, a = "SELECT * FROM cases WHERE source=? AND symbol=? AND tf=? AND resolved=1", [source, symbol, tf]
    if family:
        q, a = q + " AND family=?", a + [family]
    if direction:
        q, a = q + " AND dir=?", a + [direction]
    if before is not None:
        q, a = q + " AND exit_t < ?", a + [before]
    return pd.read_sql_query(q + " ORDER BY t", con, params=a)


def events(con, source, symbol, tf, since: int, kinds: tuple = ()) -> list[dict]:
    q = "SELECT * FROM events WHERE source=? AND symbol=? AND tf=? AND t>=?"
    a = [source, symbol, tf, since]
    if kinds:
        q += f" AND kind IN ({','.join('?' * len(kinds))})"
        a += list(kinds)
    return [dict(r) for r in con.execute(q + " ORDER BY t", a)]


def summary(con) -> list[dict]:
    out = []
    for s in con.execute("SELECT * FROM series ORDER BY source, symbol, tf"):
        n = con.execute("SELECT COUNT(*), SUM(resolved) FROM cases WHERE source=? AND symbol=? AND tf=?",
                        (s["source"], s["symbol"], s["tf"])).fetchone()
        ne = con.execute("SELECT COUNT(*) FROM events WHERE source=? AND symbol=? AND tf=?",
                         (s["source"], s["symbol"], s["tf"])).fetchone()[0]
        out.append({**dict(s), "first": str(pd.Timestamp(s["first_t"], unit="s")),
                    "last": str(pd.Timestamp(s["last_t"], unit="s")), "cases": n[0], "resolved": n[1] or 0, "events": ne})
    return out
