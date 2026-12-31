(() => {
const get=key=>{try{return localStorage.getItem(key)}catch{return null}}
const put=(key,value)=>{try{localStorage.setItem(key,value)}catch{}}
// Apply saved preferences before the sidebar or page content can paint.
let appearance,contrast
const mobile=matchMedia('(max-width: 800px)')
document.body.classList.toggle('closed',mobile.matches||get('rail')==='hide')
const page=document.body
const systemMode=matchMedia('(prefers-color-scheme: dark)')
function stylePage(){
 const mode=get('displayMode')
 const dark=mode==='auto'?systemMode.matches:mode==='dark'||(mode!=='light'&&page.dataset.mode==='dark')
 page.classList.toggle('dark',dark)
 const colors=['Ocean','Indigo','Forest','Amber']
 if(!navigator.userAgent.includes('EagleShift/')){
  page.classList.remove(...colors)
  const choice=get('palette')
  page.classList.add(colors.includes(choice)?choice:page.dataset.palette||'Ocean')
 }
 page.classList.toggle('large',get('typeSize')==='large')
 const solid=get('transparency')==='reduced'
 page.classList.toggle('solid',solid)
 if(appearance)appearance.querySelector('#solidPanels').checked=solid
 if(contrast){
  contrast.setAttribute('aria-pressed',String(solid))
  contrast.title=solid?'Use glass panels':'Reduce transparency'
 }
}
stylePage()
systemMode.addEventListener('change',stylePage)

document.addEventListener('DOMContentLoaded',()=>{
appearance=document.getElementById('appearance')
contrast=document.getElementById('contrast')
stylePage()
const sidebar=document.querySelector('#sidebar')
if(sidebar){
 const toggle=document.querySelector('#toggleMenu'),scrim=document.querySelector('#scrim')
 function menu(open){
  document.body.classList.toggle('closed',!open)
  scrim.hidden=!mobile.matches||!open
  toggle.setAttribute('aria-expanded',String(open))
  document.querySelector('main').inert=mobile.matches&&open
  document.querySelector('.topline').inert=mobile.matches&&open
  sidebar.closest('aside').inert=!open
 }
 function reset(){menu(!mobile.matches && get('rail')!=='hide')}
 reset();mobile.addEventListener('change',reset)
 toggle.onclick=()=>{
  const open=document.body.classList.contains('closed')
  menu(open)
  if(!mobile.matches)put('rail',open?'show':'hide')
  if(open&&mobile.matches)document.querySelector('#find').focus()
 }
 scrim.onclick=()=>{menu(false);toggle.focus()}
 const dialog=document.querySelector('#finder'),input=dialog.querySelector('input'),results=dialog.querySelector('div')
 const links=Array.from(sidebar.querySelectorAll('a'),a=>{
  const group=a.closest('details')?.querySelector('summary').textContent.trim()
  return [a.href,(group?group+'  /  ':'')+a.textContent.trim()]
 })
 function filter(){
  results.replaceChildren()
  for(const [href,label] of links){
   if(!label.toLowerCase().includes(input.value.toLowerCase().trim()))continue
   const link=document.createElement('a')
   link.href=href;link.textContent=label;results.append(link)
  }
  if(!results.childElementCount)results.textContent='No matching pages'
 }
 function find(){if(dialog.open)return;input.value='';filter();dialog.showModal();input.focus()}
 input.oninput=filter
 document.querySelector('#find').onclick=find
 document.addEventListener('keydown',event=>{
  if(!document.querySelector("dialog[open]")&&(event.ctrlKey||event.metaKey)&&event.key.toLowerCase()==='k'){event.preventDefault();find()}
  if(event.key==='Escape'&&!dialog.open&&!scrim.hidden)scrim.click()
  if(event.key==='Enter'&&event.target===input)results.querySelector('a')?.click()
 })
 sidebar.querySelector('.here')?.scrollIntoView({block:'nearest'})
}
if(document.querySelector('.dispatch')){
 setInterval(()=>{
  if(!document.hidden && !document.querySelector('dialog[open],nav details:focus-within') &&
     document.querySelector('#scrim')?.hidden && !document.querySelector(".toolbox input")?.value && document.activeElement===document.body &&
     !window.getSelection().toString())location.reload()
 },60000)
}
if(appearance){
 const options=appearance.querySelectorAll('select')
 function selectValues(){
  for(const control of options){
   control.value=get(control.id)||''
   if(control.selectedIndex===-1)control.selectedIndex=0
  }
 }
 document.querySelector('#appearanceButton').onclick=()=>{selectValues();appearance.showModal()}
 for(const c of options)c.onchange=()=>{put(c.id,c.value);stylePage()}
 function toggleOpacity(){put('transparency',page.classList.contains('solid')?'glass':'reduced');stylePage()}
 contrast.onclick=toggleOpacity
 appearance.querySelector('#solidPanels').onchange=toggleOpacity
 appearance.querySelector('#restoreStyle').onclick=()=>{
  for(const control of options)put(control.id,control.options[0].value)
  put('transparency','glass');selectValues();stylePage()
 }
}
for(const box of document.querySelectorAll('.toolbox')){
 const input=box.querySelector('input')
 if(!input)continue
 input.oninput=()=>{
  const query=input.value.trim().toLocaleLowerCase()
  for(const link of box.querySelectorAll('a')) link.hidden=!link.textContent.toLocaleLowerCase().includes(query)
  box.querySelector('p').hidden=!!box.querySelector('a:not([hidden])')
 }
 input.onkeydown=event=>{
  if(event.key==='Enter')box.querySelector('a:not([hidden])')?.click()
  if(event.key==='Escape'){input.value='';input.oninput()}
 }
}
// Preserve the same values and actions in the desktop table and phone layout.
for(const table of document.querySelectorAll('.records table')){
 const fields=Array.from(table.tHead.rows[0].cells,cell=>{
  const label=cell.textContent.replaceAll('_',' ')
  cell.textContent=label
  return label
 })
 for(const row of table.tBodies[0].rows){
  for(const cell of row.cells){
   if(cell.colSpan>1)continue
   cell.dataset.label=fields[cell.cellIndex]
   if(!cell.textContent.trim())cell.classList.add('blank')
  }
 }
 table.classList.add('labelled')
}

// Android uses native WebView progress, including initial connection and retry.
if(!navigator.userAgent.includes('EagleShift/')){
 const bar=document.getElementById('pageLoad')
 let reveal,expire
 function clear(){
  clearTimeout(reveal);clearTimeout(expire)
  bar.hidden=true
 }
 function start(event,url){
  if(event.defaultPrevented||url.origin!==location.origin||url.searchParams.has("csv"))return
  if(url.pathname===location.pathname&&url.search===location.search&&url.hash)return
  clear()
  reveal=setTimeout(()=>{if(!event.defaultPrevented)bar.hidden=false},150)
  // A file response can keep this page alive. Never leave a stuck indicator.
  expire=setTimeout(clear,15000)
 }
 document.addEventListener('click',event=>{
  const a=event.target.closest('a[href]')
  if(!a||a.hasAttribute('download')||a.target||event.button||event.ctrlKey||event.metaKey||event.altKey||event.shiftKey)return
  start(event,new URL(a.href,location.href))
 })
 document.addEventListener('submit',event=>{
  const form=event.target
  if(form.method==='dialog'||form.target||event.submitter?.name==='csv')return
  start(event,new URL(form.action,location.href))
 })
 window.addEventListener('pagehide',clear)
 window.addEventListener('pageshow',clear)
 window.addEventListener('offline',clear)
 window.addEventListener('keydown',event=>{if(event.key==='Escape')clear()})
}
for(const img of document.querySelectorAll('.photo-pair img')){
 function fallback(){
  const message=document.createElement('div')
  message.textContent='Photo unavailable'
  img.replaceWith(message)
 }
 img.addEventListener('error',fallback,{once:true})
 if(img.complete&&!img.naturalWidth)fallback()
}
})
})()
