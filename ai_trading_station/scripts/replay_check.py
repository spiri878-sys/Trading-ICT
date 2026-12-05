"""Rigioca giorni veri del 2026: il Brain completo, con le barre costruite come le da' MT5 (ora server NY_CLOSE,
pausa giornaliera, weekend), deve aprire dove apre il laboratorio (stessa regola, stessa direzione).
Uso: python scripts/replay_check.py --data DIR   (risultato 05/12/2026: 789 casi, 788 uguali, 1 bloccato da SPIKE M5)"""
import sys, json, pathlib, shutil
ROOT = __import__("pathlib").Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python")); sys.path.insert(0, str(ROOT / "scripts"))
import numpy as np, pandas as pd
from xai import brain as B, intraday as ID
from xai.servertime import ServerClock
import intraday_search as IS, stress_test as T

S = sys.argv[sys.argv.index("--data") + 1]   # folder with B.parquet (MT5 M1 export) and broker_csv/
clk = ServerClock("NY_CLOSE")
b = pd.read_parquet(f"{S}/B.parquet")
secs = (pd.to_datetime(b["t"]) - pd.Timestamp("1970-01-01")).dt.total_seconds().astype("int64").to_numpy()
m1 = pd.DataFrame({k: b[k].to_numpy(float) for k in ("open", "high", "low", "close")}, index=clk.to_utc(secs))
h1 = pd.read_csv(f"{S}/broker_csv/XAUUSD_H1.csv.gz"); h1.index = pd.to_datetime(h1.utc, utc=True); h1 = h1[["open","high","low","close"]]
m15 = pd.read_csv(f"{S}/broker_csv/XAUUSD_M15.csv.gz"); m15.index = pd.to_datetime(m15.utc, utc=True); m15 = m15[["open","high","low","close"]]
AGG = {"open": "first", "high": "max", "low": "min", "close": "last"}

def server_resample(df, rule):
    sv = df.copy(); off = pd.to_timedelta([clk.offset_at(t) for t in df.index], unit="s")
    sv.index = df.index + off
    r = sv.resample(rule, label="left", closed="left").agg(AGG).dropna()
    r.index = clk.to_utc(((r.index.tz_localize(None) - pd.Timestamp("1970-01-01")).total_seconds()).astype("int64"))
    return r

print("preparo H4/D1 in ora server ...", flush=True)
H4 = server_resample(h1, "4h"); D1 = server_resample(h1, "1D")

class Real(B.Source):
    def __init__(self): self.now = None; self.clock = clk
    def _cut(self, df, sec):                        # closed bars only at self.now
        return df[df.index + pd.Timedelta(seconds=sec) <= pd.Timestamp(self.now, unit="s", tz="UTC")]
    def bars(self, tf, n):
        src = {"M1": (m1, 60), "M5": (m1.resample("5min").agg(AGG).dropna(), 300), "M15": (m15, 900),
               "M30": (m15.resample("30min").agg(AGG).dropna(), 1800), "H1": (h1, 3600), "H4": (H4, 14400), "D1": (D1, 86400)}[tf]
        return self._cut(*src).iloc[-n:]
    def quote(self):
        c = float(self._cut(m1, 60)["close"].iloc[-1])
        return {"bid": c, "ask": c + 0.09, "time": self.now - 1, "last_change": self.now - 1, "point": 0.01,
                "spread_median": 9, "market_open": True}
    def ticks(self, s): return None
    def forming(self, tf): return None

# lab signals in 2026 (same rules, trend D1+H4)
IS.init(f"{S}/broker_csv", "fixed")
g, x = IS.G["g"], IS.G["x"]
X = {k: x[k].to_numpy() for k in ("d1", "h4", "h1")}
lab = []
for r in ID.LIVE_RULES:
    s = IS.apply_filter(IS.G["sigs"][r], "d1_h4", X)
    for i in np.nonzero(s)[0]:
        if g.index[i] >= pd.Timestamp("2026-02-01", tz="UTC") and g.index[i] < pd.Timestamp("2026-10-18", tz="UTC"):
            lab.append((g.index[i], r, int(s[i])))
lab.sort()
rng = np.random.default_rng(0)
pick = lab
idx2026 = g.index[(g.index >= pd.Timestamp("2026-02-01", tz="UTC")) & (g.index < pd.Timestamp("2026-10-18", tz="UTC"))]
sigset = {t for t, _, _ in lab}
quiet = [t for t in rng.choice(idx2026, 400, replace=False) if t not in sigset][:300]
ok = bad = 0
src = Real()
work = pathlib.Path(f"{S}/replay_real"); shutil.rmtree(work, ignore_errors=True); work.mkdir()
cfg = json.load(open(ROOT / "config" / "service.example.json"))["brain"]
cfg.update(memory_path="", market_context=False)
cases = [(t, r, d) for t, r, d in pick] + [(pd.Timestamp(t), None, 0) for t in quiet]
for t, r, d in cases:
    now = int((t + pd.Timedelta(minutes=15)).timestamp()) + 5
    src.now = now
    for f in work.glob("*.json"): f.unlink()
    (work / "exec_state.json").write_text(json.dumps({"heartbeat_utc": now - 2, "status": "READY", "kill_switch": 0,
                                                      "pos_present": 0, "is_real": 0, "equity": 10000, "trades_today": 0}))
    bc = B.BrainConfig(**{**cfg, "strategies": [B.StrategyEntry(**s) for s in cfg["strategies"]]})
    bc.memory_path = None
    st = B.Brain(bc, src, work).cycle(now)
    dec = json.loads((work / "decision.json").read_text()) if (work / "decision.json").exists() else None
    got = (dec["setup"], 1 if dec["direction"] == "BUY" else -1) if dec else None
    exp = (r, d) if r else None
    # several lab rules may fire on the same bar: the Brain takes the first in priority order
    same_bar = [(rr, dd) for tt, rr, dd in lab if tt == t]
    exp_first = sorted(same_bar, key=lambda z: ID.LIVE_RULES.index(z[0]))[0] if same_bar else None
    good = got == exp_first
    ok += good; bad += not good
    if not good:
        print("DIVERSO", t, "lab", exp_first, "brain", got, st["robot"], st["reasons"][:2], st["quality"])
print(f"casi {len(cases)}: uguali {ok}, diversi {bad}")
