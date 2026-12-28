import {api} from '../../api/api';
export interface Folder {path:string;read:boolean;write:boolean}
export interface Entry {name:string;path:string;directory:boolean;size:number|null;modified:number;write:boolean}
export interface Listing {path:string;parent:string|null;write:boolean;items:Entry[]}
export interface Preview {path:string;content:string;write:boolean;etag:string}
const files=api.enhanceEndpoints({addTagTypes:['Folders','Files']}).injectEndpoints({endpoints:b=>({
 folders:b.query<Folder[],void>({query:()=>'/api/ui/files/folders',providesTags:['Folders']}),
 grant:b.mutation<Folder,{path:string;write:boolean}>({query:body=>({url:'/api/ui/files/folders',method:'POST',body}),invalidatesTags:['Folders','Files']}),
 revoke:b.mutation<Folder,string>({query:path=>({url:'/api/ui/files/folders',method:'DELETE',params:{path}}),invalidatesTags:['Folders','Files']}),
 browse:b.query<Listing,string>({query:path=>({url:'/api/ui/files/browse',params:{path}}),providesTags:['Files']}),
 readFile:b.query<Preview,string>({query:path=>({url:'/api/ui/files/read',params:{path}}),providesTags:['Files']}),
 writeFile:b.mutation<{path:string;etag:string},{path:string;content:string;etag:string}>({query:body=>({url:'/api/ui/files/write',method:'POST',body}),invalidatesTags:(_r,e)=>e?[]:['Files']})
})});
export const {useFoldersQuery,useGrantMutation,useRevokeMutation,useBrowseQuery,useReadFileQuery,useWriteFileMutation}=files;
export function fileError(e:unknown){const detail=(e as {data?:{detail?:unknown}})?.data?.detail;return typeof detail==='string'?detail:'File request failed. Check the backend connection and permissions.'}
