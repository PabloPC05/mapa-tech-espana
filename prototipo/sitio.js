(()=>{
  const menu=document.querySelector('.menu-key')
  menu.hidden=false
  function setOpen(open){
    menu.setAttribute('aria-expanded',String(open))
    menu.textContent=open?'Cerrar ×':'Menú ☰'
  }
  menu.onclick=()=>setOpen(menu.getAttribute('aria-expanded')!=='true')
  document.addEventListener('click',e=>{if(!menu.contains(e.target))setOpen(false)})
  document.addEventListener('keydown',e=>{
    if(e.key==='Escape'&&menu.getAttribute('aria-expanded')==='true'){
      setOpen(false)
      menu.focus()
    }
  })
})()
