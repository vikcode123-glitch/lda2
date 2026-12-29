import {useState} from 'react';
import {useSettingsQuery,useUpdateSettingsMutation,errorText} from '../api/api';
import type {Setting,SettingsPatch} from '../api/types';
import {session} from '../api/session';
import styles from './Settings.module.scss';
function Row({row}:{row:Setting}) {
  const [draft,setDraft]=useState(String(row.value));
  const [update,{isLoading,error,isSuccess}]=useUpdateSettingsMutation();
  const changed=draft!==String(row.value);
  const valid=row.key!=='request_timeout'||(/^\d+$/.test(draft)&&Number(draft)>=1&&Number(draft)<=300);
  return <div className={styles.row}>
    <div><strong>{row.label}</strong><div><small>{row.source} · {row.requires_restart?'Restart required':'Runtime setting'} · {row.validation}</small></div></div>
    {row.editable&&row.key==='log_level'?<select aria-label={row.label} value={draft} onChange={e=>setDraft(e.target.value)}>{['DEBUG','INFO','WARNING','ERROR'].map(v=><option key={v}>{v}</option>)}</select>:
      row.editable&&row.key==='request_timeout'?<input aria-label={row.label} type="number" min={1} max={300} value={draft} onChange={e=>setDraft(e.target.value)}/>:<span>{String(row.value)}</span>}
    {row.editable&&<button disabled={!changed||!valid||isLoading} onClick={()=>{const patch:SettingsPatch=row.key==='log_level'?{log_level:draft as SettingsPatch['log_level']}:{request_timeout:Number(draft)};void update(patch);}}>{isLoading?'Saving…':'Save'}</button>}
    {!valid&&<small role="alert">Use 1–300 seconds.</small>}{error&&<small role="alert">{errorText(error)}</small>}{isSuccess&&!changed&&<small role="status">Saved</small>}
  </div>;
}
export function Settings({dark,onTheme,onForget}:{dark:boolean;onTheme:()=>void;onForget:()=>void}) {
  const {data,error,isFetching,refetch}=useSettingsQuery();
  return <div className={styles.page}>
    <section className="card"><h2>Appearance</h2><button aria-pressed={dark} onClick={onTheme}>{dark?'Use light theme':'Use dark theme'}</button></section>
    <section className="card"><h2>Backend settings</h2>
      {isFetching&&!data&&<p role="status">Loading settings…</p>}{error&&<p role="alert" className="notice">{errorText(error)} <button onClick={()=>void refetch()}>Retry</button></p>}
      {data&&<><p><small>Precedence: {data.precedence.join(' → ')}</small></p>{data.settings.map(s=><Row key={s.key+':'+s.value} row={s}/>)}
      <p><small>Changes update the configuration file. Consumers that cache settings may require a restart.</small></p></>}
    </section>
    <section className="card"><h2>Connection and models</h2><p>Backend: {session()?.address} · Change address by disconnecting and reconnecting.</p>
      {data&&<p>Provider: {data.llm.provider??'Not confirmed'} · Key status: {data.llm.key_status}. Presence is not a live API test. Gateway key: {data.llm.gateway_key_present?'Present':'Not configured'}. Select the active provider in Models.</p>}
      <button onClick={()=>void refetch()}>Test connection</button> <button onClick={onForget}>Forget token and disconnect</button>
    </section>
  </div>;
}
