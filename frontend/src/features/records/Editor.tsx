import {useEffect,useRef,useState,useCallback} from 'react';
import {useForm} from 'react-hook-form';
import {z} from 'zod';
import {zodResolver} from '@hookform/resolvers/zod';
import {conflictRecord,recordError,useRecordCommandMutation} from './recordsApi';
import {combinedDraft,payload,saveCommand,toDraft} from './helpers';
import type {Draft} from './helpers';
import type {Kind,RecordItem,RecordCommand} from './types';
import styles from './Records.module.scss';

const schema=z.object({title:z.string().trim().min(1,'Title is required').max(200),description:z.string(),status:z.enum(['todo','in_progress','completed']),priority:z.enum(['low','medium','high']),due:z.string().refine(v=>!v||!Number.isNaN(new Date(v).valueOf()),'Invalid date'),project:z.string().max(100),content:z.string(),pinned:z.boolean()});
// Keep in-memory draft and uncertain request across route changes, without storing private content on disk.
const pendingDrafts=new Map<string,{draft:Draft;pending:RecordCommand|null;base?:RecordItem}>();
export function clearRecordDrafts(){pendingDrafts.clear()}
export function Editor({kind,item,onClose,onSaved}:{kind:Kind;item?:RecordItem;onClose:()=>void;onSaved:(r:RecordItem)=>void}){
  const key=kind+':'+(item?.id??'new');
  const cached=pendingDrafts.get(key);
  const base=useRef<RecordItem|undefined>(cached?.base??item);
  const pending=useRef<RecordCommand|null>(cached?.pending??null);
  const form=useForm<Draft>({resolver:zodResolver(schema),defaultValues:cached?.draft??toDraft(item)});
  const {register,handleSubmit,reset,watch,getValues,formState:{errors,isDirty}}=form;
  const [mutate]=useRecordCommandMutation();
  const [busy,setBusy]=useState(false);
  const busyRef=useRef(false);
  const [message,setMessage]=useState(cached?.pending?'Previous save not confirmed. Retry it.':'');
  const [failed,setFailed]=useState(!!cached?.pending);
  const [conflict,setConflict]=useState<RecordItem|null>(null);
  const [saved,setSaved]=useState(false);
  const [review,setReview]=useState(false);
  const draft=watch();
  const isUnsaved=isDirty||(!saved&&!!cached)||failed||!!conflict;
  // Keep draft in memory on every change; no API token or records in localStorage.
  useEffect(()=>{
    const sub=watch(value=>{
      pendingDrafts.set(key,{draft:value as Draft,pending:pending.current,base:base.current});
      setSaved(false);
    });
    return()=>sub.unsubscribe();
  },[watch,key]);
  useEffect(()=>{
    function warn(e:BeforeUnloadEvent){if(isUnsaved||busyRef.current){e.preventDefault();e.returnValue='';}}
    window.addEventListener('beforeunload',warn);return()=>window.removeEventListener('beforeunload',warn);
  },[isUnsaved]);
  const perform=useCallback(async(values:Draft,command?:RecordCommand)=>{
    if(busyRef.current)return;
    busyRef.current=true;setBusy(true);setMessage('Saving…');setFailed(false);
    // Reuse an uncertain operation exactly, even if form changes since sending it.
    const cmd=command??pending.current??saveCommand(kind,values,base.current);
    pending.current=cmd;
    pendingDrafts.set(key,{draft:values,pending:cmd,base:base.current});
    try{
      const result=await mutate({kind,command:cmd}).unwrap();
      const sent=cmd.data;
      const current=toDraft(result);
      // If the user edited after a failed request, retain the newer draft.
      const changedAfter=JSON.stringify(payload(kind,values))!==JSON.stringify(sent);
      base.current=result;pending.current=null;setConflict(null);setReview(false);
      reset(current);
      if(changedAfter){reset(values,{keepDefaultValues:true});pendingDrafts.set(key,{draft:values,pending:null,base:result});setMessage('Previous save confirmed. New changes are unsaved.');}
      else{pendingDrafts.delete(key);setMessage('Saved · version '+result.version);setSaved(true);}
      onSaved(result);
    }catch(e){
      const latest=conflictRecord(e);
      if(latest){pending.current=null;setConflict(latest);setMessage('Changed elsewhere. Compare your work with the server.');}
      else{const code=(e as {status?:unknown})?.status;if(typeof code==='number'&&code<500)pending.current=null;setFailed(true);setMessage(recordError(e));}
      pendingDrafts.set(key,{draft:values,pending:pending.current,base:base.current});
    }finally{busyRef.current=false;setBusy(false);}
  },[kind,key,mutate,onSaved,reset]);
  const draftSignature=JSON.stringify(draft);
  useEffect(()=>{
    // Only autosave an existing note, never retry a failed request silently.
    if(kind!=='notes'||!base.current||!isDirty||busy||failed||conflict||review)return;
    const timer=window.setTimeout(()=>void handleSubmit(v=>perform(v))(),1200);
    return()=>window.clearTimeout(timer);
  },[draftSignature,kind,isDirty,busy,failed,conflict,review,handleSubmit,perform]);
  function choose(choice:'mine'|'theirs'|'combine'){
    if(!conflict)return;
    const mine=getValues(),theirs=toDraft(conflict);
    base.current=conflict;pending.current=null;setConflict(null);setFailed(false);
    reset(theirs);
    if(choice==='theirs'){setReview(false);pendingDrafts.delete(key);setSaved(true);setMessage('Loaded server version '+conflict.version);onSaved(conflict);}
    else{setReview(true);const next=choice==='combine'?combinedDraft(kind,mine,theirs):mine;reset(next,{keepDefaultValues:true});setMessage('Review your chosen changes, then save.');pendingDrafts.set(key,{draft:next,pending:null,base:conflict});}
  }
  function close(){
    if(busy)return;
    if(isUnsaved&&!window.confirm('Close editor? Unsaved work stays in this session.'))return;
    if(isUnsaved)pendingDrafts.set(key,{draft:getValues(),pending:pending.current,base:base.current});
    onClose();
  }
  return <section className="card" aria-label={kind==='tasks'?'Task editor':'Note editor'}>
    <div className={styles.heading}><h2>{base.current?'Edit':'New'} {kind==='tasks'?'task':'note'}</h2><button onClick={close} disabled={busy}>Close</button></div>
    <form className={styles.form} onSubmit={handleSubmit(v=>perform(v))}>
      <fieldset disabled={busy||!!conflict}>
        <label>Title<input {...register('title')} aria-invalid={!!errors.title}/>{errors.title&&<small role="alert">{errors.title.message}</small>}</label>
        {kind==='tasks'?<>
          <label>Description<textarea {...register('description')} rows={4}/></label>
          <label>Project<input {...register('project')}/>{errors.project&&<small role="alert">{errors.project.message}</small>}</label>
          <label>Priority<select {...register('priority')}><option value="low">Low</option><option value="medium">Medium</option><option value="high">High</option></select></label>
          <label>Status<select {...register('status')}><option value="todo">To do</option><option value="in_progress">In progress</option><option value="completed">Completed</option></select></label>
          <label>Due date and time<input type="datetime-local" {...register('due')}/>{errors.due&&<small role="alert">{errors.due.message}</small>}</label>
        </>:<>
          <label>Content<textarea className={styles.note} {...register('content')} rows={12}/></label>
          <label className={styles.check}><input type="checkbox" {...register('pinned')}/> Pin note</label>
        </>}
      </fieldset>
      <p role={failed?'alert':'status'} className={failed?'notice':undefined}>{message|| (isDirty?'Unsaved changes':kind==='notes'&&item?'Autosave is on.':'Ready')}</p>
      {!conflict&&<button type="submit" disabled={busy} className="primary">{busy?'Saving…':failed?'Retry save':'Save'}</button>}
    </form>
    {conflict&&<section className={styles.conflict} aria-label="Resolve conflict">
      <h2>Changed elsewhere</h2><p>Review both versions before saving. Your edits have not been discarded.</p>
      <div className={styles.compare}><div><h3>Keep mine</h3><pre>{JSON.stringify(getValues(),null,2)}</pre></div><div><h3>Server version {conflict.version}</h3><pre>{JSON.stringify(toDraft(conflict),null,2)}</pre></div></div>
      <div className={styles.actions}><button onClick={()=>choose('mine')}>Keep mine</button><button onClick={()=>choose('theirs')}>Take theirs</button><button onClick={()=>choose('combine')}>Combine and review</button></div>
    </section>}
  </section>;
}
