/* KB SMART RATE v1.1 — scope-local caches and network-first rate data. */
const VERSION = 'kb-interest-smart-v1.1';
const CACHE_NAME = VERSION;
const PRECACHE_URLS = ['./','./style.css','./style.css?v=smart-v11','./script.js','./script.js?v=smart-v11','./interest.json','./rate_status.json'];
self.addEventListener('install', event => {
    event.waitUntil((async () => {
        const cache = await caches.open(CACHE_NAME);
        await Promise.allSettled(PRECACHE_URLS.map(async url => {
            const res = await fetch(url,{cache:'no-store'});
            if(res.ok) await cache.put(url,res);
        }));
        await self.skipWaiting();
    })());
});
self.addEventListener('activate', event => {
    event.waitUntil((async () => {
        const names = await caches.keys();
        await Promise.all(names.filter(n=>n.startsWith('kb-interest-') && n!==CACHE_NAME).map(n=>caches.delete(n)));
        await self.clients.claim();
    })());
});
self.addEventListener('fetch', event => {
    const req=event.request, url=new URL(req.url);
    if(req.method!=='GET'||url.origin!==self.location.origin||!url.href.startsWith(self.registration.scope)) return;
    event.respondWith((async()=>{
        const cache=await caches.open(CACHE_NAME);
        // A new script query gets its own cache entry; never substitute a different version.
        const latest=req.mode==='navigate'||/\.(js|json|html)$/i.test(url.pathname);
        const cached=()=>cache.match(req);
        if(!latest) {const hit=await cached(); if(hit)return hit;}
        try {
            const res=await fetch(req,{cache:latest?'no-store':'default'});
            if(res.ok) {
                await cache.put(req,res.clone());
                // Keep latest JS version only, avoiding unlimited auto-update query caches.
                if(url.pathname.endsWith('/script.js')){
                    const keys=await cache.keys();
                    await Promise.all(keys.filter(k=>{const u=new URL(k.url);return u.pathname===url.pathname&&u.href!==url.href;}).map(k=>cache.delete(k)));
                }
            } else if(res.status>=500) {const hit=await cached();if(hit)return hit;}
            return res;
        } catch {
            const hit=await cached();if(hit)return hit;
            if(req.mode==='navigate'){
                const base=await cache.match(new URL('./',self.registration.scope).href);
                if(base)return base;
            }
            return new Response('오프라인 상태입니다.',{status:503,headers:{'Content-Type':'text/plain; charset=utf-8'}});
        }
    })());
});
