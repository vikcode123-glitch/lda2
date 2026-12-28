import {api} from '../../api/api';
import type {Filters,RecordPage,RecordItem,HistoryEntry,Kind,RecordCommand} from './types';
const recordsApi=api.enhanceEndpoints({addTagTypes:['Records']}).injectEndpoints({
  endpoints:b=>({
    recordList:b.query<RecordPage,Filters>({
      query:({kind,...params})=>({url:'/api/ui/records/'+kind,params}),providesTags:['Records'],
    }),
    recordHistory:b.query<HistoryEntry[],{kind:Kind;id:string}>({
      query:({kind,id})=>'/api/ui/records/'+kind+'/'+encodeURIComponent(id)+'/history',providesTags:['Records'],
    }),
    recordCommand:b.mutation<RecordItem,{kind:Kind;command:RecordCommand}>({
      query:({kind,command})=>({url:'/api/ui/records/'+kind+'/commands',method:'POST',body:command}),
      invalidatesTags:(_result,error)=>error?[]:['Records','Overview'],
    }),
  }),
});
export const {useRecordListQuery,useRecordHistoryQuery,useRecordCommandMutation}=recordsApi;
export function recordError(error:unknown):string {
  const e=error as {status?:unknown;data?:{detail?:unknown}}|null;
  if(e?.status===409)return 'This record changed elsewhere. Reload or resolve the conflict before retrying.';
  if(e?.status===422)return 'Check the required fields and date/time.';
  if(e?.status===404)return 'This record is no longer available.';
  if(e?.status===401)return 'Your access token was rejected. Reconnect from Settings.';
  if(e?.status==='TIMEOUT_ERROR'||e?.status==='FETCH_ERROR')return 'Connection interrupted. Your unsaved changes are still here. Retry when connected.';
  return 'Could not save or load the record. Retry after checking the backend.';
}
export function conflictRecord(error:unknown):RecordItem|undefined{
  const e=error as {status?:unknown;data?:{detail?:{current?:RecordItem}}}|null;
  return e?.status===409?e.data?.detail?.current:undefined;
}
