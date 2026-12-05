"""Portafoglio intraday (regole di scripts/intraday_search.py unite, una posizione alla volta). Uso: python scripts/intraday_portfolio.py fixed|rel (percorso CSV nel codice: adattarlo)."""
import sys; sys.path.insert(0,"scripts")
import intraday_search as S, numpy as np, pandas as pd
S.init("/tmp/claude-0/s/682887685309/scratchpad/broker_csv", sys.argv[1])
g,x=S.G["g"],S.G["x"]; o,h,l,c=(g[k].to_numpy() for k in ("open","high","low","close")); a=x["atr"].to_numpy()
X={k:x[k].to_numpy() for k in ("d1","h4","h1")}
def port(rules, tp=3.0, hold=48, filt="d1_h4", maxday=None):
    sig=np.zeros(len(c),np.int64)
    for r in rules: s=S.apply_filter(S.G["sigs"][r],filt,X); sig=np.where(sig==0,s,sig)
    sd=np.clip(np.where(sig==1,S.G["sl_l"],S.G["sl_s"]),0.5*a,3*a); sd=np.where(np.isfinite(sd),sd,0)
    ti,td,tr=S.simulate(o,h,l,c,sig,sd,tp,hold,S.G["costs"])
    t=g.index[ti]; df=pd.DataFrame({"t":t,"d":td,"r":tr})
    out=[]
    for k,(A,B) in S.PERIODS.items():
        m=df[(df.t>=pd.Timestamp(A,tz="UTC"))&(df.t<pd.Timestamp(B,tz="UTC"))]
        days=len(np.unique(x["day"][(g.index>=pd.Timestamp(A,tz="UTC"))&(g.index<pd.Timestamp(B,tz="UTC"))]))
        L,Sh=m[m.d==1].r,m[m.d==-1].r
        yrs=m.groupby(m.t.dt.year).r.sum()
        out.append(f"{k[:4]} n={len(m)} {len(m)/days:.2f}/g exp={m.r.mean():+.3f} tot={m.r.sum():+.0f}R anni+={(yrs>0).sum()}/{len(yrs)} | long {len(L)} {L.mean():+.3f} short {len(Sh)} {Sh.mean():+.3f}")
    return out
P={"3 regole (pos. in scoperta+conferma)":["ASIA_BREAK","MOMO_BREAK","IMPULSE"],
   "tutte e 10 col trend":list(S.G["sigs"]),
   "5 trend":["ASIA_BREAK","MOMO_BREAK","IMPULSE","PULLBACK_EMA20","NY_ORB"]}
P={k:v for k,v in P.items() if k.startswith("3")}
for name,rules in P.items():
    for hold in (48,):
        for tp in (3.0,):
            print(f"== {name} tp={tp} hold={hold*15//60}h")
            for line in port(rules,tp,hold): print("  ",line)
