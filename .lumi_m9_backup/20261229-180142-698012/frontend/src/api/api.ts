import { createApi, fetchBaseQuery } from '@reduxjs/toolkit/query/react';
import type { BaseQueryFn, FetchArgs, FetchBaseQueryError } from '@reduxjs/toolkit/query';
import { session } from './session';
import type { UiSettings, SettingsPatch, Overview, Usage } from './types';
const raw = fetchBaseQuery({ timeout: 8000, credentials: 'omit', redirect: 'error', cache: 'no-store' });
const secured: BaseQueryFn<string|FetchArgs, unknown, FetchBaseQueryError> = async (arg, api, options) => {
  const s = session();
  if (!s) return {error:{status:401, data:'Not connected'}};
  const a = typeof arg === 'string' ? {url:arg} : arg;
  const target = new URL(a.url, s.address);
  if (target.origin !== s.address || !a.url.startsWith('/')) return {error:{status:'CUSTOM_ERROR',error:'Non-local request blocked'}};
  const headers = new Headers(a.headers);
  headers.set('X-Assistant-Token', s.token);
  const result = await raw({...a, url:target.href, headers, redirect:'error', credentials:'omit'}, api, options);
  // Do not forward fetchBaseQuery metadata: its Request contains the access token.
  return result.error ? {error:result.error} : {data:result.data};
};
export const api = createApi({
  reducerPath: 'lumiApi', baseQuery: secured, tagTypes: ['Settings','Overview'],
  endpoints: (b) => ({
    settings: b.query<UiSettings,void>({query:()=>'/api/ui/settings', providesTags:['Settings']}),
    updateSettings: b.mutation<UiSettings,SettingsPatch>({query:(body)=>({url:'/api/ui/settings',method:'PATCH',body}),invalidatesTags:['Settings']}),
    overview: b.query<Overview,void>({query:()=>'/api/dashboard/overview',providesTags:['Overview']}),
    usage: b.query<Usage,void>({query:()=>'/api/monitoring/usage'}),
  }),
});
export const {useSettingsQuery,useUpdateSettingsMutation,useOverviewQuery,useUsageQuery}=api;
export function errorText(e: unknown): string {
  const code = (e as {status?:unknown}|null)?.status;
  if (code===401 || code===403) return 'Access token rejected. Copy your local token again and reconnect.';
  if (code==='TIMEOUT_ERROR') return 'Backend took more than 8 seconds. Check the server and retry.';
  if (code==='FETCH_ERROR') return 'Backend not reachable. Check the address, port and whether the server is running.';
  if (code===404) return 'Required settings API is unavailable. Apply the Milestone 1 backend upgrade.';
  if (code===409) return 'This setting is controlled by an environment variable or .env file.';
  return 'The request failed. Check the backend terminal and retry.';
}
