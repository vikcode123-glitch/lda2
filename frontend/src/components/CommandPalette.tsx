import {useEffect,useRef,useState} from 'react';
import {useNavigate} from 'react-router-dom';
import './CommandPalette.scss';
type Entry={label:string;path:string};
export function CommandPalette({entries}:{entries:Entry[]}){
  const dialog=useRef<HTMLDialogElement>(null);
  const input=useRef<HTMLInputElement>(null);
  const trigger=useRef<HTMLButtonElement>(null);
  const origin=useRef<HTMLElement|null>(null);
  const [search,setSearch]=useState(''),[selected,setSelected]=useState(0);
  const navigate=useNavigate();
  const matches=entries.filter(e=>e.label.toLowerCase().includes(search.trim().toLowerCase()));
  function open(){
    if(dialog.current?.open||document.querySelector('dialog[open]'))return;
    origin.current=document.activeElement instanceof HTMLElement?document.activeElement:trigger.current;
    setSearch('');setSelected(0);dialog.current?.showModal();input.current?.focus();
  }
  useEffect(()=>{const key=(e:KeyboardEvent)=>{if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'&&!e.altKey){e.preventDefault();open()}};window.addEventListener('keydown',key);return()=>window.removeEventListener('keydown',key)},[]);
  function choose(entry:Entry){dialog.current?.close();navigate(entry.path);}
  return <><button ref={trigger} type="button" onClick={open} aria-keyshortcuts="Control+K Meta+K">Commands <kbd>Ctrl K</kbd></button>
    <dialog ref={dialog} className="command-palette" aria-labelledby="palette-title" onClose={()=>{(origin.current??trigger.current)?.focus()}}>
      <h2 id="palette-title">Go to a page</h2><label htmlFor="palette-search">Search commands</label>
      <input id="palette-search" ref={input} value={search} onChange={e=>{setSearch(e.target.value);setSelected(0)}} onKeyDown={e=>{
        if(e.key==='ArrowDown'){e.preventDefault();setSelected(v=>Math.min(v+1,Math.max(0,matches.length-1)))}
        if(e.key==='ArrowUp'){e.preventDefault();setSelected(v=>Math.max(0,v-1))}
        if(e.key==='Enter'&&matches[selected]){e.preventDefault();choose(matches[selected])}
      }}/>
      <p role="status">{matches.length} matching pages{matches[selected]?' · Selected: '+matches[selected].label:''}</p>
      <div className="command-list">{matches.map((entry,index)=><button type="button" key={entry.path} className={selected===index?'command-selected':''} onClick={()=>choose(entry)}>{entry.label}</button>)}</div>
      <button type="button" onClick={()=>dialog.current?.close()}>Close</button>
    </dialog></>
}
