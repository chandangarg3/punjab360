// Chromium canvas and phone-size controls with a generated pattern. No files or network.
import {chromium} from 'playwright-core';
import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
import {memory} from './fixture.mjs';
import {photo,validateImage} from '../src/photos.mjs';

const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||'C:/Program Files/Google/Chrome/Application/chrome.exe',
  headless:true,args:['--disable-background-networking','--no-first-run']});
try{
  const db=memory();
  if(!db.store.prepare("SELECT name FROM sqlite_master WHERE name='photos'").get())
    db.store.exec(readFileSync('migrations/0003_photos.sql','utf8'));
  const page=await browser.newPage({viewport:{width:320,height:850},hasTouch:true,serviceWorkers:'block'});
  const errors=[];
  page.on('pageerror',()=>errors.push('Browser error'));
  page.setDefaultTimeout(8000);
  await page.exposeFunction('privateStage',async body=>photo(db,body));
  const origin='https://fiction.example.test';
  await page.route('**/*',route=>{
    const url=new URL(route.request().url());
    if(url.origin!==origin)return route.abort();
    if(url.pathname==='/photos.mjs')return route.fulfill({path:'public/photos.mjs',contentType:'text/javascript'});
    if(url.pathname==='/style.css')return route.fulfill({path:'public/style.css',contentType:'text/css'});
    if(url.pathname!=='/')return route.abort();
    return route.fulfill({contentType:'text/html',body:'<link rel="stylesheet" href="/style.css"><main class="wrap" id="story"><div id="picture"></div><div id="sample"></div></main>'});
  });
  await page.goto(origin);
  await page.evaluate(async()=>{
    const {photoPanel}=await import('/photos.mjs');
    window.panel=photoPanel({host:document.querySelector('#picture'),request:(_,body)=>privateStage(body),
      act:fn=>fn(),change:()=>{}});
    panel.show({issue:15});
    const canvas=document.createElement('canvas');
    canvas.width=3200;canvas.height=1600;
    const ctx=canvas.getContext('2d');
    ctx.fillStyle='#123d3c';ctx.fillRect(0,0,3200,1600);
    ctx.fillStyle='#e6bf73';ctx.fillRect(800,400,1600,800);
    const blob=await new Promise(ok=>canvas.toBlob(ok,'image/jpeg'));
    const bytes=new Uint8Array(await blob.arrayBuffer());
    const exif=new TextEncoder().encode('Exif\0\0GPS synthetic marker');
    const file=new File([bytes.slice(0,2),new Uint8Array([255,225,0,exif.length+2]),exif,bytes.slice(2)],
      'fixture.jpg',{type:'image/jpeg'});
    const selected=new DataTransfer();selected.items.add(file);
    const gallery=document.querySelectorAll('input[type=file]')[1];
    gallery.closest('details').open=true;
    gallery.files=selected.files;
    gallery.dispatchEvent(new Event('change'));
  });
  await page.waitForFunction(()=>panel.ready()&&panel.value());
  await page.locator('select').selectOption('own');
  for(const [index,value] of ['Fictional credit','Fictional permission','Gold rectangle','ਸੁਨਹਿਰੀ ਆਇਤ'].entries()){
    await page.locator('input[type=text]').nth(index).fill(value);
  }
  const boxes=page.locator('input[type=checkbox]');
  await boxes.first().check();
  await assert.rejects(validateImage(db,15,await page.evaluate(()=>panel.value())),{status:422});
  await boxes.last().check();
  const image=await page.evaluate(()=>panel.value());
  assert.equal(image.width,1600);assert.equal(image.height,800);
  const bytes=Buffer.from(await validateImage(db,15,image),'base64');
  assert.ok(!bytes.includes('GPS synthetic marker')&&!bytes.includes('Exif'));
  await page.evaluate(image=>{panel.clear();panel.show({image,issue:15})},image);
  await page.waitForFunction(()=>panel.ready()&&document.querySelector('img').naturalWidth===1600);
  await page.evaluate(()=>panel.preview(document.querySelector('#sample'),1));
  assert.equal(await page.locator('figure img').getAttribute('alt'),image.alt[1]);
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
  await page.getByRole('button',{name:'Remove image'}).click();
  assert.equal(await page.evaluate(()=>panel.value()),null);
  assert.deepEqual(errors,[]);
  console.log('PASS fictional mobile gallery, metadata removal, 1600px limit, consent and bilingual preview');
}finally{await browser.close()}
