(() => {
 const el=id=>document.getElementById(id), state=el('shareState');
 const url=el('sharing').dataset.url;
 let timer, generation=0, sending=Promise.resolve();
 function post(values){
   const body=new URLSearchParams({...values,csrfmiddlewaretoken:document.querySelector('#arrival [name=csrfmiddlewaretoken]').value});
   sending=sending.catch(()=>{}).then(async()=>{
     const res=await fetch(url,{method:'POST',body,keepalive:true,signal:AbortSignal.timeout(15000)});
     if(res.status!==204)throw Error();
   });
   return sending;
 }
 function stop(){
   const key=++generation;
   clearInterval(timer);timer=null;
   el('shareStart').disabled=true;
   state.textContent='Stopping…';
   post({action:'stop'}).then(()=>{
     if(key===generation)state.textContent='Sharing stopped.';
   }).catch(()=>{
     if(key===generation)state.textContent='Device stopped. Could not clear last point. Retry Stop sharing.';
   }).finally(()=>{if(key===generation)el('shareStart').disabled=false});
 }
 el('shareStop').onclick=stop;
 el('shareStart').onclick=()=>{
   if(!navigator.geolocation){state.textContent='GPS unavailable.';return}
   const key=++generation;
   el('shareStart').disabled=true;
   state.textContent='Checking GPS…';
   const update=()=>navigator.geolocation.getCurrentPosition(({coords:c})=>{
     if(key!==generation)return;
     post({action:'share',latitude:c.latitude.toFixed(6),longitude:c.longitude.toFixed(6),accuracy:Math.ceil(c.accuracy)})
       .then(()=>{if(key===generation)state.textContent='Sharing · updated '+new Date().toLocaleTimeString()})
       .catch(()=>{if(key===generation)state.textContent='Update failed. Retrying in 30 seconds.'});
   },err=>{
     if(key!==generation)return;
     if(err.code===1){stop();return}
     state.textContent='No GPS fix. Retrying in 30 seconds.';
   },{enableHighAccuracy:true,timeout:12000,maximumAge:0});
   timer=setInterval(update,30000);update();
 };
 window.addEventListener('pagehide',()=>{if(timer)stop()});
 document.addEventListener('visibilitychange',()=>{if(document.hidden&&timer)stop()});
})();
