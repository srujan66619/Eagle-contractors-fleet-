for(const card of document.querySelectorAll('[data-route]')){
 const id=card.dataset.route, button=card.querySelector('button'), foot=card.querySelector('footer')
 async function refresh(){
  try {
   const result=await fetch('/routes/?points='+id+'&day='+encodeURIComponent(new URLSearchParams(location.search).get('day')||''))
   if(!result.ok) throw Error()
   const {points}=await result.json()
   if(!points.length)return
   const last=points.at(-1), xs=points.map(p=>Number(p.longitude)), ys=points.map(p=>Number(p.latitude))
   const x=Math.min(...xs),y=Math.min(...ys), k=Math.cos(last.latitude*Math.PI/180)
   const scale=Math.min(560/Math.max((Math.max(...xs)-x)*k,.0001),200/Math.max(Math.max(...ys)-y,.0001))
   const coords=xs.map((v,i)=>[20+(v-x)*scale*k,220-(ys[i]-y)*scale])
   card.querySelector('polyline').setAttribute('points',coords.join(' '))
   const dot=card.querySelector('circle')
   dot.setAttribute('cx',coords.at(-1)[0]);dot.setAttribute('cy',coords.at(-1)[1]);dot.setAttribute('visibility','visible')
   foot.textContent=last.latitude+', '+last.longitude+' ± '+last.accuracy+' m · '+new Date(last.recorded).toLocaleString()
  } catch {foot.textContent='Updates unavailable. Refresh the trip list.'}
 }
 refresh();if(!new URLSearchParams(location.search).get('day'))setInterval(refresh,15000)
 if(!button)continue
 const status=card.querySelector('[role=status]')
 let watch=null
 function stop(message){
  if(watch!==null)navigator.geolocation.clearWatch(watch)
  watch=null;button.textContent='Start sharing location';status.textContent=message
 }
 button.onclick=()=>{
  if(watch!==null)return stop('Sharing stopped')
  if(!navigator.geolocation)return stop('GPS requires HTTPS and browser permission')
  button.textContent='Stop sharing';status.textContent='Requesting location'
  watch=navigator.geolocation.watchPosition(async ({coords:c})=>{
   try {
    const body=new URLSearchParams({latitude:c.latitude.toFixed(6),longitude:c.longitude.toFixed(6),accuracy:Math.ceil(c.accuracy),csrfmiddlewaretoken:document.querySelector('[name=csrfmiddlewaretoken]').value})
    const r=await fetch('/routes/'+id+'/',{method:'POST',body})
    if(r.status!==204)throw Error()
    if(watch!==null)status.textContent='Sharing location'
    refresh()
   }catch{stop('Upload failed. Check trip assignment and connection.')}
  },error=>stop(error.message),{enableHighAccuracy:true})
 }
 window.addEventListener('pagehide',()=>stop('Sharing stopped'))
}
