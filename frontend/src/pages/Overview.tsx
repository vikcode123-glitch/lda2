import {useOverviewQuery,errorText} from '../api/api';
import styles from './Overview.module.scss';
export function Overview(){
  const {data,error,isFetching,refetch}=useOverviewQuery(undefined,{pollingInterval:15000});
  if(!data)return <section className="card">{error?<><p role="alert">{errorText(error)}</p><button onClick={()=>void refetch()}>Retry</button></>:<p role="status">Loading workspace…</p>}</section>;
  const stats=[['Pending tasks',data.pending_tasks],['Completed tasks',data.completed_tasks],['Events today',data.today_events],['Notes',data.total_notes],['Running jobs',data.running_jobs],['Active reminders',data.active_reminders],['Unread notifications',data.unread_notifications],['Pending approvals',data.pending_approvals],['Conversations',data.total_conversations]] as const;
  return <div className={styles.page}><section className="card"><h1>Workspace overview</h1><small>{data.date} · {data.timezone} · Local database</small><button onClick={()=>void refetch()} disabled={isFetching}>{isFetching?'Refreshing…':'Refresh'}</button></section>{error&&<p role="alert" className="notice">Showing saved results. {errorText(error)}</p>}<div className={styles.grid}>{stats.map(([label,value])=><section className="card" key={label}><small>{label}</small><h1>{value??'—'}</h1></section>)}</div>{data.warnings.map(w=><p key={w} className="notice warning">{w}</p>)}</div>;
}
