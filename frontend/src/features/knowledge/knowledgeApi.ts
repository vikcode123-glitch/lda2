import {api} from '../../api/api';
export interface Doc {path:string;size:number;mtime:number;current:boolean}
export interface IndexJob {id:string;root:string|null;status:string;total:number;done:number;message:string;files:{path:string;status:string;message:string}[]}
export interface Status {root:string|null;documents:Doc[];count:number;last_job:IndexJob|null;method:string;semantic:boolean}
export interface Source {id:string;path:string;location:string;body:string;mtime:number}
export interface Claim extends Omit<Source,'body'> {quote:string;rank:number;score:number;matched_terms:string[]}
export interface Conflict {a:string;b:string;values:string[];newer:string|null;choice:string|null}
export interface Answer {status:string;mode:string;warning:string|null;selected:string[];claims:Claim[];conflicts:Conflict[];method:string}
export interface Question {id:string;question:string;expected_path:string|null}
export interface Evaluation {id:string;stamp:number;total:number;hits:number;mrr:number;details:{id:string;rank:number|null}[]}
const base='/api/ui/knowledge';
const knowledge=api.enhanceEndpoints({addTagTypes:['Knowledge','Quality']}).injectEndpoints({endpoints:b=>({
 knowledgeStatus:b.query<Status,void>({query:()=>base+'/status',providesTags:['Knowledge']}),
 startIndex:b.mutation<IndexJob,string>({query:folder=>({url:base+'/index',method:'POST',body:{folder}}),invalidatesTags:['Knowledge']}),
 cancelIndex:b.mutation<IndexJob,string>({query:id=>({url:base+'/jobs/'+encodeURIComponent(id)+'/cancel',method:'POST'}),invalidatesTags:['Knowledge']}),
 retryIndex:b.mutation<IndexJob,string>({query:id=>({url:base+'/jobs/'+encodeURIComponent(id)+'/retry',method:'POST'}),invalidatesTags:['Knowledge']}),
 purgeIndex:b.mutation<{removed:number},void>({query:()=>({url:base+'/purge',method:'POST'}),invalidatesTags:['Knowledge']}),
 askKnowledge:b.mutation<Answer,{question:string;use_model:boolean}>({query:body=>({url:base+'/ask',method:'POST',body,timeout:330000})}),
 knowledgeSource:b.query<Source,string>({query:id=>base+'/sources/'+encodeURIComponent(id),keepUnusedDataFor:0,providesTags:['Knowledge']}),
 judgeSource:b.mutation<{choice:string},{a:string;b:string;choice:string}>({query:body=>({url:base+'/judgment',method:'POST',body})}),
 questions:b.query<Question[],void>({query:()=>base+'/questions',providesTags:['Quality']}),
 addQuestion:b.mutation<{id:string},{question:string;expected_path:string}>({query:body=>({url:base+'/questions',method:'POST',body}),invalidatesTags:['Quality']}),
 deleteQuestion:b.mutation<{deleted:boolean},string>({query:id=>({url:base+'/questions/'+encodeURIComponent(id),method:'DELETE'}),invalidatesTags:['Quality']}),
 evaluations:b.query<Evaluation[],void>({query:()=>base+'/evaluations',providesTags:['Quality']}),
 runEvaluation:b.mutation<Evaluation,void>({query:()=>({url:base+'/evaluations',method:'POST',timeout:120000}),invalidatesTags:['Quality']}),
})});
export const {useKnowledgeStatusQuery,useStartIndexMutation,useCancelIndexMutation,useRetryIndexMutation,usePurgeIndexMutation,useAskKnowledgeMutation,useKnowledgeSourceQuery,useJudgeSourceMutation,useQuestionsQuery,useAddQuestionMutation,useDeleteQuestionMutation,useEvaluationsQuery,useRunEvaluationMutation}=knowledge;
