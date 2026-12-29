export interface Setting {
  key:string; label:string; value:string|number; source:string;
  requires_restart:boolean; editable:boolean; validation:string;
}
export interface UiSettings {
  settings: Setting[];
  llm: {provider: string|null; key_status:'configured'|'missing'|'unknown'; gemini_key_present:boolean; claude_key_present:boolean; gateway_key_present?:boolean};
  precedence: string[];
}
export interface SettingsPatch { log_level?:'DEBUG'|'INFO'|'WARNING'|'ERROR'; request_timeout?: number }
export interface Overview {
  pending_tasks:number|null; completed_tasks:number|null; today_events:number|null; total_notes:number|null;
  running_jobs:number|null; active_reminders:number; unread_notifications:number; pending_approvals:number;
  total_conversations:number; date:string; timezone:string; warnings:string[];
}
export interface Usage { calls:number; estimated_usd:number|null; unknown_cost_calls:number|null; period:string }
