const $ = s=>document.querySelector(s)
const MAX_MAP_ZOOM=13
const dates=new Intl.DateTimeFormat('es-ES',{day:'numeric',month:'short',year:'numeric',timeZone:'UTC'})
const center=[-3.4,39.8]
const mobile=()=>innerWidth<=800
const motionAllowed=()=>!matchMedia('(prefers-reduced-motion: reduce)').matches
const duration=motionAllowed()?320:0
const normalize=s=>s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'')
function escapeText(value){
  const node=document.createElement('span')
  node.textContent=value
  return node.innerHTML
}
const ticket=$('#ticket')
const params=new URLSearchParams(location.search)
let pendingFeature=null
const embedded=document.documentElement.classList.contains('embedded')
const localCredit=$('#credit').innerHTML
const saved=new Set()
const kinds=new Set()
let headlines=[],stream="press"
let agenda=[],tab=['saved','news'].includes(params.get('tab'))?params.get('tab'):'events',active,venue,vigo=false,origin,previousView,visible=[]
let showing=false,map,markers=[],timer,collapsed=false,stamp,loading=false
let palettes={},brands={}
const calendar=createCalendar(params)
if(embedded)setupExpansion()
const zoneFor=a=>a.timezone||(a.coords?.[1]<30?'Atlantic/Canary':'Europe/Madrid')
const localDay=a=>new Date().toLocaleDateString('sv-SE',{timeZone:zoneFor(a)})
function install({data,colors,logos,revision}){
  headlines=Array.isArray(data.headlines)?data.headlines:[]
  const first=!stamp
  const rows=data.events.filter(a=>!['past','cancelled'].includes(a.eventState||a.status)&&(!a.end||a.end>=localDay(a)))
  agenda=rows.map(a=>{
    if(a.cityBasis==='university')a={...a,city:null,region:null,province:null,place:null,coords:null}
    const location=a.city?(a.place||logos[a.id]):null
    const date=a.start?dates.formatRange(new Date(a.start),new Date(a.end||a.start)):a.expected||'Fecha por confirmar'
    const coords=a.city?(location?.point||a.coords):null
    const label=a.modality==='online'?'Online':a.city||a.region||'Sede por confirmar'
    const site=[label,'','',...(coords||[])]
    const key=a.id==='hackvigo'?'osix-hackvigo-2027':'osix-event-'+a.id
    try{if(localStorage.getItem(key)==='yes')saved.add(a.id)}catch{}
    return {...a,town:a.city,city:site[0],date,site,location,key,xy:coords?.length===2&&coords.every(Number.isFinite)?GeoES.project(coords):null}
  }).sort((a,b)=>(a.start||'9999').localeCompare(b.start||'9999')
    ||(a.startAt||'').localeCompare(b.startAt||'')||a.name.localeCompare(b.name,'es'))
  palettes=colors
  brands=logos
  stamp=revision
  calendar.load(agenda)
  render()
  if($('#newsletter').open)preview()
  if(first){
    const initial=agenda.find(a=>a.id===(pendingFeature||params.get('evento')||location.hash.slice(1)))
    if(initial)openEvent(null,initial,{featured:initial.id===pendingFeature})
    pendingFeature=null
  }
}
const snapshotKey='osix-agenda-student-v2'
async function resource(name){
  const response=await fetch(name,{cache:'no-store'})
  if(!response.ok)throw new Error(name+' HTTP '+response.status)
  return response
}
async function updateFeed(){
  if(loading||document.hidden||showing)return
  loading=true
  try{
    const names=['agenda.json','paletas.json','marcas.json']
    const {files}=await (await resource('manifest.json')).json()
    const revision=names.map(name=>files[name].sha256).join('-')
    if(stamp===revision)return
    const [data,colors,logos]=await Promise.all(names.map(async name=>{
      const bytes=await (await resource(files[name].path||name)).arrayBuffer()
      if(globalThis.crypto?.subtle){
        const digest=await crypto.subtle.digest('SHA-256',bytes)
        const hash=Array.from(new Uint8Array(digest),n=>n.toString(16).padStart(2,'0')).join('')
        if(hash!==files[name].sha256)throw new Error('Publicación en curso')
      }
      return JSON.parse(new TextDecoder().decode(bytes))
    }))
    if(showing)return
    if(!globalThis.crypto?.subtle){
      const after=await (await resource('manifest.json')).json()
      if(names.some(name=>after.files[name].sha256!==files[name].sha256))throw new Error('Publicación en curso')
    }
    const snapshot={data,colors,logos,revision}
    install(snapshot)
    try{localStorage.setItem(snapshotKey,JSON.stringify(snapshot))}catch{}
  }catch(error){
    console.warn('Se mantiene la última agenda disponible',error)
    if(!stamp){
      try{
        const cached=JSON.parse(localStorage.getItem(snapshotKey))
        if(cached)install(cached)
      }catch{}
      if(!stamp)$('#list').textContent=location.protocol==='file:'?'Abre la agenda con Abrir-en-Safari.command.':'Agenda no disponible. Reintentando…'
    }
  }finally{loading=false}
}
window.addEventListener('online',updateFeed)
setInterval(updateFeed,60000)
document.addEventListener('visibilitychange',updateFeed)
const glyphs={
  CTF:'<path d="M5 21V4m0 1c5-5 9 4 15-1v10c-6 5-10-4-15 1"/>',
  Competiciones:'<path d="M7 3h10v6a5 5 0 0 1-10 0ZM7 5H3v2q0 5 5 5m9-7h4v2q0 5-5 5m-4 2v6m-5 1h10"/>',
  Todos:'<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
  Hackathons:'<path d="m8 6-6 6 6 6m8-12 6 6-6 6M14 3l-4 18"/>',
  Conferencias:'<rect x="2" y="4" width="20" height="13" rx="2"/><path d="M12 17v4m-5 0h10M6 9h12m-12 4h6"/>',
  Charlas:'<rect x="9" y="2" width="6" height="13" rx="3"/><path d="M5 10a7 7 0 0 0 14 0M12 17v5m-4 0h8"/>',
  Talleres:'<path d="m3 7 9-5 9 5-9 5zM3 12l9 5 9-5M3 17l9 5 9-5"/>',
  Meetups:'<circle cx="9" cy="8" r="4"/><path d="M2 21a7 7 0 0 1 14 0M16 4a4 4 0 0 1 0 8m1 3q5 1 5 6"/>',
  Eventos:'<rect x="3" y="5" width="18" height="16" rx="3"/><path d="M7 3v5m10-5v5M3 11h18"/>',
  Novedades:'<path d="M4 5h16v16H4zM8 9h8M8 13h8M8 17h4"/>',
  Cerrar:'<path d="M6 6l12 12M18 6 6 18"/>',
  Favoritos:'<path d="m12 2.4 3.04 6.15 6.79.99-4.92 4.79 1.16 6.77L12 17.9l-6.07 3.2 1.16-6.77-4.92-4.79 6.79-.99Z"/>',

  Compartir:'<path d="M12 15V2m-5 5 5-5 5 5M5 11H3v10h18V11h-2"/>'
}
function symbol(type){return '<svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'+glyphs[type]+'</svg>'}
function status(message){$('output').textContent=message}
function coordinates(){
  const p=map.getCenter()
  const [x,y]=GeoES.unproject([p.lng,p.lat])
  status(y.toFixed(4)+'° N  ·  '+Math.abs(x).toFixed(4)+'° '+(x<0?'O':'E'))
}
function inset(){
  const box=$('section')
  const h=box.clientHeight,w=box.clientWidth
  if(mobile())return {top:Math.min(178,h*.32),left:22,right:29,bottom:collapsed?96:Math.max(98,Math.round(h*.29)+38)}
  return {top:55,left:collapsed?72:Math.min(390,w*.44),right:70,bottom:64}
}
const favoriteFlights=new Map()
function flyFavorite(star,id){
  const count=$('#nSaved')
  if(!motionAllowed()||!star.animate||!count.offsetWidth)return
  const from=star.getBoundingClientRect(),to=count.getBoundingClientRect()
  const x=from.left+from.width/2,y=from.top+from.height/2
  const dx=to.left+to.width/2-x,dy=to.top+to.height/2-y
  const arc=Math.min(100,Math.abs(dy)*.22)*(x<innerWidth/2?1:-1)
  const copy=document.createElement('span')
  copy.className='favorite-flight'
  copy.innerHTML=symbol('Favoritos')
  copy.style.left=x-12+'px'
  copy.style.top=y-12+'px'
  document.body.append(copy)
  const frames=Array.from({length:21},(_,i)=>{
    const t=i/20
    const px=dx*t+arc*4*t*(1-t),py=dy*t*(1.55-.55*t)
    return {transform:`translate(${px}px,${py}px) rotate(${72*t}deg) scale(${1-.52*t})`,
      opacity:Math.min(1,t*8,(1-t)*10)}
  })
  const anim=copy.animate(frames,{duration:580,easing:'cubic-bezier(.35,0,.2,1)'})
  favoriteFlights.set(id,anim)
  anim.oncancel=anim.onfinish=()=>{
    copy.remove()
    if(favoriteFlights.get(id)!==anim)return
    favoriteFlights.delete(id)
    if(saved.has(id)&&motionAllowed())count.animate([
      {backgroundColor:'#ffcf29',color:'#422900'},
      {backgroundColor:'#efefed',color:'#111'}
    ],{duration:480,easing:'ease-out'})
  }
}
function favoriteControl(button,event,withText=false){
  button.innerHTML='<span class="star">'+symbol('Favoritos')+'</span>'
  const caption=document.createTextNode('')
  if(withText)button.append(caption)
  const star=button.querySelector('.star')
  star.addEventListener('animationend',e=>{if(e.animationName==='star-ring')star.classList.remove('lit')})
  function sync(){
    const selected=saved.has(event.id)
    const added=selected&&button.getAttribute('aria-pressed')==='false'
    button.setAttribute('aria-pressed',String(selected))
    button.setAttribute('aria-label',(selected?'Quitar de favoritos':'Añadir a favoritos')+' · '+event.name)
    if(withText)caption.data=selected?'En favoritos':'Favorito'
    if(added)flyFavorite(star,event.id)
    star.classList.toggle('lit',added&&motionAllowed())
  }
  sync()
  return sync
}
function toggleSaved(a){
  favoriteFlights.get(a.id)?.cancel()
  if(saved.has(a.id))saved.delete(a.id)
  else saved.add(a.id)
  $('#nSaved').textContent=agenda.filter(e=>saved.has(e.id)).length
  try{localStorage.setItem(a.key,saved.has(a.id)?'yes':'no')}
  catch{return saved.has(a.id)?'Añadido a favoritos solo durante esta sesión':'Eliminado de favoritos solo durante esta sesión'}
  return saved.has(a.id)?'Añadido a favoritos':'Eliminado de favoritos'
}
function inPress(){return tab==='news'&&stream==='press'}
for(const b of document.querySelectorAll('[data-stream]')){
  b.onclick=()=>{
    stream=b.dataset.stream
    if(showing)closeEvent(false)
    clearFilters()
  }
}
function pressList(){
  const term=normalize($('#query').value.trim())
  const key=JSON.stringify(['press',stamp,term])
  if(previousRows===key)return
  previousRows=key
  $('#count').parentElement.hidden=true
  const list=$('#list')
  list.replaceChildren()
  for(const item of headlines){
    if(!normalize([item.source,item.title,item.kind].join(' ')).includes(term))continue
    const a=externalLink(item.url,'')
    if(!a)continue
    a.className='press-item'
    const line=document.createElement('small')
    line.textContent=item.source+' · Revisado el '+new Date(item.published).toLocaleDateString('es-ES',{day:'numeric',month:'short',timeZone:'Europe/Madrid'})
    const title=document.createElement('strong')
    title.textContent=item.title+' ↗'
    a.append(line,title)
    list.append(a)
  }
  list.classList.toggle('empty',!list.childElementCount)
  if(!list.childElementCount)list.textContent=term?'No hay noticias para esta búsqueda.':'Sin noticias recientes.'
  list.scrollTop=0
}
function render(){
  document.body.classList.toggle('news-mode',tab==='news')
  for(const b of document.querySelectorAll('[data-stream]'))b.setAttribute('aria-pressed',b.dataset.stream===stream)
  $('#query').placeholder=inPress()?'Busca noticias o comunidades':'Busca un evento, tema o lugar'
  $('#query').setAttribute('aria-label',$('#query').placeholder)
  const query=inPress()?'':normalize($('#query').value.trim())
  $('#nSaved').textContent=agenda.filter(e=>saved.has(e.id)).length
  document.querySelectorAll('[data-tab]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.tab===tab))
  document.querySelectorAll('[data-kind]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.kind?kinds.has(b.dataset.kind):!kinds.size))
  visible=agenda.filter(a=>calendar.matches(a)&&
    (tab!=='saved'||saved.has(a.id))&&(!kinds.size||kinds.has(a.type))&&
    normalize([a.name,a.type,a.city,a.region,a.province,a.date,a.location?.venue,a.location?.address,a.organizer,...(a.specialPartners||[]),...(a.sponsors||[]),...(a.collaborators||[])].join(' ')).includes(query))
  if(tab==='news')visible.sort((a,b)=>(b.news?.at||'').localeCompare(a.news?.at||''))
  $('#reset').hidden=!(query||kinds.size||calendar.filtered())
  calendar.draw(visible)
  updateList()
  declutter()
}
let previousRows='',venueGroup
$('#clearVenue').onclick=()=>{if(calendar.day)return calendar.clearDay();venueGroup=null;updateList()}
function updateList(){
  if(showing)return
  if(inPress())return pressList()
  const area=map?.getBounds()
  const areaRows=visible.filter(a=>!area||(a.xy?area.contains(a.xy):map.getZoom()<=map.getMinZoom()+.01))
  const rows=calendar.active?calendar.rows(visible):venueGroup?areaRows.filter(a=>venueGroup.ids.has(a.id)):areaRows
  $('#clearVenue').hidden=!calendar.day&&!venueGroup
  $('#clearVenue').textContent=calendar.day?(calendar.active?'Ver mes':'Quitar fecha'):'Ver zona'
  const list=$('#list')
  const key=JSON.stringify([stamp,tab,calendar.active,calendar.day,rows.map(a=>[a.id,saved.has(a.id)])])
  $('#count').parentElement.hidden=!calendar.day&&!venueGroup
  $('#count').textContent=calendar.day?calendar.label():venueGroup?.name||''
  if(key===previousRows)return
  previousRows=key
  list.replaceChildren()
  list.classList.toggle('empty',!rows.length)
  if(!rows.length){
    list.textContent=tab==='saved'&&$('#nSaved').textContent==='0'?'Pulsa la estrella de un evento para añadirlo a favoritos.':visible.length?'No hay eventos en esta zona.':'No se han encontrado eventos.'
    if(calendar.active){
      list.textContent=calendar.day?'Sin eventos en esta selección.':'Sin eventos este mes.'
    }else if(visible.length){
      const reset=document.createElement('button')
      reset.textContent='Ver toda España ↗'
      reset.onclick=national
      list.append(reset)
    }
  }
  for(const a of rows){
    const row=document.createElement('article')
    const btn=document.createElement('button')
    btn.dataset.site=a.id
    btn.className='result'
    const thumb=a.id==='hackvigo'?'<span class="thumb hackvigo"></span>':'<span class="thumb">'+symbol(a.type)+'</span>'
    btn.innerHTML=thumb+'<span class="result-copy"><em><span>'+escapeText(a.type)+'</span> · '+escapeText(a.city)+'</em><b>'+escapeText(a.name)+'</b><small>'+escapeText(a.date)+'</small></span>'
    if(tab==='news'&&a.news){
      const when=new Date(a.news.at).toLocaleDateString('es-ES',{day:'numeric',month:'short'})
      btn.querySelector('em').textContent=when+' · '+a.news.labels.join(' · ')
      btn.querySelector('small').textContent=a.city+' · '+a.date
    }
    decorateThumb(btn.querySelector('.thumb'),a)
    btn.onclick=e=>openEvent(e,a)
    const save=document.createElement('button')
    save.className='bookmark'
    const sync=favoriteControl(save,a)
    save.onclick=()=>{
      const message=toggleSaved(a)
      $('#confirmation').textContent=message
      clearTimeout(saveTimer)
      saveTimer=setTimeout(()=>$('#confirmation').textContent='',1700)
      sync()
      if(tab==='saved')render()
    }
    row.dataset.type=a.type
    row.append(btn,save)
    list.append(row)
  }
}
let saveTimer
function declutter(){
  if(!map||waitingForCover)return
  // MapLibre ya desplaza los marcadores durante el gesto. Solo reconciliar los grupos que cambian.
  const reuse=new Map(markers.map(m=>[m.getElement().dataset.group,m]))
  const next=[]
  const canvas=map.getCanvas()
  const width=canvas.clientWidth,height=canvas.clientHeight
  const area=map.getBounds()
  const groups=[]
  const pixels=mobile()?57:76
  for(const a of showing?[active]:visible){
    if(!a.xy)continue
    const p=map.project(a.xy)
    // Conservar un margen fuera de la vista, evitando marcadores DOM a kilómetros de la cámara.
    if(p.x < -160 || p.y < -160 || p.x > width+160 || p.y > height+160)continue
    const inside=area.contains(a.xy)
    let group=groups.find(g=>g.inside===inside&&g.point.dist(p)<pixels)
    if(!group){
      group={point:p,items:[],inside}
      groups.push(group)
    }
    group.items.push(a)
    const n=group.items.length
    group.point.x+=(p.x-group.point.x)/n
    group.point.y+=(p.y-group.point.y)/n
  }
  for(const {point,items} of groups){
    const a=items[0],multi=items.length>1,same=items.every(b=>b.city===a.city)
    const key=JSON.stringify([stamp,showing,map.getZoom()>=11,items.map(item=>item.id)])
    if(reuse.has(key)){
      next.push(reuse.get(key))
      reuse.delete(key)
      continue
    }
    const btn=document.createElement('button')
    btn.dataset.group=key
    const sharedVenue=multi&&a.location?.point&&items.every(b=>b.location?.point&&b.xy[0]===a.xy[0]&&b.xy[1]===a.xy[1])
    const label=sharedVenue&&map.getZoom()>=11?a.location.venue:multi&&!same?'':showing&&isHackUDC(a)&&a.location?.venue?.includes('Elviña')?'FIC · Elviña':a.city
    btn.className='pin agenda-pin'+(multi?' grouped':'')
    const mark=multi?'<span class="cluster">'+items.length+'</span>':symbol(a.type)
    btn.innerHTML=mark+(label?'<b>'+escapeText(label)+'</b>':'')
    btn.setAttribute('aria-label',multi?items.length+' eventos '+label:a.name)
    btn.onclick=e=>{
      if(!multi)return openEvent(e,a)
      unfold()
      if(map.getZoom()>=MAX_MAP_ZOOM-.01||items.every(b=>b.xy[0]===a.xy[0]&&b.xy[1]===a.xy[1])){
        venueGroup={ids:new Set(items.map(item=>item.id)),name:sharedVenue?a.location.venue:items.some(b=>b.location?.point)?'En esta zona':'Sede sin precisar · '+a.city}
        updateList()
        $('#list').scrollTop=0
      }else {venueGroup=null;frame(items,Math.min(map.getZoom()+3,MAX_MAP_ZOOM))}
    }
    next.push(new maplibregl.Marker({element:btn,subpixelPositioning:true}).setLngLat(map.unproject(point)).addTo(map))
  }
  reuse.forEach(m=>m.remove())
  markers=next
}
function frame(items,maxZoom=MAX_MAP_ZOOM){
  const points=items.filter(a=>a.xy)
  if(!map||!points.length)return
  const bounds=new maplibregl.LngLatBounds()
  points.forEach(a=>bounds.extend(a.xy))
  map.fitBounds(bounds,{padding:inset(),maxZoom:Math.min(maxZoom ?? MAX_MAP_ZOOM,MAX_MAP_ZOOM),duration})
}
// A escala nacional los dos ejes quedan fijos. Al acercarse se libera solo
// el recorrido que deja de caber en el encuadre, en coordenadas Mercator.
let home
function limitCamera({center,zoom}){
  if(!home)return {center}
  const ratio=2**(home.zoom-Math.max(zoom,home.zoom))
  // El recorrido inicial es pequeño y se amplía progresivamente al acercarse.
  const margin=36/(512*2**zoom)
  const clamp=(v,min,max,base)=>Math.max(min+(base-min)*ratio-margin,Math.min(max+(base-max)*ratio+margin,v))
  const point=maplibregl.MercatorCoordinate.fromLngLat(center)
  point.x=clamp(point.x,home.sw.x,home.ne.x,home.origin.x)
  point.y=clamp(point.y,home.ne.y,home.sw.y,home.origin.y)
  return {center:point.toLngLat()}
}
function fitScreen(){
  const padding=inset()
  const canvas=map.getCanvas()
  if(canvas.clientWidth<=padding.left+padding.right||canvas.clientHeight<=padding.top+padding.bottom)return
  const camera=map.cameraForBounds(GeoES.bounds,{padding})
  if(!camera)return
  const merc=p=>maplibregl.MercatorCoordinate.fromLngLat(p)
  home={...camera,sw:merc(GeoES.bounds[0]),ne:merc(GeoES.bounds[1]),origin:merc(camera.center)}
  map.setMinZoom(camera.zoom)
}
function national(){
  venueGroup=null
  updateList()
  if(!map)return
  fitScreen()
  if(home)map.easeTo({center:home.center,zoom:home.zoom,duration})
}
let foldMotion
function foldResults(close){
  if(collapsed===close)return
  collapsed=close
  const list=$('#list'),button=$('#collapse')
  const field=$('#searchbar .field')
  const top=field.getBoundingClientRect().top
  document.body.classList.toggle('search-compact',close)
  if(motionAllowed()&&field.animate){
    field.getAnimations().forEach(animation=>animation.cancel())
    const delta=top-field.getBoundingClientRect().top
    field.animate([{transform:'translateY('+delta+'px)'},{transform:'translateY(0)'}],
      {duration:230,easing:'cubic-bezier(.22,.75,.22,1)'})
  }
  button.setAttribute('aria-expanded',String(!close))
  button.setAttribute('aria-label',close?'Expandir búsqueda':'Contraer búsqueda')
  list.inert=close
  list.hidden=false
  if(matchMedia('(prefers-reduced-motion: reduce)').matches||!list.animate){
    foldMotion?.cancel()
    foldMotion=null
    list.hidden=close
    return
  }
  if(foldMotion){
    foldMotion.reverse()
    return
  }
  const height=list.getBoundingClientRect().height
  foldMotion=list.animate([
    {height:height+'px',opacity:1},
    {height:'0px',opacity:0}
  ],{duration:280,easing:'cubic-bezier(.4,0,.2,1)',direction:close?'normal':'reverse',fill:'both'})
  foldMotion.onfinish=()=>{
    list.hidden=collapsed
    foldMotion.cancel()
    foldMotion=null
  }
}
function unfold(){foldResults(false)}
$('#collapse').onclick=()=>foldResults(!collapsed)
function refresh(){
  venueGroup=null
  map?.stop()
  unfold()
  render()
  $('#list').scrollTop=0
}
function selectKind(type){
  if(showing)closeEvent(false)
  const buttons=[...document.querySelectorAll('#filters button')]
  const index=value=>buttons.findIndex(b=>b.dataset.kind===value)
  const previous=[...kinds].at(-1)||''
  const before=new Set(kinds)
  const removing=kinds.has(type)
  if(!type)kinds.clear()
  else if(removing)kinds.delete(type)
  else kinds.add(type)
  const from=index(removing?type:previous)
  const to=index([...kinds].at(-1)||'')
  for(const button of buttons)button.firstElementChild.getAnimations().forEach(a=>a.cancel())
  refresh()
  if(!motionAllowed()||from===to)return
  // El desplazamiento es relativo al ancho de cada botón, incluso mientras aparece Limpiar.
  const source=buttons[from].firstElementChild
  const destination=buttons[to].firstElementChild
  const distance=(from-to)*100
  const transform=x=>'translateX('+x+'%)'
  const options={duration:280,easing:'cubic-bezier(.22,.75,.22,1)'}
  const moving=removing&&to!==0?source:destination
  moving.animate([
    {transform:transform(moving===source?0:distance),opacity:1},
    {transform:transform(moving===source?-distance*.48:distance*.52)+' scaleX(1.13)',opacity:1,offset:.46},
    {transform:transform(moving===source?-distance:0),opacity:1}
  ],options)
  if(!type)buttons.slice(1).forEach((b,i)=>{
    if(i+1!==from&&before.has(b.dataset.kind))b.firstElementChild.animate(
      [{opacity:1},{opacity:0}],{duration:140})
  })
}
function clearFilters(){
  calendar.reset()
  $('#query').value=''
  selectKind('')
}
for(const button of document.querySelectorAll('[data-tab]')){
  button.insertAdjacentHTML('afterbegin',symbol(button.textContent.trim().split(' ')[0]))
  if(button.dataset.tab==='events')button.lastChild.textContent='Agenda'
  button.onclick=()=>{
    if(showing)closeEvent(false)
    tab=button.dataset.tab
    stream='press'
    clearFilters()
  }
}
for(const type of ['','Hackathons','Charlas','Talleres','Conferencias','Meetups','CTF','Competiciones']){
  const button=document.createElement('button')
  button.dataset.kind=type
  button.innerHTML='<span class="selection" aria-hidden="true"></span>'+symbol(type||'Todos')
  button.setAttribute('aria-label',type||'Todos')
  button.dataset.label=type||'Todos'
  button.onclick=()=>selectKind(type)
  $('#filters').append(button)
}
$('#reset').onclick=clearFilters
$('#fit').onclick=()=>{if(showing)closeEvent(false);render();national()}
function explore(){
  if(venueGroup){venueGroup=null;updateList()}
  if(showing)closeEvent(false)
}
const limitNote=$('#zoomLimit')
let limitTimer
function clearLimit(){
  clearTimeout(limitTimer)
  limitNote.textContent=''
  delete limitNote.dataset.side
  delete $('#map').dataset.edge
}
function atLimit(inward){
  return inward?map.getZoom()>=map.getMaxZoom()-.00001:map.getZoom()<=map.getMinZoom()+.00001
}
function indicateLimit(inward){
  if(!map||!atLimit(inward)){
    if(limitNote.textContent)clearLimit()
    return false
  }
  const side=inward?'plus':'minus'
  if(limitNote.dataset.side!==side){
    $('#map').dataset.edge=side
    limitNote.dataset.side=side
    limitNote.textContent=inward?'Zoom máximo':'Vista completa de España'
  }
  clearTimeout(limitTimer)
  limitTimer=setTimeout(clearLimit,520)
  return true
}
function stepZoom(inward){
  if(!map)return
  explore()
  if(!indicateLimit(inward))map.zoomTo(map.getZoom()+(inward?1:-1),{duration})
}
$('#plus').onclick=()=>stepZoom(true)
$('#minus').onclick=()=>stepZoom(false)
$('#query').oninput=()=>{if(showing)closeEvent(false);refresh()}

function offline(){
  clearTimeout(timer)
  $('#credit').innerHTML=localCredit
  markers.forEach(m=>m.remove())
  markers=[]
  map?.remove()
  map=null
  $('section').classList.remove('dark')
  status('Mapa no disponible · Consulta la lista')

  render()
}
function night(base){
  const layers=[{id:'ground',type:'background',paint:{'background-color':'#282828'}}]
  function add(id,src,type,paint,extra={}){
    layers.push({id,source:'openmaptiles','source-layer':src,type,paint,...extra})
  }
  const scale=(a,b,c)=>['interpolate',['exponential',1.55],['zoom'],12,a,16,b,19,c]
  const classes=(...values)=>['in',['get','class'],['literal',values]]
  add('parks','landcover','fill',{'fill-color':'#1c1c1c'})
  add('green','park','fill',{'fill-color':'#191919'})
  add('water','water','fill',{'fill-color':'#050505'})
  add('river','waterway','line',{'line-color':'#050505','line-width':scale(1,4,26)})
  add('blocks','building','fill',{'fill-color':'#484848','fill-outline-color':'#585858'},{minzoom:14})
  const roads=[
    ['paths',['path','track'],15,'#737373',.1,1.4,6],
    ['access',['service','pedestrian'],14,'#939393',.25,3,14],
    ['local',['minor','residential','living_street'],12,'#ccc',.6,6,30],
    ['avenue',['tertiary','secondary'],10,'#eee',1,9,46],
    ['artery',['primary','motorway','trunk'],7,'#fff',1.7,13,60]
  ]
  for(const border of [true,false]){
    for(const [id,types,minzoom,color,a,b,c] of roads){
      if(border&&id==='paths')continue
      const extra=border?2:0
      add(id+(border?'-edge':''),'transportation','line',{
        'line-color':border?'#121212':color,
        'line-width':scale(a+extra*.25,b+extra,c+extra*2)
      },{filter:classes(...types),minzoom,layout:{'line-cap':'round','line-join':'round'}})
    }
  }
  for(const [id,types,minzoom] of roads.slice(1).reverse()){
    add(id+'-label','transportation_name','symbol',{
      'text-color':'#fff','text-halo-color':'#101010','text-halo-width':2
    },{minzoom:Math.max(12,minzoom+2),filter:classes(...types),
      layout:{'symbol-placement':'line','symbol-spacing':450,'text-field':['get','name'],
        'text-font':['Noto Sans Regular'],'text-size':scale(12,14,17),'text-padding':10}})
  }
  add('cities','place','symbol',{'text-color':'#eee','text-halo-color':'#171717','text-halo-width':2},{minzoom:7,filter:classes('city','town'),layout:{'text-field':['get','name'],'text-font':['Noto Sans Regular'],'text-size':13}})
  return {version:8,glyphs:base.glyphs,sources:{openmaptiles:base.sources.openmaptiles},layers}
}

async function start(){
  $('section').classList.add('dark')
  status('Cargando mapa…')
  try{
    const design=night({glyphs:'https://tiles.openfreemap.org/fonts/{fontstack}/{range}.pbf',sources:{openmaptiles:{type:'vector',url:'https://tiles.openfreemap.org/planet'}}})
    const country=await (await fetch('espana.geojson')).json()
    await GeoES.style(design,country)
    const instance=new maplibregl.Map({container:'map',style:design,pixelRatio:Math.min(devicePixelRatio,1.5),center,zoom:5,renderWorldCopies:false,minZoom:3.1,maxZoom:MAX_MAP_ZOOM,dragRotate:false,touchPitch:false,maxPitch:0,
      cooperativeGestures:false,
      transformRequest:GeoES.transformRequest,
      transformCameraUpdate:limitCamera,attributionControl:false})
    map=instance
    fitScreen()
    instance.on('resize',()=>{
      if(map!==instance)return
      const atHome=home&&instance.getZoom()<=home.zoom+.001
      fitScreen()
      if(home&&atHome)instance.jumpTo({center:home.center,zoom:home.zoom})
      else instance.jumpTo({center:instance.getCenter()})
      scheduleSync()
    })
    instance.touchZoomRotate.disableRotation()
    instance.scrollZoom.setZoomRate(1/195)
    instance.scrollZoom.setWheelZoomRate(1/380)
    const plus=$('#plus'),minus=$('#minus')
    let lastSync=0,frameId=0
    function syncCamera(){
      frameId=0
      if(map!==instance)return
      lastSync=performance.now()
      declutter()
      updateList()
      coordinates()
      for(const button of [plus,minus]){
        const limited=String(atLimit(button===plus))
        if(button.getAttribute('data-limit')!==limited)button.setAttribute('data-limit',limited)
      }
      if(limitNote.textContent&&!atLimit(limitNote.dataset.side==='plus'))clearLimit()
    }
    // Agrupar las ráfagas del trackpad. El último fotograma siempre refleja la cámara final.
    function scheduleSync(){
      if(!frameId)frameId=requestAnimationFrame(syncCamera)
    }
    // Las transiciones de la propia ficha y los cambios de tamaño no son gestos.
    instance.on('dragstart',explore)
    instance.on('zoomstart',e=>{if(e.originalEvent)explore()})
    instance.on('movestart',e=>{
      if(e.originalEvent&&e.originalEvent.type!=='resize')explore()
    })
    const canvas=instance.getContainer()
    canvas.addEventListener('wheel',e=>{
      if(!e.deltaY)return
      explore()
      if(indicateLimit(e.deltaY<0)){
        e.preventDefault()
        e.stopPropagation()
      }
    },{passive:false,capture:true})
    canvas.addEventListener('keydown',e=>{
      if(['+','=','-','_'].includes(e.key))indicateLimit(['+','='].includes(e.key))
    })
    canvas.addEventListener('dblclick',e=>indicateLimit(!e.shiftKey))
    let pinch
    const distance=touches=>Math.hypot(touches[0].clientX-touches[1].clientX,touches[0].clientY-touches[1].clientY)
    canvas.addEventListener('touchstart',e=>{pinch=e.touches.length===2?distance(e.touches):null},{passive:true})
    canvas.addEventListener('touchmove',e=>{
      if(e.touches.length!==2||!pinch)return
      const next=distance(e.touches)
      if(Math.abs(next-pinch)<3)return
      explore()
      indicateLimit(next>pinch)
      pinch=next
    },{passive:true})
    instance.on('move',()=>{
      if(performance.now()-lastSync>=80)scheduleSync()
    })
    instance.on('moveend',scheduleSync)
    instance.on('remove',()=>cancelAnimationFrame(frameId))
    $('#credit').innerHTML='<a href="https://openfreemap.org/">OpenFreeMap</a> · <a href="https://openmaptiles.org/">© OpenMapTiles</a> · <a href="https://www.openstreetmap.org/copyright">© OpenStreetMap</a> · <a href="https://dev.events/EU/ES">dev.events</a> · <a href="https://www.geonames.org/">GeoNames</a>'
    if(home)instance.jumpTo({center:home.center,zoom:home.zoom})
    const camera=params.get('camara')?.split(',').map(Number)
    if(camera?.length===3&&camera.every(Number.isFinite)&&Math.abs(camera[0])<25&&camera[1]>25&&camera[1]<50){
      instance.jumpTo({center:camera.slice(0,2),zoom:camera[2]})
    }
    if(showing&&!calendar.active&&!waitingForCover)focusVenue()
    scheduleSync()
    render()
    map.once('load',coordinates)
  }catch(error){console.warn(error);offline()}
}
render()
function externalLink(url,label){
  try{
    const target=new URL(url)
    if(target.protocol!=='https:'||target.username||target.password)return null
    const link=document.createElement('a')
    link.href=target.href
    link.target='_blank'
    link.rel='noopener'
    link.textContent=label
    return link
  }catch{return null}
}
function registrationSection(event){
  const registration=event.registration||{}
  const today=localDay(event)
  const expired=registration.closes&&registration.closes<today
  const status=expired?'closed':registration.opens>today?'upcoming':registration.status
  const labels={upcoming:'Próxima apertura',soldout:'Plazas agotadas',open:'Inscripción abierta',closed:'Inscripciones cerradas',preregistration:'Preinscripción',interest:'Lista de interés'}
  const day=value=>value?dates.format(new Date(value)):''
  const block=document.createElement('div')
  block.className='registration'
  const heading=document.createElement('h3')
  heading.textContent='Inscripciones'
  block.append(heading)
  const details=document.createElement('dl')
  for(const [label,text] of [
    ['Estado',labels[status]],['Apertura',day(registration.opens)||registration.opensLabel||'Sin confirmar'],
    ['Cierre',day(registration.closes)||registration.closesLabel||'Sin confirmar']
  ]){
    if(!text)continue
    const term=document.createElement('dt'),value=document.createElement('dd')
    term.textContent=label
    value.textContent=text
    details.append(term,value)
  }
  block.append(details)
  const link=externalLink(status==='closed'?registration.source:registration.url||registration.source,
    status==='preregistration'?'Preinscribirme ↗':status==='interest'?'Lista de interés ↗':'Consultar inscripción ↗')
  if(link)block.append(link)
  return block
}
function appendPartners(parent,a){
  if(a.sponsors?.length||a.collaborators?.length||a.infrastructureSponsors?.length){
    const block=document.createElement('div')
    block.className='sponsors'
    for(const [label,items] of [['Patrocinadores',a.sponsors],['Infraestructura',a.infrastructureSponsors],['Colaboradores',a.collaborators]]){
      if(!items?.length)continue
      const group=document.createElement('div')
      const head=document.createElement('small')
      head.textContent=label
      const logos=document.createElement('div')
      logos.className='sponsor-logos'
      for(const name of items){
        const chip=document.createElement('span')
        chip.className='sponsor-logo'
        const caption=document.createElement('span')
        caption.textContent=name
        const url=externalLink(a.sponsorLogos?.[name],'')?.href
        if(url){
          const logo=document.createElement('img')
          logo.alt=name
          logo.loading='lazy'
          logo.referrerPolicy='no-referrer'
          logo.addEventListener('error',()=>{logo.remove();caption.hidden=false},{once:true})
          chip.append(logo)
          caption.hidden=true
          logo.src=url
        }
        chip.append(caption)
        logos.append(chip)
      }
      group.append(head,logos)
      block.append(group)
    }
    if(a.sponsorSource?.startsWith('https://')){
      const source=document.createElement('a')
      source.href=a.sponsorSource
      source.target='_blank'
      source.rel='noopener'
      source.textContent='Consultar fuente ↗'
      block.append(source)
    }
    parent.append(block)
  }
}
function setupTicket(a){
  const official=externalLink(a.url,'Ver evento ↗')
  active=a
  vigo=a.id==='hackvigo'
  venue=a.site
  if(vigo)hackVigoCard(ticket)
  else{
    ticket.className='conference'
    ticket.innerHTML=`
      <div id="poster">
        <small>${escapeText(a.type)} / ${escapeText(a.city)}</small>
        <button type="button" id="close" aria-label="Cerrar evento">${symbol('Cerrar')}</button>
        <h2 id="title">${escapeText(a.name)}</h2>
      </div>
      <div id="stub">
        <time><span><strong>${escapeText(a.date)}</strong><small>${escapeText(a.city)}${a.town?' · España':''}${a.modality==='hybrid'?' · Híbrido':''}</small></span></time>
        <hr>
        <h3>Ubicación orientativa</h3>
        <p>El mapa indica la ciudad. Consulta la sede y los horarios en la web del evento.</p>
        <div id="actions"><a target="_blank" rel="noopener">Ver evento ↗</a><button id="save"></button></div>
        <small id="notice" role="status">Fuente · ${escapeText(a.origin||official?.hostname||'Sin enlace verificado')}</small>
      </div>`
  }
  if(a.osixAction&&ActionArt.has(a)){
    ticket.className='conference own-ticket'
    ticket.dataset.art=ActionArt.kind(a)
    $('#poster').replaceChildren($('#close'),ActionArt.poster(a,true))
    $('#stub h3').textContent=a.location?.venue||a.city
    $('#stub p').textContent=a.location?.address||'Municipio y sede por confirmar.'
    $('#stub h3').before(Object.assign(document.createElement('p'),{textContent:ActionArt.description(a)}))
    if(a.location?.point){
      const [x,y]=a.location.point
      $('#stub h3').nextElementSibling.append(' · ',externalLink('https://maps.apple.com/?daddr='+y+','+x,'Cómo llegar ↗'))
    }
  }else{
    delete ticket.dataset.art
    designTicket(ticket,a)
  }
  if(vigo){
    $('#stub time strong').textContent=a.date
    $('#stub time small').textContent=a.start?'Fecha confirmada':'Fecha por confirmar'
    $('#stub time b').textContent=a.start?a.start.slice(-2):'VGO'
    $('#stub time').removeAttribute('datetime')
    if(a.start)$('#stub time').dateTime=a.start
    $('#stub>small').textContent=a.location?.venue||'Vigo · Sede por anunciar'
    $('#actions a').textContent='Ver evento ↗'
    $('#notice').textContent=''
  }
  const placeholder=value=>a.source_id==='dev.events'&&/T00:00:00(?:\.0+)?(?:Z|\+00:00)$/.test(value)
  if(a.start&&a.startAt&&!placeholder(a.startAt)){
    const timeLabel=document.createElement('small')
    const clock=value=>{
      if(!value||placeholder(value))return ''
      if(!/(Z|[+-]\d\d:\d\d)$/.test(value))return value.slice(11,16)
      return new Date(value).toLocaleTimeString('es-ES',{hour:'2-digit',minute:'2-digit',timeZone:zoneFor(a)})
    }
    const zone=zoneFor(a)
    const label=!a.timezone&&!a.town&&!/(Z|[+-]\d\d:\d\d)$/.test(a.startAt)?'Zona horaria sin confirmar':
      zone==='Atlantic/Canary'?'Hora canaria':zone==='Europe/Madrid'?'Hora peninsular':zone
    timeLabel.textContent=[clock(a.startAt),clock(a.endAt)].filter(Boolean).join(' – ')+' · '+label
    $('#stub time span').append(timeLabel)
  }
  if(a.news&&tab==='news'){
    const update=document.createElement('small')
    update.textContent=a.news.labels.join(' · ')+' · Detectado el '+new Date(a.news.at).toLocaleDateString('es-ES')
    $('#actions').before(update)
  }
  if(a.organizer){
    const organizer=document.createElement('p')
    organizer.textContent=[a.kind,'Organiza'].filter(Boolean).join(' · ')+' · '
    if(a.organizationId){
      const link=document.createElement('a')
      link.href='organizaciones/'+encodeURIComponent(a.organizationId)+'/'
      if(embedded)link.target='_top'
      link.textContent=a.organizer+' ↗'
      organizer.append(link,' · ',a.organizerActivityStatus==='confirmed'?'Actividad confirmada':'Actividad sin confirmar')
    }else organizer.append(a.organizer)
    $('#actions').before(organizer)
  }
  if(a.communitySource&&a.communitySource!==a.url){
    const proof=externalLink(a.communitySource,'Ver convocatoria de la comunidad ↗')
    if(proof)$('#actions').before(proof)
  }
  if(a.source_id==='radartech'){
    const credit=document.createElement('small')
    credit.append('Datos adaptados de ',externalLink(a.listingUrl,'RadarTech')||'RadarTech',' · ',
      externalLink('https://eventos.wiki/','eventos.wiki'),' · ',externalLink('https://agenda-tech.h1756.es/','Agenda Tech'),
      ' · ',externalLink('https://creativecommons.org/licenses/by/4.0/','CC BY 4.0'),' · ',
      externalLink('https://github.com/tech-conferences/conference-data/blob/main/LICENSE','confs.tech (MIT)'))
    $('#actions').before(credit)
  }
  if(a.specialPartners?.length){
    const partner=document.createElement('p')
    partner.className='special-partner'
    partner.textContent='Partner especial · '
    if(a.specialPartners.includes('Lovable')){
      const logo=new Image()
      logo.src='propios/lovable.svg'
      logo.alt=''
      partner.append(logo)
    }
    partner.append(a.specialPartners.join(', '))
    $('#actions').before(partner)
  }
  $('#actions').before(registrationSection(a))
  const detail=document.createElement('a')
  detail.href='agenda/eventos/'+encodeURIComponent(a.id)+'/'
  detail.textContent='Ficha completa y fuentes ↗'
  detail.className='full-detail'
  $('#actions').before(detail)
  appendPartners($('#stub'),a)
  if(a.previousEdition){
    const archive=document.createElement('div')
    archive.className='edition'
    const heading=document.createElement('h3')
    const start=new Date(a.previousStart),end=new Date(a.previousEnd)
    heading.textContent='Última edición documentada'
    if(a.previousStart&&a.previousEnd&&start<=end)heading.textContent+=' · '+dates.formatRange(start,end)
    archive.append(heading)
    const place=a.previousEdition.place||{}
    const text=[place.venue,place.address].filter(Boolean).join(' · ')
    if(text)archive.append(Object.assign(document.createElement('p'),{textContent:text}))
    for(const link of [externalLink(place.geo,'Ver ubicación ↗'),externalLink(a.previousEdition.guide,'Guía de la edición ↗')]){
      if(link)archive.append(link)
    }
    appendPartners(archive,a.previousEdition)
    $('#stub').append(archive)
  }
  const primary=$('#actions a')
  primary.className='primary'
  if(official)primary.href=official.href
  else{
    primary.removeAttribute('href')
    primary.hidden=true
  }
  if(a.start)$('#stub time').dateTime=a.start
  $('#actions').insertAdjacentHTML('beforeend','<button id="share">'+symbol('Compartir')+'Compartir</button>')
  const note=$('#notice')
  $('#share').onclick=async()=>{
    const summary=[a.name,a.city,a.date].join(' · ')
    const text=official?summary+' · '+official.href:summary
    try{
      if(navigator.share){await navigator.share({title:a.name,text:summary,url:official?.href});return}
      await navigator.clipboard.writeText(text)
      note.textContent='Copiado al portapapeles'
    }catch(err){
      if(err.name==='AbortError')return
      const field=document.createElement('textarea')
      field.readOnly=true
      field.value=text
      note.replaceChildren('Copia el texto para compartir',field)
      field.select()
    }
  }
  const save=$('#save')
  const sync=favoriteControl(save,a,true)
  save.onclick=()=>{
    note.textContent=toggleSaved(a)
    sync()
  }
  if((a.xy||!calendar.active)&&(a.start||a.expectedMonth)){
    const toggle=document.createElement('button')
    toggle.id='ticketView'
    function label(){toggle.textContent=calendar.active?'Ver en el mapa':'Ver en el calendario'}
    label()
    toggle.onclick=()=>{
      stopScene()
      calendar.forEvent(a)
      if(!a.xy){closeEvent(false);return}
      label()
      render()
      calendar.write(a.id)
      if(!calendar.active)focusVenue()
      else if(previousView)map?.jumpTo(previousView)
    }
    $('#stub time').after(toggle)
  }
  $('#close').onclick=()=>closeEvent()
}
function focusVenue(instant=false){
  ticket.style.removeProperty('--map-space')
  map?.resize()
  if(!map||!active.xy)return
  map.stop()
  const box=map.getContainer().getBoundingClientRect()
  const left=mobile()?20:ticket.offsetLeft+ticket.offsetWidth+24
  const right=box.width-58
  const top=mobile()?8:24
  const bottom=mobile()?ticket.offsetTop-8:box.height-54
  const p=map.project(active.xy)
  const inside=p.x>left+35&&p.x<right-35&&p.y>top+28&&p.y<bottom-32
  const zoom=map.getZoom()
  // En vista de ciudad mantener la escala. Desde España acercar como máximo un nivel.
  const locate=active.osixAction&&(ActionArt.kind(active)!=='impact'||instant)
  const target=locate?Math.max(zoom,12):Math.max(zoom,Math.min(zoom+1,map.getMinZoom()+1.5))
  if(inside&&target===zoom&&!locate)return
  const offset=[(left+right-box.width)/2,(top+bottom-box.height)/2]
  if(mobile()&&home){
    // Junto al límite sur la cámara no siempre puede elevar el marcador.
    // Reservar el espacio que ocupará sin saltar al zoom de calle.
    const south=limitCamera({center:GeoES.bounds[0],zoom:target}).center
    const mercY=point=>maplibregl.MercatorCoordinate.fromLngLat(point).y
    const y=box.height/2+(mercY(active.xy)-mercY(south))*512*2**target
    ticket.style.setProperty('--map-space',Math.max(192,Math.ceil(y)+78)+'px')
  }
  map.easeTo({center:active.xy,zoom:target,offset,duration:instant?0:duration})
}
// Capture the trigger before the map resizes and the directory disappears.
let launchPoint, flight=[]
function stopFlight(){
  stopScene()
  flight.forEach(a=>a.cancel())
  flight=[]
  $('.ticket-pulse')?.remove()
  $('.ticket-return')?.remove()
  $('.directory-fade')?.remove()
}
function fly(el,frames,ms,delay=0,easing='cubic-bezier(.2,.72,.24,1)'){
  const a=el.animate(frames,{duration:ms,delay,easing,fill:'backwards'})
  flight.push(a)
  return a
}
function takeoff(button){
  const r=(button?.querySelector('svg')||button)?.getBoundingClientRect()
  if(r&&!r.width&&button) {const b=button.getBoundingClientRect();return {x:b.left+b.width/2,y:b.top+b.height/2}}
  if(!r||!r.width||r.bottom<0||r.top>innerHeight)return null
  return {x:r.left+r.width/2,y:r.top+r.height/2}
}
function fadeDirectory(){
  if(!motionAllowed()||innerWidth<=800)return
  const list=$('#directory')
  const r=list.getBoundingClientRect()
  const back=list.cloneNode(true)
  back.className='directory-fade'
  back.removeAttribute('id')
  back.inert=true
  back.setAttribute('aria-hidden','true')
  back.style.cssText=`position:fixed;top:${r.top}px;left:${r.left}px;width:${r.width}px;height:${r.height}px;background:white;pointer-events:none;z-index:4`
  document.body.append(back)
  back.scrollTop=list.scrollTop
  fly(back,[{opacity:1,transform:'translateX(0)'},{opacity:0,transform:'translateX(-22px)'}],460).onfinish=()=>back.remove()
}
function reveal(delay=0){
  if(!motionAllowed())return
  if(ticket.classList.contains('own-ticket')){
    const impact=ticket.dataset.art==='impact'
    fly(ticket,[{clipPath:impact?'inset(50% 0 50%)':'inset(0 100% 0 0)'},{clipPath:'inset(0)'}],delay?760:460,delay)
    fly($('#stub'),[{opacity:0,transform:'translateY(16px)'},{opacity:1,transform:'none'}],420,delay+290)
    return
  }
  const r=ticket.getBoundingClientRect()
  const p=launchPoint||{x:r.left+r.width/2,y:r.top+65}
  const dx=p.x-r.left, dy=p.y-r.top
  const pulse=document.createElement('div')
  pulse.className='ticket-pulse'
  pulse.style.left=p.x-23+'px'
  pulse.style.top=p.y-23+'px'
  document.body.append(pulse)
  fly(pulse,[{transform:'scale(.7)',opacity:1},{transform:'scale(3.2)',opacity:0}],440).onfinish=()=>pulse.remove()
  const height=$('#poster').offsetHeight
  const fold=Math.max(0,r.height-height)
  fly(ticket,[
    {transform:`translate(${dx-22}px,${dy-14}px) rotate(-10deg) scale(.115)`,clipPath:`inset(0 0 ${fold}px round 65px)`},
    {offset:.43,transform:`translate(${dx*.37-r.width*.24}px,${dy*.32-75}px) rotate(5deg) scale(.72)`,clipPath:`inset(0 0 ${fold}px round 24px)`},
    {offset:.72,transform:'translate(0,0) rotate(0) scale(1)',clipPath:`inset(0 0 ${fold}px round 0px)`},
    {transform:'translate(0,0) rotate(0) scale(1)',clipPath:'inset(0 0 0px round 0px)'}
  ],780,0,'cubic-bezier(.32,.08,.19,1)')
  fly($('#stub'),[
    {transform:'perspective(850px) rotateX(-86deg)',transformOrigin:'top',opacity:.25},
    {transform:'perspective(850px) rotateX(0deg)',transformOrigin:'top',opacity:1}
  ],430,390)
  if(vigo){
    ticket.querySelectorAll('#title span').forEach((tile,i)=>{
      const side=i%2?1:-1
      fly(tile,[{transform:`translate(${side*36}px,-48px) rotateY(${side*105}deg)`,opacity:0},
        {transform:'translate(0,0) rotateY(0deg)',opacity:1}],375,180+(i%4)*55+Math.floor(i/4)*100)
    })
    fly($('.rande'),[{transform:'translateY(100%)'},{transform:'translateY(0)'}],430,280)
  }else fly($('#title'),[{transform:'translateY(25px) skew(-6deg)',opacity:0},{transform:'translateY(0) skew(-6deg)',opacity:1}],330,200)
  ;['time','#stub h3','#stub p','#actions','#notice'].forEach((selector,i)=>{
    fly($(selector),[{opacity:0,transform:'translateY(12px)'},{opacity:1,transform:'translateY(0)'}],240,490+i*48)
  })
}
function returnTicket(){
  if(!motionAllowed()||!launchPoint)return
  const r=ticket.getBoundingClientRect()
  const ghost=ticket.cloneNode(true)
  ghost.classList.add('ticket-return')
  ghost.inert=true
  ghost.setAttribute('aria-hidden','true')
  ghost.style.cssText=`position:fixed;left:${r.left}px;top:${r.top}px;width:${r.width}px;height:${r.height}px;pointer-events:none;overflow:hidden`
  document.body.append(ghost)
  ghost.scrollTop=ticket.scrollTop
  const {x,y}=launchPoint
  fly(ghost,[
    {transform:'translate(0,0) scale(1)',clipPath:'inset(0 0 0% round 0px)',opacity:1},
    {offset:.38,transform:'translate(0,0) scale(.93)',clipPath:'inset(0 0 65% round 18px)',opacity:1},
    {transform:`translate(${x-r.left-18}px,${y-r.top-12}px) scale(.09)`,clipPath:'inset(0 0 65% round 36px)',opacity:0}
  ],370,0,'cubic-bezier(.5,0,.4,1)').onfinish=()=>ghost.remove()
}

function openEvent(e,a,{featured=false}={}){
  if(showing){
    if(active===a)return
    closeEvent(false)
  }
  stopFlight()
  setupTicket(a)
  origin=e?.currentTarget||$('#list button')
  if(location.protocol.startsWith('http'))calendar.write(a.id)
  launchPoint=takeoff(e?.currentTarget)
  previousView=map&&{center:map.getCenter(),zoom:map.getZoom()}
  fadeDirectory()
  showing=true

  ticket.hidden=false
  document.body.classList.add('show-event')
  ticket.scrollTop=0
  window.scrollTo(0,0)
  $('#close').focus({preventScroll:true})

  const impact=ActionArt.kind(a)==='impact'
  const special=!calendar.active&&a.osixAction&&ActionArt.has(a)&&motionAllowed()&&(!impact||featured)
  const binary=special&&impact
  if(special)eventScene(a)
  if(!binary){
    declutter()
    if(!calendar.active&&(!special||a.xy))focusVenue()
  }
  if(!impact||featured)reveal(binary?impactTiming.reveal:special?1720:0)
}
function closeEvent(restore=true){
  stopFlight()
  if(restore)returnTicket()
  showing=false
  updateFeed()
  if(location.protocol.startsWith('http'))calendar.write()
  ticket.hidden=true
  document.body.classList.remove('show-event')
  if(restore){
    if(!calendar.active){
      map?.resize()
      if(previousView)map?.easeTo({...previousView,duration})
      else national()
    }
    origin?.focus({preventScroll:true})
  }

  const target=origin?.dataset.site
  render()
  if(restore&&tab==='saved'&&!saved.has(active.id))render()
  if(restore)Array.from(document.querySelectorAll('#list button')).find(b=>b.dataset.site===target)?.focus({preventScroll:true})

  declutter()
}
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&showing&&!$('#newsletter').open)closeEvent()})
updateFeed()

// Los carteles de la portada abren la misma ficha que el mapa.
if(embedded)window.addEventListener('message',event=>{
  if(event.origin!==location.origin||event.source!==parent||event.data?.type!=='osix-event')return
  const id=event.data.id
  const entry=agenda.find(item=>item.osixAction&&item.id===id)
  if(entry){
    if(showing)closeEvent(false)
    if(calendar.active)$('#mapView').click()
    openEvent(null,entry,{featured:true})
  }
  else if(!stamp)pendingFeature=id
})
