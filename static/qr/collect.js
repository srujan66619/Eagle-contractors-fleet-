(() => {
    const accounts=document.querySelector('#collectAccount');
    const preview=document.querySelector('#collectPreview');
    accounts.onchange=()=>{
        preview.replaceChildren();
        if(!accounts.value)return;
        const qr=qrcode(0,'M');
        qr.addData(accounts.value);
        qr.make();
        const size=qr.getModuleCount();
        const canvas=document.createElement('canvas');
        canvas.width=canvas.height=(size+8)*6;
        canvas.style.maxWidth='100%';
        canvas.setAttribute('aria-label','UPI payment QR');
        const ctx=canvas.getContext('2d');
        ctx.fillStyle='white';
        ctx.fillRect(0,0,canvas.width,canvas.height);
        ctx.fillStyle='black';
        for(let y=0;y<size;y++)
            for(let x=0;x<size;x++)
                if(qr.isDark(y,x))ctx.fillRect(6*(4+x),6*(4+y),6,6);
        preview.append(canvas);
    };
})();
