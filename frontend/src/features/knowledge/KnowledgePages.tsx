import {useState} from 'react';
import {Link,useParams} from 'react-router-dom';
import {useFoldersQuery,useBrowseQuery,fileError} from '../files/filesApi';
import {useKnowledgeStatusQuery,useStartIndexMutation,useCancelIndexMutation,useRetryIndexMutation,usePurgeIndexMutation,useAskKnowledgeMutation,useKnowledgeSourceQuery,useJudgeSourceMutation,useQuestionsQuery,useAddQuestionMutation,useDeleteQuestionMutation,useEvaluationsQuery,useRunEvaluationMutation} from './knowledgeApi';
import type {Claim,Conflict} from './knowledgeApi';
import s from './Knowledge.module.scss';
const name=(p:string)=>p.split(/[\\/]/).pop()||p;
const date=(n:number)=>new Date(n*1000).toLocaleString();
function ErrorMessage({error}:{error:unknown}){return error?<p role="alert" className={s.error}>{fileError(error)}</p>:null}
function useStatus(){return useKnowledgeStatusQuery(undefined,{pollingInterval:3000,refetchOnMountOrArgChange:true})}
export function DocumentsPage(){
 const q=useStatus();
 return <div className={s.page}><div className={s.row}><h1>Documents</h1><Link to="/index">Manage index</Link></div><ErrorMessage error={q.error}/>{q.isLoading&&<p>Loading…</p>}
 {!q.error&&q.data&&<section className="card"><p>{q.data.count} indexed documents · {q.data.root??'No readable folder selected'}</p><div className={s.table}><table><thead><tr><th>Document</th><th>Size</th><th>Modified</th><th>Status</th></tr></thead><tbody>{q.data.documents.map(d=><tr key={d.path}><td><strong>{name(d.path)}</strong><small>{d.path}</small></td><td>{Math.ceil(d.size/1024)} KB</td><td>{date(d.mtime)}</td><td>{d.current?'Indexed':'Refresh required'}</td></tr>)}</tbody></table></div>{!q.data.count&&<p>Choose an allowed folder and build the knowledge index.</p>}</section>}</div>
}
export function IndexPage(){
 const folders=useFoldersQuery();const q=useStatus();const [folder,setFolder]=useState('');const [sub,setSub]=useState('');
 const choices=folders.data?.filter(f=>f.read)??[];const selected=folder||choices[0]?.path||'';
 const browse=useBrowseQuery(selected,{skip:!selected});const [start,starting]=useStartIndexMutation();const [cancel,cancelling]=useCancelIndexMutation();const [retry,retrying]=useRetryIndexMutation();const [purge,purging]=usePurgeIndexMutation();
 const j=q.error?null:q.data?.last_job;const active=j?.status==='running'||j?.status==='cancelling';const busy=active||starting.isLoading||retrying.isLoading;
 return <div className={s.page}><h1>Knowledge index</h1><section className="card"><h2>Choose an allowed folder</h2><ErrorMessage error={folders.error}/><label>Allowed root<select value={selected} onChange={e=>{setFolder(e.target.value);setSub('')}}><option value="">Select a folder</option>{choices.map(f=><option key={f.path} value={f.path}>{f.path}</option>)}</select></label><label>Subfolder path (optional)<input value={sub} onChange={e=>setSub(e.target.value)} placeholder="Absolute path of a readable subfolder"/></label>{!browse.error&&browse.data&&<div className={s.row}>{browse.data.items.filter(x=>x.directory).map(x=><button key={x.path} type="button" onClick={()=>setSub(x.path)}>{x.name}</button>)}</div>}
 <div className={s.row}><button className="primary" disabled={!selected||!!folders.error||!!busy} onClick={()=>void start(sub.trim()||selected)}>Start / refresh index</button><button disabled={purging.isLoading||!!busy} onClick={()=>void purge()}>Purge unavailable sources</button></div><p className={s.muted}>Recursive indexing · TXT, MD, CSV, JSON, PDF, DOCX, XLSX. Keyword ranking (BM25); semantic embeddings are not enabled.</p>{purging.data&&<p role="status">{purging.data.removed} cached documents removed.</p>}<ErrorMessage error={starting.error||purging.error}/></section>
 <ErrorMessage error={q.error}/>{j&&<section className="card"><div className={s.row}><h2>Latest job</h2><strong>{j.status}</strong></div><p>{j.root??'Access revoked'}</p><progress aria-label="Index progress" value={j.done} max={Math.max(1,j.total)}/><p>{j.done} / {j.total} files processed</p><div className={s.row}>{['changed','unchanged','failed','removed'].map(status=><span key={status}>{status}: {j.files.filter(f=>f.status===status).length}</span>)}</div>{j.message&&<p role="status">{j.message}</p>}<div className={s.row}><button disabled={!active||cancelling.isLoading||j.status==='cancelling'} onClick={()=>void cancel(j.id)}>Cancel</button><button disabled={!!busy||!j.root} onClick={()=>void retry(j.id)}>Retry / resume</button></div><ErrorMessage error={cancelling.error||retrying.error}/><div className={s.table}><table><thead><tr><th>File</th><th>Result</th><th>Details</th></tr></thead><tbody>{j.files.map(f=><tr key={f.path}><td>{name(f.path)}</td><td>{f.status}</td><td>{f.message}</td></tr>)}</tbody></table></div></section>}</div>
}
export function Highlight({text,terms}:{text:string;terms:string[]}){
 const escaped=terms.filter(Boolean).map(t=>t.replace(/[.*+?^${}()|[\]\\]/g,'\\$&'));
 if(!escaped.length)return <>{text}</>;
 const parts=text.split(new RegExp('('+escaped.join('|')+')','gi'));
 return <>{parts.map((p,i)=>i%2?<mark key={i}>{p}</mark>:<span key={i}>{p}</span>)}</>
}
function Evidence({id,claim,full=false}:{id:string;claim?:Claim;full?:boolean}){
 const q=useKnowledgeSourceQuery(id,{pollingInterval:3000,refetchOnMountOrArgChange:true});
 if(q.error)return <p role="status">Source unavailable, changed, or permission revoked.</p>;
 if(!q.currentData)return <p>Checking source…</p>;
 const a=q.currentData;
 return <div className={s.evidence}><strong>{name(a.path)}</strong><small>{a.location} · {date(a.mtime)}</small><p className={s.passage}><Highlight text={!full&&claim&&a.body.includes(claim.quote)?claim.quote:a.body} terms={claim?.matched_terms??[]}/></p>{claim&&<small>Rank {claim.rank} · Matched: {claim.matched_terms.join(', ')}</small>}<Link to={'/sources/'+encodeURIComponent(id)}>Open source</Link></div>
}
function SourceButton({claim,onOpen}:{claim:Claim;onOpen:()=>void}){
 const q=useKnowledgeSourceQuery(claim.id,{pollingInterval:3000,refetchOnMountOrArgChange:true});
 if(q.error||!q.currentData)return null;
 return <button className={s.sourceButton} onClick={onOpen}>Rank {claim.rank} · {name(q.currentData.path)} · {q.currentData.location}</button>
}
function ConflictReview({conflict,claims}:{conflict:Conflict;claims:Claim[]}){
 const [choice,setChoice]=useState(conflict.choice);const [judge,result]=useJudgeSourceMutation();
 const a=claims.find(x=>x.id===conflict.a);const b=claims.find(x=>x.id===conflict.b);
 async function decide(value:string){try{await judge({a:conflict.a,b:conflict.b,choice:value}).unwrap();setChoice(value)}catch{/* rendered by mutation */}}
 if(!a||!b)return null;
 return <section className="card"><h3>Potential contradiction</h3><p>Different numeric values were found in passages matching the question. File modification time does not prove accuracy.</p><div className={s.columns}><div><strong>Source A {conflict.newer===a.id?'· newer file':''}</strong><Evidence id={a.id} claim={a}/><button disabled={result.isLoading} onClick={()=>void decide(a.id)}>Prefer A</button></div><div><strong>Source B {conflict.newer===b.id?'· newer file':''}</strong><Evidence id={b.id} claim={b}/><button disabled={result.isLoading} onClick={()=>void decide(b.id)}>Prefer B</button></div></div><button disabled={result.isLoading} onClick={()=>void decide('ignore')}>Ignore conflict</button><p aria-live="polite">{choice?'Preference saved: '+(choice==='ignore'?'ignored':choice===a.id?'A':'B')+'. Both sources remain available.':'No source preferred yet.'}</p><ErrorMessage error={result.error}/></section>
}
export function AskPage(){
 const [question,setQuestion]=useState('');const [remote,setRemote]=useState(false);const [ask,result]=useAskKnowledgeMutation();const [open,setOpen]=useState<Claim|null>(null);
 const a=result.isLoading||result.error?undefined:result.data;
 return <div className={s.page}><h1>Ask your knowledge</h1><section className="card"><form onSubmit={e=>{e.preventDefault();setOpen(null);void ask({question:question.trim(),use_model:remote})}}><label>Question<textarea value={question} onChange={e=>setQuestion(e.target.value)} required maxLength={4000} placeholder="What is the project budget?"/></label><label className={s.checkbox}><input type="checkbox" checked={remote} onChange={e=>setRemote(e.target.checked)}/> Allow the configured cloud model to select relevant excerpts (sends question and excerpts; masking is best effort)</label><button className="primary" disabled={!question.trim()||result.isLoading}>Ask</button></form><ErrorMessage error={result.error}/>{result.isLoading&&<p role="status">Searching current sources…</p>}</section>
 {a&&<><section className="card"><h2>Answer with sources</h2><p className={s.muted}>{a.method} · {a.mode}</p>{a.warning&&<p role="status">{a.warning}</p>}{a.status==='no_evidence'?<p>No supporting answer found in the currently readable indexed files. Try different keywords or refresh the index.</p>:a.selected.map(id=>{const c=a.claims.find(x=>x.id===id);return c?<div key={id}><Evidence id={id} claim={c}/><button onClick={()=>setOpen(c)}>View matching passage</button></div>:null})}</section>
 {a.conflicts.map(c=><ConflictReview key={c.a+c.b+String(c.choice)} conflict={c} claims={a.claims}/>)}{a.claims.length>0&&<section className="card"><h2>Retrieved sources</h2>{a.claims.map(c=><SourceButton key={c.id} claim={c} onOpen={()=>setOpen(c)}/>)}</section>}{open&&<section className="card"><div className={s.row}><h2>Matching passage</h2><button onClick={()=>setOpen(null)}>Close</button></div><Evidence id={open.id} claim={open} full/></section>}</>}</div>
}
export function SourcesPage(){
 const {id}=useParams();
 return <div className={s.page}><h1>Sources</h1><section className="card">{id?<Evidence id={id} full/>:<p>Open a citation from <Link to="/ask">Ask your knowledge</Link> to see its original indexed passage.</p>}<Link to="/ask">Back to Ask</Link></section></div>
}
export function QualityPage(){
 const q=useQuestionsQuery();const h=useEvaluationsQuery();const docs=useStatus();const [question,setQuestion]=useState('');const [path,setPath]=useState('');const [add,adding]=useAddQuestionMutation();const [remove,removing]=useDeleteQuestionMutation();const [run,running]=useRunEvaluationMutation();
 async function save(){try{await add({question:question.trim(),expected_path:path}).unwrap();setQuestion('');setPath('')}catch{/* error below */}}
 return <div className={s.page}><h1>Retrieval quality</h1><section className="card"><h2>Question set</h2><form onSubmit={e=>{e.preventDefault();void save()}}><label>Test question<input value={question} onChange={e=>setQuestion(e.target.value)} required maxLength={4000}/></label><label>Expected source<select value={path} onChange={e=>setPath(e.target.value)} required><option value="">Choose a document</option>{!docs.error&&docs.data?.documents.filter(d=>d.current).map(d=><option key={d.path} value={d.path}>{d.path}</option>)}</select></label><button className="primary" disabled={adding.isLoading||!question.trim()||!path}>Add question</button></form><ErrorMessage error={adding.error||q.error||removing.error||docs.error}/>{!q.error&&q.data?.map(x=><div className={s.row} key={x.id}><div><strong>{x.question}</strong><small>{x.expected_path??'Source no longer allowed'}</small></div><button disabled={removing.isLoading} onClick={()=>void remove(x.id)}>Remove</button></div>)}<button disabled={running.isLoading||!q.data?.some(x=>x.expected_path)||!!q.error} onClick={()=>void run()}>Run evaluation</button><ErrorMessage error={running.error}/></section><section className="card"><h2>Scores over time</h2><p>Hit@5: expected file appears in top five. MRR: average reciprocal rank (closer to 1 is better). No LLM calls.</p><ErrorMessage error={h.error}/>{!h.error&&h.data?.slice().reverse().map(e=><div key={e.id} className={s.chartRow}><small>{date(e.stamp)} · {e.total} questions</small><label>Hit@5: {Math.round(e.hits/e.total*100)}%<progress value={e.hits/e.total} max={1}/></label><label>MRR: {e.mrr.toFixed(2)}<progress value={e.mrr} max={1}/></label></div>)}{!h.error&&!h.data?.length&&<p>No evaluations yet.</p>}{running.data&&<p role="status">Latest: {running.data.hits}/{running.data.total} expected files found.</p>}</section></div>
}
