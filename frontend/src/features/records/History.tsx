import {useState} from 'react';
import {useRecordHistoryQuery,useRecordCommandMutation,recordError} from './recordsApi';
import type {Kind,RecordItem,RecordCommand} from './types';
import styles from './Records.module.scss';
import {useRef} from 'react';
export function History({kind,item,onClose,onSaved}:{kind:Kind;item:RecordItem;onClose:()=>void;onSaved:(r:RecordItem)=>void}){
  const {data,error,isFetching,refetch}=useRecordHistoryQuery({kind,id:item.id});
  const [left,setLeft]=useState(item.version);
  const [right,setRight]=useState(Math.max(1,item.version-1));
  const [run,{isLoading}]=useRecordCommandMutation();
  const [message,setMessage]=useState('');
  const uncertain=useRef<RecordCommand|null>(null);
  const a=data?.find(x=>x.version===left),b=data?.find(x=>x.version===right);
  function text(snapshot:Partial<RecordItem>|undefined){
    if(!snapshot)return 'Version unavailable';
    return [snapshot.title,kind==='notes'?snapshot.content:snapshot.description,kind==='tasks'?('Project: '+(snapshot.project??'')+' · Status: '+snapshot.status+' · Priority: '+snapshot.priority+' · Due: '+(snapshot.due_date??'None')):''].filter(Boolean).join('\n\n');
  }
  async function restore(){
    if(!a)return;
    if(!uncertain.current&&!window.confirm('Restore version '+left+' as a new version?'))return;
    const command:RecordCommand=uncertain.current??{request_id:crypto.randomUUID(),action:'restore_version',record_id:item.id,expected_version:item.version,restore_version:left};
    uncertain.current=command;
    try{const result=await run({kind,command}).unwrap();uncertain.current=null;onSaved(result);setLeft(result.version);setMessage('Restored as version '+result.version);}
    catch(e){if((e as {status?:number})?.status===409)uncertain.current=null;setMessage(recordError(e));}
  }
  return <section className="card"><div className={styles.heading}><h2>Version history — {item.title}</h2><button onClick={onClose} disabled={isLoading}>Close</button></div>
    {isFetching&&!data&&<p role="status">Loading history…</p>}{error&&<p role="alert">{recordError(error)} <button onClick={()=>void refetch()}>Retry</button></p>}
    {data&&<><div className={styles.compare}>
      {[{v:left,set:setLeft,entry:a,label:'Version A'},{v:right,set:setRight,entry:b,label:'Version B'}].map(x=><div key={x.label}><label>{x.label}<select value={x.v} disabled={isLoading||!!uncertain.current} onChange={e=>x.set(Number(e.target.value))}>{data.map(h=><option key={h.id} value={h.version}>v{h.version} — {h.action} — {new Date(h.created_at).toLocaleString()}</option>)}</select></label><pre>{text(x.entry?.snapshot)}</pre></div>)}
      </div><p>{text(a?.snapshot)===text(b?.snapshot)?'No visible text differences.':'Versions differ. Review both sides.'}</p>
      <button disabled={!a||isLoading} onClick={()=>void restore()}>{isLoading?'Restoring…':uncertain.current?'Retry restore':'Restore version A'}</button>
      <ol>{data.map(h=><li key={h.id}>v{h.version} · {h.action} · {h.source} · {new Date(h.created_at).toLocaleString()}</li>)}</ol></>}
    {message&&<p role="status">{message}</p>}
  </section>;
}
