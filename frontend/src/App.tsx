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
export default function App(){
  const [connected,setConnected]=useState(false);
  const [dark,setDark]=useState(()=>window.matchMedia?.('(prefers-color-scheme: dark)').matches??false);
  const dispatch=useDispatch<AppDispatch>();
  useEffect(()=>{document.documentElement.classList.toggle('theme-dark',dark)},[dark]);
  function forget(){clearRecordDrafts();clearSession();dispatch(api.util.resetApiState());setConnected(false);}
  if(!connected)return <Connect onConnected={()=>setConnected(true)}/>;
  return <Routes><Route element={<Shell/>}><Route index element={<Overview/>}/><Route path="settings" element={<Settings dark={dark} onTheme={()=>setDark(v=>!v)} onForget={forget}/>}/>
    <Route path="tasks" element={<RecordsPage key="tasks" kind="tasks"/>}/><Route path="notes" element={<RecordsPage key="notes" kind="notes"/>}/>
    <Route path="calendar" element={<CalendarPage/>}/><Route path="files" element={<FilesPage/>}/>
    {groups.flatMap(g=>[...g[1]]).filter(l=>!['/settings','/tasks','/notes','/calendar','/files'].includes(l[1])).map(l=><Route key={l[1]} path={l[1]} element={<section className="card"><h2>{l[0]}</h2><p>This screen will be implemented in its assigned milestone.</p><Link to="/">Back to overview</Link></section>}/>)}
    <Route path="*" element={<section className="card"><h2>Page not found</h2><Link to="/">Back to overview</Link></section>}/></Route></Routes>;
}
