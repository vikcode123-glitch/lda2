import {useState,useEffect} from 'react';
import {useJobsQuery,useCancelJobMutation,err} from './operationsApi';
export function JobsPage(){
 const [filter,setFilter]=useState('all'),[message,setMessage]=useState('');
 const {data,error,refetch,isFetching}=useJobsQuery();
 const [cancel,{isLoading}]=useCancelJobMutation();
 const running=(data??[]).some(j=>j.status==='running');
 useEffect(()=>{const timer=setInterval(()=>void refetch(),running?2000:15000);return()=>clearInterval(timer)},[running,refetch]);
 const jobs=(data??[]).filter(j=>filter==='all'||j.status===filter);
 async function stop(id:string){try{await cancel(id).unwrap();setMessage('Cancellation requested. Watch the backend status.')}catch(e){setMessage(err(e))}}
 return <section className="card"><h2>Jobs queue</h2><label>State<select value={filter} onChange={e=>setFilter(e.target.value)}><option value="all">All</option>{[...new Set((data??[]).map(j=>j.status))].map(s=><option key={s}>{s}</option>)}</select></label><button onClick={()=>void refetch()} disabled={isFetching}>Refresh</button>{error&&<p role="alert">{err(error)}</p>}{message&&<p role="status">{message}</p>}{jobs.map(j=><article className="card" key={j.id}><h3>{j.name}</h3><p>{j.status} · Priority: {j.priority??'Not reported'} · Attempts: {j.attempts??'—'} / {j.max_attempts??'—'}</p>{typeof j.progress==='number'&&<progress max={100} value={j.progress}/>}<p>Scheduled / retry: {String(j.retry_at??j.run_at??'Not reported')}</p>{(j.error||j.last_error)!=null&&Boolean(j.error||j.last_error)&&<pre>{JSON.stringify(j.error??j.last_error)}</pre>}{['queued','pending','waiting','running','retrying','scheduled'].includes(j.status)&&<button disabled={isLoading} onClick={()=>{if(window.confirm('Cancel this job?'))void stop(j.id)}}>Cancel job</button>}</article>)}{!jobs.length&&!error&&<p>No jobs in this view.</p>}<small>Legacy worker controls retries automatically. Pause and manual retry are not exposed by its API.</small></section>
}
