(() => {
 const poll=async()=>{
   try{
     const res=await fetch('/mobileattendance/',{cache:'no-store'});
     if(!res.ok)throw Error();
     const doc=new DOMParser().parseFromString(await res.text(),'text/html');
     const fresh=doc.getElementById('dutyState');
     if(!fresh){location.replace('/mobileattendance/');return}
     document.getElementById('dutyState').textContent=fresh.textContent;
     const recent=document.getElementById("recentState");if(recent)recent.textContent=fresh.textContent;
   }catch{document.getElementById('dutyState').textContent='Offline · status unknown'}
 };
 setInterval(()=>{if(!document.hidden)poll()},30000);
 document.addEventListener('visibilitychange',()=>{if(!document.hidden)poll()});
 setTimeout(poll,4000);
})();
