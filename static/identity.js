(() => {
 const form=document.getElementById('photoForm'), field=form.elements.portrait;
 const save=document.getElementById('savePhoto'), note=document.getElementById('photoNote');
 const face=document.getElementById('portrait'), original=face.cloneNode(true);
 let ready=null, revision=0;
 field.onchange=async()=>{
   const ticket=++revision, file=field.files[0];
   face.replaceChildren(...original.cloneNode(true).childNodes);
   ready=null;save.disabled=true;note.textContent='';
   if(!file)return;
   if(file.size>8*1024*1024||!['image/png','image/jpeg'].includes(file.type)){
     note.textContent='Choose a JPG or PNG up to 8 MB.';return;
   }
   try{
     const photo=await createImageBitmap(file);
     const size=Math.min(photo.width,photo.height), canvas=document.createElement('canvas');
     canvas.width=canvas.height=320;
     canvas.getContext('2d').drawImage(photo,(photo.width-size)/2,(photo.height-size)/2,size,size,0,0,320,320);
     photo.close();
     const blob=await new Promise(resolve=>canvas.toBlob(resolve,'image/png'));
     if(ticket!==revision)return;
     if(!blob)throw Error();
     ready=new File([blob],'portrait.png',{type:'image/png'});
     const img=new Image();img.src=canvas.toDataURL();img.alt='New photo preview';face.replaceChildren(img);
     note.textContent='Preview only. Save to update the ID.';save.disabled=false;
   }catch{if(ticket===revision)note.textContent='Could not open this image. Choose another photo.'}
 };
 form.onsubmit=e=>{
   if(e.submitter?.value==='remove'){field.disabled=true;return}
   if(!ready){e.preventDefault();return}
   const files=new DataTransfer();files.items.add(ready);field.files=files.files;
 };
})();
