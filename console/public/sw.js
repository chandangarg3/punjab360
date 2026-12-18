// Keep identity, app HTML, API responses and all editorial data network-only.
importScripts('/push.js');
const cacheName='index-shell-1';
const shell=new Set(['/brand/mark.svg','/brand/manrope.woff2','/brand/sourceserif4.woff2','/brand/notosansgurmukhi.woff2']);
self.addEventListener('activate',e=>e.waitUntil((async()=>{
  for (const k of await caches.keys()) if (k.startsWith('index-shell-') && k!==cacheName) await caches.delete(k);
  await self.clients.claim();
})()));
self.addEventListener('fetch',e=>{
  const url=new URL(e.request.url);
  if(e.request.method!=='GET' || url.origin!==self.location.origin || url.search || !shell.has(url.pathname))return;
  e.respondWith((async()=>{
    const cache=await caches.open(cacheName);
    const hit=await cache.match(url.href);
    if(hit) return hit;
    const response=await fetch(e.request);
    if(response.ok && !response.redirected && /^(image\/svg\+xml|font\/woff2)/.test(response.headers.get('content-type')||'')){
      await cache.put(url.href,response.clone());
    }
    return response;
  })());
});
