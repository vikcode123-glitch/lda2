import {test,expect} from '@playwright/test';
test('note conflict preserves draft and allows combined review',async({page})=>{
  const current={id:'note-1',title:'Meeting note',content:'Original',pinned:false,project:'',archived:false,deleted_at:null,version:1,created_at:'2026-01-01T08:00:00Z',updated_at:'2026-01-01T08:00:00Z'};
  let version={...current};
  let conflictOnce=true;
  await page.route('http://127.0.0.1:8000/**',async route=>{
    const req=route.request();
    const path=new URL(req.url()).pathname;
    const headers={'access-control-allow-origin':'http://127.0.0.1:5173','access-control-allow-headers':'x-assistant-token,content-type','access-control-allow-methods':'GET,POST,PATCH,OPTIONS'};
    if(req.method()==='OPTIONS')return route.fulfill({status:204,headers});
    if(path==='/api/ui/settings')return route.fulfill({headers,json:{settings:[],llm:{provider:'gemini',key_status:'configured'},precedence:[]}});
    if(path==='/api/monitoring/usage')return route.fulfill({headers,json:{estimated_usd:null}});
    if(path==='/api/dashboard/overview')return route.fulfill({headers,json:{warnings:[]}});
    if(path==='/api/ui/records/notes/commands'){
      const command=req.postDataJSON();
      if(conflictOnce){conflictOnce=false;version={...version,version:2,content:'Server edit'};return route.fulfill({status:409,headers,json:{detail:{message:'Record changed elsewhere',current:version}}});}
      version={...version,...command.data,version:3};return route.fulfill({headers,json:version});
    }
    if(path==='/api/ui/records/notes')return route.fulfill({headers,json:{items:[version],total:1,limit:250,offset:0,trash_retention_days:30}});
    return route.fulfill({status:404,headers,json:{}});
  });
  await page.goto('/');
  await page.getByLabel('Access token').fill('test-token');
  await page.getByRole('button',{name:'Connect',exact:true}).click();
  await page.getByRole('link',{name:'Notes',exact:true}).click();
  await page.getByRole('button',{name:'Edit Meeting note'}).click();
  await page.getByLabel('Content',{exact:true}).fill('My edit');
  await page.getByRole('button',{name:'Save',exact:true}).click();
  await expect(page.getByRole('heading',{name:'Changed elsewhere'})).toBeVisible();
  await page.getByRole('button',{name:'Combine and review'}).click();
  await expect(page.getByLabel('Content',{exact:true})).toHaveValue('Server edit\n\nMy edit');
  await page.getByRole('button',{name:'Save',exact:true}).click();
  await expect(page.getByRole('status').filter({hasText:'Saved · version 3'})).toBeVisible();
});
