const $=s=>document.querySelector(s)
const world=$('#world'),field=$('#field'),panel=$('aside')
const ids=['hackasturias2027oviedo','hackupc','humanai2027madrid','hackvigo','impacthon2027','ggj27malagajamweekendxxi']
const names=['HackAsturIAs','HackUPC','Human AI','HackVigo','Impacthon','MálagaJam']
const modes={
 isla:['La isla','Seis hackathones en un campus imaginario.'],
 neon:['Distrito Neón','Seis escenarios conectados en una ciudad virtual.'],
 trama:['Trama','Un recorrido urbano por seis hackathones.'],
 atlas:['Atlas de España','Cada edificio señala una sede o su ciudad.']
}
let compact,data,logos,geo,layout,mode,x,y,k,base,down,moved=false,selected=-1
function transform(){
 $('main').classList.toggle('zoomed',k>1.05)
 const s=base*k
 world.style.transform='translate('+x+'px,'+y+'px) scale('+s+')'
 world.style.setProperty('--factor',Math.min(compact&&mode==='atlas'?2.4:1.75,Math.max(.7,1/s)))
}
function reset(){
 const w=field.clientWidth,h=field.clientHeight
 base=Math.min(w/1400,h/805)
 if(compact)base=Math.min((h-195)/860,w/(mode==='atlas'?1300:540))
 if(w<740&&!compact)base*=.94
 x=(w-1400*base)/2;y=(h-800*base)/2+(compact?42:0)
 k=1;transform()
}
function zoom(target,u=field.clientWidth/2,v=field.clientHeight/2){
 const n=Math.max(.82,Math.min(3.2,target))
 x=u+(x-u)*n/k;y=v+(y-v)*n/k;k=n;transform()
}
function mark(i){
 world.querySelectorAll('[data-i]').forEach(n=>n.classList.toggle('on',+n.dataset.i===i))
}
function closePanel(){
 if(selected>=0&&compact)reset()
 panel.hidden=true;selected=-1;mark(-1)
}
function node(tag,text){const n=document.createElement(tag);n.textContent=text;return n}
function logo(i){
 const img=new Image()
 img.alt=''
 const src=logos[ids[i]]?.logo
 img.src=src?'../'+src:'../favicon.svg'
 return img
}
function show(i){
 selected=i
 const e=data[i],el=$('#detail')
 el.replaceChildren()
 if(i<0){
 el.append(node('h2','Hackathones'))
 data.forEach((event,j)=>{
 const b=node('button',''),t=node('span',names[j])
 t.append(node('em',event.city));b.append(logo(j),t);b.className='pick'
 b.onclick=()=>show(j);el.append(b)
 })
 }else{
 const formatter=new Intl.DateTimeFormat('es-ES',{dateStyle:'medium',timeZone:'UTC'})
 const date=e.start?formatter.formatRange(new Date(e.start),new Date(e.end||e.start)):e.expected
 const link=node('a','Ver ficha del evento')
 link.className='cta';link.href='../campus.html?evento='+encodeURIComponent(e.id)
 link.append(node('span','↗'))
 el.append(logo(i),node('small',e.city.toUpperCase()),node('h2',e.name))
 if(e.expired)el.append(node('p','Este evento ya no está en la agenda.'))
 else el.append(node('strong',date||'Fecha pendiente'),node('p',e.place?.venue||'Sede por confirmar'),link)
 if(compact){
 const [a,b]=layout.locations[i]
 k=1.38;x=field.clientWidth/2-a*k*base;y=field.clientHeight*.31-(b-30)*k*base;transform()
 }
 }
 mark(i);panel.hidden=false;panel.scrollTop=0
}
function draw(){
 if(!data)return
 mode=Object.hasOwn(modes,location.hash.slice(1))?location.hash.slice(1):'isla'
 document.body.dataset.mode=mode
 $('h1').textContent=modes[mode][0]
 $('#tag').textContent='MAPA 0'+(['isla','neon','atlas','trama'].indexOf(mode)+1)+'   /   OSIX ACTION'
 $('#subtitle').textContent=modes[mode][1]
 document.querySelectorAll('nav a').forEach(n=>n.toggleAttribute('aria-current',n.hash==='#'+mode))
 compact=field.clientWidth<740&&field.clientHeight>460
 layout=Art.draw(mode,data,geo,compact)
 world.innerHTML='<svg viewBox="0 0 1400 800" aria-hidden="true">'+layout.out+'</svg>'
 if(matchMedia('(prefers-reduced-motion:reduce)').matches)world.querySelector('svg').pauseAnimations()
 layout.labels.forEach(([a,b],i)=>{
 const btn=node('button','')
 btn.dataset.i=i;btn.className='label';btn.append(logo(i),names[i])
 btn.style.cssText='left:'+a+'px;top:'+b+'px;--accent:'+layout.colors[i]
 btn.setAttribute('aria-label',names[i]+', '+data[i].city)
 world.append(btn)
 })
 closePanel();reset()
}
$('#close').onclick=closePanel
$('#browse').onclick=()=>show(-1)
$('#reset').onclick=()=>{closePanel();reset()}
$('#plus').onclick=()=>zoom(k*1.25)
$('#minus').onclick=()=>zoom(k/1.25)
field.onwheel=e=>{
 e.preventDefault();const r=field.getBoundingClientRect()
 zoom(k*Math.exp(-e.deltaY*.002),e.clientX-r.left,e.clientY-r.top)
}
let pinch
const spread=touches=>Math.hypot(touches[0].clientX-touches[1].clientX,touches[0].clientY-touches[1].clientY)
field.ontouchstart=e=>{
 if(e.touches.length===2){
  down=null;moved=true;pinch=spread(e.touches)
 }
}
field.ontouchmove=e=>{
 if(!pinch||e.touches.length!==2)return
 const [a,b]=e.touches,r=field.getBoundingClientRect()
 const next=spread(e.touches)
 zoom(k*next/pinch,(a.clientX+b.clientX)/2-r.left,(a.clientY+b.clientY)/2-r.top)
 pinch=next
}
field.ontouchend=()=>{pinch=null}
field.onpointerdown=e=>{
 if(!e.isPrimary||e.button!==0)return
 moved=false;down=[e.clientX,e.clientY,x,y]
}
field.onpointermove=e=>{
 if(!down||!e.isPrimary)return
 const dx=e.clientX-down[0],dy=e.clientY-down[1]
 if(!moved&&Math.hypot(dx,dy)<5)return
 moved=true;field.setPointerCapture(e.pointerId)
 x=Math.min(field.clientWidth*.72,Math.max(field.clientWidth*.28-1400*base*k,down[2]+dx))
 y=Math.min(field.clientHeight*.68,Math.max(field.clientHeight*.32-800*base*k,down[3]+dy))
 transform()
}
field.onpointerup=field.onpointercancel=()=>{down=null}
field.onclick=e=>{
 if(moved&&e.detail)return
 const n=e.target.closest('[data-i]')
 if(n)show(+n.dataset.i)
 else closePanel()
}
window.onkeydown=e=>{if(e.key==='Escape')closePanel()}
window.onresize=draw
window.onhashchange=draw
Promise.all(['agenda.json','marcas.json','espana.geojson'].map(path=>fetch('../'+path).then(r=>r.json()))).then(([feed,brands,shape])=>{
 const centres=[[-5.84476, 43.36029], [2.15899, 41.38879], [-3.70256, 40.4165], [-8.72264, 42.23282], [-8.54569, 42.88052], [-4.42034, 36.72016]]
 const cities=['Oviedo','Barcelona','Madrid','Vigo','Santiago de Compostela','Málaga']
 data=ids.map((id,i)=>feed.events.find(e=>e.id===id)||{id,name:names[i],expired:true,city:cities[i],coords:centres[i]})
 logos=brands;geo=shape;draw()
}).catch(err=>{$('#error').textContent='No se ha podido abrir el mapa.';console.error(err)})
