import {api} from '../../api/api';
import type {Usage} from '../models/modelsApi';
export type Kind='meeting'|'presentation'|'email';
export interface Action {title:string;owner:string;quote:string}
export interface Speaker {name:string;turns:number;quotes:string[]}
export interface Slide {title:string;bullets:string[]}
export interface Payload {title?:string;slides?:Slide[];subject?:string;body?:string;summary?:string;decisions?:string[];actions?:Action[];speakers?:Speaker[]}
export interface Artifact {id:string;kind:Kind;source_path:string|null;created:number;payload:Payload;tasks:{position:number;task_id:string}[]}
export interface Run {id:string;kind:string;thread_id:string;status:string;created:number;updated:number}
export interface Step {id:string;node:string;start:number;end:number|null;status:string;duration_ms?:number;error?:string;parallel_with:string[]}
export interface RunDetail extends Run {detail:Record<string,unknown>;prompt:string|null;answer:string|null;events:{seq:number;stamp:number;event:string;detail:Record<string,unknown>}[];steps:Step[];usage:Usage;lineage:{child:string;parent:string;mode:string}|null;children:{child:string;parent:string;mode:string}[];preferred:string|null}
export interface Comparison {a:RunDetail;b:RunDetail;diff:string[];step_diff:string[]}
export interface Memory {id:string;key:string;value:string;source:string;confidence:number;version:number;created_at:string;updated_at:string;deleted_at:string|null;uses:number;last_used:string|null;disposition:string;merged_into:string|null;conflict:boolean}
export interface Provenance {memory:Memory;origins:{id:string;stamp:string;action:string;run_id:string|null;source:string}[];history:{version:number;action:string;source:string;created_at:string}[]}
const u='/api/ui';
const ext=api.enhanceEndpoints({addTagTypes:['Artifacts','RunHistory','Memory']}).injectEndpoints({endpoints:b=>({
 artifacts:b.query<Artifact[],Kind>({query:kind=>({url:u+'/artifacts',params:{kind}}),providesTags:['Artifacts']}),
 generateArtifact:b.mutation<Artifact,{kind:Kind;text:string;source_path?:string;consent:boolean}>({query:body=>({url:u+'/artifacts',method:'POST',body,timeout:330000}),invalidatesTags:['Artifacts','RunHistory']}),
 editArtifact:b.mutation<Artifact,{id:string;payload:Payload}>({query:({id,payload})=>({url:u+'/artifacts/'+encodeURIComponent(id),method:'PUT',body:{payload}}),invalidatesTags:['Artifacts']}),
 htmlArtifact:b.query<{html:string},string>({query:id=>u+'/artifacts/'+encodeURIComponent(id)+'/html',providesTags:['Artifacts']}),
 createMeetingTask:b.mutation<{id:string},{id:string;position:number}>({query:({id,position})=>({url:u+'/artifacts/'+encodeURIComponent(id)+'/tasks/'+position,method:'POST'}),invalidatesTags:['Artifacts','Overview']}),
 runHistory:b.query<Run[],void>({query:()=>u+'/run-history',providesTags:['RunHistory']}),
 runDetail:b.query<RunDetail,string>({query:id=>u+'/run-history/'+encodeURIComponent(id),providesTags:['RunHistory']}),
 replayRun:b.mutation<{id:string},{id:string;prompt?:string;consent:boolean}>({query:({id,...body})=>({url:u+'/run-history/'+encodeURIComponent(id)+'/replay',method:'POST',body,timeout:330000}),invalidatesTags:['RunHistory']}),
 resumeRun:b.mutation<{id:string},string>({query:id=>({url:u+'/run-history/'+encodeURIComponent(id)+'/resume',method:'POST',timeout:330000}),invalidatesTags:['RunHistory']}),
 preferRun:b.mutation<{chosen:string},{id:string;chosen:string}>({query:({id,chosen})=>({url:u+'/run-history/'+encodeURIComponent(id)+'/prefer',method:'POST',body:{chosen}}),invalidatesTags:['RunHistory']}),
 compareRuns:b.query<Comparison,{a:string;b:string}>({query:params=>({url:u+'/run-compare',params}),providesTags:['RunHistory']}),
 memoryList:b.query<Memory[],{q:string;view:'active'|'dropped'}>({query:params=>({url:u+'/memory',params}),providesTags:['Memory']}),
 addMemory:b.mutation<Memory,{key:string;value:string}>({query:body=>({url:u+'/memory',method:'POST',body}),invalidatesTags:['Memory']}),
 editMemory:b.mutation<Memory,{id:string;key:string;value:string;version:number}>({query:({id,...body})=>({url:u+'/memory/'+encodeURIComponent(id),method:'PATCH',body}),invalidatesTags:['Memory']}),
 deleteMemory:b.mutation<Memory,{id:string;version:number}>({query:({id,version})=>({url:u+'/memory/'+encodeURIComponent(id),method:'DELETE',params:{version}}),invalidatesTags:['Memory']}),
 memoryProvenance:b.query<Provenance,string>({query:id=>u+'/memory/'+encodeURIComponent(id),providesTags:['Memory']}),
 mergeMemory:b.mutation<Memory,{keep:string;other:string;keep_version:number;other_version:number;value:string}>({query:body=>({url:u+'/memory/merge',method:'POST',body}),invalidatesTags:['Memory']}),
})});
export const {useArtifactsQuery,useGenerateArtifactMutation,useEditArtifactMutation,useHtmlArtifactQuery,useCreateMeetingTaskMutation,useRunHistoryQuery,useRunDetailQuery,useReplayRunMutation,useResumeRunMutation,usePreferRunMutation,useCompareRunsQuery,useMemoryListQuery,useAddMemoryMutation,useEditMemoryMutation,useDeleteMemoryMutation,useMemoryProvenanceQuery,useMergeMemoryMutation}=ext;
