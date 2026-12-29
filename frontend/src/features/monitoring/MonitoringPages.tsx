import {useState} from 'react';
import {Link} from 'react-router-dom';
import {errorText} from '../../api/api';
import {useMonitorRunsQuery,useMonitorHistoryQuery,useMonitorQualityQuery,useEvaluateRoutingMutation,useMonitorHealthQuery,useDiagnosticsQuery,useSetDiagnosticsMutation,useClearDiagnosticsMutation} from './monitoringApi';
import type {Score,Category} from './monitoringApi';
import './monitoring.scss';

const money=(v:number|null|undefined)=>v==null?'Unavailable':'$'+v.toFixed(6);
const when=(v:number|null|undefined)=>v==null?'Not recorded':new Date(v*1000).toLocaleString();
const percent=(v:number|null)=>v==null?'Unavailable':(100*v).toFixed(1)+'%';

export function MonitoringPage(){
  const [input,setInput]=useState(''),[query,setQuery]=useState('');
  const runs=useMonitorRunsQuery(query,{pollingInterval:15000});
  const history=useMonitorHistoryQuery(undefined,{pollingInterval:30000});
  const [budget,setBudget]=useState('10');
  const h=history.data;
  const max=Math.max(0.000001,...(h?.days.map(d=>d.known_usd??0)??[]));
  const validBudget=budget.trim()!==''&&Number.isFinite(Number(budget))&&Number(budget)>=0;
  return <div className="monitor-grid">
    <section className="card"><h2>Run monitoring</h2><p>Local operational metadata only. No messages, tool arguments, filenames or response contents.</p>
      <form className="monitor-controls" onSubmit={e=>{e.preventDefault();setQuery(input.trim().toLowerCase())}}>
        <label>Search run ID<input value={input} pattern="[0-9a-fA-F-]*" maxLength={36} onChange={e=>setInput(e.target.value)}/></label><button>Search</button><button type="button" onClick={()=>{setInput('');setQuery('');void runs.refetch()}}>Reset</button>
      </form>
      {runs.error?<p role="alert">{errorText(runs.error)}</p>:runs.isLoading?<p role="status">Loading runs…</p>:!runs.data?.length?<p>No matching runs.</p>:<div className="monitor-table"><table><caption>Latest matching runs (up to 50)</caption><thead><tr>{['Run ID','Type / status','Assistants','Elapsed','Actions','Model calls / cost'].map(x=><th key={x} scope="col">{x}</th>)}</tr></thead><tbody>{runs.data.map(r=><tr key={r.id}><td><code>{r.id}</code></td><td>{r.kind} / {r.status}</td><td>{r.assistants.join(', ')||'Not recorded'}</td><td>{r.duration_seconds}s<br/>Model: {r.model_latency_ms}ms</td><td>{r.actions['tool.succeeded']} succeeded, {r.actions['tool.failed']} failed<br/>{r.actions['approval.requested']} approvals</td><td>{r.calls} / {money(r.known_usd)}{r.unknown_calls>0&&' (partial)'}</td></tr>)}</tbody></table></div>}
    </section>
    <section className="card"><h2>Usage history</h2><p>Last 30 UTC days plus today. Costs are configured estimates, not provider invoices.</p>
      {history.error?<p role="alert">{errorText(history.error)}</p>:!h?<p role="status">Loading usage…</p>:<>
      <p><strong>{h.total.calls}</strong> model calls · Known cost {money(h.total.known_usd)} · {h.total.unknown_calls} calls with unknown cost</p>
      <div className="monitor-chart">{h.days.map(d=><div className="monitor-bar-row" key={d.date}><span>{d.date}{!d.complete?' (today)':''}</span><div className="monitor-bar" aria-hidden="true"><span style={{width:100*(d.known_usd??0)/max+'%'}}/></div><span>{!d.observed?'No history':money(d.known_usd)}{d.unknown_calls?' + unknown':''}</span></div>)}</div>
      <h3>30-day forecast and budget what-if</h3>
      {h.forecast?<><p>Estimated {money(h.forecast.monthly_usd)} over 30 days, based on {h.forecast.days} complete historical days.</p><p>Historical low–high daily-rate scenario: {money(h.forecast.low_usd)} – {money(h.forecast.high_usd)}. This is not a statistical confidence interval.</p><label>Hypothetical monthly budget (USD)<input type="number" min="0" step="0.01" value={budget} onChange={e=>setBudget(e.target.value)}/></label>{validBudget&&<p role="status">{money(Number(budget)-h.forecast.monthly_usd)} estimated remaining (negative means over budget).</p>}</>:<p>Forecast unavailable: requires at least 7 complete historical days and no unknown cost calls in that period.</p>}
      <p>Changing this example budget does not change your actual spending limit. <Link to="/rules">Manage actual limits</Link>.</p></>}
    </section>
  </div>
}
function Result({score}:{score:Score}){return <>{score.passed}/{score.total} passed ({percent(score.rate)}){score.wilson_95&&<span> · Wilson 95%: {percent(score.wilson_95[0])}–{percent(score.wilson_95[1])}</span>}</>}
function Scores({categories}:{categories:Category[]}){return <ul>{categories.map(c=><li key={c.category}>{c.category}: <Result score={c}/>{c.errors? ' · '+c.errors+' unavailable':''}</li>)}</ul>}
export function QualityDashboard(){
  const results=useMonitorQualityQuery();const [evaluate,state]=useEvaluateRoutingMutation();
  return <div className="monitor-grid"><section className="card"><h2>Assistant quality</h2><p>Run actual local routing tests against fixed synthetic requests. No provider calls.</p>
    <button disabled={state.isLoading} onClick={async()=>{try{await evaluate().unwrap();await results.refetch()}catch{/* shown below */}}}>{state.isLoading?'Evaluating…':'Run routing evaluation'}</button>
    {state.error&&<p role="alert">{errorText(state.error)}</p>}{results.error&&<p role="alert">{errorText(results.error)}</p>}
    <p><Link to="/quality/retrieval">Retrieval evaluation and feedback</Link></p>
    <h3>Evaluation history</h3>{results.isLoading?<p role="status">Loading…</p>:!results.data?.length?<p>No evaluation recorded yet.</p>:results.data.map((r,i)=><article className="monitor-result" key={r.stamp+'-'+i}><h3>{r.kind==='routing'?'Routing evaluation':'Synthetic prompt comparison'} — {when(r.stamp)}</h3>{r.kind==='routing'?<><Result score={r.overall}/><Scores categories={r.categories}/></>:<><p>{r.scope} Matched cases: {r.matched}; difference B − A: {percent(r.difference)}.</p>{r.versions.map(v=><div key={v.version}><h4>Prompt {v.version}</h4><Result score={v.overall}/> · {v.errors} unavailable<Scores categories={v.categories}/></div>)}</>}</article>)}
    <p>Small synthetic samples are descriptive, not proof of general quality. Optional model comparison: <code>python -m scripts.compare_lumi_prompts --consent</code> (paid API calls, fixed synthetic content only).</p></section></div>
}
export function SystemHealth(){
  const health=useMonitorHealthQuery(undefined,{pollingInterval:15000});const diagnostic=useDiagnosticsQuery();
  const [setConsent,change]=useSetDiagnosticsMutation();const [clear,clearing]=useClearDiagnosticsMutation();
  return <div className="monitor-grid"><section className="card"><h2>System health</h2>{health.error?<p role="alert">{errorText(health.error)}</p>:!health.data?<p role="status">Checking…</p>:<dl><dt>Database</dt><dd>{health.data.database}</dd><dt>Last successful startup / recovery initialization</dt><dd>{when(health.data.last_startup)}</dd><dt>Last successful database backup</dt><dd>{when(health.data.last_backup)}</dd><dt>Recorded interrupted runs</dt><dd>{health.data.interrupted_runs}</dd></dl>}
    <p>Stop the server and other writers before running <code>python -m scripts.backup_lumi</code>. Backups contain private databases and require manual protection and deletion.</p></section>
    <section className="card"><h2>Local crash diagnostics</h2><p>Disabled by default. No external crash reporting. Preview: only a fixed error category, event count and latest timestamp. No stack traces, messages, identity or file paths.</p>
    {diagnostic.error?<p role="alert">{errorText(diagnostic.error)}</p>:!diagnostic.data?<p role="status">Loading consent…</p>:<>
    <label><input type="checkbox" checked={diagnostic.data.enabled} disabled={change.isLoading} onChange={async e=>{try{await setConsent(e.target.checked).unwrap();await diagnostic.refetch()}catch{/* shown below */}}}/> Enable local crash diagnostics</label>
    <ul>{diagnostic.data.reports.map(r=><li key={r.source}>{r.source}: {r.count} · {when(r.last_seen)}</li>)}</ul>{!diagnostic.data.reports.length&&<p>No recorded errors.</p>}
    <button disabled={clearing.isLoading} onClick={async()=>{try{await clear().unwrap();await diagnostic.refetch()}catch{/* shown below */}}}>Clear local diagnostic reports</button></>}
    {(change.error||clearing.error)&&<p role="alert">{errorText(change.error||clearing.error)}</p>}
    </section></div>
}
