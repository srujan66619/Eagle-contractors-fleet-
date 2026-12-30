(() => {
 const el=id=>document.getElementById(id), points=JSON.parse(el('routePoints').textContent);
 const map=L.map('routeMap'), seek=el('seek'), button=el('play');
 const seconds=p=>p.time.split(':').reduce((a,b)=>60*a+Number(b),0);
 const groups=[];
 points.forEach((p,i)=>{
   if(!i||seconds(p)-seconds(points[i-1])>120)groups.push([]);
   groups.at(-1).push(p);
 });
 L.polyline(groups,{color:'#087f78'}).addTo(map);
 map.fitBounds(points.map(p=>[p.lat,p.lng]),{padding:[25,25],maxZoom:16});
 const marker=L.circleMarker(points[0],{color:'#102540',fillOpacity:1}).addTo(map);
 seek.max=points.length-1;
 let timer;
 function show(){
   const p=points[+seek.value];marker.setLatLng(p);
   el('stamp').textContent=p.time+' IST · ± '+p.accuracy+' m';
 }
 function pause(){clearInterval(timer);timer=null;button.textContent='Play route'}
 seek.oninput=()=>{pause();show()};
 button.onclick=()=>{
   if(timer)return pause();
   if(seek.value===seek.max)seek.value=0;
   show();button.textContent='Pause';
   timer=setInterval(()=>{if(seek.value===seek.max)return pause();seek.stepUp();show()},500);
 };
 el('tiles').onclick=()=>{
   el('tiles').disabled=true;
   L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:19,
    attribution:'© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>'}).addTo(map);
 };
 show();
})();
