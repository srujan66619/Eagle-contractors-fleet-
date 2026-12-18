const studio=document.getElementById("studio");
const save=studio.querySelector("button");
const error=document.getElementById("error");
let processing=0;
for(const input of studio.querySelectorAll('input[type=file]')){
 input.onchange=async()=>{
  if(!input.files.length)return;
  processing++; save.disabled=true;
  const preview=input.parentNode.querySelector('img');
  try {
   const file=input.files[0];
   if(file.size>8*1024*1024 || !['image/png','image/jpeg'].includes(file.type))throw Error();
   const bitmap=await createImageBitmap(file);
   const box={logo:[512,320],favicon:[96,96],letterhead:[1500,360]}[input.name];
   const canvas=document.createElement('canvas');
   const scale=Math.min(1,box[0]/bitmap.width,box[1]/bitmap.height);
   canvas.width=Math.max(1,Math.round(bitmap.width*scale));
   canvas.height=Math.max(1,Math.round(bitmap.height*scale));
   canvas.getContext('2d').drawImage(bitmap,0,0,canvas.width,canvas.height);
   bitmap.close();
   const png=await new Promise(resolve=>canvas.toBlob(resolve,'image/png'));
   if(!png||png.size>524288)throw Error();
   const transfer=new DataTransfer();
   transfer.items.add(new File([png],input.name+'.png',{type:'image/png'}));
   input.files=transfer.files;
   input.parentNode.querySelector('input[type=checkbox]').checked=false;
   preview.src=URL.createObjectURL(png);
   error.textContent='';
  }catch{
   error.textContent='Choose a smaller PNG or JPEG for '+input.name+'.';
   input.value='';
  }finally{save.disabled=--processing>0}
 };
 input.parentNode.querySelector('input[type=checkbox]').onchange=e=>{
  if(e.target.checked){input.value='';input.parentNode.querySelector('img').removeAttribute('src')}
 };
}
studio.onsubmit=()=>processing===0;
