const back=document.querySelector('#back')
if(document.referrer&&new URL(document.referrer).origin===location.origin&&history.length>1){
  back.onclick=event=>{
    if(event.ctrlKey||event.metaKey||event.shiftKey||event.altKey)return
    event.preventDefault()
    history.back()
  }
}
const find=document.querySelector('.find')
if(find){
  const input=find.querySelector('input')
  const normalize=s=>s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').trim()
  const selects=Array.from(find.querySelectorAll('select'))
  const status=document.querySelector('[role=status]')
  const records=Array.from(document.querySelectorAll('[data-search]'),row=>({
    row,kind:row.firstElementChild.textContent,cities:(row.dataset.city||'').split('|'),state:row.dataset.status,
    upcoming:row.hasAttribute('data-upcoming'),
    text:normalize([...row.children].map(node=>node.textContent).join(' ')+' '+row.dataset.search)
  }))
  function filter(){
    const tokens=normalize(input.value).split(/\s+/).filter(Boolean)
    const {status:state,kind,city}=Object.fromEntries(selects.map(s=>[s.name,s.value]))
    let matches=0
    for(const entry of records){
      const active=!state||(state==='upcoming'?entry.upcoming:
        state==='unconfirmed'?entry.state!=='confirmed':entry.state===state)
      const show=active&&(!kind||kind===entry.kind)&&(!city||entry.cities.includes(city))
        &&tokens.every(term=>entry.text.includes(term))
      if(entry.row.hidden===show)entry.row.hidden=!show
      if(show)matches++
    }
    if(selects.length){
      status.textContent=matches?matches+' de '+records.length+' organizaciones':'No hay coincidencias.'
      status.hidden=false
    }else status.hidden=matches>0
  }
  input.addEventListener('input',filter)
  for(const select of selects)select.addEventListener('change',filter)
  window.addEventListener('pageshow',filter)
  find.hidden=false
  filter()
}
