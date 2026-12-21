'use strict'
const $=id=>document.getElementById(id)
const svg=(tag,attrs,parent)=>{
  const el=document.createElementNS('http://www.w3.org/2000/svg',tag)
  for(const [key,value] of Object.entries(attrs))el.setAttribute(key,value)
  parent.append(el)
  return el
}
const project=([lon,lat])=>lat<31?[40+(lon+18.3)*43,535+(29.6-lat)*55]:[(lon+11.7)*53,38+(44.2-lat)*68]
function activate(el,fn){
  el.setAttribute('role','button')
  el.setAttribute('tabindex','0')
  el.onclick=fn
  el.onkeydown=e=>{if(['Enter',' '].includes(e.key)){e.preventDefault();fn()}}
}
const paths=new Map()
let entries=[],events=new Map(),region='',town='',frame,view=[0,0,1]
const hint=()=>$('hint').textContent=region||'Selecciona una comunidad'
function go(area='',city=''){
  const url=new URL(location.href)
  url.search=''
  if(area)url.searchParams.set('zona',area)
  if(city)url.searchParams.set('municipio',city)
  if(location.protocol.startsWith('http'))history.pushState(null,'',url)
  render()
}
function draw(feature){
  const {name}=feature.properties
  const {type,coordinates}=feature.geometry
  const rings=type==='Polygon'?coordinates:coordinates.flat()
  const d=rings.map(r=>'M'+r.map(p=>project(p).map(n=>n.toFixed(2)).join(',')).join('L')+'Z').join('')
  const path=svg('path',{d,'fill-rule':'evenodd','aria-label':name},$('land'))
  paths.set(name,path)
  activate(path,()=>go(name===region?'':name))
  path.onpointerenter=path.onfocus=()=>{$('hint').textContent=name}
  path.onpointerleave=path.onblur=hint
}
function show(rows){
  const list=$('items')
  list.replaceChildren()
  $('town').hidden=!town
  $('town').textContent=town+' ×'
  $('total').textContent=rows.length+(rows.length===1?' organización':' organizaciones')
  rows.sort((a,b)=>b.eventIds.length-a.eventIds.length||a.name.localeCompare(b.name,'es'))
  for(const [i,row] of rows.entries()){
    const item=document.createElement('article')
    item.style.animationDelay=Math.min(i,7)*42+'ms'
    const meta=document.createElement('span')
    meta.className='meta'
    meta.textContent=row.city+' · '+row.kind
    const a=document.createElement('a')
    try{
      const url=new URL(row.url)
      if(url.protocol==='https:'&&!url.username&&!url.password)a.href=url.href
    }catch{}
    a.textContent=row.name
    a.target='_blank'
    a.rel='noopener'
    item.append(meta,a)
    const next=row.eventIds.map(id=>events.get(id)).find(Boolean)
    if(next){
      const event=document.createElement('a')
      event.className='event'
      event.href='agenda/eventos/'+encodeURIComponent(next.id)+'/'
      const day=next.start?new Date(next.start+'T12:00:00').toLocaleDateString('es-ES',{day:'numeric',month:'short'}):'Por confirmar'
      event.textContent=day+' · '+next.name
      item.append(event)
    }
    list.append(item)
  }
  if(!rows.length)list.textContent='Todavía no hay organizaciones verificadas en esta zona.'
  list.scrollTop=0
}
function marks(rows){
  const [dx,dy,k]=view
  const groups=new Map()
  for(const row of rows){
    const key=region?row.city:row.region
    if(!groups.has(key))groups.set(key,[])
    groups.get(key).push(row)
  }
  const placed=[]
  for(const [name,items] of [...groups].sort((a,b)=>b[1].length-a[1].length)){
    const bounds=paths.get(items[0].region).getBBox()
    let x=bounds.x+bounds.width/2,y=bounds.y+bounds.height/2
    if(region&&items[0].coords)[x,y]=project(items[0].coords)
    x=x*k+dx;y=y*k+dy
    const scale=innerWidth<700?1.32:1
    const origin=[x,y]
    for(let i=0;i<24&&placed.some(([a,b])=>Math.hypot(x-a,y-b)<43*scale);i++){
      x=origin[0]+Math.cos(i*2.4)*(48+i*4)*scale
      y=origin[1]+Math.sin(i*2.4)*(48+i*4)*scale
    }
    placed.push([x,y])
    if(x!==origin[0])svg('line',{x1:origin[0],y1:origin[1],x2:x,y2:y,stroke:'#777'},$('labels'))
    const g=svg('g',{transform:'translate('+x+' '+y+') scale('+scale+')','aria-label':name+' · '+items.length,class:region?'town'+(town===name?' picked':''):''},$('labels'))
    svg('circle',{r:20},g)
    svg('text',{y:-.5},g).textContent=items.length
    if(region&&(groups.size<=3||name===town)&&!placed.slice(0,-1).some(([a,b])=>Math.abs(a-x)<115&&Math.abs(b-y)<70)){
      svg('text',{y:36,class:'name'},g).textContent=name
    }
    g.onpointerenter=g.onfocus=()=>{$('hint').textContent=name+' · '+items.length}
    g.onpointerleave=g.onblur=hint
    activate(g,()=>region?go(region,name===town?'':name):go(name))
  }
}
function render(){
  const url=new URLSearchParams(location.search)
  region=paths.has(url.get('zona'))?url.get('zona'):''
  const rows=entries.filter(row=>!region||row.region===region)
  town=region&&rows.some(r=>r.city===url.get('municipio'))?url.get('municipio'):''
  $('area').value=region
  $('back').hidden=!region
  $('legend').textContent=region?'Municipios de actividad':'Organizaciones por comunidad'
  hint()
  show(rows.filter(r=>!town||r.city===town))
  $('labels').replaceChildren()
  $('mapa').classList.toggle('zoom',!!region)
  for(const [name,path] of paths)path.classList.toggle('active',name===region)
  let target=[0,0,1]
  if(region){
    const b=paths.get(region).getBBox()
    const scale=Math.min(740/b.width,520/b.height)
    target=[440-(b.x+b.width/2)*scale,324-(b.y+b.height/2)*scale,scale]
  }
  cancelAnimationFrame(frame)
  const initial=view,start=performance.now()
  const duration=matchMedia('(prefers-reduced-motion: reduce)').matches||initial.every((n,i)=>n===target[i])?0:680
  function move(now){
    const t=duration?Math.min(1,Math.max(0,(now-start)/duration)):1
    const f=t*t*t*(10+t*(-15+6*t))
    view=initial.map((n,i)=>n+(target[i]-n)*f)
    $('land').setAttribute('transform','translate('+view[0]+' '+view[1]+') scale('+view[2]+')')
    if(t<1)frame=requestAnimationFrame(move)
    else marks(rows)
  }
  move(start)
}
async function load(path){
  const r=await fetch(path,{cache:'no-cache'})
  if(!r.ok)throw Error(path)
  return r.json()
}
async function start(){
  const [map,data,agenda]=await Promise.all(['autonomias.geojson','organizaciones.json','agenda.json'].map(load))
  entries=data.organizations
  events=new Map(agenda.events.map(e=>[e.id,e]))
  map.features.forEach(draw)
  for(const name of [...paths.keys()].sort((a,b)=>a.localeCompare(b,'es')))$('area').add(new Option(name,name))
  $('area').onchange=e=>go(e.target.value)
  $('back').onclick=()=>go()
  $('town').onclick=()=>go(region)
  window.onpopstate=render
  render()
  setInterval(async()=>{
    if(document.hidden)return
    try{
      const [latest,feed]=await Promise.all(['organizaciones.json','agenda.json'].map(load))
      if(feed.updatedAt===agenda.updatedAt&&JSON.stringify(latest.organizations)===JSON.stringify(entries)&&latest.updatedAt===data.updatedAt)return
      agenda.updatedAt=feed.updatedAt
      events=new Map(feed.events.map(e=>[e.id,e]))
      data.updatedAt=latest.updatedAt
      entries=latest.organizations
      render()
    }catch{ /* Conservar la última versión legible. */ }
  },60000)
}
start().catch(()=>{$('total').textContent='No se ha podido cargar el directorio.'})
