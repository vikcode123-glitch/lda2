import {test,expect} from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
test('keyboard palette, safe monitoring, health and diagnostic consent',async({page})=>{
  let enabled=false;
  const headers={'access-control-allow-origin':'http://127.0.0.1:5173','access-control-allow-headers':'x-assistant-token,content-type','access-control-allow-methods':'GET,POST,PUT,DELETE,OPTIONS'};
  await page.route('http://127.0.0.1:8000/**',async route=>{
    const req=route.request(),path=new URL(req.url()).pathname;
    if(req.method()==='OPTIONS')return route.fulfill({status:204,headers});
    let json:unknown={};
    if(path==='/api/ui/settings')json={settings:[],llm:{provider:'gemini',key_status:'configured'},precedence:[]};
    else if(path==='/api/dashboard/overview')json={warnings:[]};
    else if(path.endsWith('/notifications'))json=[];
    else if(path.endsWith('/monitoring/runs'))json=[];
    else if(path.endsWith('/monitoring/usage'))json={days:[],forecast:null,total:{calls:0,known_usd:null,unknown_calls:0,input_tokens:0,output_tokens:0}};
    else if(path.endsWith('/monitoring/health'))json={database:'reachable',last_startup:1,last_backup:null,interrupted_runs:0};
    else if(path.endsWith('/monitoring/diagnostics')){
      if(req.method()==='PUT')enabled=req.postDataJSON().enabled;
      json={enabled,reports:[]};
    }
    return route.fulfill({headers,json});
  });
  await page.goto('/monitoring');
  await page.getByLabel('Access token').fill('test-token');
  await page.getByRole('button',{name:'Connect',exact:true}).click();
  await expect(page.getByRole('heading',{name:'Run monitoring'})).toBeVisible();
  await page.keyboard.press('Control+k');
  const dialog=page.getByRole('dialog');
  await expect(dialog).toBeVisible();
  await expect(dialog.getByLabel('Search commands')).toBeFocused();
  await dialog.getByLabel('Search commands').fill('System health');
  await page.keyboard.press('Enter');
  await expect(page.getByRole('heading',{name:'System health',exact:true}).last()).toBeVisible();
  await expect(page.getByLabel('Enable local crash diagnostics')).not.toBeChecked();
  await page.getByLabel('Enable local crash diagnostics').check();
  await expect(page.getByLabel('Enable local crash diagnostics')).toBeChecked();
  await page.keyboard.press('Control+k');
  await page.keyboard.press('Escape');
  await expect(dialog).not.toBeVisible();
  const axe=await new AxeBuilder({page}).withTags(['wcag2a','wcag2aa','wcag21aa']).analyze();
  expect(axe.violations).toEqual([]);
});
