import {useState,useRef,useEffect} from 'react';
import type {ReactNode} from 'react';
import {visibleRange} from './helpers';
import type {RecordItem} from './types';
import styles from './Records.module.scss';
export function WindowedList<T extends {id:string}>({items,render,resetKey}:{items:T[];render:(item:T)=>ReactNode;resetKey:string}){
  const container=useRef<HTMLDivElement>(null);
  const [scroll,setScroll]=useState(0);
  const [height,setHeight]=useState(504);
  useEffect(()=>{
    const el=container.current;if(!el)return;
    const observer=new ResizeObserver(()=>setHeight(el.clientHeight));observer.observe(el);return()=>observer.disconnect();
  },[]);
  useEffect(()=>{if(container.current)container.current.scrollTop=0;setScroll(0)},[resetKey]);
  const rowHeight=84;
  const {start,end}=visibleRange(items.length,scroll,height,rowHeight);
  return <div ref={container} className={styles.window} onScroll={e=>setScroll(e.currentTarget.scrollTop)} tabIndex={0} aria-label="Scrollable records">
    <div role="list" style={{height:items.length*rowHeight,position:'relative'}}>
      {items.slice(start,end).map((item,i)=><div role="listitem" aria-posinset={start+i+1} aria-setsize={items.length} key={item.id} className={styles.virtualRow} style={{top:(start+i)*rowHeight,height:rowHeight}}>{render(item)}</div>)}
    </div>
  </div>;
}
