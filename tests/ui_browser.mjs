import {chromium} from 'playwright';
import {readFile} from 'node:fs/promises';
import assert from 'node:assert/strict';
const browser=await chromium.launch({headless:true});
try{
 const page=await browser.newPage();const errors=[];page.on('pageerror',e=>errors.push(e.message));
 const html=(await readFile('index.html','utf8')).replaceAll('__TOKEN__','fixture');
 const origin='http://127.0.0.1:8765';
 let polls=0,posted=false,cancelMode=false,cancelled=false,uiEvents=[];
 await page.route(origin+'/**',async route=>{
  const u=new URL(route.request().url());
  if(u.pathname==='/')return route.fulfill({contentType:'text/html',body:html});
  assert.equal(route.request().headers()['x-vloid-token'],'fixture');
  if(u.pathname==='/jobs')return route.fulfill({json:{jobs:[{id:'avatar-test',status:'success',kind:'generate'}]}});
  if(u.pathname==='/ui-event'){uiEvents.push(route.request().postDataJSON());return route.fulfill({json:{saved:true}})}
  if(u.pathname==='/jobs/avatar-test/cancel'){assert.equal(route.request().method(),'POST');cancelled=true;return route.fulfill({status:202,json:{status:'cancelling'}})}
  if(u.pathname==='/jobs/avatar-test/live')return route.fulfill({json:{text:'fixture live log',bytes:16,truncated:false}});
  if(u.pathname==='/jobs/avatar-test/diagnostics.zip')return route.fulfill({contentType:'application/zip',body:'fixture zip'});
  if(u.pathname==='/generate'){
   assert.equal(route.request().headers()['x-vloid-vrm-version'],'0');posted=true;
   return route.fulfill({status:202,json:{id:'avatar-test',status:'running'}});
  }
  if(u.pathname==='/jobs/avatar-test'){
   if(cancelMode)return route.fulfill({json:{id:'avatar-test',status:cancelled?'interrupted':'running',stage:'04',completed:[],files:[],cancellable:!cancelled,error:cancelled?'中断':null}});
   polls++;return route.fulfill({json:{id:'avatar-test',status:polls===1?'running':'success',stage:polls===1?'06':'12',completed:polls===1?['04','05']:['04','05','06','07','08','09','10','11','12'],files:polls===1?[]:[{name:'avatar-test.vroid',bytes:4},{name:'avatar-test.vrm',bytes:4}]}})
  }
  if(u.pathname==='/jobs/avatar-test/avatar-test.vrm')return route.fulfill({contentType:'application/octet-stream',body:'test'});
  return route.fulfill({status:404});
 });
 await page.goto(origin);
 assert.equal(await page.locator('#generate').isDisabled(),true);
 const encoded=await page.evaluate(()=>{const c=document.createElement('canvas');c.width=32;c.height=32;const x=c.getContext('2d');x.fillStyle='red';x.fillRect(0,0,32,32);return c.toDataURL('image/png').split(',')[1]});
 const png=Buffer.from(encoded,'base64');
 await page.locator('#file').setInputFiles({name:'input.png',mimeType:'image/png',buffer:png});
 await page.waitForFunction(()=>!document.querySelector('#generate').disabled);
 await page.locator('#version').selectOption('0');
 await page.locator('#generate').click();
 await page.waitForFunction(()=>document.querySelector('#progress').value===9);
 await page.locator('#outputs .file').nth(1).waitFor();
 const promise=page.waitForEvent('download');
 await page.locator('#outputs button').nth(1).click();
 const download=await promise;assert.equal(download.suggestedFilename(),'avatar-test.vrm');
 const zip=page.waitForEvent('download');await page.locator('#zip').click();assert.equal((await zip).suggestedFilename(),'diagnostics.zip');
 assert.match(await page.locator('#live').textContent(),/fixture live log/);
 assert.equal(posted,true);assert.deepEqual(errors,[]);
 cancelMode=true;page.on('dialog',dialog=>dialog.accept());
 await page.locator('#generate').click();
 await page.waitForFunction(()=>!document.querySelector('#cancel').disabled);
 await page.locator('#cancel').click();
 await page.waitForFunction(()=>document.querySelector('#status').textContent.includes('停止: 中断'));
 assert.equal(cancelled,true);assert.equal(await page.locator('#outputs .file').count(),0);
 await page.evaluate(()=>window.dispatchEvent(new ErrorEvent('error',{message:'fixture browser failure'})));
 await page.waitForFunction(()=>true);
 for(let i=0;i<30&&!uiEvents.length;i++)await new Promise(r=>setTimeout(r,50));
 assert.ok(uiEvents.some(e=>e.operation==='browser-error'&&e.message.includes('fixture browser failure')));assert.deepEqual(errors,[]);
 console.log('UI browser input, stage polling, format option and download passed');
}finally{await browser.close()}
