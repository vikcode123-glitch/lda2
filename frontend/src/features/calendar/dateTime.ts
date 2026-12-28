export type Mode='day'|'week'|'month';
export function dateKey(d:Date){return d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0')}
export function addDays(d:Date,n:number){return new Date(d.getFullYear(),d.getMonth(),d.getDate()+n)}
export function weekStart(d:Date,first:number){return addDays(d,-((d.getDay()-first+7)%7))}
export function rangeFor(d:Date,mode:Mode,first:number){
 const start=mode==='month'?weekStart(new Date(d.getFullYear(),d.getMonth(),1),first):mode==='week'?weekStart(d,first):new Date(d.getFullYear(),d.getMonth(),d.getDate());
 const count=mode==='month'?42:mode==='week'?7:1;
 return {start,end:addDays(start,count),days:Array.from({length:count},(_,i)=>addDays(start,i))};
}
export function intersects(start:string,end:string,day:Date){return new Date(start)<addDays(day,1)&&new Date(end)>day}
export function localInput(date:Date){return dateKey(date)+'T'+String(date.getHours()).padStart(2,'0')+':'+String(date.getMinutes()).padStart(2,'0')}
export function formatTime(value:string,tz?:string){return new Intl.DateTimeFormat(undefined,{hour:'numeric',minute:'2-digit',...(tz?{timeZone:tz}:{})}).format(new Date(value))}
export function formatZone(value:string,tz:string){return new Intl.DateTimeFormat(undefined,{dateStyle:'medium',timeStyle:'short',timeZone:tz}).format(new Date(value))}
