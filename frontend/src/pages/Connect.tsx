import {useRef,useState} from 'react';
import {useForm} from 'react-hook-form';
import {z} from 'zod';
import {zodResolver} from '@hookform/resolvers/zod';
import {useDispatch} from 'react-redux';
import {api,errorText} from '../api/api';
import {clearSession,localAddress,setSession} from '../api/session';
import type {AppDispatch} from '../app/store';
import {asset,Icon} from '../components/Icon';
import styles from './Connect.module.scss';
const schema=z.object({
  address:z.string().refine(v=>{try{localAddress(v);return true}catch{return false}},'Use a local HTTP address such as http://127.0.0.1:8000.'),
  token:z.string().trim().min(1,'Enter your access token.').regex(/^[\x21-\x7E]+$/,'Remove whitespace inside the token.'),
});
type Form=z.infer<typeof schema>;
export function Connect({onConnected}:{onConnected:()=>void}) {
  const {register,handleSubmit,resetField,formState:{errors}}=useForm<Form>({resolver:zodResolver(schema),defaultValues:{address:'http://127.0.0.1:8000',token:''}});
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const abort=useRef<(()=>void)|null>(null);
  const dispatch=useDispatch<AppDispatch>();
  async function submit(values:Form) {
    setError('');
    try {setSession(values.address,values.token);} catch {setError('Check the local address and token.');return;}
    setBusy(true);
    const request=dispatch(api.endpoints.settings.initiate(undefined,{forceRefetch:true}));
    abort.current=()=>request.abort();
    try {await request.unwrap(); resetField('token'); onConnected();}
    catch(e) {clearSession(); dispatch(api.util.resetApiState()); setError((e as {name?:string})?.name==='AbortError'?'Connection cancelled. Try again when ready.':errorText(e));}
    finally {request.unsubscribe();abort.current=null;setBusy(false);}
  }
  return <main className={styles.page}>
    <section className={styles.brand}><img src={asset('brand/logo-full.svg')} alt="Lumi"/><h1>Your workspace. Your control.</h1><p>Connect to the assistant running on your computer.</p><img className={styles.art} src={asset('illustrations/ill-offline.svg')} alt=""/></section>
    <form className={'card '+styles.form} onSubmit={handleSubmit(submit)} noValidate>
      <h1>Connect to Lumi</h1><p>Enter your local backend address and access token.</p>
      {error&&<p className="notice" role="alert">{error}</p>}
      <label>Backend address<input {...register('address')} disabled={busy} spellCheck={false} aria-invalid={!!errors.address}/></label>
      {errors.address&&<small role="alert">{errors.address.message}</small>}
      <label>Access token<input {...register('token')} type="password" disabled={busy} autoComplete="off" aria-invalid={!!errors.token}/></label>
      {errors.token&&<small role="alert">{errors.token.message}</small>}
      <small>Run <code>python -m scripts.assistant_cli token</code> in your backend terminal. The token stays in this session only.</small>
      <button className="primary" disabled={busy} type="submit">{busy?'Connecting…':'Connect'} <Icon name={busy?'loader':'plug'}/></button>
      {busy&&<button type="button" onClick={()=>abort.current?.()}>Cancel connection</button>}
    </form>
  </main>;
}
