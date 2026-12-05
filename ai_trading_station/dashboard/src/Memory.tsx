// HISTORICAL PRICE ACTION & MARKET MEMORY panel: shows what the Brain computed (brain_state.json "market",
// "context", proposal.analogs). Read-only: no command can be sent from here.

type Any = any;
const f = (x: Any, d = 2) => (x === null || x === undefined || Number.isNaN(Number(x)) ? "–" : Number(x).toFixed(d));

function Stats({ title, s }: { title: string; s: Any }) {
  if (!s || !s.n) return <p className="note">{title}: nessun caso</p>;
  return (
    <div className="op">
      <b>{title}</b> — {s.what}
      <table><tbody>
        <tr><td>Casi</td><td>{s.n} ({s.wins} positivi) · {s.from} → {s.to} · {s.months} mesi</td></tr>
        <tr><td>Aspettativa</td><td>{f(s.expectancy_r)} R · IC90 {s.ci90 ? `[${f(s.ci90[0])}, ${f(s.ci90[1])}]` : "–"}</td></tr>
        <tr><td>PF · DD max</td><td>{f(s.profit_factor)} · {f(s.max_dd_r)} R</td></tr>
        <tr><td>Affidabilità</td><td className={s.reliability === "INDICATIVO" ? "pos" : "neg"}>{s.reliability}</td></tr>
      </tbody></table>
    </div>
  );
}

export default function MemoryPanel({ b }: { b: Any }) {
  const m: Any = b.market ?? {};
  const ctx: Any = b.context ?? {};
  const an: Any = b.proposal?.analogs;
  if (!b.market) return null;
  return (
    <section className="panel wide">
      <h3>Historical price action &amp; market memory</h3>
      {m.error && <p className="neg">Analisi non disponibile: {m.error}</p>}
      {ctx.explanation && <p className="expl">{ctx.explanation}</p>}
      <div className="cols">
        <div>
          <h4>Sessione e tempo reale</h4>
          <table><tbody>
            <tr><td>Sessione</td><td>{m.session} ({(m.session_flags ?? []).join(", ")})</td></tr>
            <tr><td>Prezzo</td><td>{f(m.live?.price)}</td></tr>
            <tr><td>Candela in formazione</td><td>{m.live?.forming?.available ? `${m.live.forming.direction} · ${m.live.forming.elapsed_pct}% (IN CORSO)` : "non disponibile"}</td></tr>
            <tr><td>Tick/min · intensità</td><td>{m.live?.ticks?.available ? `${f(m.live.ticks.ticks_per_min, 0)} · ${f(m.live.ticks.intensity)}` : "non disponibile"}</td></tr>
            <tr><td>Spread ora / mediano</td><td>{m.live?.ticks?.available ? `${f(m.live.ticks.spread_now)} / ${f(m.live.ticks.spread_median)}` : "–"}</td></tr>
          </tbody></table>
          <table className="small"><tbody>{(m.live?.levels ?? []).slice(0, 8).map((l: Any, i: number) => (
            <tr key={i}><td>{l.name}</td><td>{f(l.level)}</td><td className={l.status === "CONFERMATO" ? "pos" : ""}>{l.state}</td><td>{f(l.dist)}</td></tr>))}</tbody></table>
          <p className="note">{m.live?.rule}</p>
        </div>
        <div>
          <h4>Contesto storico</h4>
          <p className="small">{m.origin?.text}</p>
          <table className="small"><tbody>{Object.entries(m.horizons ?? {}).map(([k, v]: [string, Any]) => (
            <tr key={k}><td>{k.replace(/_/g, " ")}</td><td>{v.trend}</td><td>{f(v.change_atr, 1)} ATR</td></tr>))}</tbody></table>
          <h4>Zone (supporti / resistenze)</h4>
          <table className="small"><tbody>{(m.zones ?? []).slice(0, 6).map((z: Any, i: number) => (
            <tr key={i}><td>{z.role}</td><td>{f(z.low)}–{f(z.high)}</td><td>{z.touches} tocchi</td><td>{(z.timeframes ?? []).join("/")}</td><td>{f(z.dist_atr, 1)} ATR</td></tr>))}</tbody></table>
          <h4>Rotture recenti H1</h4>
          <table className="small"><tbody>{(m.breakouts ?? []).map((x: Any, i: number) => (
            <tr key={i}><td>{String(x.time).slice(5, 16)}</td><td>{x.dir}</td><td>{f(x.level)}</td><td>{x.esito}</td></tr>))}</tbody></table>
          <p className="small">Fase H4: {m.phase_h4?.label} · volatilità H1 {m.volatility?.H1?.phase}</p>
        </div>
        <div>
          <h4>Casi storici comparabili</h4>
          {an ? (an.error ? <p className="neg">{an.error}</p> : <>
            <p className="small">Fonte: {an.source_note}</p>
            <Stats title="Simili a vista" s={an.visual} />
            <Stats title="Statisticamente comparabili" s={an.comparable} />
            {(an.comparable?.differences ?? []).length > 0 && <p className="small">Differenze dal caso attuale: {an.comparable.differences.map((d: Any) => `${d.feature} ${f(d.now)} vs ${f(d.cases_median)}`).join("; ")}</p>}
            <table className="small"><tbody>{(an.comparable?.examples ?? []).map((e: Any, i: number) => (
              <tr key={i}><td>{String(e.t).slice(0, 16)}</td><td className={e.r > 0 ? "pos" : "neg"}>{f(e.r)} R</td><td>{e.reason}</td></tr>))}</tbody></table>
            <p className="note">{an.note}</p></>) : <p className="note">Nessuna proposta attiva: i casi comparabili si calcolano prima di ogni BUY/SELL.</p>}
          <h4>Memoria</h4>
          <table className="small"><tbody>{(m.memory?.series ?? []).map((s: Any, i: number) => (
            <tr key={i}><td>{s.source}</td><td>{s.tf}</td><td>{s.first?.slice(0, 10)} → {s.last?.slice(0, 10)}</td><td>{s.cases} casi</td></tr>))}</tbody></table>
          {!(m.memory?.series ?? []).length && <p className="note">Memoria non configurata (memory_path).</p>}
        </div>
      </div>
      {ctx.questions && <details><summary>Le 11 domande prima di ogni trade</summary>
        <ol className="small">{Object.entries(ctx.questions).map(([k, v]: [string, Any]) => <li key={k}>{String(v)}</li>)}</ol></details>}
    </section>
  );
}
