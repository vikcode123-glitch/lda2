import {api} from '../../api/api';
export interface Approval {id:string;tool:string;args:Record<string,unknown>;status:string;agent:string;run_id:string;deadline:number;result:unknown}
export interface Thread {id:string;title:string;archived:boolean}
export interface ThreadStatus extends Thread {status:string;run_id:string|null;last_run_status:string|null;is_running:boolean;can_send:boolean;can_resume:boolean;needs_resume:boolean;pending_approvals:Approval[]}
export interface Message {id:string;role:'user'|'assistant';content:string;run_id?:string|null}
export interface Job {id:string;name:string;status:string;progress?:number;priority?:string|number;attempts?:number;max_attempts?:number;error?:unknown;last_error?:unknown;run_at?:string|number;retry_at?:string|number;payload?:unknown}
export interface Reminder {id:string;kind:string;title:string;message:string;timezone:string;repeat_rule:string;missed_policy:string;status:string;next_at:string|null;revision:number;failures:number;retry_after:string|null}
export interface ReminderInput {title:string;message:string;due_at:string;repeat:string;timezone:string;missed_policy:string;revision?:number}
export interface Notice {id:string;title:string;message:string;kind:string;scheduled_at:string;triggered_at:string;occurrences:number;read_at:string|null;data:unknown}
export interface Upload {id:string;name:string;folder:string;size:number;sha256:string;received:number;status:string;path:string|null}
const ops=api.enhanceEndpoints({addTagTypes:['Threads','Jobs','Reminders','Notifications','Uploads']}).injectEndpoints({endpoints:b=>({
 threads:b.query<{threads:Thread[]},void>({query:()=>'/api/threads',providesTags:['Threads']}),
 createThread:b.mutation<Thread,void>({query:()=>({url:'/api/threads',method:'POST',body:{}}),invalidatesTags:['Threads','Overview']}),
 thread:b.query<ThreadStatus,string>({query:id=>'/api/threads/'+encodeURIComponent(id),providesTags:['Threads']}),
 messages:b.query<{messages:Message[];has_more:boolean;total:number},string>({query:id=>'/api/threads/'+encodeURIComponent(id)+'/messages?limit=200',providesTags:['Threads']}),
 stop:b.mutation<unknown,{id:string;run_id:string|null}>({query:({id,run_id})=>({url:'/api/threads/'+encodeURIComponent(id)+'/cancel',method:'POST',body:{run_id}}),invalidatesTags:['Threads']}),
 decide:b.mutation<unknown,{id:string;approve:boolean}>({query:({id,approve})=>({url:'/api/approvals/'+encodeURIComponent(id)+'/decision',method:'POST',body:{approve}}),invalidatesTags:['Threads','Overview']}),
 jobs:b.query<Job[],void>({query:()=>'/api/jobs/?limit=100',transformResponse:(r:Job[]|{items?:Job[];jobs?:Job[]})=>Array.isArray(r)?r:r.items??r.jobs??[],providesTags:['Jobs']}),
 cancelJob:b.mutation<unknown,string>({query:id=>({url:'/api/jobs/'+encodeURIComponent(id)+'/cancel',method:'POST'}),invalidatesTags:['Jobs','Overview']}),
 reminders:b.query<Reminder[],void>({query:()=>'/api/reminders?limit=200',providesTags:['Reminders']}),
 newReminder:b.mutation<Reminder,{body:ReminderInput;briefing:boolean;key:string}>({query:({body,briefing,key})=>({url:briefing?'/api/reminders/daily-briefing':'/api/reminders',method:'POST',headers:{'Idempotency-Key':key},body:briefing?{title:body.title,first_at:body.due_at,timezone:body.timezone,missed_policy:body.missed_policy}:body}),invalidatesTags:['Reminders','Overview']}),
 editReminder:b.mutation<Reminder,{id:string;body:ReminderInput}>({query:({id,body})=>({url:'/api/ui/reminders/'+encodeURIComponent(id),method:'PATCH',body}),invalidatesTags:['Reminders','Overview']}),
 reminderAction:b.mutation<Reminder,{id:string;action:'cancel'|'retry'}>({query:({id,action})=>({url:'/api/reminders/'+encodeURIComponent(id)+'/'+action,method:'POST'}),invalidatesTags:['Reminders','Overview']}),
 reminderHistory:b.query<{seq:number;event:string;stamp:string;detail:Record<string,unknown>}[],string>({query:id=>'/api/reminders/'+encodeURIComponent(id)+'/history',providesTags:['Reminders']}),
 notifications:b.query<Notice[],void>({query:()=>'/api/notifications?limit=100',providesTags:['Notifications']}),
 readNotice:b.mutation<unknown,string>({query:id=>({url:'/api/notifications/'+encodeURIComponent(id)+'/read',method:'POST'}),invalidatesTags:['Notifications','Overview']}),
 uploads:b.query<Upload[],void>({query:()=>'/api/ui/uploads',providesTags:['Uploads']}),
 beginUpload:b.mutation<Upload,{name:string;folder:string;size:number;sha256:string}>({query:body=>({url:'/api/ui/uploads',method:'POST',body}),invalidatesTags:['Uploads']}),
 uploadAction:b.mutation<Upload,{id:string;action:string}>({query:({id,action})=>({url:'/api/ui/uploads/'+encodeURIComponent(id)+'/'+action,method:'POST'}),invalidatesTags:['Uploads']})
})});
export const {useThreadsQuery,useCreateThreadMutation,useThreadQuery,useMessagesQuery,useStopMutation,useDecideMutation,useJobsQuery,useCancelJobMutation,useRemindersQuery,useNewReminderMutation,useEditReminderMutation,useReminderActionMutation,useReminderHistoryQuery,useNotificationsQuery,useReadNoticeMutation,useUploadsQuery,useBeginUploadMutation,useUploadActionMutation}=ops;
export function err(e:unknown){const d=(e as {data?:{detail?:unknown}})?.data?.detail;return typeof d==='string'?d:'Request failed. Check the backend and refresh before trying again.'}
