// "COME L'AI CONFRONTA IL MERCATO DI OGGI CON IL PASSATO": everything comes from brain_state.json "analogs"
// (python/xai/analogs.py). Percentages are shown only when the sample has >= 30 cases (the backend omits them).
type Any = any;
const f = (x: Any, d = 2) => (x === null || x === undefined || Number.isNaN(Number(x)) ? "–" : Number(x).toFixed(d));
const pct = (x: Any) => (x === null || x === undefined ? "campione insufficiente" : `${x}%`);
const rel = (r: string) => <b className={r === "INDICATIVO" || r === "SUFFICIENTE_PER_DESCRIVERE" ? "pos" : "neg"}>{r}</b>;

function After({ a }: { a: Any }) {
  if (!a || !a.n) return <p className="note">Movimento successivo: nessun caso con dati sufficienti.</p>;
  return (
    <table className="small"><tbody>
      <tr><td>Dopo {a.bars} barre: salito / sceso</td><td>{a.up} / {a.down} volte ({a.up_pct === undefined ? "percentuali non mostrate: meno di 30 casi" : `${a.up_pct}% / ${a.down_pct}%`})</td></tr>
      <tr><td>Movimento medio (mediano)</td><td>{f(a.mean_move_atr)} ATR ({f(a.median_move_atr)}) · nella direzione del setup {f(a.mean_move_setup_dir_atr)} ATR</td></tr>
      <tr><td>MFE medio (miglior escursione)</td><td>{f(a.mfe_r)} R · {f(a.mfe_atr)} ATR</td></tr>
      <tr><td>MAE medio (peggior escursione)</td><td>{f(a.mae_r)} R · {f(a.mae_atr)} ATR</td></tr>
      <tr><td>Affidabilità del campione</td><td>{rel(a.reliability)}</td></tr>
    </tbody></table>
  );
}

function Split({ title, rows }: { title: string; rows: Any }) {
  const e = Object.entries(rows ?? {});
  if (!e.length) return null;
  return (<>
    <h4>{title}</h4>
    <table className="small"><thead><tr><td></td><td>Casi</td><td>Positivi</td><td>% pos.</td><td>Aspett. R</td><td>PF</td><td>Su/giù</td><td>Mov. ATR</td><td>Affidabilità</td></tr></thead>
      <tbody>{e.map(([k, s]: [string, Any]) => (
        <tr key={k}><td>{k}</td><td>{s.n}</td><td>{s.wins ?? "–"}</td><td>{s.win_rate_hist == null ? "–" : `${Math.round(s.win_rate_hist * 100)}%`}</td>
          <td>{f(s.expectancy_r)}</td><td>{f(s.profit_factor)}</td><td>{s.up ?? "–"}/{s.down ?? "–"}</td><td>{f(s.mean_move_atr)}</td><td>{s.reliability ?? "–"}</td></tr>))}</tbody></table>
  </>);
}

export default function ComparePanel({ b }: { b: Any }) {
  const a: Any = b.analogs;
  return (
    <section className="panel wide">
      <h3>Come l'AI confronta il mercato attuale con il passato</h3>
      {!a ? <p className="note">Nessun setup da confrontare in questo momento (il confronto si fa sulla proposta o sul miglior candidato della candela chiusa). Memoria configurata: {(b.market?.memory?.series ?? []).length ? "sì" : "no"}.</p>
        : a.error ? <p className="neg">Confronto non disponibile: {a.error}</p> : <>
        <p className="small">Oggetto: <b>{a.subject}</b> · {a.family} {a.dir > 0 ? "BUY" : "SELL"} · fonte {a.source} ({a.source_note})</p>
        <div className="cols">
          <div>
            <h4>Archivio e campione</h4>
            <table className="small"><tbody>
              <tr><td>Periodo storico analizzato</td><td>{a.archive?.from} → {a.archive?.to} ({a.archive?.tf}, {a.archive?.cases} casi in archivio)</td></tr>
              <tr><td>Configurazioni simili a vista</td><td>{a.visual?.n ?? 0} ({a.visual?.from} → {a.visual?.to}, {a.visual?.months} mesi)</td></tr>
              <tr><td>Statisticamente comparabili</td><td>{a.comparable?.n ?? 0}</td></tr>
              <tr><td>Somiglianza media (min–max)</td><td>{a.comparable?.similarity_mean_pct == null ? "–" : `${a.comparable.similarity_mean_pct}% (${a.comparable.similarity_range_pct[0]}–${a.comparable.similarity_range_pct[1]}%)`}</td></tr>
              <tr><td>Esito trade comparabili</td><td>{a.comparable?.n ? `${a.comparable.wins} positivi · ${pct(a.comparable.win_rate_hist == null ? null : Math.round(a.comparable.win_rate_hist * 100))} · aspett. ${f(a.comparable.expectancy_r)} R · PF ${f(a.comparable.profit_factor)} · DD ${f(a.comparable.max_dd_r)} R` : "–"}</td></tr>
              <tr><td>Affidabilità</td><td>{a.comparable?.reliability ? rel(a.comparable.reliability) : "–"} {a.comparable?.ci90 ? `IC90 [${f(a.comparable.ci90[0])}, ${f(a.comparable.ci90[1])}]` : ""}</td></tr>
            </tbody></table>
            <details><summary>Metodo di calcolo della somiglianza</summary><p className="small">{a.similarity_method}</p></details>
            <p className="note">{a.verdict}</p>
          </div>
          <div>
            <h4>Dopo il setup — casi comparabili</h4>
            <After a={a.comparable?.after} />
            <h4>Dopo il setup — tutti i simili a vista</h4>
            <After a={a.visual?.after} />
          </div>
          <div>
            <Split title="Per sessione (simili a vista)" rows={a.by_session} />
            <Split title="Per timeframe (stessa famiglia e direzione)" rows={a.by_timeframe} />
            <h4>Casi più somiglianti</h4>
            <table className="small"><tbody>{(a.comparable?.examples ?? []).map((e: Any, i: number) => (
              <tr key={i}><td>{String(e.t).slice(0, 16)}</td><td>{e.session}</td><td>{e.similarity_pct}%</td><td className={e.r > 0 ? "pos" : "neg"}>{f(e.r)} R</td><td>{e.reason}</td><td>{f(e.move_atr)} ATR</td></tr>))}</tbody></table>
          </div>
        </div>
        <p className="note">{a.note}. Con meno di 30 casi non si mostrano percentuali.</p></>}
    </section>
  );
}
