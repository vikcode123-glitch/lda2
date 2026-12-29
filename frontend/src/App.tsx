import {lazy,Suspense,useEffect,useState} from 'react';
import {Route,Routes,Link} from 'react-router-dom';
import {useDispatch} from 'react-redux';
import {api} from './api/api';
import {clearSession} from './api/session';
import type {AppDispatch} from './app/store';
import {Connect} from './pages/Connect';
import {Settings} from './pages/Settings';
import {Overview} from './pages/Overview';
import {groups,Shell} from './components/Shell';
import {RecordsPage} from './features/records/RecordsPage';
import {clearRecordDrafts} from './features/records/Editor';
const CalendarPage=lazy(()=>import('./features/calendar/CalendarPage').then(m=>({default:m.CalendarPage})));
const FilesPage=lazy(()=>import('./features/files/FilesPage').then(m=>({default:m.FilesPage})));
import {ChatPage,clearChatDrafts} from './features/operations/ChatPage';
const JobsPage=lazy(()=>import('./features/operations/JobsPage').then(m=>({default:m.JobsPage})));
const RemindersPage=lazy(()=>import('./features/operations/RemindersPage').then(m=>({default:m.RemindersPage})));
const UploadsPage=lazy(()=>import('./features/operations/UploadsPage').then(m=>({default:m.UploadsPage})));
const ModelsPage=lazy(()=>import('./features/models/ModelPages').then(m=>({default:m.ModelsPage})));
const UsagePage=lazy(()=>import('./features/models/ModelPages').then(m=>({default:m.UsagePage})));
const AssistantsPage=lazy(()=>import('./features/models/ModelPages').then(m=>({default:m.AssistantsPage})));
const LinkedRecord=lazy(()=>import('./features/models/ModelPages').then(m=>({default:m.LinkedRecord})));
const DocumentsPage=lazy(()=>import('./features/knowledge/KnowledgePages').then(m=>({default:m.DocumentsPage})));
const IndexPage=lazy(()=>import('./features/knowledge/KnowledgePages').then(m=>({default:m.IndexPage})));
const AskPage=lazy(()=>import('./features/knowledge/KnowledgePages').then(m=>({default:m.AskPage})));
const SourcesPage=lazy(()=>import('./features/knowledge/KnowledgePages').then(m=>({default:m.SourcesPage})));
const QualityPage=lazy(()=>import('./features/knowledge/KnowledgePages').then(m=>({default:m.QualityPage})));
const ArtifactPage=lazy(()=>import('./features/assistants/ArtifactPages').then(m=>({default:m.ArtifactPage})));
const RunsPage=lazy(()=>import('./features/assistants/RunPages').then(m=>({default:m.RunsPage})));
const RunPage=lazy(()=>import('./features/assistants/RunPages').then(m=>({default:m.RunPage})));
const ComparePage=lazy(()=>import('./features/assistants/RunPages').then(m=>({default:m.ComparePage})));
const MemoryPage=lazy(()=>import('./features/assistants/MemoryPage').then(m=>({default:m.MemoryPage})));
const ApprovalsPage=lazy(()=>import('./features/trust/ApprovalsPage').then(m=>({default:m.ApprovalsPage})));
const RulesPage=lazy(()=>import('./features/trust/RulesPage').then(m=>({default:m.RulesPage})));
const AuditPage=lazy(()=>import('./features/trust/AuditPage').then(m=>({default:m.AuditPage})));
const PrivacyPage=lazy(()=>import('./features/trust/PrivacyPage').then(m=>({default:m.PrivacyPage})));
const WorkflowsPage=lazy(()=>import('./features/workflows/WorkflowPages').then(m=>({default:m.WorkflowsPage})));
const WorkflowHistory=lazy(()=>import('./features/workflows/WorkflowPages').then(m=>({default:m.WorkflowHistory})));
const TriggersPage=lazy(()=>import('./features/workflows/WorkflowPages').then(m=>({default:m.TriggersPage})));
const PermissionsPage=lazy(()=>import('./features/workflows/PermissionsPage').then(m=>({default:m.PermissionsPage})));
const MonitoringPage=lazy(()=>import('./features/monitoring/MonitoringPages').then(m=>({default:m.MonitoringPage})));
const QualityDashboard=lazy(()=>import('./features/monitoring/MonitoringPages').then(m=>({default:m.QualityDashboard})));
const SystemHealth=lazy(()=>import('./features/monitoring/MonitoringPages').then(m=>({default:m.SystemHealth})));
export default function App(){
  const [connected,setConnected]=useState(false);
  const [dark,setDark]=useState(()=>window.matchMedia?.('(prefers-color-scheme: dark)').matches??false);
  const dispatch=useDispatch<AppDispatch>();
  useEffect(()=>{document.documentElement.classList.toggle('theme-dark',dark)},[dark]);
  function forget(){clearChatDrafts();clearRecordDrafts();clearSession();dispatch(api.util.resetApiState());setConnected(false);}
  if(!connected)return <Connect onConnected={()=>setConnected(true)}/>;
  return <Suspense fallback={<p role="status">Loading page…</p>}><Routes><Route element={<Shell/>}><Route index element={<Overview/>}/><Route path="settings" element={<Settings dark={dark} onTheme={()=>setDark(v=>!v)} onForget={forget}/>}/>
    <Route path="tasks" element={<RecordsPage key="tasks" kind="tasks"/>}/><Route path="notes" element={<RecordsPage key="notes" kind="notes"/>}/>
    <Route path="calendar" element={<CalendarPage/>}/><Route path="files" element={<FilesPage/>}/>
    <Route path="chat" element={<ChatPage/>}/><Route path="jobs" element={<JobsPage/>}/><Route path="reminders" element={<RemindersPage key="reminders"/>}/><Route path="briefing" element={<RemindersPage key="briefing" briefing/>}/><Route path="uploads" element={<UploadsPage/>}/>
    <Route path="models" element={<ModelsPage/>}/><Route path="usage" element={<UsagePage/>}/><Route path="assistants" element={<AssistantsPage/>}/><Route path="records/:kind/:id" element={<LinkedRecord/>}/>
    <Route path="documents" element={<DocumentsPage/>}/><Route path="index" element={<IndexPage/>}/><Route path="ask" element={<AskPage/>}/><Route path="sources" element={<SourcesPage/>}/><Route path="sources/:id" element={<SourcesPage/>}/><Route path="quality" element={<QualityDashboard/>}/><Route path="quality/retrieval" element={<QualityPage/>}/><Route path="monitoring" element={<MonitoringPage/>}/><Route path="health-status" element={<SystemHealth/>}/>
    <Route path="assistants/meeting" element={<ArtifactPage key="meeting" kind="meeting"/>}/><Route path="assistants/presentation" element={<ArtifactPage key="presentation" kind="presentation"/>}/><Route path="assistants/email" element={<ArtifactPage key="email" kind="email"/>}/><Route path="runs" element={<RunsPage/>}/><Route path="runs/compare" element={<ComparePage/>}/><Route path="runs/:id" element={<RunPage/>}/><Route path="memory" element={<MemoryPage/>}/>
    <Route path="approvals" element={<ApprovalsPage/>}/><Route path="rules" element={<RulesPage/>}/><Route path="audit" element={<AuditPage/>}/><Route path="privacy" element={<PrivacyPage/>}/>
    <Route path="workflows" element={<WorkflowsPage/>}/><Route path="workflows/triggers" element={<TriggersPage/>}/><Route path="workflows/history" element={<WorkflowHistory/>}/><Route path="permissions" element={<PermissionsPage/>}/>
    {groups.flatMap(g=>[...g[1]]).filter(l=>!['/settings','/tasks','/notes','/calendar','/files','/chat','/jobs','/reminders','/briefing','/uploads','/models','/usage','/assistants','/documents','/index','/ask','/sources','/quality','/runs','/memory','/approvals','/rules','/audit','/privacy','/workflows','/permissions','/monitoring','/health-status'].includes(l[1])).map(l=><Route key={l[1]} path={l[1]} element={<section className="card"><h2>{l[0]}</h2><p>This screen will be implemented in its assigned milestone.</p><Link to="/">Back to overview</Link></section>}/>)}
    <Route path="*" element={<section className="card"><h2>Page not found</h2><Link to="/">Back to overview</Link></section>}/></Route></Routes></Suspense>;
}
