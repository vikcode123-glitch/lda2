import {useEffect,useState} from 'react';
import {useRoutePreviewMutation,useCorrectRouteMutation,usePermissionsQuery} from './workflowApi';
import {err} from '../operations/operationsApi';
import s from './Workflow.module.scss';
export function RoutingPanel({message,assistant,onReady}:{message:string;assistant:string;onReady?:(ready:string)=>void}){
 const [preview,state]=useRoutePreviewMutation(),[correct,cs]=useCorrectRouteMutation(),[choice,setChoice]=useState(''),[feedback,setFeedback]=useState(false),[note,setNote]=useState('');
 const q=usePermissionsQuery();
 // Never use an obsolete response for a changed message.
 const [result,setResult]=useState<{message:string;assistant:string;data:{assistants:string[];reason:string;none_fits:boolean}}|null>(null);
 const current=result?.message===message&&result.assistant===assistant?result.data:null;
 useEffect(()=>{setResult(null);setFeedback(false);setNote('');if(!message.trim())return;let alive=true;const timer=setTimeout(()=>{void preview({message,assistant}).unwrap().then(data=>{if(alive)setResult({message,assistant,data})}).catch(()=>{})},350);return()=>{alive=false;clearTimeout(timer)}},[message,assistant,preview]);
 useEffect(()=>{onReady?.(current&&!current.none_fits?message+"\n"+assistant:"")},[current,onReady,message,assistant]);
 if(!message.trim())return null;
 return <div className={s.panel} aria-live="polite">{state.error&&!current?<p role="alert">{err(state.error)}</p>:!current?<p>Checking assistant routing…</p>:<><strong>{current.none_fits?'None fits':current.assistants.join(' + ')}</strong><p>{current.reason}</p><button onClick={()=>setFeedback(v=>!v)}>Wrong assistant</button>{feedback&&<div className={s.row}><label>Correct assistant<select value={choice} onChange={e=>setChoice(e.target.value)}><option value="">Choose</option>{q.data?.assistants.map(a=><option key={a.name}>{a.name}</option>)}</select></label><button disabled={!choice||cs.isLoading} onClick={()=>void correct({query:message,agent:choice}).unwrap().then(async()=>{const data=await preview({message,assistant}).unwrap();setResult({message,assistant,data});setNote('Correction saved for this exact request.');setFeedback(false)}).catch(()=>{})}>Save correction</button></div>}{note&&<p>{note}</p>}{cs.error&&<p role="alert">{err(cs.error)}</p>}</>}</div>
}
