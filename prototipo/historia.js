const historyRoot=document.querySelector('#historia')
const view=historyRoot.querySelector('.history-view')
const canvas=historyRoot.querySelector('.history-canvas')
const line=canvas.querySelector('.branches')
const entries=[...line.children]
const links=[...view.querySelectorAll('.edition-links a')]
const tools=view.querySelector('.history-tools')
const [prev,next]=tools.querySelectorAll('button')
const step=tools.querySelector('.step')
const reduced=matchMedia('(prefers-reduced-motion: reduce)')
const narrow=matchMedia("(max-width:760px)")
let pinned=false, distance=0, stride=0, current=0, scheduled=0

function render(){
  scheduled=0
  if(!narrow.matches&&!distance){
    current=0
  }else if(narrow.matches){
    current=entries.reduce((index,e,i)=>e.getBoundingClientRect().top<innerHeight*.42?i:index,0)
  }else{
    if(!stride)return
    if(pinned)canvas.scrollLeft=Math.max(0,Math.min(distance,window.scrollY))
    current=Math.min(entries.length-1,Math.max(0,Math.round(canvas.scrollLeft/stride)))
  }
  const year=entries[current].querySelector('time').dateTime.slice(0,4)
  links.forEach(a=>{
    if(a.hash==='#y'+year)a.setAttribute('aria-current','location')
    else a.removeAttribute('aria-current')
  })
  prev.disabled=current===0
  next.disabled=current===entries.length-1
  step.textContent=String(current+1).padStart(2,'0')+' / '+entries.length
  if(!narrow.matches&&stride)tools.style.setProperty('--fraction',(1+canvas.scrollLeft/stride)/entries.length)
}
function schedule(){if(!scheduled)scheduled=requestAnimationFrame(render)}
function layout(){
  tools.hidden=narrow.matches
  if(narrow.matches){
    pinned=false
    historyRoot.classList.remove('pinned')
    historyRoot.style.height=''
    canvas.scrollLeft=0
    canvas.removeAttribute('tabindex')
    canvas.setAttribute('aria-label','Recorrido de eventos')
    render()
    return
  }
  canvas.tabIndex=0
  canvas.setAttribute('aria-label','Recorrido de eventos. Usa el desplazamiento o las flechas izquierda y derecha.')
  const height=Math.max(...entries.map(e=>e.querySelector('article').offsetHeight))
  line.style.setProperty('--tall',height*2+'px')
  // El recorrido termina en el borde del último contenido, incluido su margen.
  const last=entries.at(-1).querySelector('article')
  line.style.setProperty('--tail',Math.ceil(last.offsetLeft+last.getBoundingClientRect().width)+'px')
  distance=Math.max(0,canvas.scrollWidth-canvas.clientWidth)
  stride=distance/Math.max(1,entries.length-1)
  tools.hidden=distance===0
  historyRoot.classList.add('pinned')
  pinned=view.offsetHeight+historyRoot.offsetTop<=innerHeight+2
  historyRoot.classList.toggle('pinned',pinned)
  historyRoot.style.height=pinned?view.offsetHeight+distance+'px':''
  render()
}
function go(index,instant=false){
  const x=Math.max(0,Math.min(distance,Math.round(stride*index)))
  const behavior=instant||reduced.matches?'instant':'smooth'
  if(narrow.matches)entries[index]?.scrollIntoView({behavior,block:'start'})
  else if(pinned)window.scrollTo({top:x,behavior})
  else canvas.scrollTo({left:x,behavior})
}
tools.hidden=false
prev.onclick=()=>go(current-1)
next.onclick=()=>go(current+1)
links.forEach(a=>a.onclick=e=>{
  if(e.ctrlKey||e.altKey||e.shiftKey||e.metaKey)return
  e.preventDefault()
  go(entries.indexOf(document.querySelector(a.hash)))
  if(location.protocol.startsWith('http'))history.replaceState(null,'',a.hash)
})
view.addEventListener('keydown',e=>{
  if(narrow.matches||e.altKey||e.ctrlKey||e.metaKey)return
  const destination={ArrowLeft:current-1,ArrowRight:current+1,Home:0,End:entries.length-1}[e.key]
  if(destination===undefined)return
  e.preventDefault()
  go(destination)
})
canvas.addEventListener('focusin',e=>{
  if(!narrow.matches&&e.target.matches(':focus-visible')&&e.target.closest('li'))go(entries.indexOf(e.target.closest('li')),true)
})
view.addEventListener('wheel',e=>{
  if(e.ctrlKey||!e.cancelable||narrow.matches||!stride)return
  const horizontal=Math.abs(e.deltaX)>Math.abs(e.deltaY)
  if(!horizontal&&(pinned||!canvas.contains(e.target)))return
  const unit=e.deltaMode===1?16:e.deltaMode===2?innerHeight:1
  let delta=(horizontal?e.deltaX:e.deltaY)*unit
  // La página controla el recorrido fijo. Al salir, conserva el resto del gesto.
  if(!pinned){
    const from=canvas.scrollLeft
    const to=Math.max(0,Math.min(distance,from+delta))
    if(!horizontal&&to===from)return
    canvas.scrollLeft=to
    delta-=to-from
  }
  e.preventDefault()
  if(delta)window.scrollBy({top:delta,behavior:'instant'})
},{passive:false})
let swipe
canvas.addEventListener('touchstart',e=>{
  swipe=e.touches.length===1?[e.touches[0].clientX,e.touches[0].clientY,window.scrollY]:null
},{passive:true})
canvas.addEventListener('touchmove',e=>{
  if(!pinned||!swipe||e.touches.length!==1||!stride)return
  const dx=swipe[0]-e.touches[0].clientX
  if(Math.abs(dx)>Math.abs(swipe[1]-e.touches[0].clientY))window.scrollTo({top:swipe[2]+dx,behavior:'instant'})
},{passive:true})
canvas.addEventListener('touchend',()=>{
  if(pinned&&swipe&&window.scrollY>0&&window.scrollY<distance&&Math.abs(canvas.scrollLeft-swipe[2])>8){
    const dx=canvas.scrollLeft-swipe[2]
    go(Math.round((canvas.scrollLeft+Math.sign(dx)*stride*.28)/stride))
  }
  swipe=null
})
window.addEventListener('scroll',schedule,{passive:true})
canvas.addEventListener('scroll',()=>{if(!pinned)schedule()},{passive:true})
window.addEventListener('resize',layout)
const sizes=new ResizeObserver(layout)
for(const entry of entries)sizes.observe(entry.querySelector('article'))
layout()
document.fonts.ready.then(()=>{
  layout()
  const index=entries.findIndex(e=>e.id&&'#'+e.id===location.hash)
  if(index>=0)go(index,true)
})
