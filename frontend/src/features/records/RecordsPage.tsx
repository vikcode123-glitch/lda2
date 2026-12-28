import {useCallback,useEffect,useRef,useState} from 'react';
import {useRecordListQuery,useRecordCommandMutation,recordError} from './recordsApi';
import {Editor} from './Editor';
import {History} from './History';
import {WindowedList} from './WindowedList';
import {Icon,asset} from '../../components/Icon';
import type {Action,Filters,Kind,RecordCommand,RecordItem,View} from './types';
import styles from './Records.module.scss';

function Highlight({text,q}:{text:string;q:string}){
  if(!q.trim())return <>{text}</>;
  const needle=q.toLocaleLowerCase();const lower=text.toLocaleLowerCase();const chunks=[];let from=0,at=lower.indexOf(needle);
  while(at>=0){chunks.push(<span key={from+':text'}>{text.slice(from,at)}</span>,<mark key={at+':mark'}>{text.slice(at,at+needle.length)}</mark>);from=at+needle.length;at=lower.indexOf(needle,from);}
  chunks.push(<span key="last">{text.slice(from)}</span>);return <>{chunks}</>;
}
function snippet(text:string,q:string){const at=q?text.toLowerCase().indexOf(q.toLowerCase()):-1;const start=Math.max(0,at-40);return (start?'…':'')+text.slice(start,start+180)+(text.length>start+180?'…':'');}
function displayDue(value?:string|null){if(!value)return 'No due date';return new Date(value).toLocaleString()}
const pageSize=250;
export function RecordsPage({kind}:{kind:Kind}){
  const [view,setView]=useState<View>('active');
  const [search,setSearch]=useState(''),[q,setQ]=useState('');
  const [sort,setSort]=useState<Filters['sort']>('updated'),[direction,setDirection]=useState<Filters['direction']>('desc');
  const [status,setStatus]=useState(''),[priority,setPriority]=useState(''),[project,setProject]=useState(''),[pinned,setPinned]=useState(false),[offset,setOffset]=useState(0);
  const [editor,setEditor]=useState<{key:string;item?:RecordItem}|null>(null);
  const [history,setHistory]=useState<RecordItem|null>(null);
  const [message,setMessage]=useState('');
  const [failed,setFailed]=useState(false);
  const [mutate,{isLoading:changing}]=useRecordCommandMutation();
  const pending=useRef<RecordCommand|null>(null);
  useEffect(()=>{const t=setTimeout(()=>{setQ(search.trim());setOffset(0)},300);return()=>clearTimeout(t)},[search]);
  const filters:Filters={kind,view,q,sort,direction,status,priority,project,pinned,offset,limit:pageSize};
  const {currentData:data,error,isFetching,refetch}=useRecordListQuery(filters,{pollingInterval:15000});
  const result=data?.items??[];
  // Stable callback: editor autosave must not restart on every parent render.
  const onSaved=useCallback((r:RecordItem)=>{setMessage('Saved — version '+r.version);setHistory(h=>h?.id===r.id?r:h);},[]);
  const title=kind==='tasks'?'Tasks':'Notes';
  async function runAction(action:Action,item:RecordItem){
    if(pending.current)return;
    if(action==='delete'&&!window.confirm('Move "'+item.title+'" to trash? You can restore it.'))return;
    const cmd:RecordCommand={request_id:crypto.randomUUID(),action,record_id:item.id,expected_version:item.version};
    pending.current=cmd;await sendAction(cmd);
  }
  async function sendAction(command:RecordCommand){
    setFailed(false);setMessage('Saving change…');
    try{const r=await mutate({kind,command}).unwrap();pending.current=null;onSaved(r);}
    catch(e){if(typeof (e as {status?:unknown})?.status==='number'&&Number((e as {status:number}).status)<500){pending.current=null;void refetch();}else setFailed(true);setMessage(recordError(e));}
  }
  return <div className={styles.page}>
    <div className={styles.heading}><div><h1>{title}</h1><p><small>Manage your local {kind}.</small></p></div><button className="primary" onClick={()=>{setEditor({key:'new'});setHistory(null)}} disabled={!!editor}> <Icon name="plus"/> New {kind==='tasks'?'task':'note'}</button></div>
    <div className={styles.actions} role="group" aria-label="Record view">{(['active','archived','trash'] as const).map(v=><button key={v} aria-pressed={view===v} className={view===v?'primary':undefined} onClick={()=>{setView(v);setOffset(0)}}>{v==='active'?'Active':v==='archived'?'Archive':'Trash'}</button>)}</div>
    {editor&&<Editor key={editor.key} kind={kind} item={editor.item} onClose={()=>setEditor(null)} onSaved={onSaved}/>}
    {history&&<History kind={kind} item={history} onClose={()=>setHistory(null)} onSaved={onSaved}/>}
    <section className="card">
      <div className={styles.filters}>
        <label>Search<input value={search} onChange={e=>setSearch(e.target.value)} placeholder={'Search '+kind}/></label>
        <label>Sort<select value={sort} onChange={e=>{setSort(e.target.value as Filters['sort']);setOffset(0)}}><option value="updated">Last updated</option><option value="created">Created date</option><option value="title">Title</option>{kind==='tasks'&&<><option value="due">Due date</option><option value="priority">Priority</option></>}</select></label>
        <label>Direction<select value={direction} onChange={e=>{setDirection(e.target.value as Filters['direction']);setOffset(0)}}><option value="desc">Descending</option><option value="asc">Ascending</option></select></label>
        {kind==='tasks'?<>
          <label>Status<select value={status} onChange={e=>{setStatus(e.target.value);setOffset(0)}}><option value="">All</option><option value="todo">To do</option><option value="in_progress">In progress</option><option value="completed">Completed</option></select></label>
          <label>Priority<select value={priority} onChange={e=>{setPriority(e.target.value);setOffset(0)}}><option value="">All</option><option value="low">Low</option><option value="medium">Medium</option><option value="high">High</option></select></label>
          <label>Project (exact)<input value={project} onChange={e=>{setProject(e.target.value);setOffset(0)}}/></label>
        </>:<label className={styles.check}><input type="checkbox" checked={pinned} onChange={e=>{setPinned(e.target.checked);setOffset(0)}}/> Pinned only</label>}
      </div>
      {view==='trash'&&<p><small>Items are restorable while retained. Cleanup policy: {data?.trash_retention_days??30} days by default; cleanup runs separately.</small></p>}
      {error&&<p role="alert" className="notice">{recordError(error)} <button onClick={()=>void refetch()}>Retry</button></p>}
      {message&&<p role={failed?'alert':'status'}>{message} {failed&&<button disabled={changing} onClick={()=>{if(pending.current)void sendAction(pending.current)}}>Retry original action</button>}</p>}
      {isFetching&&<p role="status"><small>Refreshing…</small></p>}
      {data&&result.length===0&&<div className={styles.empty}><img src={asset(q?'illustrations/ill-empty-search.svg':'illustrations/ill-empty-list.svg')} alt=""/><h2>{q?'No results':'Nothing here yet'}</h2><p>{q?'Try a different search.':'New records will appear here.'}</p></div>}
      {result.length>0&&<WindowedList items={result} resetKey={JSON.stringify(filters)} render={item=><div className={styles.item}>
        <div className={styles.summary}>
          <strong><Highlight text={item.title} q={q}/> {item.pinned&&<span title="Pinned">· Pinned</span>}</strong>
          <small>{kind==='tasks'?<><span>{item.status?.replace('_',' ')} · {item.priority} · {displayDue(item.due_date)}</span>{item.project&&' · '+item.project}</>:<Highlight text={snippet(item.content??'',q)} q={q}/>} · v{item.version}</small>
        </div>
        <div className={styles.actions}>
          {view==='active'&&<><button disabled={!!editor} onClick={()=>{setEditor({key:item.id,item});setHistory(null)}} aria-label={'Edit '+item.title}>Edit</button><button disabled={changing||!!pending.current} onClick={()=>void runAction('archive',item)}>Archive</button></>}
          {view==='archived'&&<button disabled={changing||!!pending.current} onClick={()=>void runAction('unarchive',item)}>Restore</button>}
          {view==='trash'?<button disabled={changing||!!pending.current} onClick={()=>void runAction('restore_deleted',item)}>Restore</button>:<button disabled={changing||!!pending.current} onClick={()=>void runAction('delete',item)}>Trash</button>}
          <button onClick={()=>{if(editor)return;setHistory(item)}} disabled={!!editor}>History</button>
        </div>
      </div>}/>}
      <div className={styles.heading}>
        <small>{data?data.total===0?'0 records':(offset+1)+'–'+(offset+result.length)+' of '+data.total:'Loading records'}</small>
        <div className={styles.actions}><button disabled={offset===0||isFetching} onClick={()=>setOffset(Math.max(0,offset-pageSize))}>Previous</button><button disabled={!data||offset+pageSize>=data.total||isFetching} onClick={()=>setOffset(offset+pageSize)}>Next</button><button disabled={isFetching} onClick={()=>void refetch()}>Refresh</button></div>
      </div>
    </section>
  </div>;
}
