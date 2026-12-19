// Do not cache authentication, business data or submissions on staff devices.
self.addEventListener("fetch",event=>{
 if(event.request.mode==="navigate" && event.request.method==="GET"){
  event.respondWith(fetch(event.request).catch(()=>new Response(
   '<meta name="viewport" content="width=device-width"><h2>Server unavailable</h2><p>Check the connection and reopen Fleet. Verify your last entry before submitting again.</p>',
   {status:503,headers:{"Content-Type":"text/html; charset=utf-8"}})));
 }
});
self.addEventListener('notificationclick',event=>{
  event.notification.close();
  event.waitUntil(self.clients.openWindow('/renewals/'));
});
