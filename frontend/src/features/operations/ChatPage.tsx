import {useEffect,useRef,useState} from 'react';
import {useDispatch} from 'react-redux';
import {useSearchParams} from 'react-router-dom';
import {RunDetails,assistantOptions} from '../models/ModelPages';
import {ActionPreviews,ApprovalDialog} from '../trust/ApprovalsPage';
import {RoutingPanel} from '../workflows/RoutingPanel';
import {usePermissionsQuery} from '../workflows/workflowApi';
import {session} from '../../api/session';
import {api} from '../../api/api';
import type {AppDispatch} from '../../app/store';
import {useThreadsQuery,useCreateThreadMutation,useThreadQuery,useMessagesQuery,useStopMutation,err} from './operationsApi';
import type {Message} from './operationsApi';
import {initial,active,disconnected,transition} from './chatState';
import type {StreamState} from './chatState';
import {SafeText} from './SafeText';
import styles from './Operations.module.scss';
const drafts=new Map<string,StreamState>();
export function clearChatDrafts(){drafts.clear()}
function Bubble({m}:{m:Message}){const [expanded,setExpanded]=useState(false);const long=m.content.length>1500;return <article className={m.role==='user'?styles.user:styles.assistant}><strong>{m.role==='user'?'You':'Lumi'}</strong><SafeText text={long&&!expanded?m.content.slice(0,1500)+'…':m.content}/>{long&&<button onClick={()=>setExpanded(v=>!v)}>{expanded?'Collapse':'Show full message'}</button>}</article>}
function Conversation({id,assistant}:{id:string;assistant:string}){
 const [dryRun,setDryRun]=useState(false);const [routeKey,setRouteKey]=useState('');
 const dispatch=useDispatch<AppDispatch>();
 const {currentData:info,refetch:check}=useThreadQuery(id,{pollingInterval:2000});
 const {currentData:history,refetch:reload}=useMessagesQuery(id);
 const [stop]=useStopMutation();const [review,setReview]=useState('');
 const [draft,setDraft]=useState(''),[error,setError]=useState(''),[view,setView]=useState<StreamState>(()=>drafts.get(id)??initial());
 const ref=useRef(view),socket=useRef<WebSocket|null>(null),timer=useRef<ReturnType<typeof setTimeout>|null>(null),alive=useRef(true);
 function update(s:StreamState,flush=false){ref.current=s;drafts.set(id,s);if(flush){if(timer.current)clearTimeout(timer.current);timer.current=null;if(alive.current)setView(s)}else if(!timer.current){timer.current=setTimeout(()=>{timer.current=null;if(alive.current)setView(ref.current)},50)}}
 useEffect(()=>{alive.current=true;return ()=>{alive.current=false;if(timer.current)clearTimeout(timer.current);timer.current=null;const ws=socket.current;socket.current=null;if(ws){ws.onclose=null;ws.onmessage=null;ws.onerror=null;ws.onopen=null;ws.close()}if(active(ref.current)&&session())drafts.set(id,disconnected(ref.current))}},[id]);
 function start(message:string,resume=false){
  if(active(ref.current)||socket.current||!info||!(resume?info.can_resume:info.can_send))return;
  if(!resume&&routeKey!==message+'\n'+assistant){setError('Wait for routing or choose a suitable assistant.');return}
  const s=session();if(!s){setError('Connect to local backend first');return}
  const wire=JSON.stringify(resume?{type:'resume'}:{message,dry_run:dryRun,...(assistant==='auto'?{}:{agent:assistant})});
  if(!resume&&(!message.trim()||message.length>4000||wire.length>5000)){setError('Message is empty or too long; maximum 4000 characters.');return}
  setError('');update(resume?{...ref.current,phase:'connecting'}:{...initial(),message,phase:'connecting'},true);
  if(!resume)setDraft('');
  try{
   const ws=new WebSocket(s.address.replace(/^http:/,'ws:')+'/ws/chat/'+encodeURIComponent(id),['assistant.v1',s.token]);socket.current=ws;
   ws.onopen=()=>{if(socket.current===ws)ws.send(wire)};
   ws.onmessage=e=>{if(socket.current!==ws)return;try{const msg=JSON.parse(String(e.data)) as Record<string,unknown>;update(transition(ref.current,msg),msg.type!=='chunk');if(msg.type==='done'){socket.current=null;ws.close();void check();void reload();dispatch(api.util.invalidateTags(['Overview']));}}catch{update(disconnected(ref.current),true);socket.current=null;ws.close();setError('Invalid stream frame; check conversation status.')}};
   ws.onerror=()=>{if(socket.current===ws)setError('Streaming connection failed. Check status before sending again.')};
   ws.onclose=()=>{if(socket.current===ws){socket.current=null;update(disconnected(ref.current),true);void check();void reload()}};
  }catch{update(disconnected(ref.current),true);setError('Cannot open WebSocket. Check local token format and connection.')}
 }
 async function cancel(){try{setError('');await stop({id,run_id:ref.current.run_id??info?.run_id??null}).unwrap();if(active(ref.current))update({...ref.current,phase:'cancel_requested'},true);else {update({...ref.current,phase:'cancel_requested'},true);void check();void reload()}}catch(e){setError(err(e));void check()}}
 const reviewItem=info?.pending_approvals.find(a=>a.id===review);
 const busy=active(view),match=history?.messages.some(m=>m.role==='assistant'&&m.content===view.text)&&view.phase==='completed';
 const userInHistory=history?.messages.at(-1)?.content===view.message||history?.messages.at(-2)?.content===view.message;
 return <section className={styles.chat}><div className={styles.header}><h2>{info?.title??'Conversation'}</h2><small>Stream: {view.phase} · Backend: {info?.status??'checking'}{view.agent?' · '+view.agent:''}</small><button onClick={()=>{void check();void reload()}}>Refresh history</button></div>
 {history?.has_more&&<p>Showing latest 200 messages.</p>}{history?.messages.map(m=><div key={m.id}><Bubble m={m}/>{m.role==='user'&&m.run_id&&m.run_id!==view.run_id&&<RunDetails id={m.run_id}/>}</div>)}
 {view.run_id&&<RunDetails key={view.run_id} id={view.run_id} live={active(view)||view.phase==='waiting_approval'}/>}
 {!view.run_id&&info?.run_id&&!history?.messages.some(m=>m.run_id===info.run_id)&&<RunDetails key={info.run_id} id={info.run_id} live={info.is_running}/>}
 {view.message&&!userInHistory&&<Bubble m={{id:'pending-user',role:'user',content:view.message}}/>}
 {(view.text||busy)&&!match&&<article className={styles.assistant}><strong>Lumi · {view.phase}</strong><SafeText text={view.text||'Waiting for response…'}/>{view.phase!=='completed'&&<small>Not a completed response.</small>}</article>}
 {!!view.events.length&&<details><summary>Tool and action progress</summary>{view.events.map((e,i)=><p key={i}>{e}</p>)}</details>}
 {info?.pending_approvals.map(a=><section className="card" key={a.id}><strong>Approval required: {a.tool}</strong><button onClick={()=>setReview(a.id)}>Review proposal</button></section>)}
 {reviewItem&&<ApprovalDialog key={reviewItem.id} item={reviewItem} now={Date.now()/1000} onClose={()=>{setReview('');void check()}}/>}
 {view.run_id&&<ActionPreviews id={view.run_id}/>}
 {error&&<p role="alert" className="notice">{error}</p>}{view.phase==='dropped'&&<p role="status">Connection lost. Backend may still be running. Refresh or resume only when available; partial text has been retained in this session.</p>}
 <div className={styles.actions}>{(busy||info?.is_running||info?.needs_resume)&&<button className={styles.danger} disabled={view.phase==='cancel_requested'||(!ref.current.run_id&&!info?.is_running&&!info?.needs_resume)} onClick={()=>void cancel()}>Stop</button>}
 {info?.can_resume&&!busy&&<button onClick={()=>start('',true)}>Resume checkpoint</button>}
 {info?.can_send&&!busy&&['dropped','failed','cancelled'].includes(view.phase)&&<><button onClick={()=>setDraft(view.message)}>Retry (review first)</button><button onClick={()=>setDraft('Continue from the previous partial response if available. Do not repeat completed actions.')}>Continue from here</button></>}
 {view.phase==='cancel_requested'&&info&&!info.is_running&&!info.needs_resume&&<button onClick={()=>{update({...ref.current,phase:info?.last_run_status==='cancelled'?'cancelled':'dropped'},true);void reload()}}>Reconcile backend status</button>}
 </div>
 <label><input type="checkbox" checked={dryRun} onChange={e=>setDryRun(e.target.checked)} disabled={busy||!info?.can_send}/> Dry run (preview tool actions; no writes)</label>{dryRun&&<p role="status">Dry-run active — tools will not execute; model calls may still incur cost.</p>}
 {view.message&&view.agent&&!busy&&<details><summary>Wrong assistant for previous request?</summary><RoutingPanel message={view.message} assistant="auto"/></details>}
 <RoutingPanel message={draft} assistant={assistant} onReady={setRouteKey}/>
 <form className={styles.composer} onSubmit={e=>{e.preventDefault();start(draft)}}><textarea aria-label="Message" maxLength={4000} value={draft} onChange={e=>setDraft(e.target.value)} placeholder="Ask Lumi…"/><button className="primary" disabled={!draft.trim()||busy||!info?.can_send||routeKey!==draft+'\n'+assistant}>Send</button></form>
 </section>
}
export function ChatPage(){
 const [params,setParams]=useSearchParams();const candidate=params.get('assistant')??'auto';const permissions=usePermissionsQuery(undefined,{pollingInterval:8000});const options:[string,string][]=[...assistantOptions.map(([id,label]):[string,string]=>[id,label]),...(permissions.data?.assistants.filter(a=>!assistantOptions.some(([id])=>id===a.name)).map(a=>[a.name,a.name] as [string,string])??[])];const assistant=options.some(([id])=>id===candidate)?candidate:'auto';
 const [id,setId]=useState(()=>params.get('thread')??''),[error,setError]=useState('');const {data,error:queryError}=useThreadsQuery(undefined,{pollingInterval:15000});const [create,{isLoading}]=useCreateThreadMutation();
 async function add(){try{const t=await create().unwrap();setId(t.id);setError('')}catch(e){setError(err(e))}}
 return <div className={styles.chatLayout}><aside className="card"><label>Assistant<select value={assistant} onChange={e=>setParams(p=>{p.set('assistant',e.target.value);return p})}>{options.map(([id,label])=><option key={id} value={id}>{label}</option>)}</select></label><button className="primary" disabled={isLoading} onClick={()=>void add()}>New conversation</button>{(error||queryError)&&<p role="alert">{error||err(queryError)}</p>}{data?.threads.map(t=><button className={id===t.id?'primary':undefined} key={t.id} onClick={()=>setId(t.id)}>{t.title}</button>)}</aside>{id?<Conversation key={id} id={id} assistant={assistant}/>:<section className="card"><h2>Chat with Lumi</h2><p>Select or create a conversation.</p></section>}</div>
}
