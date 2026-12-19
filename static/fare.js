// Work in hundredths, then round half up once, matching Trip.fare.
function tripEstimate(form, saved={}) {
 const raw=name=>form.elements[name]?.value ?? saved[name] ?? '';
 const hundredths=name=>{
   const value=raw(name);
   if(value==='')return 0n;
   const match=/^(\d*)\.?([0-9]{0,2})$/.exec(value);
   if(!match)throw new Error('Check number format');
   return BigInt(match[1]||0)*100n+BigInt(match[2].padEnd(2,'0'));
 };
 const format=n=>String(n/100n)+'.'+String(n%100n).padStart(2,'0');
 try {
   let distance=null;
   if(raw('end_km')!==''){
     if(raw('start_km')==='')return 'Start reading required';
     distance=hundredths('end_km')-hundredths('start_km');
     if(distance<0n)return 'Check odometer readings';
   }
   if(raw('manual_distance')!=='')distance=hundredths('manual_distance');
   const total=raw('fare_override')!==''?hundredths('fare_override'):
     hundredths('base_fare')+hundredths('service_charges')+
     (((distance??0n)*hundredths('per_km')+hundredths('waiting_minutes')*hundredths('per_minute_waiting')+50n)/100n);
   return (distance===null?'Distance pending':format(distance)+' km')+' · Estimated fare ₹'+format(total);
 } catch {
   return 'Check number format';
 }
}
