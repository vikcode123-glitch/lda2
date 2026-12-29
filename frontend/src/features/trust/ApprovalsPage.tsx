import {useEffect,useRef,useState} from 'react';
import {Link} from 'react-router-dom';
import {useTrustApprovalsQuery,useDecideTrustMutation,useActionPreviewsQuery} from './trustApi';
import type {ApprovalInfo} from './trustApi';
import {err} from '../operations/operationsApi';
import s from './Trust.module.scss';
export function Failure({error}:{error:unknown}){return error?<p role="alert" className={s.error}>{err(error)}</p>:null}
function useClock(){const [time,setTime]=useState(()=>Date.now()/1000);useEffect(()=>{const t=setInterval(()=>setTime(Date.now()/1000),1000);return()=>clearInterval(t)},[]);return time}
export function ApprovalDialog({item,now,onClose}:{item:ApprovalInfo;now:number;onClose:()=>void}){
 const dialog=useRef<HTMLDialogElement>(null);const deny=useRef<HTMLButtonElement>(null);const [decide,state]=useDecideTrustMutation();
 const pending=item.status==='pending'&&item.deadline>now;
 useEffect(()=>{const el=dialog.current;el?.showModal();deny.current?.focus();return()=>{if(el?.open)el.close()}},[]);
 async function submit(approve:boolean){try{await decide({id:item.id,approve}).unwrap();onClose()}catch{/* error visible */}}
 return <dialog ref={dialog} className={s.dialog} aria-labelledby="approval-title" onCancel={e=>{e.preventDefault();onClose()}}><h2 id="approval-title">Review assistant action</h2><p><strong>{item.tool}</strong> · {item.agent}</p><p>Requester: {item.agent} · Rule: ask first</p><p>Risk: changes or access may occur if approved. Verify the exact fields before continuing.</p><pre>{JSON.stringify(item.args,null,2)}</pre><p>Expiry: {new Date(item.deadline*1000).toLocaleString()} · {pending?Math.ceil(item.deadline-now)+' seconds remaining':item.status==='pending'?'Expired':item.status}</p><p>Preview only — reviewing does not execute the action.</p><Failure error={state.error}/><div className={s.row}><button ref={deny} autoFocus disabled={!pending||state.isLoading} onClick={()=>void submit(false)}>Deny</button><button className="primary" disabled={!pending||state.isLoading} onClick={()=>void submit(true)}>Approve</button><button onClick={onClose}>Close</button></div></dialog>
}
export function ApprovalsPage(){
 const clock=useClock(),q=useTrustApprovalsQuery(undefined,{pollingInterval:2000});const [selected,setSelected]=useState(''),[filter,setFilter]=useState('pending');
 // Server timestamp is authoritative; client ticks are approximate between refreshes.
 const now=q.data? q.data.server_time+Math.max(0,Math.min(5,clock-(q.fulfilledTimeStamp??Date.now())/1000)):clock;
 const items=q.error?[]:q.currentData?.items??[];
 const chosen=items.find(x=>x.id===selected);
 const status=(a:ApprovalInfo)=>a.status==='pending'&&a.deadline<=now?'expired':a.status;
 return <div className={s.page}><h1>Approvals</h1><section className="card"><label>Status<select value={filter} onChange={e=>setFilter(e.target.value)}>{['pending','approved','rejected','expired','completed','failed','cancelled','all'].map(x=><option key={x} value={x}>{x}</option>)}</select></label><Failure error={q.error}/>{items.filter(a=>filter==='all'||status(a)===filter).map(a=><article key={a.id} className={s.panel}><div className={s.row}><strong>{a.tool}</strong><span className={status(a)==='expired'?s.error:undefined}>{status(a)}</span></div><small>{a.agent} · deadline {new Date(a.deadline*1000).toLocaleString()}</small><pre>{JSON.stringify(a.args,null,2)}</pre><div className={s.row}><button onClick={()=>setSelected(a.id)}>{status(a)==='pending'?'Review action':'Inspect'}</button><Link to={'/runs/'+a.run_id}>Run</Link></div></article>)}{!items.some(a=>filter==='all'||status(a)===filter)&&!q.error&&<p>No matching approvals.</p>}</section>{chosen&&<ApprovalDialog key={chosen.id} item={chosen} now={now} onClose={()=>{setSelected('');void q.refetch()}}/>}</div>
}
export function ActionPreviews({id}:{id:string}){
 const q=useActionPreviewsQuery(id,{pollingInterval:2000,skip:!id});
 return <details className="card"><summary>Policy decisions and action previews</summary><Failure error={q.error}/>{!q.error&&q.currentData?.map(p=><article key={p.call_id} className={s.panel}><strong>{p.tool} · {p.state}</strong><p>{p.reason} · {p.decision}{p.dry?' · dry run (no execution)':''}</p><pre>{JSON.stringify(p.args,null,2)}</pre></article>)}{!q.currentData?.length&&!q.error&&<p>No action plan recorded.</p>}</details>
}
