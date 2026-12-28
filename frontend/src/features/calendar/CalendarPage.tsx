import {useState,useRef} from 'react';
import {useForm} from 'react-hook-form';
import {z} from 'zod';
import {zodResolver} from '@hookform/resolvers/zod';
import {rangeFor,addDays,dateKey,localInput,formatTime,formatZone,intersects} from './dateTime';
import type {Mode} from './dateTime';
import {useCalendarQuery,useEventCommandMutation,useInterpretMutation,calError} from './calendarApi';
import type {EventSpec,Occurrence,Command,SaveResult} from './calendarApi';
import {Icon,asset} from '../../components/Icon';
import styles from './Calendar.module.scss';
const schema=z.object({title:z.string().trim().min(1,'Enter a title').max(200),description:z.string(),start_local:z.string().min(1),end_local:z.string().min(1),timezone:z.string().min(1),all_day:z.boolean(),repeat:z.enum(['once','daily','weekly','monthly']),until:z.string()}).refine(x=>x.end_local>x.start_local,{path:['end_local'],message:'End must be after start'});
type Draft=z.infer<typeof schema>;
const localZone=Intl.DateTimeFormat().resolvedOptions().timeZone||'Asia/Kolkata';
function Editor({date,event,onSave,onClose}:{date:Date;event?:Occurrence;onSave:(r:SaveResult)=>void;onClose:()=>void}){
 const start=new Date(date.getFullYear(),date.getMonth(),date.getDate(),9),end=new Date(start.getTime()+3600000);
 const {register,handleSubmit,watch,setValue,formState:{errors}}=useForm<Draft>({resolver:zodResolver(schema),defaultValues:event?{...event,repeat:event.series_repeat,until:event.until??'',start_local:event.start_local.slice(0,16),end_local:event.end_local.slice(0,16)}:{title:'',description:'',start_local:localInput(start),end_local:localInput(end),timezone:localZone,all_day:false,repeat:'once',until:''}});
 const [scope,setScope]=useState<Command['scope']>(event?.series_repeat!=='once'?'one':'all');
 const [phrase,setPhrase]=useState(''),[message,setMessage]=useState(''),[error,setError]=useState('');
 const [interpret,{isLoading:interpreting}]=useInterpretMutation();const [save,{isLoading}]=useEventCommandMutation();
 const pending=useRef<Command|null>(null);
 async function transmit(cmd:Command){
  pending.current=cmd;
  try{const r=await save(cmd).unwrap();pending.current=null;onSave(r);onClose();}
  catch(e){if(typeof (e as {status?:unknown}).status==='number'&&Number((e as {status:number}).status)<500)pending.current=null;setError(calError(e));}
 }
 async function submit(d:Draft){
  setError('');
  const data:EventSpec={...d,until:d.until||null};
  if(d.all_day){data.start_local=d.start_local.slice(0,10)+'T00:00';data.end_local=d.end_local.slice(0,10)+'T00:00';if(data.end_local<=data.start_local){setError('All-day end date must be after start date (exclusive).');return}}
  const cmd:Command=pending.current??{request_id:crypto.randomUUID(),action:event?'edit':'create',...(event?{event_id:event.id,version:event.version,occurrence:event.occurrence,scope}:{}),data};
  await transmit(cmd);
 }
 async function parse(){setError('');try{const x=await interpret({phrase,timezone:watch('timezone')}).unwrap();setValue('start_local',x.local,{shouldDirty:true});setMessage(x.local+' · '+x.timezone+(x.dst_shifted?' · Clock shifted forward':'')+' · Review before saving');}catch(e){setError(calError(e))}}
 return <section className="card"><div className={styles.heading}><h2>{event?'Edit event':'New event'}</h2><button disabled={isLoading} onClick={()=>{if(!pending.current||window.confirm("The last save may have succeeded. Refresh calendar before editing again."))onClose()}}>Close</button></div>
 <form className={styles.form} onSubmit={handleSubmit(submit)}><fieldset disabled={isLoading||!!pending.current}>
 <label>Title<input {...register('title')}/>{errors.title&&<small role="alert">{errors.title.message}</small>}</label>
 <label>Time zone<input {...register('timezone')} list="zones"/><datalist id="zones">{[...new Set([localZone,'Asia/Kolkata','UTC','America/New_York','Europe/London','Europe/Berlin','Asia/Tokyo'])].map(t=><option key={t} value={t}/>)}</datalist></label>
 <label>Natural-language start<input value={phrase} onChange={e=>setPhrase(e.target.value)} placeholder="next Friday 5pm"/></label><button type="button" disabled={!phrase||interpreting} onClick={()=>void parse()}>{interpreting?'Interpreting…':'Interpret date'}</button>{message&&<p role="status">{message}</p>}
 <label>Start<input type="datetime-local" {...register('start_local')}/></label><label>End<input type="datetime-local" {...register('end_local')}/>{errors.end_local&&<small role="alert">{errors.end_local.message}</small>}</label>
 <label className={styles.check}><input type="checkbox" {...register('all_day')}/> All day (end date exclusive)</label>
 <label>Repeat<select {...register('repeat')}><option value="once">Does not repeat</option><option value="daily">Daily</option><option value="weekly">Weekly</option><option value="monthly">Monthly</option></select></label>
 {watch('repeat')!=='once'&&<label>Repeat until (optional)<input type="date" {...register('until')}/></label>}
 {event&&event.series_repeat!=='once'&&<label>Apply changes to<select value={scope} onChange={e=>setScope(e.target.value as Command['scope'])}><option value="one">Only this occurrence</option><option value="following">This and following occurrences</option><option value="all">All occurrences</option></select></label>}
 <label>Description<textarea rows={3} {...register('description')}/></label>
 </fieldset>{error&&<p role="alert" className="notice">{error}</p>}<button type={pending.current?"button":"submit"} onClick={()=>{if(pending.current)void transmit(pending.current)}} className="primary" disabled={isLoading}>{isLoading?'Saving…':pending.current?'Retry original save':'Save event'}</button></form></section>
}
export function CalendarPage(){
 const [date,setDate]=useState(()=>new Date()),[mode,setMode]=useState<Mode>('month'),[first,setFirst]=useState(1);
 const [editing,setEditing]=useState<{day:Date;event?:Occurrence}|null>(null),[undo,setUndo]=useState<string|null>(null),[message,setMessage]=useState('');
 const [command,{isLoading}]=useEventCommandMutation();const pending=useRef<Command|null>(null);
 const range=rangeFor(date,mode,first);const {currentData:data,error,isFetching,refetch}=useCalendarQuery({start:range.start.toISOString(),end:range.end.toISOString()});
 function move(n:number){setDate(d=>mode==='month'?new Date(d.getFullYear(),d.getMonth()+n,1):addDays(d,n*(mode==='week'?7:1)))}
 function saved(r:SaveResult){setUndo(r.undo_id);setMessage('Saved. Calendar conflicts are marked in amber.');}
 async function run(c:Command){pending.current=c;try{const r=await command(c).unwrap();pending.current=null;saved(r);if(r.status==='undone')setMessage('Last change undone.');}catch(e){if(typeof (e as {status?:unknown}).status==='number'&&Number((e as {status:number}).status)<500)pending.current=null;setMessage(calError(e));}}
 const header=date.toLocaleDateString(undefined,{month:'long',year:'numeric',...(mode==='day'?{day:'numeric'}:{})});
 return <div className={styles.page}><div className={styles.heading}><h1>Calendar</h1><button className="primary" onClick={()=>setEditing({day:date})}><Icon name="calendar-plus"/> New event</button></div>
 <div className={styles.toolbar}><button aria-label="Previous period" onClick={()=>move(-1)}>←</button><h2>{header}</h2><button aria-label="Next period" onClick={()=>move(1)}>→</button><button onClick={()=>setDate(new Date())}>Today</button>{(['day','week','month'] as const).map(m=><button key={m} className={m===mode?'primary':undefined} aria-pressed={m===mode} onClick={()=>setMode(m)}>{m}</button>)}<label>Week starts<select value={first} onChange={e=>setFirst(Number(e.target.value))}><option value={1}>Monday</option><option value={0}>Sunday</option></select></label></div>
 <small>Displayed in {localZone}. Original event time zones appear on each event.</small>
 {message&&<p role="status">{message}</p>}{undo&&<button disabled={isLoading||!!pending.current} onClick={()=>void run({request_id:crypto.randomUUID(),action:'undo',undo_id:undo})}>Undo last change</button>}{pending.current&&<button disabled={isLoading} onClick={()=>void run(pending.current!)}>Retry original action</button>}
 {editing&&<Editor key={editing.event?editing.event.id+':'+editing.event.occurrence:dateKey(editing.day)} date={editing.day} event={editing.event} onSave={saved} onClose={()=>setEditing(null)}/>}
 {error&&<p role="alert" className="notice">{calError(error)} <button onClick={()=>void refetch()}>Retry</button></p>}{isFetching&&<p role="status">Refreshing events…</p>}
 <section className={mode==='day'?styles.day:styles.grid} aria-label={mode+' calendar'}>
 {range.days.map(day=>{const events=(data?.items??[]).filter(e=>intersects(e.start_time,e.end_time,day));return <section key={dateKey(day)} className={styles.cell}>
 <button className={styles.date} onClick={()=>setEditing({day})} aria-label={'Add event on '+dateKey(day)}>{day.toLocaleDateString(undefined,{weekday:'short',day:'numeric',...(mode!=='month'?{month:'short'}:{})})}</button>
 {events.map(e=><div key={e.id+':'+e.occurrence} className={e.clash?styles.clash:styles.event}>
 <button className={styles.eventTitle} onClick={()=>setEditing({day,event:e})}>{e.title}</button><small>{e.all_day?'All day':formatTime(e.start_time)+'–'+formatTime(e.end_time)}{e.clash?' · Clash':''}{e.exception?' · Exception':''}{e.dst_shifted?' · DST shift':''}</small><small>{e.timezone!==localZone?formatZone(e.start_time,e.timezone)+' · '+e.timezone:e.series_repeat!=='once'?'Repeats '+e.series_repeat:''}</small>
 <button disabled={isLoading||!!pending.current} onClick={()=>{if(window.confirm('Remove this occurrence? You can undo the change.'))void run({request_id:crypto.randomUUID(),action:'skip',event_id:e.id,version:e.version,occurrence:e.occurrence})}}>Remove</button></div>)}</section>})}</section>
 {data?.items.length===0&&<div className="card"><img width="100" src={asset('illustrations/ill-empty-list.svg')} alt=""/><p>No events in this period.</p></div>}
 {!!data?.exceptions.length&&<section className="card"><h2>Recurrence exceptions</h2>{data.exceptions.map(e=><p key={e.id+':'+e.occurrence}>{e.title} · {new Date(e.original_start).toLocaleString()} · {e.kind}</p>)}</section>}</div>
}
