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
