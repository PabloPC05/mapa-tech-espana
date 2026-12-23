function openNewsletter(){
  if(!frame)return
  frame.scrollIntoView({block:'nearest'})
  const open=()=>{
    try{
      const mail=frame.contentDocument?.getElementById('mail')
      mail?.click()
      return !!mail
    }catch{return false}
  }
  if(!open())frame.addEventListener('load',open,{once:true})
}

const frame=document.querySelector('#eventos iframe')
document.querySelector('.subscribe')?.addEventListener('click',event=>{
  if(event.ctrlKey||event.metaKey||event.shiftKey||event.altKey)return
  event.preventDefault()
  openNewsletter()
})
if(new URLSearchParams(location.search).has('newsletter'))openNewsletter()
const features=document.getElementById('features')
let version
function showFeatured(event){
  const link=document.createElement('a')
  link.className='spot'
  link.href='campus.html?evento='+encodeURIComponent(event.id)
  const info=document.createElement('div')
  info.className='spot-info'
  const dates=document.createElement('span')
  const format=new Intl.DateTimeFormat('es-ES',{dateStyle:'medium',timeZone:'UTC'})
  const when=event.start?format.formatRange(new Date(event.start),new Date(event.end||event.start)):event.expected
  const place=event.modality==='online'?'Online':event.city||event.region||'Sede por confirmar'
  dates.textContent=[when,place].filter(Boolean).join(' · ')
  const arrow=document.createElement('b')
  arrow.textContent='↗'
  arrow.setAttribute('aria-hidden','true')
  info.append(dates,arrow)
  link.append(ActionArt.has(event)?ActionArt.poster(event):event.name,info)
  link.onclick=e=>{
    if(e.ctrlKey||e.metaKey||e.shiftKey||e.altKey||!frame.contentWindow?.openEvent)return
    e.preventDefault()
    const reduced=matchMedia('(prefers-reduced-motion: reduce)').matches
    const open=()=>frame.contentWindow.postMessage({type:'osix-event',id:event.id},location.origin)
    const distance=Math.abs(frame.getBoundingClientRect().top)
    frame.scrollIntoView({behavior:reduced?'instant':'smooth',block:'start'})
    if(reduced||distance<50)open()
    else setTimeout(open,Math.min(520,Math.sqrt(distance)*16))
  }
  return link
}
async function featuredEvents(){
  try{
    const response=await fetch('agenda.json',{cache:'no-cache'})
    if(!response.ok)return
    const feed=await response.json()
    const items=feed.events.filter(e=>e.osixAction).sort((a,b)=>
      (a.start||a.expectedMonth||'9999').localeCompare(b.start||b.expectedMonth||'9999','es'))
    const key=JSON.stringify(items)
    if(key===version)return
    features.replaceChildren(...items.map(showFeatured))
    document.getElementById('propios').hidden=!items.length
    version=key
  }catch{/* Conservar los enlaces si falla la lectura. */}
}
featuredEvents()
setInterval(()=>{if(!document.hidden)featuredEvents()},60000)
