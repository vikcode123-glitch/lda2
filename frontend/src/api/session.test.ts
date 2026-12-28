import {describe,it,expect,afterEach} from 'vitest';
import {clearSession,localAddress,setSession,session} from './session';
import {errorText} from './api';
afterEach(clearSession);
describe('local connection',()=>{
  it('accepts loopback and trims token',()=>{setSession(' http://127.0.0.1:8000 ',' token ');expect(session()).toEqual({address:'http://127.0.0.1:8000',token:'token'});clearSession();expect(session()).toBeNull();});
  it.each(['https://example.org','http://localhost.evil.test','http://localhost:8000/path','http://user@localhost:8000','http://localhost:8000/?token=x','http://localhost:8000/#x'])('blocks %s',url=>expect(()=>localAddress(url)).toThrow());
  it('distinguishes authentication, timeout and network failure',()=>{expect(errorText({status:401})).toMatch(/token rejected/i);expect(errorText({status:'TIMEOUT_ERROR'})).toMatch(/8 seconds/);expect(errorText({status:'FETCH_ERROR'})).toMatch(/not reachable/);});
});
