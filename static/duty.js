(() => {
 const state=document.getElementById('dutyState')
 const shift=document.querySelector('#arrival [name=close]').value
 const person=document.getElementById('duty').dataset.person
 let latest=0
 function display(value){
   state.textContent=value
   state.dataset.state=value
   const recent=document.getElementById('recentState')
   if(recent)recent.textContent=value
 }
 async function poll(){
   if(document.hidden)return
   const id=++latest
   const controller=new AbortController()
   const timeout=setTimeout(()=>controller.abort(),12000)
   try{
     const res=await fetch('/mobileattendance/',{cache:'no-store',signal:controller.signal})
     if(!res.ok)throw Error()
     const doc=new DOMParser().parseFromString(await res.text(),'text/html')
     if(id!==latest)return
     const fresh=doc.getElementById('dutyState')
     if(!fresh || person!==doc.getElementById('duty')?.dataset.person ||
        shift!==doc.querySelector('#arrival [name=close]')?.value){
       location.replace('/mobileattendance/')
       return
     }
     display(fresh.textContent)
   }catch{
     if(id===latest)display('Offline · status unknown')
   }finally{
     clearTimeout(timeout)
   }
 }
 setInterval(poll,30000)
 document.addEventListener('visibilitychange',poll)
 window.addEventListener('online',poll)
 window.addEventListener('offline',()=>{latest++;display('Offline · status unknown')})
 window.addEventListener('pageshow',event=>{if(event.persisted)poll()})
 setTimeout(poll,4000)
})()
