(() => {
  const table=document.getElementById('tripRegister');
  const options=[...document.querySelectorAll('.print-columns input')];
  const total=table.rows[table.rows.length-1];
  const labels=total.cells[0].colSpan;
  for(const option of options)option.onchange=()=>{
    if(!options.some(box=>box.checked)){option.checked=true;return}
    const index=Number(option.dataset.column);
    for(const row of table.rows){
      if(row!==total)row.cells[index].hidden=!option.checked;
      else if(index>=labels)row.cells[index-labels+1].hidden=!option.checked;
    }
    const count=options.slice(0,labels).filter(box=>box.checked).length;
    total.cells[0].hidden=!count;
    total.cells[0].colSpan=count||1;
  };
})();
