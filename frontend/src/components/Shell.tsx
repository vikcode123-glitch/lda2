import {useEffect,useState} from 'react';
import {CommandPalette} from './CommandPalette';
import {useLocalDiagnostics} from '../features/monitoring/useLocalDiagnostics';
import {NavLink,Outlet,useLocation,useNavigate} from 'react-router-dom';
import {useOverviewQuery,useSettingsQuery,errorText} from '../api/api';
import {asset,Icon} from './Icon';
import {useModelUsageQuery} from '../features/models/modelsApi';
import {useNotificationsQuery,useReadNoticeMutation} from '../features/operations/operationsApi';
import styles from './Shell.module.scss';
type NavItem = readonly [string,string,string];
export const groups: readonly (readonly [string,readonly NavItem[]])[] = [
  ['Talk',[['Chat','/chat','message-square']]],
  ['Workspace',[['Tasks','/tasks','list-checks'],['Notes','/notes','sticky-note'],['Calendar','/calendar','calendar'],['Files','/files','folder-open']]],
  ['Automation',[['Jobs','/jobs','clock'],['Reminders','/reminders','bell'],['Daily briefing','/briefing','calendar'],['Uploads','/uploads','upload'],['Runs','/runs','route'],['Workflows','/workflows','workflow'],['Assistants','/assistants','bot'],['Permissions','/permissions','shield-check']]],
  ['Trust',[['Approvals','/approvals','shield-check'],['Rules','/rules','shield-alert'],['Audit','/audit','scroll-text'],['Memory','/memory','brain'],['Privacy & Control','/privacy','lock']]],
  ['Knowledge',[['Documents','/documents','file-text'],['Index','/index','book-open'],['Ask','/ask','search'],['Sources','/sources','link']]],
  ['System',[['Monitoring','/monitoring','chart-line'],['System health','/health-status','settings'],['Usage & Cost','/usage','coins'],['Models','/models','cpu'],['Quality','/quality','chart-line'],['Settings','/settings','settings']]],
] as const;
export function Shell() {
  const {pathname}=useLocation(); const navigate=useNavigate();
  useLocalDiagnostics();
  const [search,setSearch]=useState('');
  const links=groups.flatMap(g=>[...g[1]]);
  const matches=links.filter(l=>l[0].toLowerCase().includes(search.toLowerCase()));
  const {data, error, isFetching,refetch}=useSettingsQuery(undefined,{pollingInterval:15000});
  const overview=useOverviewQuery(undefined,{pollingInterval:15000});
  const usage=useModelUsageQuery(undefined,{pollingInterval:15000});
  const notifications=useNotificationsQuery(undefined,{pollingInterval:5000});
  const [markRead]=useReadNoticeMutation();
  const unread=notifications.data?.find(n=>!n.read_at);
  const title=pathname==='/'?'Overview':links.find(l=>l[1]===pathname)?.[0]??'Lumi';
  useEffect(()=>{document.title=title+' — Lumi'},[title]);
  const status=error?'Disconnected':isFetching?'Checking…':'Connected';
  return <div className={styles.shell}>
    <a className="skip-link" href="#main-content">Skip to main content</a>
    <aside className={styles.sidebar} aria-label="Main navigation">
      <NavLink to="/" className={styles.logo} aria-label="Lumi overview"><img className={styles.full} src={asset('brand/logo-full.svg')} alt="Lumi"/><img className={styles.mark} src={asset('brand/logo-mark.svg')} alt=""/></NavLink>
      <nav>{groups.map(([group,items])=><section key={group}><span className={styles.group}>{group}</span>{items.map(([label,path,icon])=><NavLink key={path} to={path} title={label} aria-label={label} className={({isActive})=>isActive?styles.active:undefined}><Icon name={icon}/><span className={styles.label}>{label}</span>{label==='Approvals'&&!!overview.data?.pending_approvals&&<small>{overview.data.pending_approvals}</small>}{label==='Jobs'&&!!overview.data?.running_jobs&&<small>{overview.data.running_jobs}</small>}</NavLink>)}</section>)}</nav>
    </aside>
    <div className={styles.body}>
      <header className={styles.top}><h1>{title}</h1>
        <div className={styles.search}><Icon name="search"/><input aria-label="Find a page" value={search} onChange={e=>setSearch(e.target.value)} placeholder="Find a page…" onKeyDown={e=>{if(e.key==='Escape')setSearch('');if(e.key==='Enter'&&matches.length){navigate(matches[0][1]);setSearch('');}}}/>
        {search&&<div className={styles.matches}>{matches.length?matches.map(l=><button key={l[1]} onClick={()=>{navigate(l[1]);setSearch('');}}>{l[0]}</button>):<small>No pages found</small>}</div>}</div>
        <CommandPalette entries={[{label:"Overview",path:"/"},...links.map(([label,path])=>({label,path})),{label:"Retrieval evaluation",path:"/quality/retrieval"},{label:"Workflow history",path:"/workflows/history"},{label:"Workflow triggers",path:"/workflows/triggers"}]}/>
        <button onClick={()=>void refetch()} title="Check backend connection" className={styles.status}><Icon name={error?'wifi-off':'plug'}/>{status}</button>
        <small className={styles.cost}>Today: {usage.data?.known_cost_usd==null?'Not available':'$'+usage.data.known_cost_usd+(usage.data.unknown_cost_calls?' (partial)':'')}</small>
        <button aria-label="Local user settings" onClick={()=>navigate('/settings')}><Icon name="user"/></button>
      </header>
      {error?<div className="notice" role="alert">{errorText(error)} <button onClick={()=>navigate('/settings')}>Connection settings</button></div>:data?.llm.key_status==='missing'&&!data.llm.gateway_key_present?<div className="notice warning" role="status">No configured model key detected. Check Gemini or Claude settings in the backend .env file.</div>:null}
      {unread&&<div className="notice" role="status"><strong>{unread.title}</strong> — {unread.message} <button onClick={()=>navigate(unread.kind==='briefing'?'/briefing':'/reminders')}>View</button> <button onClick={()=>void markRead(unread.id)}>Mark read</button></div>}
      <main id="main-content" tabIndex={-1} className={styles.content}><Outlet/></main>
    </div>
  </div>;
}
