import {test,expect} from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
test('local-only network, rejected token, trimmed token, forget',async({page})=>{
  const external:string[]=[];
  await page.route('**/*',async route=>{
    const u=new URL(route.request().url());
    if(!['127.0.0.1','localhost'].includes(u.hostname)){external.push(u.origin);return route.abort();}
    if(u.port==='8000'){
      const headers={'access-control-allow-origin':'http://127.0.0.1:5173','access-control-allow-headers':'x-assistant-token,content-type','access-control-allow-methods':'GET,PATCH,OPTIONS'};
      if(route.request().method()==='OPTIONS')return route.fulfill({status:204,headers});
      if(route.request().headers()['x-assistant-token']!=='valid-token')return route.fulfill({status:401,headers,json:{detail:'Local token required'}});
      return route.fulfill({headers,json:u.pathname.includes('settings')?{settings:[],llm:{provider:'gemini',key_status:'configured'},precedence:[]}:u.pathname.includes('usage')?{estimated_usd:null}:{warnings:[]}});
    }
    return route.continue();
  });
  await page.goto('/');
  const axe=await new AxeBuilder({page}).withTags(['wcag2a','wcag2aa','wcag21aa']).analyze();
  expect(axe.violations).toEqual([]);
  await page.getByLabel('Backend address').fill('http://127.0.0.1:8999');
  await page.route('http://127.0.0.1:8999/**',r=>r.abort());
  await page.getByLabel('Access token').fill('wrong');
  await page.getByRole('button',{name:'Connect',exact:true}).click();
  await expect(page.getByRole('alert')).toContainText('not reachable');
  await page.getByLabel('Backend address').fill('http://127.0.0.1:8000');
  await page.getByRole('button',{name:'Connect',exact:true}).click();
  await expect(page.getByRole('alert')).toContainText('token rejected');
  await page.getByLabel('Access token').fill(' valid-token ');
  await page.getByRole('button',{name:'Connect',exact:true}).click();
  await expect(page.getByRole('navigation')).toBeVisible();
  await page.getByRole('link',{name:'Settings',exact:true}).click();
  await page.getByRole('button',{name:'Forget token and disconnect'}).click();
  await expect(page.getByRole('heading',{name:'Connect to Lumi'})).toBeVisible();
  expect(external).toEqual([]);
});
