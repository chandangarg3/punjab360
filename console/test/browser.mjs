// Offline simulated phones. All HTTPS traffic is fulfilled in memory with fictional data.
import { chromium } from 'playwright-core';
import { runtime } from './runtime.mjs';
import { mkdirSync } from 'node:fs';
import assert from 'node:assert/strict';
const fixtureData=await runtime();
const {env,handle,headers,password,activation,db}=fixtureData;
const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||'C:/Program Files/Google/Chrome/Application/chrome.exe',
  headless:true,args:['--disable-background-networking','--no-first-run']});
mkdirSync('.test',{recursive:true});
const errors=[];
async function phone(width,backup=false) {
  const ctx=await browser.newContext({viewport:{width,height:850},serviceWorkers:'block',hasTouch:true});
  const page=await ctx.newPage();
  page.setDefaultTimeout(12000);
  const cdp=await ctx.newCDPSession(page);
  await cdp.send('WebAuthn.enable');
  await cdp.send('WebAuthn.addVirtualAuthenticator',{options:{protocol:'ctap2',transport:'internal',
    hasResidentKey:true,hasUserVerification:true,isUserVerified:true,automaticPresenceSimulation:true,
    defaultBackupEligibility:backup,defaultBackupState:backup}});
  page.on('pageerror',e=>errors.push(e.name));
  await ctx.route('**/*',async route=>{
    const r=route.request(),url=new URL(r.url());
    if(url.origin!==env.ORIGIN)return route.abort();
    const req=new Request(url,{method:r.method(),headers:{...await r.allHeaders(),
      'cf-access-jwt-assertion':headers['Cf-Access-Jwt-Assertion']},body:r.postDataBuffer()||undefined});
    const resp=await handle(req,env);
    if(!resp.ok)console.log('Fictional route refused',url.pathname,resp.status);
    await route.fulfill({status:resp.status,headers:Object.fromEntries(resp.headers),body:Buffer.from(await resp.arrayBuffer())});
  });
  await page.goto(env.ORIGIN);
  return page;
}
async function view(page,id) {
  const target=page.locator('#'+id);
  await target.waitFor({state:'visible'});
  await page.evaluate(()=>document.fonts.ready);
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
}
async function enrol(page) {
  await view(page,'fields');
  await page.fill('#user',env.CONSOLE_USER);
  await page.fill('#password',password);
  await page.fill('#activation',activation);
  await page.click('#enter');
}
async function snap(page,name) {
  await page.evaluate(async()=>{await Promise.all(document.getAnimations().map(a=>a.finished.catch(()=>{})))});
  await page.screenshot({path:'.test/'+name+'.png',fullPage:true});
}
try {
  assert.equal((await handle(new Request(env.ORIGIN+'/'))).status,401);
  assert.equal((await handle(new Request(env.ORIGIN+'/',{headers:{
    'Cf-Access-Jwt-Assertion':await fixtureData.jwt({email:'wrong@example.invalid'})}}))).status,403);
  const synced=await phone(375,true);
  await enrol(synced);
  await view(synced,'retry');
  assert.equal((await db.prepare('SELECT COUNT(*) AS n FROM device').first()).n,0);
  await synced.close();
  const page=await phone(390);
  await view(page,'fields');
  await snap(page,'enrol');
  await enrol(page);
  await page.getByRole('button',{name:'Unlock this device'}).waitFor();
  await page.click('#enter');
  await view(page,'home');
  assert.equal(await page.innerText('#failures'),'1');
  assert.equal(await page.innerText('#health'),'1 of 2');
  assert.equal(await page.innerText('#condition'),'Checks need attention');
  await snap(page,'phone');
  for (const width of [320,360,430,768,1280]){
    await page.setViewportSize({width,height:880});
    await view(page,'home');
    if(width===1280)await snap(page,'desktop');
  }
  await page.reload();
  await view(page,'home');
  await page.evaluate(()=>window.dispatchEvent(new Event('offline')));
  assert.ok(await page.isHidden('#desk'));
  assert.equal(await page.locator('#events').count(),1);
  assert.equal(await page.locator('#events').textContent(),'');
  await page.reload();
  await view(page,'home');
  await page.click('#queueTab');
  await view(page,'cards');
  const stories=page.locator('#cards button');
  await stories.first().waitFor();
  assert.equal(await stories.count(),3);
  assert.match(await stories.first().innerText(),/Tier C/i);
  await snap(page,'queue');
  await stories.first().click();
  await view(page,'story');
  await page.click('#save');
  await page.waitForFunction(()=>document.querySelector('#saved').textContent==='Saved revision');
  for(const box of await page.locator('#checks input').all())await box.check();
  assert.ok(await page.isDisabled('#preview'));
  await page.fill('#primaryLink','https://example.org/fictional-order');
  await page.click('#save');
  await page.waitForFunction(()=>document.querySelector('#saved').textContent==='Saved revision');
  for(const box of await page.locator('#checks input').all())await box.check();
  await page.check('#read');
  assert.ok(await page.isDisabled('#preview'));
  await page.fill('#typed','PUBLISH');
  assert.ok(await page.isEnabled('#preview'));
  await page.click('#hold');
  await page.fill('#reasonHeld','Await a fictional record');
  await page.click('#decide');
  await view(page,'cards');
  await stories.last().click();
  await view(page,'story');
  await page.click('#reject');
  await page.click('#decide');
  await view(page,'cards');
  await stories.last().click();
  await view(page,'story');
  await page.setViewportSize({width:390,height:870});
  await page.fill('#notes','private note');
  const original=await page.inputValue('#be');
  await page.fill('#be','Punjab presents its budget today for the fictional example in this test');
  await page.locator('#overlap mark').waitFor();
  await page.locator('#overlap button').click();
  await page.fill('#be',original);
  await page.fill('#te','Fictional budget presented');
  await page.evaluate(()=>window.dispatchEvent(new Event('offline')));
  assert.ok(await page.isHidden('#desk'));
  await page.evaluate(()=>window.dispatchEvent(new Event('online')));
  await view(page,'story');
  assert.equal(await page.inputValue('#te'),'Fictional budget presented');
  fixtureData.inbox.dropNext();
  await page.click('#save');
  await page.waitForFunction(()=>document.querySelector('#message').textContent.includes('unavailable'));
  assert.equal(await page.inputValue('#notes'),'private note');
  const writes=fixtureData.inbox.writes;
  await page.click('#save');
  await page.waitForFunction(()=>document.querySelector('#saved').textContent==='Saved revision');
  assert.equal(fixtureData.inbox.writes,writes);
  assert.ok(await page.isDisabled('#preview'));
  await snap(page,'card');
  for(const box of await page.locator('#checks input').all())await box.check();
  await page.click('#preview');
  assert.equal(await page.locator('#copy div').count(),2);
  await page.fill('#te','Fictional budget updated');
  assert.ok(await page.isHidden('#final'));
  assert.ok(await page.isDisabled('#preview'));
  await page.click('#save');
  await page.waitForFunction(()=>document.querySelector('#saved').textContent==='Saved revision');
  for(const box of await page.locator('#checks input').all())await box.check();
  await page.click('#preview');
  await page.click('#approve');
  await view(page,'cards');
  assert.match(await page.innerText('#message'),/Approval queued/);
  fixtureData.inbox.verify();
  // Reopen the held item. A second independent desk simulation receives Tier C.
  await stories.first().click();
  await view(page,'story');
  assert.match(await page.innerText('#why'),/Await a fictional record/);
  await page.setViewportSize({width:320,height:810});
  await view(page,'story');
  await page.click('#save');
  await page.waitForFunction(()=>document.querySelector('#saved').textContent==='Saved revision');
  for(const box of await page.locator('#checks input').all())await box.check();
  await page.fill('#typed','PUBLISH');
  assert.ok(await page.isDisabled('#preview'));
  await page.check('#read');
  await page.click('#preview');
  await view(page,'final');
  await page.click('#approve');
  await view(page,'cards');
  fixtureData.inbox.verify(fixtureData.inbox.issues[2]);
  console.log('PASS fictional bilingual review and signed Tier B and C handoffs');
  const second=await phone(375);
  await view(second,'retry');
  assert.ok(await second.isHidden('#fields'));
  await second.close();
  await page.click('#logTab');
  await view(page,'history');
  assert.ok((await page.innerText('#events')).includes('Signed in'));
  await page.setViewportSize({width:375,height:800});
  await snap(page,'log');
  await page.click('#logout');
  await view(page,'retry');
  await page.reload();
  await page.getByRole('button',{name:'Unlock this device'}).waitFor();
  await page.click('#enter');
  await view(page,'home');
  await db.prepare('UPDATE device SET revoked=1').run();
  await page.click('#refresh');
  await view(page,'retry');
  assert.ok(await page.isHidden('#desk'));
  assert.deepEqual(errors,[]);
  console.log('PASS fictional browser enrolment, synced credential rejection, second phone, resume, activity, logout, reauthentication, revocation and widths 320–1280');
} finally {await browser.close();await fixtureData.close()}
