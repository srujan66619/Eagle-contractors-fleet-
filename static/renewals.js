(() => {
 const badge=document.querySelector('.bell b');
 const toggle=document.querySelector('#notify');
 const notice=document.querySelector('#notice');
 const key='vehicle-reminders';
 const supported=window.isSecureContext && 'Notification' in window && 'serviceWorker' in navigator;
 const enabled=()=>supported && Notification.permission==='granted' && localStorage.getItem(key)==='on';
 function updateButton(){
   if(!toggle)return;
   toggle.disabled=!supported || Notification.permission==='denied';
   toggle.textContent=enabled()?'Turn off browser reminders':'Enable browser reminders';
   if(toggle.disabled)notice.textContent='Allow notifications in a supported browser on HTTPS or localhost. In-app alerts stay active.';
 }
 async function refresh(){
   try{
     const response=await fetch('/renewals/?count=1',{cache:'no-store'});
     if(!response.ok)return;
     const data=await response.json();
     badge.textContent=data.count;
     if(!enabled())return;
     if(!data.count){
       localStorage.removeItem(key+'-last');
       return;
     }
     const stamp=[data.today,data.count,data.expired,data.revision].join('/');
     if(localStorage.getItem(key+'-last')===stamp)return;
     const worker=await navigator.serviceWorker.ready;
     await worker.showNotification('Vehicle document reminders',{
       body:data.expired+' expired · '+(data.count-data.expired)+' due within 30 days',
       tag:'vehicle-renewals'
     });
     localStorage.setItem(key+'-last',stamp);
   }catch(error){
     if(notice)notice.textContent='Could not refresh reminders. Check the connection and notification settings.';
   }
 }
 if(toggle)toggle.onclick=async()=>{
   if(enabled())localStorage.removeItem(key);
   else if(await Notification.requestPermission()==='granted'){
     localStorage.setItem(key,'on');
     localStorage.removeItem(key+'-last');
     refresh();
   }
   updateButton();
 };
 updateButton();
 if(enabled())refresh();
 setInterval(refresh,60000);
 document.addEventListener('visibilitychange',()=>{if(!document.hidden)refresh()});
})();
