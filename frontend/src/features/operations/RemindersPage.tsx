import {useState} from 'react';
import {localInput} from '../calendar/dateTime';
import {useRemindersQuery,useNewReminderMutation,useEditReminderMutation,useReminderActionMutation,useReminderHistoryQuery,useNotificationsQuery,useReadNoticeMutation,err} from './operationsApi';
import type {Reminder,ReminderInput} from './operationsApi';
import styles from './Operations.module.scss';
function Edit({item,briefing,onClose}:{item?:Reminder;briefing:boolean;onClose:()=>void}){
 const [title,setTitle]=useState(item?.title??(briefing?'Daily briefing':'')),[message,setMessage]=useState(item?.message??''),[date,setDate]=useState(localInput(item?.next_at?new Date(item.next_at):new Date(Date.now()+120000))),[repeat,setRepeat]=useState(item?.repeat_rule??'once'),[policy,setPolicy]=useState(item?.missed_policy??'coalesce'),[error,setError]=useState('');
 const [create,{isLoading:c}]=useNewReminderMutation(),[edit,{isLoading:e}]=useEditReminderMutation();
 const [key]=useState(()=>crypto.randomUUID());
 const timezone=Intl.DateTimeFormat().resolvedOptions().timeZone;
 async function submit(){
  try{
   const instant=new Date(date);if(!Number.isFinite(instant.getTime()))throw new Error('Invalid date');
   const body:ReminderInput={title,message,due_at:instant.toISOString(),repeat:briefing?'daily':repeat,timezone:item?.timezone??timezone,missed_policy:policy};
   if(item)await edit({id:item.id,body:{...body,revision:item.revision}}).unwrap();else await create({body,briefing,key}).unwrap();
   onClose();
  }catch(x){setError(x instanceof Error?x.message:err(x))}
 }
 return <form className="card" onSubmit={ev=>{ev.preventDefault();void submit()}}><h3>{item?'Edit schedule':briefing?'New daily briefing':'New reminder'}</h3><label>Title<input required maxLength={200} value={title} onChange={ev=>setTitle(ev.target.value)}/></label>{!briefing&&<label>Message<textarea maxLength={2000} value={message} onChange={ev=>setMessage(ev.target.value)}/></label>}<label>Next time ({timezone})<input required type="datetime-local" value={date} onChange={ev=>setDate(ev.target.value)}/></label><small>Repeats in {item?.timezone??timezone}; displayed time uses your computer's zone.</small>{!briefing&&<label>Repeat<select value={repeat} onChange={ev=>setRepeat(ev.target.value)}>{['once','daily','weekly','monthly'].map(r=><option key={r}>{r}</option>)}</select></label>}<label>Missed schedule<select value={policy} onChange={ev=>setPolicy(ev.target.value)}><option value="coalesce">Deliver late / merge missed work</option><option value="skip">Skip missed work</option></select></label>{error&&<p role="alert">{error}</p>}<div className={styles.actions}><button className="primary" disabled={c||e}>Save</button><button type="button" disabled={c||e} onClick={onClose}>Close</button></div></form>
}
function History({id}:{id:string}){const {data,error}=useReminderHistoryQuery(id);return <section className="card"><h3>Schedule history</h3>{error&&<p role="alert">{err(error)}</p>}{data?.map(h=><article key={h.seq}><strong>{h.event}</strong> — {new Date(h.stamp).toLocaleString()}<pre>{JSON.stringify(h.detail,null,2)}</pre></article>)}</section>}
export function RemindersPage({briefing=false}:{briefing?:boolean}){
 const [editor,setEditor]=useState<Reminder|'new'|null>(null),[history,setHistory]=useState(''),[msg,setMsg]=useState('');
 const {data,error}=useRemindersQuery(undefined,{pollingInterval:5000});
 const {data:notices,error:noticeError}=useNotificationsQuery(undefined,{pollingInterval:5000});
 const [act,{isLoading}]=useReminderActionMutation(),[read]=useReadNoticeMutation();
 async function action(id:string,a:'cancel'|'retry'){try{await act({id,action:a}).unwrap();setMsg('Schedule updated.')}catch(e){setMsg(err(e))}}
 return <div className={styles.page}><div className={styles.header}><h2>{briefing?'Daily briefing':'Reminders'}</h2><button className="primary" onClick={()=>setEditor('new')}>New {briefing?'briefing':'reminder'}</button></div>{error&&<p role="alert">{err(error)}</p>}{msg&&<p role="status">{msg}</p>}{editor&&<Edit key={editor==='new'?'new':editor.id} item={editor==='new'?undefined:editor} briefing={briefing} onClose={()=>setEditor(null)}/>}
 {data?.filter(r=>briefing?r.kind==='briefing':r.kind!=='briefing').map(r=><section className="card" key={r.id}><h3>{r.title}</h3><p>{r.status} · {r.repeat_rule} · {r.timezone} · {r.missed_policy}</p><p>Next: {r.next_at?new Date(r.next_at).toLocaleString():'None'} · failures {r.failures}</p>{r.retry_after&&<p>Retry: {new Date(r.retry_after).toLocaleString()}</p>}<div className={styles.actions}>{r.status==='active'&&r.kind!=='calendar'&&<button onClick={()=>setEditor(r)}>Edit</button>}{['active','failed'].includes(r.status)&&<button disabled={isLoading} onClick={()=>{if(window.confirm('Cancel this schedule?'))void action(r.id,'cancel')}}>Cancel</button>}{r.status==='failed'&&<button disabled={isLoading} onClick={()=>void action(r.id,'retry')}>Retry</button>}<button onClick={()=>setHistory(history===r.id?'':r.id)}>History</button></div>{history===r.id&&<History id={r.id}/>}</section>)}
 <section className="card"><h2>Notifications</h2>{noticeError&&<p role="alert">{err(noticeError)}</p>}{notices?.filter(n=>briefing?n.kind==='briefing':n.kind!=='briefing').map(n=><article key={n.id} className="card"><strong>{n.title} {n.read_at?'':'· Unread'}</strong><p>{n.message}</p><small>Due {new Date(n.scheduled_at).toLocaleString()} · Delivered {new Date(n.triggered_at).toLocaleString()} · {n.occurrences} occurrence(s) · {Math.max(0,Math.floor((Date.parse(n.triggered_at)-Date.parse(n.scheduled_at))/1000))} seconds late</small>{!n.read_at&&<button onClick={()=>void read(n.id).unwrap().catch(e=>setMsg(err(e)))}>Mark read</button>}</article>)}</section></div>
}
