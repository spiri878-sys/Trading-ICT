import MemoryPanel from "./Memory";
import ComparePanel from "./Compare";
import { useEffect, useRef, useState } from "react";
import { Robot, RobotState, STATE_STYLE } from "./robot";
import { makeCommand, Params } from "./sign";

type Any = Record<string, any>;

const fmt = (v: unknown, d = 2) => (typeof v === "number" ? v.toFixed(d) : v == null || v === "" ? "–" : String(v));
const ago = (utc?: number) => (utc ? `${Math.max(0, Math.round(Date.now() / 1000 - utc))} s fa` : "–");

function useState2(token: string) {
  const [data, setData] = useState<Any | null>(null);
  const [err, setErr] = useState("");
  useEffect(() => {
    if (!token) return;
    const es = new EventSource(`/api/stream?token=${encodeURIComponent(token)}`);
    es.onmessage = (e) => { setData(JSON.parse(e.data)); setErr(""); };
    es.onerror = () => setErr("servizio locale non raggiungibile");
    return () => es.close();
  }, [token]);
  return { data, err };
}

function RobotView({ state }: { state: RobotState }) {
  const host = useRef<HTMLDivElement>(null);
  const robot = useRef<Robot | null>(null);
  useEffect(() => {
    robot.current = new Robot(host.current!);
    return () => robot.current?.dispose();
  }, []);
  useEffect(() => robot.current?.setState(state), [state]);
  return <div className="robot" ref={host} />;
}

function Panel({ title, children }: { title: string; children: React.ReactNode }) {
  return <section className="panel"><h3>{title}</h3>{children}</section>;
}

function Row({ k, v, cls }: { k: string; v: React.ReactNode; cls?: string }) {
  return <div className="row"><span>{k}</span><b className={cls}>{v}</b></div>;
}

function Commands({ token }: { token: string }) {
  const [secret, setSecret] = useState("");
  const [msg, setMsg] = useState("");
  const [lot, setLot] = useState("0.01");
  const [maxT, setMaxT] = useState("5");
  const [daily, setDaily] = useState("");
  const send = async (action: string, params: Params = {}, dangerous = false) => {
    if (!secret) { setMsg("inserisci il segreto dei comandi (InpCommandSecret)"); return; }
    if (dangerous && !window.confirm(`Confermi ${action}?`)) return;
    let p = params;
    if (action === "REARM") {
      const w = window.prompt("Scrivi RIARMA per riarmare il kill switch");
      if (w !== "RIARMA") { setMsg("riarmo annullato"); return; }
      p = { word: w };
    }
    const wire = await makeCommand(action, p, secret, { confirm: dangerous });
    const r = await fetch("/api/command", { method: "POST", headers: { "X-XAI-Token": token, "Content-Type": "application/json" }, body: wire });
    const j = await r.json().catch(() => ({}));
    setMsg(`${action}: ${j.status ?? r.status} — l'Executor verifica firma e regole`);
  };
  return (
    <Panel title="Comandi (firmati qui, decisi dall'Executor)">
      <input type="password" placeholder="segreto comandi (non salvato)" value={secret} onChange={(e) => setSecret(e.target.value)} autoComplete="off" />
      <div className="btns">
        <button onClick={() => send("PAUSE")}>Pausa</button>
        <button onClick={() => send("RESUME")}>Riprendi</button>
        <button className="warn" onClick={() => send("STOP", {}, true)}>Stop</button>
        <button className="danger" onClick={() => send("KILL_SWITCH", {}, true)}>Kill switch</button>
        <button onClick={() => send("REARM", {}, true)}>Riarma</button>
      </div>
      <div className="inline">
        <label>Lotto fisso</label><input value={lot} onChange={(e) => setLot(e.target.value)} />
        <button onClick={() => send("SET_FIXED_LOT", { lot: Number(lot) }, true)}>Imposta</button>
      </div>
      <div className="inline">
        <label>Max trade/giorno</label><input value={maxT} onChange={(e) => setMaxT(e.target.value)} />
        <button onClick={() => send("SET_MAX_TRADES_DAY", { value: parseInt(maxT, 10) })}>Imposta</button>
      </div>
      <div className="inline">
        <label>Perdita giornaliera % (solo più stretta)</label><input value={daily} onChange={(e) => setDaily(e.target.value)} />
        <button onClick={() => send("TIGHTEN_RISK", { daily_loss_pct: Number(daily) })}>Stringi</button>
      </div>
      <div className="btns">
        <button onClick={() => send("SET_NEWS_FILTER", { on: 1 })}>Filtro news ON</button>
        <button onClick={() => send("SET_NEWS_FILTER", { on: 0 }, true)}>Filtro news OFF</button>
        <button onClick={() => send("SET_AI", { on: 1 })}>AI ON</button>
        <button onClick={() => send("SET_AI", { on: 0 })}>AI OFF</button>
      </div>
      <p className="note">Il passaggio DEMO → REALE non è un comando: si fa solo dagli input MT5. Il lotto non supera mai MaxLotCap.</p>
      {msg && <p className="msg">{msg}</p>}
    </Panel>
  );
}

export default function App() {
  const [token, setToken] = useState(sessionStorage.getItem("xai_token") ?? "");
  const [draft, setDraft] = useState("");
  const { data, err } = useState2(token);
  const b: Any = data?.brain ?? {};
  const ex: Any = data?.executor ?? {};
  const state: RobotState = err ? "DISCONNECTED" : (b.robot ?? "ANALYZING");
  if (!token) {
    return (
      <div className="login">
        <h2>XAI Control Room</h2>
        <p>Token del servizio locale (variabile XAI_TOKEN sul VPS)</p>
        <input type="password" value={draft} onChange={(e) => setDraft(e.target.value)} />
        <button onClick={() => { sessionStorage.setItem("xai_token", draft); setToken(draft); }}>Entra</button>
      </div>
    );
  }
  const st = STATE_STYLE[state] ?? STATE_STYLE.ERROR;
  const mtf: Any = b.mtf ?? {};
  return (
    <div className="app">
      <header>
        <h1>XAI · XAUUSD</h1>
        <span className="badge" style={{ background: "#" + st.color.toString(16).padStart(6, "0") }}>{st.label}</span>
        <span className={ex.is_real ? "acct real" : "acct demo"}>{ex.is_real ? "CONTO REALE" : "DEMO"}</span>
        {err && <span className="err">{err}</span>}
      </header>
      <main>
        <div className="left">
          <RobotView state={state} />
          <Panel title="Perché">
            <ul>{(b.reasons ?? []).map((r: string, i: number) => <li key={i}>{r}</li>)}</ul>
            <Row k="Aggiornato" v={ago(b.utc)} />
          </Panel>
          {b.proposal && (
            <Panel title="Proposta">
              <Row k="Azione" v={b.proposal.action} cls={b.proposal.action === "BUY" ? "pos" : "neg"} />
              <Row k="Famiglia" v={b.proposal.family} />
              <Row k="Entrata / Stop / Target" v={`${fmt(b.proposal.entry)} / ${fmt(b.proposal.sl)} / ${fmt(b.proposal.tp)}`} />
              <Row k="R:R · punteggio" v={`${fmt(b.proposal.rr)} · ${fmt(b.proposal.score, 0)}`} />
              <Row k="Confluenze" v={(b.proposal.confluence ?? []).join(", ") || "–"} />
              <Row k="Invalidazione" v={b.proposal.invalidation} />
            </Panel>
          )}
        </div>
        <div className="grid">
          <Panel title="Executor MT5">
            <Row k="Collegato" v={b.executor?.connected ? "sì" : "NO"} cls={b.executor?.connected ? "pos" : "neg"} />
            <Row k="Stato" v={ex.status} />
            <Row k="Equity · saldo" v={`${fmt(ex.equity)} · ${fmt(ex.balance)}`} />
            <Row k="Trade oggi / max" v={`${fmt(ex.trades_today, 0)} / ${fmt(ex.max_trades_per_day, 0)}`} />
            <Row k="Lotto (modo)" v={`${fmt(ex.eff_fixed_lot)} (${fmt(ex.eff_lot_mode)}) · tetto ${fmt(ex.max_lot_cap)}`} />
            <Row k="Limiti giorno/sett/DD %" v={`${fmt(ex.daily_loss_pct)} / ${fmt(ex.weekly_loss_pct)} / ${fmt(ex.max_drawdown_pct)}`} />
            <Row k="Perdite di fila" v={fmt(ex.consec_losses, 0)} />
            <Row k="Kill switch" v={ex.kill_switch ? `ATTIVO ${ex.kill_reason}` : "no"} cls={ex.kill_switch ? "neg" : ""} />
            <Row k="Ultimo veto" v={ex.last_veto} />
            <Row k="Anomalie esecuzione" v={ex.exec_anomaly || "nessuna"} />
          </Panel>
          <Panel title="Posizione">
            {ex.pos_present ? (<>
              <Row k="Ticket" v={ex.pos_ticket} />
              <Row k="Volume" v={fmt(ex.pos_volume)} />
              <Row k="Stop (iniziale)" v={`${fmt(ex.pos_sl)} (${fmt(ex.pos_initial_sl)})`} />
              <Row k="Target" v={fmt(ex.pos_tp)} />
              <Row k="BE · parziale" v={`${ex.pos_be_done ? "sì" : "no"} · ${ex.pos_partial_done ? "sì" : "no"}`} />
            </>) : <p className="note">Nessuna posizione aperta.</p>}
          </Panel>
          <Panel title="Qualità dati">
            <Row k="Stato" v={b.quality?.status} cls={b.quality?.status === "VALID" ? "pos" : "neg"} />
            <ul className="small">{(b.quality?.details ?? []).slice(0, 6).map((d: string, i: number) => <li key={i}>{d}</li>)}</ul>
          </Panel>
          <Panel title="Multi-timeframe">
            <Row k="Punteggio · bias D1/H4" v={`${fmt(mtf.score)} · ${fmt(mtf.bias, 0)}`} />
            <Row k="Allineamento" v={fmt(mtf.alignment)} />
            <table><tbody>{Object.entries(mtf.tf ?? {}).map(([tf, r]: [string, any]) => (
              <tr key={tf}><td>{tf}</td><td className={r.dir > 0 ? "pos" : r.dir < 0 ? "neg" : ""}>{r.dir > 0 ? "▲" : r.dir < 0 ? "▼" : "•"}</td>
                <td>{r.regime}</td><td>ADX {fmt(r.adx, 0)}</td><td>RSI {fmt(r.rsi, 0)}</td><td>{r.event}</td></tr>))}</tbody></table>
            {(mtf.conflicts ?? []).length > 0 && <p className="neg">Conflitti: {mtf.conflicts.join("; ")}</p>}
          </Panel>
          <Panel title="Notizie e intermarket">
            <Row k="Calendario MT5" v={b.news?.calendar_available ? "disponibile" : "non disponibile"} />
            <Row k="Fase" v={`${fmt(b.news?.phase)} ${b.news?.event ?? ""}`} />
            <Row k="Intermarket" v={b.intermarket ? `${b.intermarket.context} (${fmt(b.intermarket.bias)})` : "non configurato"} />
          </Panel>
          <Panel title="AI (solo parere)">
            <Row k="Esito" v={b.ai ? `${b.ai.decision} — ${b.ai.why}` : "–"} />
            {(b.ai?.opinions ?? []).map((o: Any, i: number) => (
              <div key={i} className="op"><b>{o.model}</b>: {o.verdict} {o.direction} ({o.confidence}) {o.error}
                <ul className="small">{(o.evidence ?? []).map((e: string, k: number) => <li key={k}>+ {e}</li>)}
                  {(o.contrary ?? []).map((e: string, k: number) => <li key={"c" + k}>− {e}</li>)}</ul></div>))}
            <Row k="Costo oggi / mese" v={b.ai_cost ? `$${fmt(b.ai_cost.today_usd, 3)} / $${fmt(b.ai_cost.month_usd, 3)} (budget $${fmt(b.ai_cost.daily_budget)})` : "–"} />
          </Panel>
          <Panel title="Registro decisioni (ultime)">
            <table className="small"><tbody>{[...(data?.audit_tail ?? [])].reverse().slice(0, 10).map((a: Any, i: number) => (
              <tr key={i}><td>{new Date(a.utc * 1000).toISOString().slice(5, 16).replace("T", " ")}</td>
                <td>{a.final ?? a.action}</td><td>{a.proposal?.family ?? ""}</td><td>{a.why ?? (a.reasons ?? []).join("; ")}</td></tr>))}</tbody></table>
          </Panel>
          <Commands token={token} />
        </div>
        <div className="full"><ComparePanel b={b} /><MemoryPanel b={b} /></div>
      </main>
    </div>
  );
}
