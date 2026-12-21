function setupExpansion(){
  const frame=window.frameElement
  const host=frame.ownerDocument
  const buttons=document.querySelectorAll('.expand-view')
  const fullscreen=()=>host.fullscreenElement===frame||host.webkitFullscreenElement===frame
  const expanded=()=>fullscreen()||frame.classList.contains('expanded-frame')
  const update=()=>{
    const full=expanded()
    document.body.classList.toggle('expanded',full)
    for(const button of buttons){
      button.setAttribute('aria-label',full?'Salir de pantalla completa':'Pantalla completa')
      button.setAttribute('aria-pressed',String(full))
      button.querySelector('path').setAttribute('d',full?'M10 4v6H4m10-6v6h6M4 14h6v6m4 0v-6h6':'M4 10V4h6m4 0h6v6m0 4v6h-6m-4 0H4v-6')
    }
    requestAnimationFrame(()=>map?.resize())
  }
  async function toggle(){
    if(fullscreen()){
      await (host.exitFullscreen||host.webkitExitFullscreen).call(host)
    }else if(expanded()){
      frame.classList.remove('expanded-frame')
    }else{
      try{
        const enter=frame.requestFullscreen||frame.webkitRequestFullscreen
        if(!enter)throw Error()
        await enter.call(frame)
      }catch{frame.classList.add('expanded-frame')}
    }
    update()
  }
  for(const button of buttons)button.onclick=toggle
  for(const name of ['fullscreenchange','webkitfullscreenchange'])host.addEventListener(name,update)
  function escape(e){
    if(e.key==='Escape'&&expanded()&&!document.querySelector('dialog[open]')){
      e.preventDefault()
      e.stopImmediatePropagation()
      toggle()
    }
  }
  document.addEventListener('keydown',escape,true)
  host.addEventListener('keydown',escape,true)
  window.addEventListener('pagehide',()=>{
    for(const name of ['fullscreenchange','webkitfullscreenchange'])host.removeEventListener(name,update)
    host.removeEventListener('keydown',escape,true)
  })
  update()
}

const impactTiming={locate:2150,reveal:3430}
let sceneFrame=0,waitingForCover=false
function stopScene(){
  waitingForCover=false
  cancelAnimationFrame(sceneFrame)
  document.getElementById('event-scene')?.remove()
}
function eventScene(entry){
  stopScene()
  if(!motionAllowed())return
  const impact=ActionArt.kind(entry)==='impact'
  waitingForCover=impact
  // Extensión de la comunidad en autonomias.geojson. No representa una sede.
  const galicia=[[-9.29907,41.80804],[-6.73395,43.78831]]
  if(!impact&&map&&!entry.xy){
    const padding=mobile()?{top:26,bottom:Math.max(30,map.getCanvas().clientHeight-ticket.offsetTop+14),left:35,right:50}:
      {top:72,bottom:76,left:ticket.offsetWidth+45,right:90}
    map.fitBounds(galicia,{padding,duration:1950,retainPadding:false,maxZoom:8})
  }
  const canvas=document.createElement('canvas')
  canvas.id='event-scene'
  canvas.setAttribute('aria-hidden','true')
  document.querySelector('main').append(canvas)
  const ctx=canvas.getContext('2d')
  const start=performance.now()
  const clamp=v=>Math.min(1,Math.max(0,v))
  const streams=Array.from({length:200},()=>[Math.random(),Math.random()])
  let covered=false
  function draw(now){
    const t=(now-start)/1000
    if(!showing||active!==entry||calendar.active)return stopScene()
    if(!motionAllowed()){
      stopScene()
      focusVenue(true)
      declutter()
      return
    }
    // El primer fotograma opaco debe haberse pintado antes de cambiar la cámara.
    if(waitingForCover&&(!covered||now-start<impactTiming.locate)){
      if(!covered&&t>=.75)covered=true
    }else if(waitingForCover){
      waitingForCover=false
      focusVenue(true)
      declutter()

    }
    if(t>4.65&&!waitingForCover)return stopScene()
    const w=canvas.clientWidth,h=canvas.clientHeight,r=Math.min(devicePixelRatio,1.5)
    if(canvas.width!==Math.round(w*r)||canvas.height!==Math.round(h*r)){
      canvas.width=Math.round(w*r)
      canvas.height=Math.round(h*r)
    }
    ctx.setTransform(r,0,0,r,0,0)
    ctx.clearRect(0,0,w,h)
    const left=mobile()?0:ticket.offsetWidth
    const bottom=mobile()?ticket.offsetTop:h
    const revealIn=(impactTiming.reveal-(now-start))/1000
    const fade=impact?clamp(t*1.35)*(waitingForCover?1:clamp((revealIn+.3)*2.65)):clamp(t*3)*clamp((4.65-t)*1.04)
    const cx=(w+left)/2,cy=bottom/2
    ctx.globalAlpha=fade
    ctx.fillStyle=impact?'#010b06':'#02091455'
    ctx.fillRect(0,0,w,h)
    if(impact){
      if(!waitingForCover&&revealIn<=-.3)return stopScene()
      ctx.font='bold 14px monospace'
      for(let x=0,i=0;x<w;x+=16,i++){
        const [lag,speed]=streams[i%streams.length]
        const y=(t*320*(.7+speed)+lag*(h+430))%(h+430)
        for(let j=0;j<25;j++){
          const row=Math.floor(y/17)-j
          if(row<0||row*17>h+17)continue
          ctx.globalAlpha=fade*(1-j/25)**1.5
          ctx.fillStyle=j===0?'#edffe7':'#6bff72'
          ctx.fillText((i*3+row*7+Math.floor(t*9*speed))%2,x,row*17)
        }
      }
      const line=waitingForCover?'> IMPACTHON / ETSE · USC':'> SANTIAGO DE COMPOSTELA'
      ctx.globalAlpha=fade
      ctx.fillStyle='#061409'
      ctx.fillRect(w/2-128,h/2-23,256,46)
      ctx.fillStyle='#8eff77'
      ctx.font='bold 15px monospace'
      ctx.fillText(line.slice(0,Math.floor((waitingForCover?t:t-impactTiming.locate/1000)*25))+'_',w/2-115,h/2+5)
    }else{
      const center=entry.xy||[-8.01651,42.79818]
      const point=map?.project(center)||{x:cx,y:cy}
      const progress=1-(1-clamp(t/2.1))**3
      const x=cx+(point.x-cx)*progress+Math.sin(t*7)*70*(1-progress)
      const y=cy+(point.y-cy)*progress-80*(1-progress)
      const size=Math.max(42,Math.min(120,bottom*.24,(w-left)*.22))
      const radius=size*(1.85-.85*progress)
      ctx.strokeStyle='#ffffff77'
      ctx.beginPath()
      ctx.moveTo(0,y);ctx.lineTo(w,y);ctx.moveTo(x,0);ctx.lineTo(x,h);ctx.stroke()
      ctx.save()
      ctx.translate(x,y)
      ctx.rotate((1-progress)*.48)
      ctx.strokeStyle='#fff'
      ctx.lineWidth=2
      for(let n=0;n<4;n++){
        ctx.beginPath()
        ctx.moveTo(-radius*.66,-radius);ctx.lineTo(-radius,-radius);ctx.lineTo(-radius,-radius*.66)
        ctx.stroke()
        ctx.rotate(Math.PI/2)
      }
      ctx.strokeStyle='#94bdff'
      ctx.setLineDash([2,6])
      ctx.beginPath();ctx.arc(0,0,radius*.81,0,Math.PI*2);ctx.stroke()
      ctx.setLineDash([])
      ctx.strokeRect(-5,-5,10,10)
      ctx.restore()
      const label=entry.xy?entry.city.toUpperCase():'GALICIA · SEDE POR CONFIRMAR'
      const len=label.length*7.3+24
      const pos=Math.max(8,Math.min(x-len/2,w-len-8))
      const top=Math.max(6,Math.min(bottom-35,y+radius+12))
      ctx.globalAlpha=fade*clamp((t-1.63)*2.8)
      ctx.fillStyle='#1543d2';ctx.fillRect(pos,top,len,29)
      ctx.font='bold 12px monospace';ctx.fillStyle='white'
      ctx.fillText(label,pos+12,top+19)
    }
    sceneFrame=requestAnimationFrame(draw)
  }
  sceneFrame=requestAnimationFrame(draw)
}
