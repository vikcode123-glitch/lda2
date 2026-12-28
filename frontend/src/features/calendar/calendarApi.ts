import {api} from '../../api/api';
export interface EventSpec {title:string;description:string;start_local:string;end_local:string;timezone:string;all_day:boolean;repeat:'once'|'daily'|'weekly'|'monthly';until:string|null}
export interface Occurrence extends EventSpec {id:string;version:number;occurrence:number;start_time:string;end_time:string;series_repeat:EventSpec['repeat'];exception:boolean;clash:boolean;dst_shifted:boolean;series_timezone:string}
export interface CalendarResult {items:Occurrence[];exceptions:{id:string;title:string;occurrence:number;original_start:string;kind:'edited'|'skipped'}[]}
export interface Command {request_id:string;action:'create'|'edit'|'skip'|'undo';event_id?:string;version?:number;occurrence?:number;scope?:'one'|'following'|'all';data?:EventSpec;undo_id?:string}
export interface SaveResult {status:string;event_id?:string;undo_id:string|null}
const cal=api.enhanceEndpoints({addTagTypes:['Calendar']}).injectEndpoints({endpoints:b=>({
 calendar:b.query<CalendarResult,{start:string;end:string}>({query:params=>({url:'/api/ui/calendar/events',params}),providesTags:['Calendar']}),
 eventCommand:b.mutation<SaveResult,Command>({query:body=>({url:'/api/ui/calendar/commands',method:'POST',body}),invalidatesTags:(_r,e)=>e?[]:['Calendar','Overview']}),
 interpret:b.mutation<{local:string;utc:string;timezone:string;dst_shifted:boolean},{phrase:string;timezone:string}>({query:body=>({url:'/api/ui/calendar/interpret',method:'POST',body})})
})});
export const {useCalendarQuery,useEventCommandMutation,useInterpretMutation}=cal;
export function calError(e:unknown){const x=e as {status?:unknown;data?:{detail?:unknown}};return typeof x?.data?.detail==='string'?x.data.detail:x?.status===409?'Event changed elsewhere; refresh.':'Request failed. Check your connection and retry.'}
