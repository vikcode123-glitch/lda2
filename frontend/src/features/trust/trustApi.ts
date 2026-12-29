import {api} from '../../api/api';
import type {Approval} from '../operations/operationsApi';
export type Decision='allow'|'approval'|'blocked';
export interface ActorRule{actor:string;tool:string;decision:Decision}
export interface Rules {allow:string[];approval:string[];blocked:string[];actor_rules:ActorRule[];max_daily_model_calls:number;max_run_model_calls:number;max_run_tool_calls:number;approval_timeout_seconds:number;file_reads_alert_threshold:number;input_usd_per_million:number|null;output_usd_per_million:number|null;daily_cost_alert_usd:number;daily_spend_limit_usd:number|null}
export interface RuleDoc{rules:Rules;etag:string;tools:string[]}
export interface ApprovalInfo extends Approval{agent:string;run_id:string;deadline:number;result:unknown}
export interface Preview{run_id:string;call_id:string;actor:string;tool:string;state:string;decision:Decision;reason:string;args:Record<string,unknown>;dry:boolean;stamp:number}
export interface AuditItem{id:string;seq:number;stamp:number;event:string;run_id:string;detail:Record<string,unknown>;digest:string;previous:string}
export interface Outbound{id:string;run_id:string;actor:string;provider:string|null;model:string|null;stamp:number;metadata:{message_count:number;characters:number;masked_occurrences:number;unique_placeholders:number;roles:Record<string,number>}}
export interface Redaction{thread_id:string;token:string}
const u='/api/ui/trust';
const ext=api.enhanceEndpoints({addTagTypes:['TrustRules','TrustApprovals','TrustAudit','Privacy']}).injectEndpoints({endpoints:b=>({
 trustRules:b.query<RuleDoc,void>({query:()=>u+'/rules',providesTags:['TrustRules']}),
 saveTrustRules:b.mutation<RuleDoc,{rules:Rules;etag:string}>({query:body=>({url:u+'/rules',method:'PUT',body}),invalidatesTags:['TrustRules','TrustAudit']}),
 testRule:b.mutation<{decision:Decision;reason:string},{rules:Rules;actor:string;tool:string;args:Record<string,unknown>}>({query:body=>({url:u+'/rules/test',method:'POST',body})}),
 trustApprovals:b.query<{server_time:number;items:ApprovalInfo[]},void>({query:()=>u+'/approvals',providesTags:['TrustApprovals']}),
 decideTrust:b.mutation<{status:string},{id:string;approve:boolean}>({query:({id,approve})=>({url:'/api/approvals/'+encodeURIComponent(id)+'/decision',method:'POST',body:{approve}}),invalidatesTags:['TrustApprovals','TrustAudit','Overview']}),
 actionPreviews:b.query<Preview[],string>({query:id=>u+'/previews/'+encodeURIComponent(id)}),
 auditLog:b.query<{items:AuditItem[];total:number;offset:number},{q:string;event:string;offset:number}>({query:params=>({url:u+'/audit',params:{...params,limit:500}}),providesTags:['TrustAudit']}),
 verifyAudit:b.mutation<{valid:boolean;entries?:number;sequence?:number;head?:string},void>({query:()=>({url:u+'/audit/verify',method:'GET',timeout:60000})}),
 outbound:b.query<Outbound[],void>({query:()=>u+'/outbound',providesTags:['Privacy']}),
 redactions:b.query<Redaction[],void>({query:()=>u+'/redactions',providesTags:['Privacy']}),
 revealRedaction:b.mutation<{original:string},{thread_id:string;token:string;confirmation:string}>({query:body=>({url:u+'/redactions/reveal',method:'POST',body})}),
 alerts:b.query<AuditItem[],void>({query:()=>({url:u+'/audit',params:{event:'alert.',limit:100}}),transformResponse:(r:{items:AuditItem[]})=>r.items}),
 dataInventory:b.query<{files:{name:string;bytes:number}[]},void>({query:()=>u+'/data'}),
 exportData:b.mutation<Record<string,unknown>,void>({query:()=>({url:u+'/export',method:'GET',timeout:60000})}),
 erasePlan:b.mutation<{ticket:string;expires:number;files:string[]},{confirmation:string;acknowledged:boolean}>({query:body=>({url:u+'/erase-plan',method:'POST',body})}),
})});
export const {useTrustRulesQuery,useSaveTrustRulesMutation,useTestRuleMutation,useTrustApprovalsQuery,useDecideTrustMutation,useActionPreviewsQuery,useAuditLogQuery,useVerifyAuditMutation,useOutboundQuery,useRedactionsQuery,useRevealRedactionMutation,useAlertsQuery,useDataInventoryQuery,useExportDataMutation,useErasePlanMutation}=ext;
