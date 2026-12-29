import {api} from '../../api/api';
export type Totals={calls:number;known_usd:number|null;unknown_calls:number;input_tokens:number;output_tokens:number};
export type Run=Totals&{id:string;kind:string;status:string;created:number;duration_seconds:number;assistants:string[];model_latency_ms:number;actions:Record<string,number>};
export type History={days:(Totals&{date:string;observed:boolean;complete:boolean})[];forecast:null|{days:number;monthly_usd:number;low_usd:number;high_usd:number};total:Totals};
export type Score={passed:number;total:number;rate:number|null;wilson_95:number[]|null};
export type Category=Score&{category:string;errors?:number};
export type Quality={stamp:number;kind:'routing';version:string;overall:Score;categories:Category[]}|{stamp:number;kind:'prompt_comparison';versions:{version:string;overall:Score;categories:Category[];errors:number}[];matched:number;difference:number|null;scope:string};
export type Health={database:string;last_startup:number|null;last_backup:number|null;interrupted_runs:number};
export type Diagnostics={enabled:boolean;reports:{source:string;count:number;last_seen:number}[]};
const prefix='/api/ui/monitoring';
export const monitoringApi=api.injectEndpoints({endpoints:b=>({
  monitorRuns:b.query<Run[],string>({query:q=>prefix+'/runs?q='+encodeURIComponent(q)}),
  monitorHistory:b.query<History,void>({query:()=>prefix+'/usage'}),
  monitorQuality:b.query<Quality[],void>({query:()=>prefix+'/quality'}),
  evaluateRouting:b.mutation<unknown,void>({query:()=>({url:prefix+'/quality/routing',method:'POST'})}),
  monitorHealth:b.query<Health,void>({query:()=>prefix+'/health'}),
  diagnostics:b.query<Diagnostics,void>({query:()=>prefix+'/diagnostics'}),
  setDiagnostics:b.mutation<Diagnostics,boolean>({query:enabled=>({url:prefix+'/diagnostics',method:'PUT',body:{enabled}})}),
  clearDiagnostics:b.mutation<Diagnostics,void>({query:()=>({url:prefix+'/diagnostics',method:'DELETE'})}),
})});
export const {useMonitorRunsQuery,useMonitorHistoryQuery,useMonitorQualityQuery,useEvaluateRoutingMutation,useMonitorHealthQuery,useDiagnosticsQuery,useSetDiagnosticsMutation,useClearDiagnosticsMutation}=monitoringApi;
