import {useEffect,useState} from 'react';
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
import {CalendarPage} from './features/calendar/CalendarPage';
import {FilesPage} from './features/files/FilesPage';
import {ChatPage,clearChatDrafts} from './features/operations/ChatPage';
import {JobsPage} from './features/operations/JobsPage';
import {RemindersPage} from './features/operations/RemindersPage';
import {UploadsPage} from './features/operations/UploadsPage';
import {ModelsPage,UsagePage,AssistantsPage,LinkedRecord} from './features/models/ModelPages';
import {DocumentsPage,IndexPage,AskPage,SourcesPage,QualityPage} from './features/knowledge/KnowledgePages';
import {ArtifactPage} from './features/assistants/ArtifactPages';
import {RunsPage,RunPage,ComparePage} from './features/assistants/RunPages';
import {MemoryPage} from './features/assistants/MemoryPage';
import {ApprovalsPage} from './features/trust/ApprovalsPage';
import {RulesPage} from './features/trust/RulesPage';
import {AuditPage} from './features/trust/AuditPage';
import {PrivacyPage} from './features/trust/PrivacyPage';
import {WorkflowsPage,WorkflowHistory,TriggersPage} from './features/workflows/WorkflowPages';
import {PermissionsPage} from './features/workflows/PermissionsPage';
export default function App(){
  const [connected,setConnected]=useState(false);
  const [dark,setDark]=useState(()=>window.matchMedia?.('(prefers-color-scheme: dark)').matches??false);
  const dispatch=useDispatch<AppDispatch>();
  useEffect(()=>{document.documentElement.classList.toggle('theme-dark',dark)},[dark]);
  function forget(){clearChatDrafts();clearRecordDrafts();clearSession();dispatch(api.util.resetApiState());setConnected(false);}
  if(!connected)return <Connect onConnected={()=>setConnected(true)}/>;
  return <Routes><Route element={<Shell/>}><Route index element={<Overview/>}/><Route path="settings" element={<Settings dark={dark} onTheme={()=>setDark(v=>!v)} onForget={forget}/>}/>
    <Route path="tasks" element={<RecordsPage key="tasks" kind="tasks"/>}/><Route path="notes" element={<RecordsPage key="notes" kind="notes"/>}/>
    <Route path="calendar" element={<CalendarPage/>}/><Route path="files" element={<FilesPage/>}/>
    <Route path="chat" element={<ChatPage/>}/><Route path="jobs" element={<JobsPage/>}/><Route path="reminders" element={<RemindersPage key="reminders"/>}/><Route path="briefing" element={<RemindersPage key="briefing" briefing/>}/><Route path="uploads" element={<UploadsPage/>}/>
    <Route path="models" element={<ModelsPage/>}/><Route path="usage" element={<UsagePage/>}/><Route path="assistants" element={<AssistantsPage/>}/><Route path="records/:kind/:id" element={<LinkedRecord/>}/>
    <Route path="documents" element={<DocumentsPage/>}/><Route path="index" element={<IndexPage/>}/><Route path="ask" element={<AskPage/>}/><Route path="sources" element={<SourcesPage/>}/><Route path="sources/:id" element={<SourcesPage/>}/><Route path="quality" element={<QualityPage/>}/>
    <Route path="assistants/meeting" element={<ArtifactPage key="meeting" kind="meeting"/>}/><Route path="assistants/presentation" element={<ArtifactPage key="presentation" kind="presentation"/>}/><Route path="assistants/email" element={<ArtifactPage key="email" kind="email"/>}/><Route path="runs" element={<RunsPage/>}/><Route path="runs/compare" element={<ComparePage/>}/><Route path="runs/:id" element={<RunPage/>}/><Route path="memory" element={<MemoryPage/>}/>
    <Route path="approvals" element={<ApprovalsPage/>}/><Route path="rules" element={<RulesPage/>}/><Route path="audit" element={<AuditPage/>}/><Route path="privacy" element={<PrivacyPage/>}/>
    <Route path="workflows" element={<WorkflowsPage/>}/><Route path="workflows/triggers" element={<TriggersPage/>}/><Route path="workflows/history" element={<WorkflowHistory/>}/><Route path="permissions" element={<PermissionsPage/>}/>
    {groups.flatMap(g=>[...g[1]]).filter(l=>!['/settings','/tasks','/notes','/calendar','/files','/chat','/jobs','/reminders','/briefing','/uploads','/models','/usage','/assistants','/documents','/index','/ask','/sources','/quality','/runs','/memory','/approvals','/rules','/audit','/privacy','/workflows','/permissions'].includes(l[1])).map(l=><Route key={l[1]} path={l[1]} element={<section className="card"><h2>{l[0]}</h2><p>This screen will be implemented in its assigned milestone.</p><Link to="/">Back to overview</Link></section>}/>)}
    <Route path="*" element={<section className="card"><h2>Page not found</h2><Link to="/">Back to overview</Link></section>}/></Route></Routes>;
}
