import {useEffect} from 'react';
import {session} from '../../api/session';
import {useDiagnosticsQuery} from './monitoringApi';

export function useLocalDiagnostics(){
  const {data}=useDiagnosticsQuery(undefined,{pollingInterval:15000});
  const enabled=data?.enabled===true;
  useEffect(()=>{
    if(!enabled)return;
    let last=0;
    const report=()=>{
      const s=session();
      if(!s||Date.now()-last<10000)return;
      last=Date.now();
      // Never inspect the error event or send its contents.
      void fetch(s.address+'/api/ui/monitoring/diagnostics',{method:'POST',
        headers:{'Content-Type':'application/json','X-Assistant-Token':s.token},
        credentials:'omit',redirect:'error',cache:'no-store',body:JSON.stringify({source:'browser_error'})}).catch(()=>{});
    };
    window.addEventListener('error',report);
    window.addEventListener('unhandledrejection',report);
    return()=>{window.removeEventListener('error',report);window.removeEventListener('unhandledrejection',report)};
  },[enabled]);
}
