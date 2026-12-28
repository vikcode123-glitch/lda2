import {useState} from 'react';
import {useFoldersQuery,useGrantMutation,useRevokeMutation,useBrowseQuery,useReadFileQuery,useWriteFileMutation,fileError} from './filesApi';
import type {Preview} from './filesApi';
import {Icon,asset} from '../../components/Icon';
import styles from './Files.module.scss';
function TextEditor({file,onClose}:{file:Preview;onClose:()=>void}){
 const [content,setContent]=useState(file.content),[saved,setSaved]=useState(file.content),[etag,setEtag]=useState(file.etag),[message,setMessage]=useState('');
 const [write,{isLoading}]=useWriteFileMutation();
 async function save(){try{const r=await write({path:file.path,content,etag}).unwrap();setSaved(content);setEtag(r.etag);setMessage('Saved.');}catch(e){setMessage(fileError(e));}}
 return <section className="card"><div className={styles.heading}><h2>Text preview</h2><button onClick={()=>{if(content===saved||window.confirm('Discard unsaved text?'))onClose()}}>Close</button></div><small className={styles.path}>{file.path}</small>
 <textarea aria-label="File content" rows={12} readOnly={!file.write} disabled={isLoading} value={content} onChange={e=>setContent(e.target.value)}/>
 <div className={styles.actions}><small>{file.write?'Read and write':'Read only'} · {content!==saved?'Unsaved changes':'No unsaved changes'}</small>{file.write&&<button className="primary" disabled={isLoading||content===saved} onClick={()=>void save()}>{isLoading?'Saving…':'Save file'}</button>}</div>{message&&<p role="status">{message}</p>}</section>
}
function FilePreview({path,onClose}:{path:string;onClose:()=>void}){
 const {currentData:data,error,isFetching,refetch}=useReadFileQuery(path);
 if(error)return <section className="card"><p role="alert">{fileError(error)}</p><button onClick={()=>void refetch()}>Retry</button> <button onClick={onClose}>Close</button></section>;
 if(!data)return <p role="status">{isFetching?'Loading file…':'No file available'}</p>;
 return <TextEditor key={data.path} file={data} onClose={onClose}/>;
}
export function FilesPage(){
 const {data:folders,error:foldersError,isFetching:loading,refetch}=useFoldersQuery();
 const [path,setPath]=useState(''),[file,setFile]=useState(''),[input,setInput]=useState('workspace'),[canWrite,setCanWrite]=useState(false),[message,setMessage]=useState('');
 const {currentData:listing,error,isFetching,refetch:refresh}=useBrowseQuery(path,{skip:!path});
 const [grant,{isLoading:granting}]=useGrantMutation();const [revoke,{isLoading:revoking}]=useRevokeMutation();
 async function add(){setMessage('');if(!window.confirm('Grant '+(canWrite?'read and write':'read')+' permission to '+input+'? Existing assistants may use this rule.'))return;try{const r=await grant({path:input,write:canWrite}).unwrap();setPath(r.path);setMessage('Folder permission saved.');}catch(e){setMessage(fileError(e));}}
 async function remove(p:string){if(!window.confirm('Revoke access to this folder and its nested grants?'))return;try{await revoke(p).unwrap();setFile('');setPath('');setMessage('Permission revoked.');}catch(e){setMessage(fileError(e));}}
 function browse(p:string){setPath(p);setFile('')}
 return <div className={styles.page}><div className={styles.heading}><h1>Files</h1><small>Local workspace only</small></div>
 <section className="card"><h2>Allowed folders</h2><p><small>New grants are limited to the project workspace. The most specific folder rule takes precedence.</small></p>{foldersError&&<p role="alert">{fileError(foldersError)} <button onClick={()=>void refetch()}>Retry</button></p>}{loading&&<p role="status">Loading permissions…</p>}
 {folders?.map(f=><div className={styles.rule} key={f.path}><Icon name={f.read?'folder-open':'folder-lock'}/><div className={styles.path}><strong>{f.path}</strong><small>{f.read?f.write?'Read and write':'Read only':'Blocked'}</small></div><button disabled={!f.read} onClick={()=>browse(f.path)}>Browse</button><button disabled={revoking||!f.read} onClick={()=>void remove(f.path)}>Remove access</button></div>)}
 <form className={styles.actions} onSubmit={e=>{e.preventDefault();void add()}}><label>Folder path<input value={input} onChange={e=>setInput(e.target.value)} required/></label><label className={styles.check}><input type="checkbox" checked={canWrite} onChange={e=>setCanWrite(e.target.checked)}/> Allow writing</label><button className="primary" disabled={granting}>Add / update permission</button></form>{message&&<p role="status">{message}</p>}</section>
 <section className="card"><div className={styles.heading}><h2>Workspace browser</h2>{path&&<button onClick={()=>void refresh()}>Refresh</button>}</div>
 <form className={styles.actions} onSubmit={e=>{e.preventDefault();browse(input)}}><label>Open path<input value={input} onChange={e=>setInput(e.target.value)}/></label><button>Open</button></form>
 {!path&&<div className={styles.empty}><img width="120" src={asset('illustrations/ill-empty-list.svg')} alt=""/><p>Select an allowed folder.</p></div>}
 {isFetching&&<p role="status">Loading folder…</p>}{error&&<p className="notice" role="alert">{fileError(error)}</p>}
 {listing&&<><div className={styles.actions}><button disabled={!listing.parent} onClick={()=>listing.parent&&browse(listing.parent)}>Parent folder</button><small className={styles.path}>{listing.path} · {listing.write?'Read and write':'Read only'}</small></div>
 <div className={styles.table} role="table" aria-label="Folder contents"><div role="row" className={styles.fileRow}><strong role="columnheader">Name</strong><strong role="columnheader">Permission</strong><strong role="columnheader">Modified</strong><strong role="columnheader">Size</strong></div>{listing.items.map(i=><div role="row" className={styles.fileRow} key={i.path}><span role="cell"><button className={styles.fileName} onClick={()=>i.directory?browse(i.path):setFile(i.path)}><Icon name={i.directory?'folder-open':'file-text'}/>{i.name}</button></span><small role="cell">{i.write?'Read/write':'Read only'}</small><small role="cell">{new Date(i.modified*1000).toLocaleString()}</small><small role="cell">{i.size===null?'—':i.size.toLocaleString()+' B'}</small></div>)}</div>{listing.items.length===0&&<p>No accessible entries.</p>}</>}
 </section>{file&&<FilePreview key={file} path={file} onClose={()=>setFile('')}/>}</div>
}
