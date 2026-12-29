import {api} from '../../api/api';
import type {ApprovalInfo} from '../trust/trustApi';
export type Kind='trigger'|'assistant'|'variable'|'condition'|'loop'|'approval'|'subworkflow'|'end';
export type Branch='next'|'true'|'false';
export interface Node{id:string;kind:Kind;label:string;config:Record<string,unknown>}
export interface Edge{source:string;target:string;branch:Branch}
export interface Spec{name:string;nodes:Node[];edges:Edge[]}
export interface Doc{id:string;version:number;spec:Spec;stamp:number}
export interface Head{id:string;name:string;version:number}
export interface Issue{node:string|null;message:string}
export interface Routing{assistants:string[];reason:string;none_fits:boolean}
export interface Tool{name:string;enabled:boolean;decision:string;schema:unknown}
export interface Plugin{name:string;folder:string;enabled:boolean|number}
export interface Permissions{assistants:{name:string;tools:{name:string;decision:string}[]}[];tools:Tool[];plugins:Plugin[]}
export interface Step{node:string;label:string;workflow:string;iteration:number;status:string;result:unknown;side_effect:boolean}
export interface Run{id:string;thread_id:string;status:string;created:number;updated:number;detail:{version:number;dry_run:boolean;steps:Step[];compensation:Record<string,unknown>[];error?:string;failed_node?:string;preview_incomplete?:boolean}}
export interface TriggerInput{workflow_id:string;version:number;kind:'schedule'|'file'|'inbox'|'calendar'|'workflow';target:string;interval_seconds:number;enabled:boolean}
export interface Trigger extends TriggerInput{id:string;state:unknown;last_error:string|null}
const u='/api/ui/automation';
const x=api.enhanceEndpoints({addTagTypes:['Workflow','WorkflowRun','Trigger','Permissions']}).injectEndpoints({endpoints:b=>({
 routePreview:b.mutation<Routing,{message:string;assistant:string}>({query:body=>({url:u+'/route',method:'POST',body})}),
 correctRoute:b.mutation<unknown,{query:string;agent:string}>({query:body=>({url:'/api/assistants/feedback',method:'POST',body})}),
 permissions:b.query<Permissions,void>({query:()=>u+'/permissions',providesTags:['Permissions']}),
 customAssistant:b.mutation<unknown,{name:string;description:string;tools:string[]}>({query:body=>({url:'/api/assistants',method:'POST',body}),invalidatesTags:['Permissions']}),
 savePlugin:b.mutation<Plugin,Plugin>({query:body=>({url:u+'/plugins',method:'POST',body}),invalidatesTags:['Permissions']}),
 toolSwitch:b.mutation<Permissions,{tool:string;enabled:boolean}>({query:({tool,enabled})=>({url:u+'/tools/'+encodeURIComponent(tool),method:'PUT',body:{enabled}}),invalidatesTags:['Permissions']}),
 workflowList:b.query<Head[],void>({query:()=>u+'/workflows',providesTags:['Workflow']}),
 loadWorkflow:b.query<Doc,{id:string;version?:number}>({query:({id,version})=>({url:u+'/workflows/'+encodeURIComponent(id),params:version?{version}:{}}),providesTags:['Workflow']}),
 saveWorkflow:b.mutation<Doc,{id?:string;spec:Spec;expected?:number}>({query:({id,...body})=>({url:u+'/workflows'+(id?'/'+encodeURIComponent(id):''),method:id?'PUT':'POST',body}),invalidatesTags:['Workflow']}),
 validateWorkflow:b.mutation<{errors:Issue[]},Spec>({query:body=>({url:u+'/validate',method:'POST',body})}),
 workflowVersions:b.query<{version:number;stamp:number}[],string>({query:id=>u+'/workflows/'+encodeURIComponent(id)+'/versions',providesTags:['Workflow']}),
 restoreWorkflow:b.mutation<Doc,{id:string;version:number;expected:number}>({query:({id,...body})=>({url:u+'/workflows/'+encodeURIComponent(id)+'/restore',method:'POST',body}),invalidatesTags:['Workflow']}),
 startWorkflow:b.mutation<Run,{id:string;version:number;inputs:Record<string,unknown>;dry_run:boolean;key:string}>({query:({id,...body})=>({url:u+'/workflows/'+encodeURIComponent(id)+'/run',method:'POST',body,timeout:120000}),invalidatesTags:['WorkflowRun','Overview']}),
 workflowRuns:b.query<Run[],void>({query:()=>u+'/runs',providesTags:['WorkflowRun']}),
 resumeWorkflow:b.mutation<Run,string>({query:id=>({url:u+'/runs/'+encodeURIComponent(id)+'/resume',method:'POST',timeout:120000}),invalidatesTags:['WorkflowRun','Overview']}),
 compensateWorkflow:b.mutation<Run,{id:string;confirmation:string}>({query:({id,...body})=>({url:u+'/runs/'+encodeURIComponent(id)+'/compensate',method:'POST',body,timeout:60000}),invalidatesTags:['WorkflowRun','Overview']}),
 workflowApprovals:b.query<ApprovalInfo[],string>({query:id=>u+'/runs/'+encodeURIComponent(id)+'/approvals'}),
 triggerList:b.query<Trigger[],void>({query:()=>u+'/triggers',providesTags:['Trigger']}),
 createTrigger:b.mutation<Trigger,TriggerInput>({query:body=>({url:u+'/triggers',method:'POST',body}),invalidatesTags:['Trigger']}),
 toggleTrigger:b.mutation<Trigger,{id:string;enabled:boolean}>({query:({id,enabled})=>({url:u+'/triggers/'+encodeURIComponent(id),method:'PUT',body:{enabled}}),invalidatesTags:['Trigger']}),
 inboxArrival:b.mutation<unknown,{target:string;item_id:string}>({query:body=>({url:u+'/inbox',method:'POST',body})})
})});
export const {useRoutePreviewMutation,useCorrectRouteMutation,usePermissionsQuery,useCustomAssistantMutation,useSavePluginMutation,useToolSwitchMutation,useWorkflowListQuery,useLazyLoadWorkflowQuery,useSaveWorkflowMutation,useValidateWorkflowMutation,useWorkflowVersionsQuery,useRestoreWorkflowMutation,useStartWorkflowMutation,useWorkflowRunsQuery,useResumeWorkflowMutation,useWorkflowApprovalsQuery,useCompensateWorkflowMutation,useTriggerListQuery,useCreateTriggerMutation,useToggleTriggerMutation,useInboxArrivalMutation}=x;
