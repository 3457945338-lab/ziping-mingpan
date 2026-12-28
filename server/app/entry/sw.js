// No caching of reports, private inputs or API responses.
self.addEventListener('fetch',event=>{
 if(event.request.mode==='navigate' && event.request.method==='GET'){
 event.respondWith(fetch(event.request).catch(()=>new Response('<meta charset=utf-8><meta name="viewport" content="width=device-width, initial-scale=1"><title>子平命盘 · Ziping</title><h1>暂时无法连接</h1><p>请检查网络，恢复后刷新页面。</p><h2 lang="en">You’re offline</h2><p lang="en">Check your connection and refresh this page.</p>',{headers:{'Content-Type':'text/html;charset=utf-8','Cache-Control':'no-store'}})));
 }
});
