import {mix,smooth,clamp} from './orbita.js'
import {marks} from './catalogo.js'

function texture(w,h,paint) {
  const img=document.createElement('canvas')
  img.width=w
  img.height=h
  paint(img.getContext('2d'),w,h)
  return img
}
const bloom=texture(128,128,c=>{
  const g=c.createRadialGradient(64,64,0,64,64,64)
  for(const [t,a] of [[0,1],[.08,.91],[.24,.59],[.5,.23],[.8,.05],[1,0]]) g.addColorStop(t,'rgba(255,255,255,'+a+')')
  c.fillStyle=g
  c.fillRect(0,0,128,128)
})
function flare(c,x,y,w,h,alpha) {
  c.globalAlpha=clamp(alpha)
  c.drawImage(bloom,x-w/2,y-h/2,w,h)
}

// Pequeños destellos prerasterizados para evitar miles de reescalados por fotograma.
const sparks=Array.from({length:16},(_,i)=>texture(24,18,c=>{
  c.globalCompositeOperation='lighter'
  const d=(i+1)/3
  flare(c,12,9,d*4,d*3,.16)
  flare(c,12,9,d*1.9,d*1.6,.68)
  c.globalAlpha=.96
  c.fillStyle='#fff'
  c.fillRect(12-d*.32,9-d*.25,Math.max(1,d*.6),Math.max(1,d*.44))
}))
const column=texture(96,384,(c,w,h)=>{
  const data=c.createImageData(w,h)
  for(let j=0;j<h;j++) for(let i=0;i<w;i++) {
    const t=j/h,x=Math.abs(i-w/2)
    const core=Math.exp(-x*x/((1-t)*23+1.4))
    const air=Math.exp(-x*x/((1-t)*260+14))
    const a=4*(j*w+i)
    data.data.fill(255,a,a+3)
    data.data[a+3]=255*(core*.86+air*.29)*t**1.46
  }
  c.putImageData(data,0,0)
})

export function drawBeams(ctx,beams,time) {
  ctx.save()
  ctx.globalCompositeOperation='lighter'
  for(const b of beams) {
    const {x,y,h,w,seed,skew}=b
    const pulse=(.79+.21*Math.sin(time*.002+seed))*b.power
    ctx.save()
    ctx.translate(x,y)
    ctx.transform(1,0,skew,1,0,0)
    ctx.globalAlpha=pulse
    ctx.drawImage(column,-w/2,-h,w,h)
    flare(ctx,0,-1,w*.69,10,pulse*.68)
    flare(ctx,0,-2,w*.34,w*.33,pulse*.5)
    flare(ctx,0,-h*.19,w*.13,h*.78,pulse*.36)
    ctx.restore()
  }
  ctx.restore()
}

function fits(box,obstacles) {
  return !obstacles.some(b=>box.l<b.r && box.r>b.l && box.t<b.b && box.b>b.t)
}
function labels(ctx,cam,options,hits,obstacles) {
  const {w,h}=cam,small=w<680
  let count=0
  ctx.save()
  ctx.textAlign='center'
  ctx.textBaseline='middle'
  ctx.shadowBlur=5
  ctx.shadowColor='#000'
  ctx.lineJoin='round'
  ctx.lineWidth=3
  ctx.strokeStyle='#000b'
  for(const {text,x,y,entry,r,kind} of options) {
    if(kind==='org'&&count>=(small?7:19)) break
    if(count>=(small?3:7) && kind==='city' && cam.view.z<1) break
    const size=small?12:kind==='org'?13:15
    ctx.font='650 '+size+'px Jakarta, sans-serif'
    const width=ctx.measureText(text).width
    if(width>w-18) continue
    const positions=[[0,r+11],[0,-r-11],[r+width/2+6,0],[-r-width/2-6,0]]
    if(kind==='group') {
      const side=x>cam.cx?1:-1
      const gap=(r+width/2+54)*side
      const offset=(y>cam.cy?1:-1)*(r*.62+34)
      if(!small) positions.unshift([gap,0],[gap,-48],[gap,48],[-gap,0])
      else positions.unshift([0,offset])
    }
    for(const [dx,dy] of positions) {
      const px=x+dx,py=y+dy
      const box={l:px-width/2-8,t:py-14,r:px+width/2+8,b:py+14}
      if(box.l<5||box.t<(small?120:88)||box.r>w-5||box.b>h-(small?160:120)||!fits(box,obstacles)) continue
      obstacles.push(box)
      if(kind==='group' && Math.hypot(dx,dy)>36) {
        ctx.save()
        ctx.strokeStyle='#fffa'
        ctx.lineWidth=.85
        ctx.beginPath()
        ctx.moveTo(x,y)
        ctx.lineTo(px-clamp(dx,-width/2-4,width/2+4),py-clamp(dy,-11,11))
        ctx.stroke()
        ctx.restore()
      }
      ctx.strokeText(text,px,py)
      ctx.fillStyle=kind==='city'?'#eee':'#fff'
      ctx.fillText(text,px,py)
      hits.push({box,entry})
      count++
      break
    }
  }
  ctx.restore()
}

export function lights(ctx,cam,cities,match,active,focus,obstacles,mini=false) {
  const {w,h,view,scale}=cam
  const hits=[],beams=[],options=[]
  const local=mini?0:smooth(4.4,6,view.z)
  const detail=smooth(7.58,8.35,view.z)
  ctx.save()
  ctx.globalCompositeOperation='lighter'
  for(const city of cities) {
    if(mini&&!city.islands) continue
    if(local===1 && focus && city!==focus) continue
    const center=cam.project(city)
    if(!center&&local<1) continue
    const p=center||{x:-1e4,y:-1e4}
    if((p.x<-w*2||p.x>3*w||p.y<-h*2||p.y>3*h) && !(local===1&&city===focus)) continue
    const lamps=city.lamps.filter(l=>match(l.item))
    const events=city.events.filter(active)
    if(!lamps.length&&!events.length) continue
    const {x,y}=p
    const n=lamps.length
    const size=mini?.35:clamp(.32+Math.log2(1+scale)*.41,.4,1.42)
    const aura=(22+Math.sqrt(n)*6)*size
    if(n) {
      const exposure=1-smooth(5,45,n)*.29
      flare(ctx,x,y,aura*2.7,aura*2.3,.23*exposure*(1-local))
      flare(ctx,x,y,aura*.94,aura*.69,.17*exposure*(1-local))
      flare(ctx,x,y,aura*1.9,1.4,.24*(1-local))
    }
    const spread=(mini?.22:Math.min(3.4,scale**.53))*(1-local)
    ctx.fillStyle='#fff'
    for(const l of lamps) {
      const pos=local?cam.project(l):p
      if(!pos) continue
      const px=mix(x,pos.x,local)+l.a*spread,py=mix(y,pos.y,local)+l.b*spread*.68
      if(px<0||py<0||px>w||py>h) continue
      const d=(1.74+3.8/Math.sqrt(n))*l.energy*size+local*(w<680?.35:1.55)
      if(!local && n>3) {
        const sprite=sparks[clamp(Math.round(d*3),1,16)-1]
        ctx.globalAlpha=clamp(l.energy*(n>30?.76:1.04),.35,1)
        ctx.drawImage(sprite,Math.round(px)-12,Math.round(py)-9)
        continue
      }
      if(local>0){
        const depth=clamp(py/h+.45)
        const height=local*(3+l.energy*10)*depth
        flare(ctx,px,py-height*.38,d*1.1,height*2,.4*local)
        flare(ctx,px,py,d*8,d*2,.23*local)
        flare(ctx,px,py-height*.75,d*.52,height,.92*local)
      }
      flare(ctx,px,py,d*4,d*3,n>6?.14:.43)
      flare(ctx,px,py,d*1.9,d*1.6,.68)
      ctx.globalAlpha=clamp(.93*l.energy)
      ctx.fillRect(px-d*.32,py-d*.25,Math.max(.92,d*.6),Math.max(.9,d*.44))
      if(local===1) {
        hits.push({x:px,y:py,r:12,entry:l})
        if(detail || n<18) options.push({text:marks(l.item)+l.item.name,x:px,y:py,r:6,entry:l,kind:'org'})
      }
    }
    if(local<1) {
      hits.push({x,y,r:Math.max(14,aura*.27),entry:city})
      if(!mini) {
        const r=Math.max(7,aura*.42)
        if(n>18) obstacles.push({l:x-r,r:x+r,t:y-r*.66,b:y+r*.66})
        options.push({text:city.name,x,y,r,entry:city,kind:'city'})
      }
    } else if(!detail) {
      for(const g of city.groups) {
        const pt=cam.project(g)
        const total=g.items.filter(match).length
        if(!total||!pt) continue
        options.push({text:g.name+' · '+total,x:pt.x,y:pt.y,r:Math.max(10,Math.sqrt(total)*6),entry:g,kind:'group'})
      }
    }
    events.forEach((item,i)=>{
      const seed=(item.start?Date.parse(item.start)/86400000:0)*.32+i*132.1+city.x
      const height=(mini?30:clamp(Math.min(h*.195,w*.23),76,185))*(.7+.23*Math.sin(seed)+.18*local)
      const skew=-(x-w/2)/w*.61+Math.sin(seed)*.067
      const bx=x+(i-(events.length-1)/2)*(mini?2:mix(w<680?1.7:4,24,local))
      const width=(mini?15:mix(w<680?18:38,48,local))
      if(bx<-width||bx>w+width||y<0||y>h+height) return
      beams.push({x:bx,y,h:height,w:width,skew,seed,power:clamp(1.45/Math.sqrt(events.length),.44,1)})
      hits.push({x:bx,y,skew,h:height,entry:{item,city}})
    })
  }
  ctx.restore()
  if(detail) {
    const distance=o=>(o.x-cam.cx)**2+(o.y-cam.cy)**2
    options.sort((a,b)=>distance(a)-distance(b))
  }
  if(!mini) labels(ctx,cam,options,hits,obstacles)
  return {hits,beams}
}
