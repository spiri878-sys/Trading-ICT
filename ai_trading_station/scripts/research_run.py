"""Run the research lab on the cached real data and write research/RISULTATI_LAB.md (+ .json).

Data: COMEX gold futures (GC=F, Yahoo) as a proxy of XAUUSD (declared), DXY as intermarket driver.
H1: ~2.4 years (Yahoo intraday limit). D1: since 2000 (robustness on a different timeframe).
Usage: python scripts/research_run.py                 (cached Yahoo/FRED data, see datafeed.cache_all)
       python scripts/research_run.py --csv DIR        (broker history exported by vps_kit/ESPORTA_DATI.bat)
       python scripts/research_run.py --mt5 XAUUSD     (on the VPS: years of the broker's own XAUUSD H1/M15 bars;
                                                        DXY driver if the broker offers a symbol, e.g. --dxy USDX)
"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))

import numpy as np  # noqa: E402

from xai import datafeed as D, lab as L, strategies as SE  # noqa: E402

OUT = ROOT / "research"


def fmt(x, nd=2):
    return "-" if x is None or (isinstance(x, float) and np.isnan(x)) else (f"{x:.{nd}f}" if isinstance(x, float) else str(x))


MT5 = {}
CSV = {}
SUF = [""]
COSTS = [None]


def load(tf):
    if CSV:
        import pandas as pd  # noqa: PLC0415
        name = {"1h": "H1", "15m": "M15", "1d": "D1"}[tf]
        g = pd.read_csv(Path(CSV["dir"]) / f"{CSV['symbol']}_{name}.csv.gz")
        if CSV["clock"] is None:                                         # file already in UTC (column utc)
            g.index = pd.to_datetime(g["utc"], utc=True)
        else:                                                            # UTC from the broker's own server time
            g.index = CSV["clock"].to_utc(g["time_server"].to_numpy())
        if CSV.get("since"):
            g = g[g.index >= pd.Timestamp(CSV["since"], tz="UTC")]
        g.index.name = "utc"
        g = g.rename(columns={"tick_volume": "volume"})[["open", "high", "low", "close", "volume", "spread"]]
        return g, None
    if MT5:
        g = D.mt5_bars(MT5["symbol"], {"1h": "H1", "15m": "M15", "1d": "D1"}[tf], MT5["bars"], MT5["clock"])
        g = g.rename(columns={"tick_volume": "volume"})
        dx = None
        if MT5.get("dxy"):
            dx = D.mt5_bars(MT5["dxy"], {"1h": "H1", "15m": "M15", "1d": "D1"}[tf], MT5["bars"], MT5["clock"])["close"]
        return g, dx
    return D.load("GOLD_FUT", tf), D.load("DXY", tf)["close"]


def study(tf: str, max_hold: int):
    g, dx = load(tf)
    f = SE.F(g, dx) if dx is not None else SE.F(g)
    bias = L.htf_bias(g) if tf in ("1h", "15m") else None
    im = L.intermarket_ctx(f) if dx is not None else None
    bt = L.BTConfig(max_hold=max_hold, costs=COSTS[0] or L.Costs())
    fams = list(SE.STANDARD)          # TREND_FOLLOW_H4 has its own test (scripts/trend_follow.py)
    rows = []
    for fam in fams:
        wf = L.walk_forward(f, [fam], bt, bias, im)
        tr = wf["trades"]
        oos = wf["oos"]
        mc = L.monte_carlo(tr)
        rnd = L.random_benchmark(f, tr, bt)
        first = 210 + int(0.4 * (f.n - 210))
        pert = L.perturb(f, [fam], SE.EngineConfig(), bt, bias, im, first, f.n - 1)
        gt = L.gate(oos, mc, rnd, pert)
        allm = L.metrics(L.backtest(f, [fam], SE.EngineConfig(), bt, bias, im))
        rows.append({"family": fam, "all_n": allm.get("n", 0), "all_exp": allm.get("expectancy_r"), "oos": oos, "mc": mc, "rnd": rnd, "pert_share": pert["share_positive"],
                     "chosen_rr": wf["chosen_rr"], "gate": gt["pass"],
                     "failed": [k for k, v in gt["checks"].items() if not v[1]]})
    # ablation on the portfolio of all families (OOS part only, fixed rr 2.0)
    first = 210 + int(0.4 * (f.n - 210))
    abl = {}
    variants = {
        "A_tecnica": (SE.EngineConfig(use_regime_filter=False, use_htf_filter=False), None, None),
        "B_tecnica+regime+HTF": (SE.EngineConfig(), bias, None),
        "C_B+intermarket": (SE.EngineConfig(), bias, im),
    }
    for name, (cfg, b, m) in variants.items():
        tr = L.backtest(f, fams, cfg, bt, b, m, first, f.n - 1)
        abl[name] = L.metrics(tr)
    return {"tf": tf, "bars": f.n, "first": str(g.index[0]), "last": str(g.index[-1]), "rows": rows, "ablation": abl}


def main():
    t0 = time.time()
    a = sys.argv[1:]
    if "--csv" in a:                                  # broker history exported by vps_kit (ESPORTA_DATI.bat)
        from xai.servertime import ServerClock  # noqa: PLC0415
        CSV.update(dir=a[a.index("--csv") + 1], symbol=a[a.index("--symbol") + 1] if "--symbol" in a else "XAUUSD",
                   clock=ServerClock(a[a.index("--server-time") + 1]) if "--server-time" in a else None,
                   since=a[a.index("--since") + 1] if "--since" in a else None)
        SUF[0] = "_" + (a[a.index("--tag") + 1] if "--tag" in a else "BROKER")
        if "--costs" in a and a[a.index("--costs") + 1] == "vantage":      # spread 0.09 $ measured on Vantage M1
            COSTS[0] = L.Costs(spread=0.12, slippage=0.05, commission=0.07)
        tfs = a[a.index("--tf") + 1].split(",") if "--tf" in a else ["15m", "1h"]
        res = [study(tf, {"15m": 64, "1h": 48}[tf]) for tf in tfs]
    elif "--mt5" in a:
        from xai.servertime import ServerClock  # noqa: PLC0415
        MT5.update(symbol=a[a.index("--mt5") + 1], bars=int(a[a.index("--bars") + 1]) if "--bars" in a else 60000,
                   dxy=a[a.index("--dxy") + 1] if "--dxy" in a else None,
                   clock=ServerClock(a[a.index("--server-time") + 1] if "--server-time" in a else "NY_CLOSE"))
        with D.mt5_session(MT5["symbol"]):           # initialize + symbol check + shutdown (A2)
            res = [study("15m", 64), study("1h", 48)]
    else:
        res = [study("1h", 48), study("1d", 20)]
    (OUT / f"risultati_lab{SUF[0]}.json").write_text(json.dumps(res, indent=1, default=str))
    L_ = ["# Risultati del laboratorio di ricerca (dati reali)", "",
          f"Generato da `scripts/research_run.py` in {time.time() - t0:.0f} s. Dati: "
          + (f"storico del broker esportato da MT5 ({CSV['symbol']}, cartella {CSV['dir']}), regola oraria "
             f"{CSV['clock'].rule if CSV['clock'] else 'colonna utc'}, nessun driver intermarket. " if CSV else
             f"barre del broker MT5 ({MT5['symbol']}), driver {MT5.get('dxy') or 'nessuno'}. " if MT5 else
             "futures oro COMEX (GC=F, Yahoo) come **proxy** di XAUUSD (base e orari diversi dallo spot del broker); "
             "DXY come driver intermarket. ") +
          (f"Costi: spread {COSTS[0].spread} $ + slittamento {COSTS[0].slippage} $ per lato + commissione "
           f"{COSTS[0].commission} $ a operazione. " if COSTS[0] else "Costi: spread 0,30 $ + slittamento 0,10 $ per lato. ") + "Ingresso all'apertura della barra dopo il segnale; "
          "se stop e target sono toccati nella stessa barra vince lo stop. Solo risultati **fuori campione** "
          "(walk-forward ancorato, 4 finestre, R:R scelto solo sul passato).", "",
          "Criteri per passare in DEMO (docs/02): >=200 trade OOS, aspettativa >0,10R, PF >1,25, >=70% anni "
          "positivi, batte il caso p<0,05, Monte Carlo p5 >0, >=70% varianti di parametri positive.", "",
          "Attenzione ai test multipli: 18 famiglie x 2 timeframe = 36 prove; con p<0,05 ci si aspetta circa 2 "
          "'successi' per puro caso. Un p del caso di 0,03 su una sola famiglia NON basta da solo (Bonferroni: "
          "servirebbe p<0,0014). Trade OOS = 0 significa che nel primo periodo di prova la famiglia ha dato meno "
          "di 15 trade: campione troppo piccolo per scegliere i parametri, non un risultato.", ""]
    for r in res:
        L_ += [f"## Timeframe {r['tf']} — {r['bars']} barre, {r['first'][:10]} → {r['last'][:10]}", "",
               "| Famiglia | Trade tutto il periodo (in campione) | Aspett. R in campione | Trade OOS | Win% | Aspett. R | PF | Max DD R | Anni + | p caso | MC p5 R | Varianti + | Esito | Criteri mancati |",
               "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for x in sorted(r["rows"], key=lambda x: -(x["oos"].get("expectancy_r") or -9)):
            o = x["oos"]
            L_.append(f"| {x['family']} | {x['all_n']} | {fmt(x['all_exp'])} | {o.get('n', 0)} | {fmt(100 * o['win_rate'], 0) if o.get('n') else '-'} | "
                      f"{fmt(o.get('expectancy_r'))} | {fmt(o.get('pf'))} | {fmt(o.get('max_dd_r'), 1)} | "
                      f"{fmt(o.get('years_positive'))} | {fmt(x['rnd'].get('p_value'))} | {fmt(x['mc'].get('total_p5'), 1)} | "
                      f"{fmt(x['pert_share'])} | {'**DEMO**' if x['gate'] else 'NO'} | {', '.join(x['failed'])} |")
        L_ += ["", "Ablation sul portafoglio di tutte le famiglie (parte fuori campione, R:R 2):", "",
               "| Variante | Trade | Aspett. R | PF | Max DD R | Trade/settimana |", "|---|---|---|---|---|---|"]
        for k, m in r["ablation"].items():
            L_.append(f"| {k} | {m.get('n', 0)} | {fmt(m.get('expectancy_r'))} | {fmt(m.get('pf'))} | "
                      f"{fmt(m.get('max_dd_r'), 1)} | {fmt(m.get('trades_per_week'))} |")
        L_.append("")
    (OUT / f"RISULTATI_LAB{SUF[0]}.md").write_text("\n".join(L_) + "\n")
    print("\n".join(L_))


if __name__ == "__main__":
    main()
