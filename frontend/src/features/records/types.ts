export type Kind='tasks'|'notes';
export type View='active'|'archived'|'trash';
export type Status='todo'|'in_progress'|'completed';
export type Priority='low'|'medium'|'high';
export interface RecordItem {
  id:string; title:string; version:number; created_at:string; updated_at:string;
  deleted_at:string|null; archived:boolean; project:string; pinned:boolean;
  description?:string; status?:Status; priority?:Priority; due_date?:string|null; content?:string;
}
export interface Filters {
  kind:Kind; view:View; q:string; sort:'updated'|'title'|'created'|'due'|'priority';
  direction:'asc'|'desc'; status:string; priority:string; project:string; pinned:boolean; limit:number; offset:number;
}
export interface RecordPage {items:RecordItem[];total:number;limit:number;offset:number;trash_retention_days:number}
export interface HistoryEntry {id:string;version:number;action:string;source:string;created_at:string;snapshot:Partial<RecordItem>}
export type Action='create'|'update'|'delete'|'archive'|'unarchive'|'restore_deleted'|'restore_version';
export interface RecordCommand {request_id:string;action:Action;record_id?:string;expected_version?:number;restore_version?:number;data?:Record<string,unknown>}
