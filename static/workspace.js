const sidebar=document.querySelector('#sidebar')
if(sidebar){
 const toggle=document.querySelector('#toggleMenu'),scrim=document.querySelector('#scrim')
 const mobile=matchMedia('(max-width: 800px)')
 function menu(open){
  document.body.classList.toggle('closed',!open)
  scrim.hidden=!mobile.matches||!open
  toggle.setAttribute('aria-expanded',String(open))
  sidebar.closest('aside').inert=!open
 }
 function reset(){menu(!mobile.matches && localStorage.getItem('rail')!=='hide')}
 reset();mobile.addEventListener('change',reset)
 toggle.onclick=()=>{
  const open=document.body.classList.contains('closed')
  menu(open)
  if(!mobile.matches)localStorage.setItem('rail',open?'show':'hide')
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
 function find(){input.value='';filter();dialog.showModal();input.focus()}
 input.oninput=filter
 document.querySelector('#find').onclick=find
 document.addEventListener('keydown',event=>{
  if((event.ctrlKey||event.metaKey)&&event.key.toLowerCase()==='k'){event.preventDefault();find()}
  if(event.key==='Escape'&&!dialog.open&&!scrim.hidden)scrim.click()
  if(event.key==='Enter'&&event.target===input)results.querySelector('a')?.click()
 })
 sidebar.querySelector('.here')?.scrollIntoView({block:'nearest'})
}
if(document.querySelector('.dispatch')){
 setInterval(()=>{
  if(!document.hidden && !document.querySelector('dialog[open],nav details:focus-within') &&
     document.querySelector('#scrim')?.hidden && document.activeElement===document.body &&
     !window.getSelection().toString())location.reload()
 },60000)
}
const contrast=document.getElementById('contrast')
if(contrast){
 function setOpacity(solid){
  document.body.classList.toggle('solid',solid)
  contrast.setAttribute('aria-pressed',String(solid))
 }
 setOpacity(localStorage.getItem('transparency')==='reduced')
 contrast.onclick=()=>{
  const solid=!document.body.classList.contains('solid')
  setOpacity(solid)
  localStorage.setItem('transparency',solid?'reduced':'glass')
 }
}
