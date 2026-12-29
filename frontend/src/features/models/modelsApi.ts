import {api} from '../../api/api';
export interface ModelSpec {provider:'gemini'|'anthropic'|'claude_gateway';model:string;input_rate:string|null;output_rate:string|null;context_window:number|null;price_source:string}
export interface Model extends Omit<ModelSpec,'provider'> {id:string;provider:string;tested:number|null;test_status:string|null;test_error:string|null;availability:string|null}
export interface Catalog {primary:string;fallbacks:string[];models:Model[]}
export interface Attempt {id:string;run_id:string;agent:string;catalog_id:string|null;provider:string|null;model:string|null;input_tokens:number|null;output_tokens:number|null;cost:string|null;latency_ms:number|null;status:string;reason:string|null;error:string|null}
export interface Action {tool:string;status:string;requested:Record<string,unknown>;result:Record<string,unknown>;changed:Record<string,{before:unknown;after:unknown}>;kind:string|null;record_id:string|null}
export interface Usage {routing?:{assistants:string[];reason:string;none_fits:boolean}|null;attempts:Attempt[];actions:Action[];known_cost_usd:string|null;unknown_cost_calls:number;calls:number;input_tokens:number;output_tokens:number;unknown_token_calls:number}
const modelsApi=api.enhanceEndpoints({addTagTypes:['ModelCatalog','ModelUsage','RunDetails']}).injectEndpoints({endpoints:b=>({
 modelCatalog:b.query<Catalog,void>({query:()=>'/api/ui/models',providesTags:['ModelCatalog']}),
 addModel:b.mutation<{id:string},ModelSpec>({query:body=>({url:'/api/ui/models',method:'POST',body}),invalidatesTags:['ModelCatalog']}),
 testModel:b.mutation<{status:string;error:string|null;run_id:string},string>({query:id=>({url:'/api/ui/models/'+encodeURIComponent(id)+'/test',method:'POST',timeout:330000}),invalidatesTags:['ModelCatalog','ModelUsage']}),
 selectModels:b.mutation<{primary:string;fallbacks:string[]},{primary:string;fallbacks:string[]}>({query:body=>({url:'/api/ui/models/selection',method:'PUT',body}),invalidatesTags:['ModelCatalog']}),
 modelUsage:b.query<Usage,void>({query:()=>'/api/ui/model-usage',providesTags:['ModelUsage']}),
 runDetails:b.query<Usage,string>({query:id=>'/api/ui/runs/'+encodeURIComponent(id)+'/details',providesTags:['RunDetails']}),
 assistantList:b.query<Record<string,string[]>,void>({query:()=>'/api/assistants'}),
 linkedRecord:b.query<Record<string,unknown>,{kind:string;id:string}>({query:({kind,id})=>'/api/'+kind+'/'+encodeURIComponent(id)})
})});
export const {useModelCatalogQuery,useAddModelMutation,useTestModelMutation,useSelectModelsMutation,useModelUsageQuery,useRunDetailsQuery,useAssistantListQuery,useLinkedRecordQuery}=modelsApi;
