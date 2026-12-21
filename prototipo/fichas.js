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
  const records=Array.from(document.querySelectorAll('[data-search]'),row=>[
    row,normalize([...row.children].map(node=>node.textContent).join(' ')+' '+row.dataset.search)
  ])
  function filter(){
    const tokens=normalize(input.value).split(/\s+/)
    let matches=0
    for(const [row,text] of records){
      row.hidden=!tokens.every(term=>text.includes(term))
      if(!row.hidden)matches++
    }
    document.querySelector('[role=status]').hidden=matches>0
  }
  input.addEventListener('input',filter)
  window.addEventListener('pageshow',filter)
  find.hidden=false
}
