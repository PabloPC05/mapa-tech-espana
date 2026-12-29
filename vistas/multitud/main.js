import {person} from './people.js'
import {catalogue, shortName, activity, locationText} from './catalogue.js'
import {controls, add, link, back, render} from './ui.js'
import {random, country, circles, gathering, theatre} from './formations.js'
const $=s=>document.querySelector(s)
const canvas=$('canvas'), ctx=canvas.getContext('2d',{alpha:false})
const reduced=matchMedia('(prefers-reduced-motion: reduce)')
const clamp=(x,a,b)=>Math.max(a,Math.min(x,b))
const mix=(a,b,t)=>a+(b-a)*t
const ease=t=>t*t*(3-2*t)
const number=n=>n.toLocaleString('de-DE')
const orgCount=n=>number(n)+(n===1?' organización':' organizaciones')
const get=url=>fetch(url).then(r=>{if(!r.ok) throw Error(r.status);return r.json()})
const [data,geo]=await Promise.all([
  get('../datos.json'),get('../../espana.geojson'),document.fonts.load('800 14px Jakarta')
]).catch(error=>{
  $('#count').textContent='No se pudo cargar el catálogo. Vuelve a intentarlo.'
  throw error
})
const people=data.organizations.map((org,i)=>{
  const towns=org.cities?.length ? org.cities : [org.city]
  return {org,towns,coords:data.places[towns[0]],id:i+1,seed:random(i+562),ox:0,oy:0}
})
const {cities,events,read}=catalogue(data,people)
const rings=geo.geometry.coordinates.map(r=>r[0])
const camera={x:0,y:0,z:1}
let w,h,dpr,scene,view,flags=[],start,duration,raf=0,hover=null
const cursor={x:-1000,y:-1000}
const depth=people.slice()
const banner=$('#banner')
let lastTop, cachedCountry
function layout() {
  if(view.mode==='pais') {
    if(!cachedCountry || cachedCountry.w!==w || cachedCountry.h!==h) {
      const field=country(people,rings,data.places,cities,w,h)
      const positions=people.map(({tx,ty,th,facing})=>({tx,ty,th,facing}))
      cachedCountry={w,h,field,positions}
    } else people.forEach((p,i)=>Object.assign(p,cachedCountry.positions[i]))
    return {...cachedCountry.field}
  }
  if(view.ev) return theatre(people,view.lead,w,h,events.indexOf(view.ev))
  if(['ciudad','provincia','sin'].includes(view.mode) && view.list.length)
    return circles(people,view.list,w,h)
  return gathering(people,view.list,w,h)
}

function focus() {
  const lead=view.lead
  camera.to={x:0,y:0,z:1}
  if(!lead&&!view.ev)return
  const height=banner.offsetHeight
  scene.bannerWidth=banner.offsetWidth
  scene.bannerHeight=height
  const size=Math.max(50,Math.min(w*.36,h*.33,h-height-40))
  const y=(h+height+size)*.5
  scene.bannerY=Math.max(0,y-size-height-10)
  banner.style.top=scene.bannerY+'px'
  banner.style.opacity=0
  if(!lead) {
    scene.bannerY=Math.max(0,(h-height)/2)
    banner.style.top=scene.bannerY+'px'
  } else if(view.ev) {
    lead.ty=y
    lead.th=size/(.88+.23*lead.seed)
  } else {
    const z=size/(lead.th*(.88+.23*lead.seed))
    camera.to={x:w*.5-z*lead.tx,y:y-z*lead.ty,z}
  }
}
function setup(intro=false) {
  w=canvas.clientWidth; h=canvas.clientHeight
  dpr=Math.min(devicePixelRatio,2)
  canvas.width=Math.round(w*dpr)
  canvas.height=Math.round(h*dpr)
  scene=layout()
  scene.members=new Set(view.list)
  focus()
  const top=canvas.getBoundingClientRect().top
  const shift=((lastTop??top)-top)/camera.z
  lastTop=top
  makeFlags()
  duration=0
  for(const p of people) {
    p.fx=p.x; p.fy=p.y+shift; p.fh=p.height
    const a=2*Math.PI*random(p.id+356)
    if(intro || p.x==null) {
      const r=(.51+.10*random(p.id+76))/Math.max(Math.abs(Math.cos(a)),Math.abs(Math.sin(a)))
      p.fx=w*(.5+r*Math.cos(a)); p.fy=h*(.5+r*Math.sin(a)); p.fh=p.th*1.52
    }
    const distance=Math.hypot(p.tx-p.fx,p.ty-p.fy)
    p.delay=120*p.seed+60*random(p.id+863)
    p.ms=(intro?1060:800)+Math.min(700,distance*.57)+p.seed*260
    p.cycles=clamp(distance/(Math.max(1,p.th)*3.25),2.5,6.5)
    p.arc=(random(p.id+24)-.5)*Math.min(distance*.59,350)
    duration=Math.max(duration,p.delay+p.ms)
    p.ox=p.oy=0
  }
  camera.from={x:camera.x,y:camera.y,z:camera.z}
  if(view.lead&&!view.ev) {
    duration=920
    for(const p of people) {p.ms=760; p.delay=0}
  }
  if(view.paging) {
    duration=600
    for(const p of people) {p.ms=450; p.delay*=.6}
  }
  if(intro) camera.from={x:w*.24,y:-h*1.03,z:3.1}
  start=performance.now()
  cursor.x=cursor.y=-1000
  hideHint()
  request()
}
function navigate(intro=false) {
  const previous=view
  view=read(new URLSearchParams(location.hash.slice(1)))
  view.paging=Boolean(previous?.ev && view.ev || previous?.lead && view.lead && !previous?.ev && !view.ev)
  render(view,events,orgCount(view.list.length))
  setup(intro&&!view.lead&&!view.ev)
}
function makeFlags() {
  $('#flags').replaceChildren()
  flags=scene.flags.map(f=>{
    const button=document.createElement('button')
    button.className='flag'
    button.textContent=f.mode==='grupo'?shortName(f.name):f.name
    button.title=f.name
    const count=document.createElement('span')
    count.textContent=number(f.count)
    button.append(count)
    button.setAttribute('aria-label',f.name+', '+orgCount(f.count))
    button.onclick=()=>f.mode==='grupo'?add(f.mode,f.name):link({[f.mode]:f.name})
    $('#flags').append(button)
    return {...f,button}
  }).map(f=>({...f,bw:f.button.offsetWidth,bh:f.button.offsetHeight}))
}
function drawFlags(t) {
  const used=[]
  const small=w<700
  for(const f of flags) {
    const x=f.x*camera.z+camera.x,y=f.y*camera.z+camera.y
    const l=clamp(x,6,w-f.bw-6), top=y-f.bh-(small?14:27)
    const gap=view.mode==='pais'?(small?13:44):4
    const hide=camera.z>4 || t<.69 || top<0 || y>h || x<0 || x>w ||
      used.some(b=>l<b.r+gap&&l+f.bw>b.l-gap&&top<b.b+gap*.6&&y>b.t-gap*.6) ||
      used.length>(small?4:8)*camera.z && view.mode==='pais'
    if(f.button.hidden!==hide) f.button.hidden=hide
    if(hide) continue
    used.push({l,r:l+f.bw,b:y,t:top})
    f.button.style.transform='translate('+l+'px,'+top+'px)'
    f.button.style.opacity=clamp((t-.69)*6,0,1)
  }
}
function drawGround(t) {
  if(!scene.inset) return
  const {x,y,w:width,h:height}=scene.inset
  ctx.save()
  ctx.translate(camera.x,camera.y)
  ctx.scale(camera.z,camera.z)
  ctx.globalAlpha=clamp((t-.5)*3,0,1)
  ctx.strokeStyle='#aaa'; ctx.lineWidth=1/camera.z
  ctx.beginPath()
  for(const path of scene.lines) {
    ctx.moveTo(...path[0])
    for(const pt of path)ctx.lineTo(...pt)
  }
  ctx.stroke()
  ctx.strokeRect(x,y,width,height)
  ctx.fillStyle='#333'
  ctx.font=(12/camera.z)+'px monospace'
  ctx.fillText('CANARIAS',x+5/camera.z,y+15/camera.z)
  ctx.restore()
}
function request(){if(!raf)raf=requestAnimationFrame(frame)}
function frame(now) {
  raf=0
  const elapsed=reduced.matches?duration+1:Math.max(0,now-start)
  const t=clamp(elapsed/duration,0,1)
  if(camera.from) {
    const u=ease(Math.min(1,t*1.19))
    for(const key of ['x','y','z'])camera[key]=mix(camera.from[key],camera.to[key],u)
    if(u===1) camera.from=null
  }
  ctx.setTransform(dpr,0,0,dpr,0,0)
  ctx.fillStyle='#fff'
  ctx.fillRect(0,0,w,h)
  if(!view.lead)drawGround(t)
  const {x:cx,y:cy,z}=camera
  const cells=t<1?new Map():null
  if(view.mode==="pais" && w>=700) $("#title").style.opacity=z===1&&!camera.x&&!camera.y?clamp((t-.72)*5,0,1):0
  else $("#title").style.opacity=1
  for(const p of people) {
    if(t===1 && scene.placed && cursor.x<0 && Math.abs(p.ox)+Math.abs(p.oy)<.01 && p.dir===p.facing)continue
    const u=t===1?1:clamp((elapsed-p.delay)/p.ms,0,1)
    const travel=ease(u), offset=Math.sin(travel*Math.PI)*p.arc
    const dx=p.tx-p.fx, dy=p.ty-p.fy, dist=Math.hypot(dx,dy)||1
    const x=u===1?p.tx:p.fx+dx*travel+dy/dist*offset
    const y=u===1?p.ty:p.fy+dy*travel-dx/dist*offset
    p.height=mix(p.fh,p.th,travel)
    p.running=u<.99 && dist>5
    p.stride=Math.floor(12*(p.seed+p.cycles*(.48*u+.52*travel)))%12
    p.out=!scene.members.has(p)&&!p.running
    let ox=0,oy=0
    if(p.out) {p.x=x;p.y=y;continue}
    if(p.running && cells) {
      p.dir=(dx+dy/dist*p.arc*Math.cos(travel*Math.PI)*Math.PI)<0?-1:1
      // Local steering around the runners ahead. Fade it out at the assigned spot.
      const key=Math.floor(x/16)+Math.floor(y/16)*16384
      const q=cells.get(key)
      if(q) {
        const push=(1-travel)*Math.min(14,p.height*.48)
        ox=(x>q.x?1:-1)*push; oy=(y>q.y?1:-1)*push*.6
      }
      cells.set(key,p)
    } else {
      const vx=x*z+cx-cursor.x,vy=(y-p.height*.5)*z+cy-cursor.y
      const r=Math.hypot(vx,vy)
      p.dir=r<100?(vx<0?1:-1):p.facing
      if(!reduced.matches && r>1 && r<58) {
        const push=Math.min(16,p.height*z*.48)*(1-r/58)/r/z
        ox=vx*push;oy=vy*push
      }
    }
    p.ox=mix(p.ox,ox,.23);p.oy=mix(p.oy,oy,.23)
    p.x=x+p.ox;p.y=y+p.oy
    p.sx=p.x*z+cx;p.sy=p.y*z+cy;p.sh=p.height*z*(.88+.23*p.seed)
  }
  if(t<1||!scene.placed||cursor.x>=0)depth.sort((a,b)=>a.y-b.y)
  for(const p of depth) {
    if(p===view.lead || p.out) continue
    let {sx:x,sy:y,sh:s}=p
    if(view.lead && !view.ev) {
      const v=ease(t)
      const delta=x-w/2
      x+=Math.sign(delta||1)*Math.max(0,w*.35-Math.abs(delta))*.95*v
      s*=1-.34*v
    }
    if(x<-s||x>w+s||y<0||y>h+s)continue
    const phase=reduced.matches?0:now*.001
    const wave=(phase+p.seed*14)%14
    const gesture=p.running?0:wave>12.8?3+Math.floor(wave*5)%2:Math.floor((phase*.65+p.seed*5)%3)
    const step=p.running?p.stride:-1
    person(ctx,x,y,s,p.id,p.dir,step,gesture,0)
  }
  if(view.lead||view.ev) {
    const reveal=clamp((t-.65)*4,0,1)
    banner.style.opacity=reveal
    banner.style.pointerEvents=reveal===1?'auto':'none'
    const p=view.lead
    if(!p && reveal>0) {
      // Stage supports when no catalogue organisation is linked to the event.
      ctx.save()
      ctx.globalAlpha=reveal
      ctx.fillStyle='#050505'
      for(const side of [-1,1]) {
        const x=w*.5+side*scene.bannerWidth*.37, y=scene.bannerY+scene.bannerHeight
        ctx.fillRect(x-3,y-20,6,70)
        ctx.beginPath()
        ctx.ellipse(x,y+50,24,4,0,0,Math.PI*2)
        ctx.fill()
      }
      ctx.restore()
    }
    if(p) {
      const {sx:x,sy:y,sh:s}=p
      if(reveal>0) {
        ctx.globalAlpha=reveal
        ctx.fillStyle='#050505'
        ctx.fillRect(x+s*.29,scene.bannerY+10,Math.max(3,s*.032),y-s*.9-scene.bannerY-10)
        ctx.globalAlpha=1
      }
      person(ctx,x,y,s,p.id,reveal?1:p.dir,p.running?p.stride:-1,reveal?3:0,0,true)
    }
  } else if(t<1||!scene.placed) {
    drawFlags(t)
    scene.placed=t===1
    if(t===1 && z>4) {
      const centre=hit(w/2,h/2)
      if(centre)hint(centre)
    }
  }
  if(t===1)scene.placed=true
  if(!reduced.matches)request()
}
function hideHint(){hover=null;$('#hint').hidden=true}
controls(events)
$('#replay').onclick=()=>setup(true)
window.onhashchange=()=>navigate()
window.onresize=()=>navigate()
reduced.onchange=request
function project(x,y,z) {
  camera.x=clamp(x,w*(.1-z),w*.9);camera.y=clamp(y,h*(.1-z),h*.9);camera.z=z;camera.from=null
  scene.placed=false
  hideHint()
  request()
}
function zoom(x,y,ratio) {
  if(view.lead||view.ev)return
  const z=clamp(camera.z*ratio,.7,24), k=z/camera.z
  project(x-(x-camera.x)*k,y-(y-camera.y)*k,z)
}
$('#plus').onclick=()=>zoom(w/2,h/2,1.55)
$('#minus').onclick=()=>zoom(w/2,h/2,1/1.55)
$('#fit').onclick=()=>view.lead||view.ev?back():project(0,0,1)
canvas.onwheel=e=>{
  e.preventDefault()
  zoom(e.offsetX,e.offsetY,Math.exp(clamp(-e.deltaY*.0017,-.5,.5)))
}
function hit(x,y) {
  let nearest,dist=Infinity
  for(const p of depth) {
    if(!scene.members.has(p))continue
    const d=Math.hypot(p.sx-x,(p.sy-p.sh*.52-y)*.68)
    if(d<Math.max(10,p.sh*.37)&&d<dist){dist=d;nearest=p}
  }
  return nearest
}
function hint(p) {
  const el=$('#hint')
  if(!p) {hideHint();return}
  hover=p
  el.hidden=false
  el.textContent=[p.org.name,locationText(p.org),activity(p.org)].join(' · ')
  el.style.left=clamp(p.sx-el.offsetWidth/2,4,w-el.offsetWidth-4)+'px'
  const top=p.sy-p.sh-el.offsetHeight-10
  el.style.top=(top<0?Math.min(h-el.offsetHeight-4,p.sy+8):top)+'px'
}
const active=new Map()
let drag
function touches() {
  const [a,b]=active.values()
  return b?{x:(a.x+b.x)/2,y:(a.y+b.y)/2,d:Math.hypot(a.x-b.x,a.y-b.y)}:{...a,d:0}
}
canvas.onpointerdown=e=>{
  if(view.lead||view.ev)return
  canvas.setPointerCapture(e.pointerId)
  active.set(e.pointerId,{x:e.offsetX,y:e.offsetY})
  drag={...touches(),moved:active.size>1,target:hit(e.offsetX,e.offsetY)}
}
canvas.onpointermove=e=>{
  if(view.lead||view.ev)return
  const x=e.offsetX,y=e.offsetY
  if(active.has(e.pointerId)) {
    active.set(e.pointerId,{x,y})
    const t=touches()
    const dx=t.x-drag.x,dy=t.y-drag.y
    if(!drag.moved && Math.hypot(dx,dy)<5)return
    if(t.d&&drag.d) zoom(drag.x,drag.y,t.d/drag.d)
    project(camera.x+dx,camera.y+dy,camera.z)
    drag={...t,moved:true}
    canvas.style.cursor='grabbing'
  } else {
    cursor.x=x;cursor.y=y
    const p=hit(x,y)
    canvas.style.cursor=p?'pointer':'grab'
    if(p!==hover)hint(p)
    request()
  }
}
canvas.onpointerup=canvas.onpointercancel=e=>{
  if(!active.delete(e.pointerId))return
  if(active.size) {drag={...touches(),moved:true};return}
  canvas.style.cursor=''
  if(!drag.moved && drag.target && e.type==='pointerup')add('org',drag.target.org.id)
}
canvas.onpointerleave=()=>{
  cursor.x=cursor.y=-1000
  hideHint()
  request()
}
window.onkeydown=e=>{
  if(e.key==='Escape'){ $('#query').blur();back();return }
  if(e.target===$('#query')||e.metaKey||e.ctrlKey||e.altKey)return
  if(e.key==='/'){e.preventDefault();$('#query').focus();$('#query').select();return}
  if(view.lead||view.ev) {
    if(e.key==='ArrowRight')$('#next').click()
    if(e.key==='ArrowLeft')$('#prev').click()
    return
  }
  if(e.key==='+'||e.key==='=') $('#plus').click()
  if(e.key==='-') $('#minus').click()
  const dir={ArrowUp:[0,80],ArrowDown:[0,-80],ArrowRight:[-80,0],ArrowLeft:[80,0]}[e.key]
  if(dir){e.preventDefault();project(camera.x+dir[0],camera.y+dir[1],camera.z)}
}
navigate(true)
