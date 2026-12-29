import {camera,landscape,origin,point,smooth,mix,clamp} from './orbita.js'
import {catalog,date,day,marks,norm} from './catalogo.js'
import {lights,drawBeams} from './luces.js'

const $=id=>document.getElementById(id)
const earth=$('earth'),query=$('query'),sheet=$('sheet'),results=$('results')
const ctx=earth.getContext('2d',{alpha:false}), sky=$('sky').getContext('2d')
const reduced=matchMedia('(prefers-reduced-motion: reduce)')
const [paint,data]=await Promise.all([
  landscape(),fetch('../datos.json').then(r=>r.json()).then(catalog),
  document.fonts.load('600 14px Jakarta')
]).catch(error=>{
  $('totals').textContent='No se ha podido cargar el mapa. Recarga la página.'
  throw error
})

const home={...origin,z:0}
const archipelago={...point([-15.6,28.46]),z:1.55}
let today=day(new Date()),dates,when='',words=[],focus=null,selected=null,group=null
let view=home,cam,scene,flight,frame,dirty=true,miniDirty=true,choices=[]
const match=item=>words.every(w=>item.terms.includes(w))
const past=e=>e.start&&(e.end||e.start)<today
const upcoming=e=>e.start&&!past(e)
function active(e) {
  if(!match(e)) return false
  if(!when) return upcoming(e)
  if(when==='?') return !e.start
  return e.start && e.start<=when && (e.end||e.start)>=when
}
const count=(n,one,many)=>n.toLocaleString('es-ES')+' '+(n===1?one:many)
const orgCount=n=>count(n,'organización','organizaciones')
const eventCount=n=>count(n,'evento','eventos')
const locationOf=e=>e.modality==='online'?'En línea':e.city||e.cities?.join(' · ')||'Sin municipio'
function period(e) {
  let text=date(e.start)
  if(e.end&&e.end!==e.start&&e.start) text+=' – '+date(e.end)
  if(e.startAt&&e.timezone&&e.start) {
    try {
      text+=' · '+new Date(e.startAt).toLocaleTimeString('es',{timeZone:e.timezone,hour:'2-digit',minute:'2-digit',timeZoneName:'short'})
    } catch { /* Se conserva la fecha si la zona no está disponible. */ }
  }
  return (past(e)?'Pasado · ':'')+text
}
const description=item=>item.isEvent?[period(item),locationOf(item)]:
  [item.university||item.kind,locationOf(item)]
const titleOf=item=>(item.isEvent?(item.eventState==='confirmed'?'':'○ '):marks(item))+item.name
const combined=parts=>parts.filter(Boolean).join(' · ')

function el(tag,text,parent,cls) {
  const node=document.createElement(tag)
  node.textContent=text
  if(cls) node.className=cls
  parent.append(node)
  return node
}
function row(parent,text,sub,action) {
  const b=el('button','',parent,'entry')
  el('b',text,b)
  if(sub) el('small',sub,b)
  b.onclick=action
  return b
}
function timeline() {
  // Cada paso es un día con actividad. También incluimos los días intermedios
  // de los encuentros de varios días y una posición para fechas pendientes.
  const days=new Set()
  for(const e of data.events) {
    if(!e.start) continue
    const d=new Date(e.start+'T12:00:00')
    for(let i=0;i<366&&day(d)<=(e.end||e.start);i++) {
      days.add(day(d))
      d.setDate(d.getDate()+1)
    }
  }
  dates=['',...[...days].sort()]
  if(data.events.some(e=>!e.start)) dates.push('?')
  if(!dates.includes(when)) when=''
  $('time').max=dates.length-1
  $('time').disabled=dates.length<2
  $('ticks').replaceChildren()
  for(const [i,s] of dates.entries()){
    const tick=el('i','',$('ticks'))
    tick.classList.toggle('big',!i||s.slice(0,7)!==dates[i-1].slice(0,7))
    tick.classList.toggle('past',!!s&&s<today)
  }
  $('months').replaceChildren()
  const labels=[...days].sort()
  el('span','Próximos',$('months'))
  if(labels.length) {
    const endpoint=s=>new Date(s+'T12:00:00').toLocaleDateString('es',{month:'short',year:'2-digit'})
    el('span',endpoint(labels[0])+' — '+endpoint(labels.at(-1)),$('months'))
  }
  if(dates.at(-1)==='?') el('span','Sin fecha',$('months'))
}
function update() {
  const items=(focus?.orgs||data.orgs).filter(match)
  const events=data.events.filter(active)
  const remote=events.filter(e=>!e.locations.length)
  $('title').textContent=focus?.name||'España'
  $('title').classList.toggle('long',$('title').textContent.length>14)
  $('totals').textContent=combined([orgCount(items.length),eventCount((focus?.events||data.events).filter(match).length)])
  $('region').setAttribute('aria-label','Explorar '+$('title').textContent)
  $('time').value=dates.indexOf(when)
  const label=!when?'Próximos':when==='?'?'Sin fecha':(when<today?'Pasado · ':when===today?'Hoy · ':'')+date(when)
  $('time').setAttribute('aria-valuetext',label)
  $('dates').textContent=(when?label+' · '+eventCount(events.length):count(events.length,'próximo evento','próximos eventos'))+' ↗'
  $('reset').hidden=!when
  $('remote').textContent=remote.length+' sin ubicación ↗'
  $('remote').hidden=!remote.length
  miniDirty=true
  invalidate()
}
function hash() {
  const p=new URLSearchParams()
  if(query.value) p.set('q',query.value)
  if(when) p.set('fecha',when)
  if(focus) p.set('ciudad',focus.name)
  if(group) p.set('universidad',group.name)
  if(selected) p.set('ficha',selected.id)
  const value=p.size?'#'+p:''
  if(location.hash!==value) history.replaceState(null,'',location.pathname+location.search+value)
}

const islandTerrain=document.createElement('canvas')
function miniMap() {
  const c=$('islands').querySelector('canvas').getContext('2d')
  const w=180,h=77
  const mini=camera({...archipelago,z:1.48},w,h)
  c.setTransform(2,0,0,2,0,0)
  if(islandTerrain.width!==360) {
    islandTerrain.width=360
    islandTerrain.height=154
    const base=islandTerrain.getContext('2d')
    base.scale(2,2)
    paint(base,mini,false)
  }
  c.drawImage(islandTerrain,0,0,w,h)
  const {beams}=lights(c,mini,data.cities,match,active,null,[],true)
  drawBeams(c,beams,0)
  miniDirty=false
}
function invalidate() {
  dirty=true
  if(!frame) frame=requestAnimationFrame(render)
}
function render(time) {
  frame=0
  if(flight) {
    const t=reduced.matches?1:clamp((time-flight.start)/flight.duration)
    const {from,to,peak}=flight
    const interactive=flight.duration===240
    const easing=interactive?1-(1-t)**3:smooth(0,1,t)
    const z=peak==null?mix(from.z,to.z,easing):
      t<.49?mix(from.z,peak,smooth(0,.49,t)):mix(peak,to.z,smooth(.51,1,t))
    const travel=interactive?easing:peak!=null?smooth(.32,.68,t):to.z>from.z?smooth(0,.55,t):smooth(.45,1,t)
    view={x:mix(from.x,to.x,travel),y:mix(from.y,to.y,travel),z,
      roll:peak==null?0:.095*Math.sin(2*Math.PI*t)*Math.sign(to.x-from.x)}
    if(t===1) { view=to;flight=null }
    dirty=true
  }
  const w=innerWidth,h=innerHeight
  if(dirty) {
    sky.clearRect(0,0,w,h)
    const ratio=Math.min(devicePixelRatio,flight||dragging?Math.min(1,Math.sqrt(645000/(w*h))):2)
    for(const c of [ctx,sky]){
      if(c.canvas.width!==Math.round(w*ratio)||c.canvas.height!==Math.round(h*ratio)){
        c.canvas.width=Math.round(w*ratio)
        c.canvas.height=Math.round(h*ratio)
        c.scale(ratio,ratio)
      }
    }
    cam=camera(view,w,h)
    $('islands').hidden=view.z>.78||!data.cities.some(c=>c.islands)
    if(miniDirty&&!$('islands').hidden) miniMap()
    $('minus').disabled=view.z===0
    $('plus').disabled=view.z>=10.8
    const obstacles=['area','islands','controls','agenda','finder'].map(id=>$(id).getBoundingClientRect())
      .map(r=>({l:r.left,t:r.top,r:r.right,b:r.bottom}))
    paint(ctx,cam,!!flight||dragging)
    const visibleCity=flight?.peak!=null && view.z>=6 ? nearestCity(cam.cx,cam.cy) : focus
    scene=lights(ctx,cam,data.cities,match,active,visibleCity,obstacles)
    dirty=false
  } else {
    for(const b of scene.beams) {
      const r=b.w+Math.abs(b.skew*b.h)
      sky.clearRect(b.x-r,b.y-b.h-3,2*r,b.h+b.w)
    }
  }
  drawBeams(sky,scene.beams,reduced.matches?0:time)
  if(flight||(!reduced.matches&&scene.beams.length)) frame=requestAnimationFrame(render)
}
function fly(to,duration=1150,route=false) {
  const distance=Math.hypot(view.x-to.x,view.y-to.y)
  const peak=route&&distance>7&&view.z>2.8&&to.z>2.8?
    Math.min(view.z-1,to.z-1,Math.max(-1.1,Math.log2(560/distance))):null
  flight={from:view,to,start:performance.now()-(duration===240?25:0),duration:peak==null?duration:2200,peak}
  $('hint').hidden=true
  invalidate()
}
function closeSearch() {
  results.hidden=true
  query.setAttribute('aria-expanded','false')
  query.blur()
}
function dismiss() {
  selected=null
  sheet.close()
  closeSearch()
  $('hint').hidden=true
}
function overview(clear=false) {
  dismiss()
  focus=group=null
  if(clear) {words=[];query.value='';when=''}
  fly(home)
  update()
  hash()
}
function visit(city,district=null,instant=false) {
  dismiss()
  focus=city
  group=district
  const {x,y}=district||city
  const to={x,y,z:district?9.12:7.13}
  if(instant) {view=to;flight=null}
  else fly(to,1450,true)
  update()
  hash()
}
function dialog(title,kicker) {
  closeSearch()
  const content=$('content')
  content.replaceChildren()
  el('div',kicker,content,'eyebrow')
  const h=el('h2',title,content)
  h.id='heading'
  sheet.showModal()
  sheet.scrollTop=0
  return content
}
function itemRow(parent,item,city) {
  return row(parent,titleOf(item),combined(description(item)),()=>show(item,city))
}
function show(item,city,instant=false) {
  const target=item.locations.includes(city)?city:item.locations[0]
  if(item.isEvent&&!active(item)) when=item.start||'?'
  if(!match(item)) {query.value='';words=[]}
  if(target) {
    visit(target,null,instant)
    if(!item.isEvent) {
      const lamp=target.lamps.find(l=>l.item===item)
      const to={x:lamp.x,y:lamp.y,z:9.66}
      if(instant) view=to
      else fly(to,1550,true)
    }
  } else overview()
  selected=item
  const content=dialog(item.name,item.kind||item.type||'Evento')
  const para=(...parts)=>el('p',combined(parts),content)
  if(item.isEvent) {
    para(period(item))
    para(item.venue,locationOf(item),item.region)
    para(item.organizer||'Organizador desconocido',item.eventState==='confirmed'?'Evento confirmado':'○ Evento sin confirmar')
  } else {
    para(item.university,item.network)
    para(locationOf(item),item.region,item.cityBasis==='university'?'≈ Ciudad aproximada por universidad':'')
    para(item.activity==='confirmed'?'Actividad confirmada':'○ Actividad sin confirmar',
      item.lastActivityAt?'Última actividad el '+date(item.lastActivityAt):'')
  }
  if(/^https?:\/\//i.test(item.url)) {
    const link=el('a','Abrir fuente ↗',content)
    link.href=item.url
    link.target='_blank'
    link.rel='noopener noreferrer'
  }
  for(const c of item.locations) row(content,'Volar a '+c.name+' ↗','',()=>visit(c))
  if(item.isEvent) {
    const org=data.orgs.find(o=>o.id===item.organizationId)
    if(org) itemRow(content,org,target)
  } else for(const e of data.events.filter(e=>e.organizationId===item.id)) itemRow(content,e,target)
  update()
  hash()
}
function list(title,items) {
  const content=dialog(title,items.length+' resultados')
  if(!items.length) el('p','Sin resultados para esta selección.',content)
  for(const item of items) itemRow(content,item,focus)
}
function guide() {
  const content=dialog('España de noche','OSIX Action')
  for(const text of [
    'Cada luz representa una organización estudiantil o comunidad. Cada foco corresponde a un evento de la agenda nacional.',
    'Las luces se agrupan por municipio y universidad. Su posición dentro del grupo es ilustrativa. Una organización con dos campus figura en ambos y cuenta una vez en el total nacional.',
    '≈ Ciudad aproximada por universidad.  ○ Actividad o evento sin confirmar.',
    'Pulsa una ciudad, baja con la rueda o usa el gesto de pinza. Arrastra para moverte. El título abre el catálogo de la zona. La línea temporal recorre días con eventos.',
    'Teclado · / para buscar, flechas para moverte, + y − para el zoom, Escape para volver.',
    'Relieve sombreado a partir de Terrain Tiles de Mapzen. SRTM y GMTED2010, cortesía del U.S. Geological Survey. ETOPO1, NOAA/NESDIS/NCEI. Curvatura exagerada y nubes simuladas.'
  ]) el('p',text,content)
  const lost=data.orgs.filter(o=>!o.locations.length)
  row(content,'Sin municipio',orgCount(lost.length),()=>list('Sin municipio',lost))
  row(content,'En línea o sin municipio','Todos los eventos sin ubicación',()=>list('Sin ubicación',data.events.filter(e=>!e.locations.length)))
}
function search() {
  const q=norm(query.value)
  words=q.split(/\s+/).filter(Boolean)
  const cities=data.cities.filter(match).sort((a,b)=>Number(b.terms===q)-Number(a.terms===q))
  const items=data.all.filter(match).sort((a,b)=>Number(norm(b.name)===q)-Number(norm(a.name)===q))
  results.replaceChildren()
  results.hidden=false
  query.setAttribute('aria-expanded','true')
  el('p',combined([orgCount(items.filter(i=>!i.isEvent).length),eventCount(items.filter(i=>i.isEvent).length)]),results)
  choices=[]
  const rows=[
    ...cities.map(c=>()=>row(results,c.name,combined([orgCount(c.orgs.length),eventCount(c.events.length)]),()=>{
      // Elegir una ciudad termina la búsqueda y recupera las luces durante el vuelo.
      query.value=''
      words=[]
      visit(c)
    })),
    ...items.map(item=>()=>itemRow(results,item,focus))
  ]
  function more() {
    for(const create of rows.splice(0,32)) choices.push(create())
    if(rows.length) {
      const button=row(results,'Ver más','',()=>{
        button.remove()
        const idx=choices.length
        more()
        choices[idx]?.focus()
      })
    }
  }
  if(!q) {
    choices.push(row(results,'Todas las organizaciones',orgCount(data.orgs.length),()=>list('Organizaciones',data.orgs)))
    choices.push(row(results,'Agenda completa',eventCount(data.events.length),()=>list('Eventos',data.events)))
  }
  more()
  results.scrollTop=0
  update()
  hash()
}
query.onfocus=search
query.oninput=()=>{
  if(!focus&&view.z>0) fly(home,590)
  search()
}
$('finder').onkeydown=e=>{
  const idx=choices.indexOf(document.activeElement)
  if(e.key==='Enter'&&e.target===query) {e.preventDefault();choices[0]?.click()}
  if(e.key==='ArrowDown'||e.key==='ArrowUp'){
    e.preventDefault()
    const next=idx+(e.key==='ArrowDown'?1:-1)
    if(next<0) query.focus()
    else choices[next]?.focus()
  }
}
$('finder').onfocusout=e=>{if(!$('finder').contains(e.relatedTarget)) closeSearch()}
$('clear').onclick=()=>{query.value='';words=[];closeSearch();update();hash()}
$('home').onclick=()=>overview(true)
$('fit').onclick=()=>overview()
$('region').onclick=()=>list(focus?.name||'España',[...(focus?.events||data.events),...(focus?.orgs||data.orgs)].filter(match))
$('islands').onclick=()=>{dismiss();group=focus=null;fly(archipelago,1350);update();hash()}
$('help').onclick=guide
$('dates').onclick=()=>list('Agenda nacional',data.events.filter(active))
$('remote').onclick=()=>list('Sin ubicación',data.events.filter(e=>active(e)&&!e.locations.length))
$('time').oninput=e=>{when=dates[e.target.value];update();hash()}
$('reset').onclick=()=>{when='';update();hash()}
$('close').onclick=()=>sheet.close()
sheet.onclick=e=>{
  const box=sheet.getBoundingClientRect()
  if(e.target===sheet&&(e.clientX<box.left||e.clientX>box.right||e.clientY<box.top||e.clientY>box.bottom)) sheet.close()
}
sheet.onclose=()=>{if(!sheet.open){selected=null;hash()}}


function pick(x,y) {
  let nearest=null,best=Infinity
  if(cam.view.z<1.6) {
    // Prioriza la mancha luminosa principal entre centros muy próximos.
    for(const hit of scene.hits) if(hit.entry.orgs && !hit.box &&
      Math.hypot(x-hit.x,y-hit.y)<Math.min(hit.r,5+Math.sqrt(hit.entry.orgs.length)*.62)) return hit.entry
  }
  for(const hit of scene.hits) {
    if(hit.box) {
      const {l,t,r,b}=hit.box
      if(x>=l&&x<=r&&y>=t&&y<=b) return hit.entry
    } else if(hit.h) {
      const height=hit.y-y
      if(height<10||height>hit.h*.88) continue
      const d=Math.abs(x-hit.x+hit.skew*height)
      if(d<9&&d+7<best) {nearest=hit.entry;best=d+7}
    } else {
      const d=Math.hypot(x-hit.x,y-hit.y)
      if(d<hit.r&&d<best) {nearest=hit.entry;best=d}
    }
  }
  return nearest
}
function activate(entry) {
  if(entry.item) show(entry.item,entry.city||entry.g.city)
  else if(entry.items) visit(entry.city,entry)
  else visit(entry)
}
function tooltip(e) {
  const hint=$('hint'),{clientX:x,clientY:y}=e
  const obj=pick(x,y)
  earth.style.cursor=obj?'pointer':'grab'
  hint.hidden=!obj
  if(!obj) return
  hint.textContent=obj.item?combined([titleOf(obj.item),obj.item.isEvent?period(obj.item):obj.g.name]):
    combined([obj.name,orgCount((obj.orgs||obj.items).filter(match).length),obj.events?eventCount(obj.events.filter(active).length):''])
  hint.style.left=clamp(x+14,6,innerWidth-hint.offsetWidth-6)+'px'
  hint.style.top=(y<110?y+20:y-hint.offsetHeight-12)+'px'
}
function nearestCity(x,y) {
  let best=Infinity,city
  for(const c of data.cities) {
    if(!c.orgs.some(match)&&!c.events.some(active)) continue
    const p=cam.project(c)
    if(!p) continue
    const d=Math.hypot(x-p.x,y-p.y)
    if(d<best){city=c;best=d}
  }
  return city
}
function anchored(base,z,x,y,tx=x,ty=y) {
  const from=camera(base,innerWidth,innerHeight).unproject(x,y)
  const to=camera({...base,z},innerWidth,innerHeight).unproject(tx,ty)
  return {x:clamp(base.x+(from&&to?from.x-to.x:0),origin.x-1440,origin.x+730),
    y:clamp(base.y+(from&&to?from.y-to.y:0),origin.y-1350,origin.y+500),z}
}
function move(base,z,x,y,tx=x,ty=y,instant=false,anchor=null) {
  if(!cam) return
  const level=clamp(z,0,10.8)
  const target=anchored(base,level,x,y,tx,ty)
  if(anchor&&level>base.z&&level<=7.5) {
    const k=clamp(level/4,.22,1)
    target.x=mix(target.x,anchor.x,k)
    target.y=mix(target.y,anchor.y,k)
  }
  if(level<5.7) focus=group=null
  if(level<8) group=null
  if(level>=5.7&&!focus) {
    focus=anchor||nearestCity(x,y)
    if(focus){target.x=focus.x;target.y=focus.y}
  }
  if(focus) {
    const radius=3.6+2**(7-level)
    target.x=clamp(target.x,focus.x-radius,focus.x+radius)
    target.y=clamp(target.y,focus.y-radius,focus.y+radius)
  }
  if(level===0&&base.z>0) Object.assign(target,home)
  if(instant) {flight=null;view=target}
  else fly(target,240)
  if((focus?.name||'España')!==$('title').textContent) update()
  else invalidate()
  hash()
}
let lastZoom=0,anchor
function zoom(delta,x=cam.cx,y=cam.cy) {
  const base=flight?.duration===240?flight.to:view
  const now=performance.now()
  if(delta<=0||base.z>=7||focus) anchor=null
  else if(now-lastZoom>420||!anchor) {
    const hit=pick(x,y)
    anchor=hit?.orgs?hit:hit?.city
    if(!anchor&&base.z<3) {
      // Un único municipio conserva el foco durante toda la ráfaga de rueda.
      anchor=data.cities.find(c=>{
        const pt=cam.project(c)
        return pt && Math.hypot(pt.x-x,pt.y-y)<Math.min(24,7+Math.sqrt(c.orgs.length)) &&
          (c.orgs.some(match)||c.events.some(active))
      })
    }
  }
  lastZoom=now
  move(base,base.z+delta,x,y,x,y,false,anchor)
}
$('plus').onclick=()=>zoom(1.15)
$('minus').onclick=()=>zoom(-1.15)
earth.addEventListener('wheel',e=>{
  e.preventDefault()
  closeSearch()
  // Bajar con la rueda es caer hacia la ciudad; la pinza (ctrlKey) conserva su sentido.
  const speed=e.ctrlKey?-.025:e.deltaMode?.25:.006
  zoom(clamp(e.deltaY*speed,-1.35,1.35),e.clientX,e.clientY)
},{passive:false})

let dragging=false,start,moved=false
const pointers=new Map()
function gesture() {
  const [a,b=a]=pointers.values()
  return {x:(a.clientX+b.clientX)/2,y:(a.clientY+b.clientY)/2,
    span:Math.max(1,Math.hypot(a.clientX-b.clientX,a.clientY-b.clientY)),base:view}
}
earth.onpointerdown=e=>{
  if(e.button!==0) return
  closeSearch()
  earth.setPointerCapture(e.pointerId)
  pointers.set(e.pointerId,e)
  start=gesture()
  moved=pointers.size>1
  $('hint').hidden=true
}
earth.onpointermove=e=>{
  if(!scene) return
  if(!pointers.has(e.pointerId)) {
    if(!flight&&e.pointerType==='mouse') tooltip(e)
    return
  }
  pointers.set(e.pointerId,e)
  const {x,y,span}=gesture()
  if(!moved&&Math.hypot(x-start.x,y-start.y)<5) return
  dragging=moved=true
  move(start.base,start.base.z+Math.log2(span/start.span),start.x,start.y,x,y,true)
}
earth.onpointerleave=()=>{$('hint').hidden=true}
earth.onpointerup=earth.onpointercancel=e=>{
  pointers.delete(e.pointerId)
  if(pointers.size){start=gesture();return}
  dragging=false
  if(!moved&&e.type==='pointerup'&&scene) {
    const entry=pick(e.clientX,e.clientY)
    if(entry) activate(entry)
  }
  invalidate()
}
window.onkeydown=e=>{
  if(sheet.open) return
  if(e.key==='Escape'){
    if(!results.hidden) closeSearch()
    else if(query.value) $('clear').click()
    else if(group) visit(focus)
    else overview()
    return
  }
  if(e.target===query||!cam||e.metaKey||e.ctrlKey||e.altKey) return
  if(e.key==='/'){e.preventDefault();query.focus();return}
  if(e.target===$('time')||results.contains(e.target)) return
  if(['+','=','-'].includes(e.key)) zoom(e.key==='-'?-1:1)
  const delta={ArrowLeft:[90,0],ArrowRight:[-90,0],ArrowDown:[0,-90],ArrowUp:[0,90]}[e.key]
  if(delta) {
    e.preventDefault()
    move(view,view.z,cam.cx,cam.cy,cam.cx+delta[0],cam.cy+delta[1])
  }
}
function restore() {
  const params=new URLSearchParams(location.hash.slice(1))
  dismiss()
  when=params.get('fecha')||''
  query.value=params.get('q')||''
  words=norm(query.value).split(/\s+/).filter(Boolean)
  timeline()
  const city=data.places.get(params.get('ciudad'))
  const item=data.all.find(i=>i.id===params.get('ficha'))
  const district=city?.groups.find(g=>g.name===params.get('universidad'))
  view=home
  focus=group=flight=null
  if(item) show(item,city,true)
  else if(city) visit(city,district,true)
  else update()
}
window.onhashchange=restore
window.onresize=()=>{miniDirty=true;invalidate()}
reduced.onchange=invalidate
function checkDay() {
  const now=day(new Date())
  if(today!==now){today=now;timeline();update()}
}
document.addEventListener('visibilitychange',checkDay)
setInterval(checkDay,60000)
restore()
