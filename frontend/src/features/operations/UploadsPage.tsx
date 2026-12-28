import {useEffect,useRef,useState} from 'react';
import {useFoldersQuery} from '../files/filesApi';
import {session} from '../../api/session';
import {useUploadsQuery,useBeginUploadMutation,useUploadActionMutation,err} from './operationsApi';
import type {Upload} from './operationsApi';
import styles from './Operations.module.scss';
const CHUNK=256*1024,MAX=20*1024*1024;
async function hash(file:File){return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',await file.arrayBuffer())),b=>b.toString(16).padStart(2,'0')).join('')}
async function req(path:string,options:RequestInit,signal:AbortSignal){
 const s=session();if(!s)throw new Error('Not connected');
 const res=await fetch(s.address+path,{...options,signal,headers:{'X-Assistant-Token':s.token},redirect:'error',credentials:'omit',cache:'no-store'});
 if(!res.ok){const b=await res.json().catch(()=>null);throw new Error(typeof b?.detail==='string'?b.detail:'Upload request failed: '+res.status)}
 return await res.json() as Upload;
}
export function UploadsPage(){
 const [folder,setFolder]=useState(''),[selected,setSelected]=useState<File|null>(null),[message,setMessage]=useState(''),[progress,setProgress]=useState<Upload|null>(null),[busy,setBusy]=useState(false),[resumeId,setResumeId]=useState('');
 const {data:folders}=useFoldersQuery();const {data:uploads,error,refetch}=useUploadsQuery(undefined,{pollingInterval:2000});
 const [begin]=useBeginUploadMutation(),[action]=useUploadActionMutation();
 const transferId=useRef<string|null>(null),control=useRef<AbortController|null>(null),mounted=useRef(true),running=useRef(false),generation=useRef(0);
 useEffect(()=>{mounted.current=true;return()=>{mounted.current=false;generation.current++;control.current?.abort()}},[]);
 async function run(){
  if(!selected||running.current)return;if(selected.size<=0||selected.size>MAX){setMessage('Files must be 1 byte to 20 MiB.');return}
  running.current=true;setBusy(true);setMessage('Checking file…');const g=++generation.current;const ac=new AbortController();control.current=ac;
  try{
   const digest=await hash(selected);if(ac.signal.aborted)return;let u:Upload;
   if(resumeId){u=await req('/api/ui/uploads/'+encodeURIComponent(resumeId),{},ac.signal);if(u.sha256!==digest||u.size!==selected.size)throw new Error('Select the same original file to resume');if(u.status==='paused')u=await req('/api/ui/uploads/'+u.id+'/resume',{method:'POST'},ac.signal);if(u.status!=='uploading')throw new Error('Upload is not active')}
   else {u=await begin({name:selected.name,folder,size:selected.size,sha256:digest}).unwrap();if(ac.signal.aborted)return;}
   transferId.current=u.id;if(mounted.current){setProgress(u);setResumeId(u.id)}
   while(u.received<u.size){const part=selected.slice(u.received,u.received+CHUNK);u=await req('/api/ui/uploads/'+u.id+'/chunk?offset='+u.received,{method:'PUT',body:part},ac.signal);if(mounted.current&&generation.current===g)setProgress(u)}
   u=await req('/api/ui/uploads/'+u.id+'/finish',{method:'POST'},ac.signal);if(mounted.current&&generation.current===g){setProgress(u);setMessage('File saved to workspace. Knowledge indexing is a separate operation.');setResumeId('');setSelected(null)}
  }catch(e){if(mounted.current&&generation.current===g)setMessage(ac.signal.aborted?'Transfer interrupted; use the server offset to resume.':e instanceof Error?e.message:err(e))}
  finally{transferId.current=null;running.current=false;if(mounted.current){setBusy(false);void refetch()}}
 }
 async function command(id:string,a:string){
  if(transferId.current===id&&running.current){generation.current++;control.current?.abort()}
  try{const r=await action({id,action:a}).unwrap();setProgress(r);setMessage(a==='cancel'?'Upload cancelled; staged bytes removed.':'Upload paused. Select original file to resume.');if(a==='cancel'&&resumeId===id)setResumeId('')}catch(e){setMessage(err(e))}void refetch()
 }
 return <div className={styles.page}><section className="card"><h2>Uploads and imports</h2><p>Choose a writable workspace folder and a file. Maximum 20 MiB per file.</p><label>Destination<select value={folder} onChange={e=>setFolder(e.target.value)} disabled={busy||!!resumeId}><option value="">Choose folder</option>{folders?.filter(f=>f.write).map(f=><option key={f.path}>{f.path}</option>)}</select></label><label>{resumeId?'Select original file again':'File'}<input type="file" accept=".txt,.md,.csv,.json,.pdf,.xlsx,.docx" disabled={busy} onChange={e=>setSelected(e.target.files?.[0]??null)}/></label><button className="primary" disabled={busy||!selected||(!folder&&!resumeId)} onClick={()=>void run()}>{busy?'Transferring…':resumeId?'Resume selected upload':'Start upload'}</button>{resumeId&&!busy&&<button onClick={()=>{setResumeId('');setProgress(null)}}>Choose new upload</button>}{progress&&<div><progress max={progress.size} value={progress.received}/> {Math.floor(100*progress.received/progress.size)}% · {progress.status}</div>}{message&&<p role="status">{message}</p>}</section><section className="card"><h2>Transfer history</h2>{error&&<p role="alert">{err(error)}</p>}{uploads?.map(u=><article className="card" key={u.id}><strong>{u.name}</strong><p>{u.status} · {u.received.toLocaleString()} / {u.size.toLocaleString()} bytes</p><progress max={u.size} value={u.received}/>{u.path&&<small>{u.path}</small>}{['uploading','paused'].includes(u.status)&&<div className={styles.actions}>{u.status==='uploading'&&<button onClick={()=>void command(u.id,'pause')}>Pause</button>}<button disabled={busy} onClick={()=>{setResumeId(u.id);setSelected(null);setProgress(u);setMessage('Select the same file using the file picker above.')}}>Resume</button><button onClick={()=>{if(window.confirm('Cancel and remove staged bytes?'))void command(u.id,'cancel')}}>Cancel</button></div>}</article>)}</section></div>
}
