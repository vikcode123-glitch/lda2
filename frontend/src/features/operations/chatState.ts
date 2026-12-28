export type Phase='idle'|'connecting'|'streaming'|'waiting_approval'|'completed'|'cancel_requested'|'cancelled'|'failed'|'dropped';
export interface StreamState {phase:Phase;text:string;message:string;run_id:string|null;agent:string;events:string[]}
export const initial=():StreamState=>({phase:'idle',text:'',message:'',run_id:null,agent:'',events:[]});
export function active(state:StreamState){return ['connecting','streaming','cancel_requested'].includes(state.phase)}
export function disconnected(state:StreamState):StreamState{return active(state)?{...state,phase:'dropped'}:state}
export function transition(s:StreamState,e:Record<string,unknown>):StreamState{
 switch(e.type){
 case 'start':return {...s,phase:s.phase==='cancel_requested'?s.phase:'streaming'};
 case 'run':return {...s,run_id:typeof e.run_id==='string'?e.run_id:null,agent:typeof e.agent==='string'?e.agent:s.agent,phase:s.phase==='cancel_requested'?s.phase:'streaming'};
 case 'chunk':return {...s,text:s.text+(typeof e.content==='string'?e.content:'')};
 case 'tool_requested':case 'tool_result':return {...s,events:[...s.events.slice(-99),String(e.type)+': '+String(e.tool??'')+(e.status?' — '+String(e.status):'')]};
 case 'approval_required':return {...s,phase:'waiting_approval'};
 case 'error':return {...s,phase:'failed',events:[...s.events,String(e.message??'Backend error')]};
 case 'done':{
  const phase=s.phase==='failed'?'failed':String(e.status);
  return {...s,phase:['completed','waiting_approval','cancelled','failed'].includes(phase)?phase as Phase:'dropped'};
 }
 default:return s;
 }
}
