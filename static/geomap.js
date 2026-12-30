(() => {
 const el=id=>document.getElementById(id), note=el('mapNotice');
 const map=L.map('geoMap',{worldCopyJump:true}).setView([20.59,78.96],5);
 const layer=L.layerGroup().addTo(map);
 const edit=!!el('id_latitude');
 const label=text=>{const span=document.createElement('span');span.textContent=text;return span};
 let first=true, mine;
 function point(p,color){
   const xy=[p.lat,p.lng];
   L.circle(xy,{radius:p.radius,color,weight:2,fillOpacity:0.1}).addTo(layer);
   L.circleMarker(xy,{radius:7,color,fillOpacity:1}).bindTooltip(label(p.name)).addTo(layer);
 }
 el('streets').onclick=()=>{
   el('streets').disabled=true;
   note.textContent='Street map enabled for this page.';
   L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{
     maxZoom:19,attribution:'© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>'
   }).on('tileerror',()=>note.textContent='Street map unavailable. Coordinates and zone circles still work.').addTo(map);
 };
 function choose(lat,lng){
   el('id_latitude').value=lat.toFixed(6);
   el('id_longitude').value=L.Util.wrapNum(lng,[-180,180],true).toFixed(6);
   redraw();
 }
 el('myLocation').onclick=()=>{
   if(!navigator.geolocation){note.textContent='Location unavailable. Use HTTPS and allow GPS.';return}
   navigator.geolocation.getCurrentPosition(({coords:c})=>{
     map.setView([c.latitude,c.longitude],16);
     if(edit) choose(c.latitude,c.longitude);
     else {
       mine?.remove();
       mine=L.circleMarker([c.latitude,c.longitude],{color:'#ae5200'}).bindTooltip('You').addTo(map);
     }
     note.textContent='Device location ± '+Math.ceil(c.accuracy)+' m';
   },()=>note.textContent='Location unavailable. Check GPS permissions.',{enableHighAccuracy:true,timeout:15000});
 };
 function redraw(){
   layer.clearLayers();
   const lat=el('id_latitude').value, lng=el('id_longitude').value;
   if(!lat||!lng||Math.abs(lat)>90||Math.abs(lng)>180)return;
   const radius=Math.max(1,+el('id_radius_metres').value||100);
   point({lat:+lat,lng:+lng,radius,name:'Site centre'},'#087f78');
   map.setView([+lat,+lng], Math.max(2,Math.min(18,Math.floor(23-Math.log2(radius)))));
 }
 if(edit){
   for(const id of ['id_latitude','id_longitude','id_radius_metres'])el(id).addEventListener('change',redraw);
   map.on('click',e=>choose(e.latlng.lat,e.latlng.lng));
   redraw();return;
 }
 let seq=0;
 async function refresh(){
   const ticket=++seq;
   try{
     const response=await fetch('/locations/?minutes='+el('minutes').value,{cache:'no-store',signal:AbortSignal.timeout(15000)});
     if(!response.ok)throw Error();
     const {people,sites,alerts}=await response.json();
     if(seq!==ticket)return;
     layer.clearLayers();el('points').replaceChildren();
     el("signals").replaceChildren(...alerts.map(a=>{const row=document.createElement("p");if(a.state!=="Sharing")row.className="warn";row.textContent=a.name+" · "+a.state+" · "+a.time+" IST";return row}));
     const all=el('zones').checked?people.concat(sites):people;
     for(const p of all){
       point(p,p.time?'#102540':'#087f78');
       const row=document.createElement('div');row.className='row';
       const button=document.createElement('button');button.textContent=p.name;
       button.onclick=()=>map.setView([p.lat,p.lng],16);
       row.append(button,label((p.time?p.time+' IST · ± ':'Zone · ')+p.radius+' m · '+p.lat+', '+p.lng));
       el('points').append(row);
     }
     if(first&&all.length){map.fitBounds(all.map(p=>[p.lat,p.lng]),{maxZoom:16,padding:[24,24]});first=false}
     el('geoState').textContent=people.length+' employees sharing · '+sites.length+' geofences · Updated '+new Date().toLocaleTimeString();
   }catch{
     if(ticket!==seq)return;
     layer.clearLayers();el('points').replaceChildren();
     el('signals').replaceChildren();
     el('geoState').textContent='Could not refresh. Check your connection and login.';
   }
 }
 el('geoFilters').onsubmit=e=>{e.preventDefault();refresh()};
 el('geoFilters').onchange=refresh;
 setInterval(()=>{if(el('refresh').checked&&!document.hidden)refresh()},30000);
 document.addEventListener('visibilitychange',()=>{if(!document.hidden)refresh()});
 refresh();
})();
