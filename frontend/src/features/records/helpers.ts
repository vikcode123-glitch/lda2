import type {Kind,RecordItem,RecordCommand} from './types';
export interface Draft {title:string; description:string; status:'todo'|'in_progress'|'completed'; priority:'low'|'medium'|'high';due:string;project:string;content:string;pinned:boolean}
export function localDate(iso?:string|null){
  if(!iso)return '';
  const d=new Date(iso);if(Number.isNaN(d.valueOf()))return '';
  const pad=(v:number)=>String(v).padStart(2,'0');
  return d.getFullYear()+'-'+pad(d.getMonth()+1)+'-'+pad(d.getDate())+'T'+pad(d.getHours())+':'+pad(d.getMinutes());
}
export function toDraft(item?:RecordItem):Draft{
  return {title:item?.title??'',description:item?.description??'',status:item?.status??'todo',priority:item?.priority??'medium',due:localDate(item?.due_date),project:item?.project??'',content:item?.content??'',pinned:item?.pinned??false};
}
export function payload(kind:Kind,draft:Draft):Record<string,unknown>{
  if(kind==='notes')return {title:draft.title.trim(),content:draft.content,pinned:draft.pinned};
  return {title:draft.title.trim(),description:draft.description,status:draft.status,priority:draft.priority,project:draft.project.trim(),due_date:draft.due?new Date(draft.due).toISOString():null};
}
export function saveCommand(kind:Kind,draft:Draft,item?:RecordItem):RecordCommand{
  return {request_id:crypto.randomUUID(),action:item?'update':'create',...(item?{record_id:item.id,expected_version:item.version}:{}),data:payload(kind,draft)};
}
export function visibleRange(count:number,scroll:number,height:number,rowHeight=84,buffer=10){
  return {start:Math.max(0,Math.floor(scroll/rowHeight)-buffer),end:Math.min(count,Math.ceil((scroll+height)/rowHeight)+buffer)};
}
export function combinedDraft(kind:Kind,mine:Draft,theirs:Draft):Draft{
  const join=(a:string,b:string)=>a===b?a:[a,b].filter(Boolean).join('\n\n');
  return kind==='notes'?{...mine,content:join(theirs.content,mine.content)}:{...mine,description:join(theirs.description,mine.description)};
}
