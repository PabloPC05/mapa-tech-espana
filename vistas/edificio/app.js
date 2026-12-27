'use strict'
const $=s=>document.querySelector(s)
let street
const world=$('#world'), create=$('#create'), tour=$('#tour'), dialog=$('dialog')
const reduced=matchMedia('(prefers-reduced-motion: reduce)')
const icons={
  right:'M3 12h17M13 5l7 7-7 7',left:'M21 12H4M11 5l-7 7 7 7',
  up:'M5 15l7-7 7 7',down:'M5 9l7 7 7-7',back:'M15 5l-7 7 7 7',forward:'M9 5l7 7-7 7',
  close:'M5 5l14 14M19 5L5 19',pin:'M12 22S4 14 4 9a8 8 0 1 1 16 0q0 5-8 13M15 9a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
  dice:'M3 3h18v18H3zM7 7h.5M16 7h.5M7 17h.5M16 17h.5M12 12h.5',
  search:'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0M15 15l6 6',
  list:'M3 5h1M3 12h1M3 19h1M8 5h13M8 12h13M8 19h13',
  mute:'M3 9h4l5-5v16l-5-5H3zM16 10l5 5M21 10l-5 5',
  sound:'M3 9h4l5-5v16l-5-5H3zM16 9q3 3 0 6M19 5q6 7 0 14'
}
function icon(key){
  return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+icons[key]+'"/></svg>'
}
for(const el of document.querySelectorAll('[data-icon]'))el.insertAdjacentHTML('afterbegin',icon(el.dataset.icon))
const button=(id,fn)=>$('#'+id).onclick=fn
const now=()=>performance.now()/1000
const clamp=(n,lo=0,hi=1)=>Math.min(hi,Math.max(lo,n))
const ease=n=>(1-cos(PI*clamp(n)))/2
const fmt=n=>String(n).padStart(2,'0')
const nicknames=['Bytecito','Croqueta','Chispas','Tinta','Píxel','Ñapa','Bitácora','Cacharro','Pistacho','Calcetín','Pestaña']
const nickname=()=>nicknames[Math.floor(Math.random()*nicknames.length)]
let mote=nickname()
const alias=$('#alias')
const nameTag=()=>alias.value.trim()||mote
alias.placeholder=mote
alias.oninput=()=>{
  alias.value=[...new Intl.Segmenter('es',{granularity:'grapheme'}).segment(alias.value)].slice(0,16).map(s=>s.segment).join('')
  changed=now();invalidate()
}
let avatar=[0,0,0,0,0,0],saved=false,changed=-10
try{
  alias.value=localStorage.osixElEdificioNombre||''
  const a=JSON.parse(localStorage.osixElEdificio||'null')
  if(a?.length===6&&attributes.every((r,i)=>Number.isInteger(a[i])&&a[i]>=0&&a[i]<r.length-1)){avatar=a;saved=true}
}catch{}
let width,height,dpr,compact,back,mode='create',frame
function paintAvatar(react=true){
  if(react)changed=now()
  document.querySelectorAll('.part span').forEach((el,i)=>el.textContent=attributes[i][avatar[i]+1])
  const mini=$('#edit canvas')
  mini.getContext('2d').drawImage(surface(96,96,1,()=>{box(0,0,96,96,W,0);at(49,56,.79,()=>portrait(avatar,1))}),0,0)
  invalidate()
}
attributes.forEach(([name,...options],i)=>{
  const row=document.createElement('div')
  row.className='part'
  row.innerHTML='<b>'+name+'</b><button aria-label="'+name+' anterior">'+icon('back')+'</button><span aria-live="polite"></span><button aria-label="'+name+' siguiente">'+icon('forward')+'</button>'
  row.querySelectorAll('button').forEach((b,j)=>b.onclick=()=>{
    avatar[i]=(avatar[i]+options.length+(j?1:-1))%options.length;paintAvatar()
  })
  $('#parts').append(row)
})
function randomize(){
  alias.value='';const last=mote
  do{mote=nickname()}while(last===mote)
  alias.placeholder=mote
  avatar=attributes.map(r=>Math.floor(Math.random()*(r.length-1)));paintAvatar()
}
function save(){
  saved=true
  try{localStorage.osixElEdificio=JSON.stringify(avatar);localStorage.osixElEdificioNombre=nameTag()}catch{}
}
button('roll',randomize)
button('quick',()=>{randomize();enter()})
button('enter',()=>enter())
button('edit',()=>{
  if(ride||transition)skip()
  setMode('create');$('#enter').focus()
})
let audio, sound=false
function bell(hz=840){
  if(!sound)return
  const o=audio.createOscillator(),gain=audio.createGain()
  o.connect(gain);gain.connect(audio.destination)
  o.frequency.value=hz;gain.gain.value=.065
  gain.gain.exponentialRampToValueAtTime(.0001,audio.currentTime+.55)
  o.start();o.stop(audio.currentTime+.56)
}
button('sound',()=>{
  audio??=new AudioContext();sound=!sound
  $('#sound').innerHTML=icon(sound?'sound':'mute')
  $('#sound').setAttribute('aria-pressed',sound);bell()
})
function invalidate(){if(!frame)frame=requestAnimationFrame(render)}
function resize(){
  width=world.clientWidth;height=world.clientHeight;compact=width<=900
  dpr=Math.min(devicePixelRatio,2)
  world.width=width*dpr;world.height=height*dpr
  c=world.getContext('2d',{alpha:false})
  c.lineCap=c.lineJoin='round';c.scale(dpr,dpr)
  if(street){if(ride)skip();layout()}
  back=null;invalidate()
}
function foyer(t){
  const narrow=width<=700&&height>462, h=narrow?create.offsetTop:height
  const z=Math.min(h/(narrow?775:873),width/(narrow?790:1190))
  const x=width*(narrow ? 0.5:width<=900 ? 0.255:.315),y=h*.535
  if(!back)back=surface(width,height,dpr,()=>{box(0,0,width,height,light,0);at(x,y,z,portal)})
  c.drawImage(back,0,0,width,height)
  at(x,y,z,()=>{
    const react=reduced.matches?0:sin(PI*clamp((t-changed)/.52))
    oval(0,295,159,18)
    at(0,288-react*19,2.4,()=>person(avatar,t,{mood:react>.3?1:0,pose:.35+react*1.6}))
    at(-6,165-react*19,1,()=>{box(-41,-15,82,29,W,2,4);lettering(nameTag(),0,6,16,K,73)},-.095)
    cat(-249,344,1.58,t)
    for(let i=0;i<5;i++)sparkle([-144,153,-158,156,-120][i],[-132,-68,69,154,199][i],1.3+sin(t*3+i*8)*.46)
    at(-161,-201+sin(t*3)*4,1,()=>{
      ink('M-97 0C-109 -82 94 -89 103 -12Q109 27 52 42L76 85 10 47C-49 57 -94 43 -97 0Z',W,4)
      lettering('¡Buenas!',3,9,38)
      line('M-107 -35l-25 -14M-99 -50l-15 -19M-115 -16l-21 -2',4)
    },-.13)
  })
}
function render(ms){
  frame=0
  const t=reduced.matches?1.75:ms/1000
  if(mode==='create')foyer(t)
  else drawTour(t)
  if(!reduced.matches)invalidate()
}
addEventListener('resize',resize)
reduced.onchange=()=>{resize();if(reduced.matches&&mode!=='create')skip()}
document.fonts.ready.then(resize)
resize();paintAvatar(false)

const unknown='Sede por confirmar'
const normalize=s=>String(s??'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase()
const cmp=(a,b)=>a.localeCompare(b,'es')
const seedFor=s=>[...s].reduce((n,ch)=>(Math.imul(n,31)+ch.charCodeAt(0))>>>0,7)
const esc=s=>String(s??'').replace(/[&<>"']/g,v=>'&#'+v.charCodeAt(0)+';')
const textDate=(v,short=false)=>v?new Date(v.slice(0,10)+'T12:00Z').toLocaleDateString('es-ES',{
  day:'numeric',month:short?'short':'long',year:short?undefined:'numeric',timeZone:'UTC'
}).replaceAll('.',''):'Fecha por confirmar'
function eventTime(r){
  let label=textDate(r.start)
  if(r.startAt&&r.timezone){
    try{label+=' · '+new Date(r.startAt).toLocaleTimeString('es-ES',{timeZone:r.timezone,hour:'2-digit',minute:'2-digit'})}catch{}
  }
  if(r.end&&r.end!==r.start)label+=' – '+textDate(r.end)
  return label
}
const streets=[],allBuildings=[],groups=new Map(),catalog=[]
let current,floors=[],level=0,chosen=null,ride,transition,inside=false,arrived=0
let entered=false

function loadCatalogue(data,names){
  const byProvince=new Map(),homes=new Map()
  for(const name of [...names,unknown])byProvince.set(name,{name,blocks:new Map()})
  function block(r,city){
    const province=city?(data.provinces[city]||r.province||unknown):unknown
    if(!byProvince.has(province))byProvince.set(province,{name:province,blocks:new Map()})
    const st=byProvince.get(province)
    const university=city&&r.university
    const name=university||(city?'Comunidades de '+city:unknown)
    const key=(university?university+' · ':'')+(city||unknown)
    if(!st.blocks.has(key))st.blocks.set(key,{street:st,key,name,city,university,events:[],groups:[]})
    return st.blocks.get(key)
  }
  function add(record,home,isEvent){
    const entry={...record,home,isEvent,seed:seedFor(record.id),scene:sceneFor(record)}
    entry.search=normalize([entry.name,entry.network,entry.type,entry.kind,entry.organizer,entry.city,entry.venue,home.name,home.city,home.street.name].join(' '))
    home[isEvent?'events':'groups'].push(entry);catalog.push(entry)
  }
  for(const r of data.organizations){
    const cities=[...new Set([r.city,...r.cities||[]].filter(Boolean))]
    const blocks=(cities.length?cities:[null]).map(city=>block(r,city))
    groups.set(r.id,r);homes.set(r.id,blocks)
    for(const home of blocks)add(r,home,false)
  }
  for(const r of data.events){
    const linked=homes.get(r.organizationId)
    add(r,linked?.find(b=>b.city===r.city)||linked?.[0]||block(r,r.city),true)
  }
  for(const st of byProvince.values()){
    const buildings=[...st.blocks.values()]
    for(const b of buildings){
      b.events.sort((a,b)=>cmp(a.start||'z',b.start||'z'))
      b.groups.sort((a,b)=>Number(b.activity==='confirmed')-Number(a.activity==='confirmed')||
        cmp(a.kind||'',b.kind||'')||cmp(a.scene,b.scene)||cmp(a.name,b.name))
      b.activity=b.groups.filter(r=>r.activity==='confirmed').length
      b.next=b.events.find(e=>e.start>=data.asOf)?.start
      b.label=b.name+(b.university?' · '+b.city:'')
    }
    st.buildings=buildings.sort((a,b)=>cmp(a.next||'z',b.next||'z')||b.events.length-a.events.length||b.activity-a.activity||b.groups.length-a.groups.length||cmp(a.label,b.label))
    st.count=new Set(buildings.flatMap(b=>b.groups.map(r=>r.id))).size
    st.events=buildings.reduce((n,b)=>n+b.events.length,0)
    streets.push(st);allBuildings.push(...buildings)
  }
  streets.sort((a,b)=>a.name===unknown?1:b.name===unknown?-1:cmp(a.name,b.name))
  catalog.sort((a,b)=>Number(b.isEvent)-Number(a.isEvent)||cmp(a.start||'z',b.start||'z')||cmp(a.name,b.name))
}
function snapshot(){
  const q=new URLSearchParams(location.hash.slice(1))
  const st=streets.find(s=>s.name===q.get('provincia'))
  if(!st)return null
  const b=st.blocks.get(q.get('edificio'))||st.buildings[0]
  return {st,b,r:b&&[...b.events,...b.groups].find(r=>r.id===q.get('sala'))}
}
function address(r){
  if(!street)return
  const q=new URLSearchParams({provincia:street.name})
  if(current)q.set('edificio',current.key)
  if(r)q.set('sala',r.id)
  history.replaceState(null,'','#'+q)
}
function setMode(next){
  mode=next
  $('nav').hidden=mode!=='tour'
  $('header strong').hidden=mode==='tour'
  create.hidden=mode!=='create';tour.hidden=mode!=='tour'
  $('#travel').hidden=!['train','street'].includes(mode)
  $('#edit').hidden=mode==='create'

  $('#skip').hidden=!transition&&!ride
  back=null;invalidate()
}
function badge(r){
  return (r.cityBasis==='university'?'≈ ':'')+(!r.isEvent&&r.activity!=='confirmed'?'? ':'')
}
const count=(n,label)=>n+' '+label+(n===1?'':'s')
function browse(kind='Todo',local=false){
  if(!streets.length)return
  const query=$('#query'),results=$('#results')
  query.value=''
  dialog.className=''
  $('#heading').textContent=local?'Edificios · '+street.name:kind==='Provincias'?'Viajar a…':'Catálogo'
  const tabs=local?['Edificios']:['Todo','Provincias','Edificios','Eventos','Grupos']
  const rows=[]
  function append(tab,name,sub,fn,search=''){
    rows.push({tab,name,sub,fn,search:search||normalize(name+' '+sub)})
  }
  if(!local)for(const st of streets)append('Provincias',st.name,count(st.events,'evento')+' · '+count(st.count,'grupo'),()=>visit(st))
  for(const b of local?street.buildings:allBuildings)append('Edificios',b.label,b.street.name+' · '+count(b.events.length,'evento')+' · '+count(b.groups.length,'grupo'),()=>visit(b.street,b))
  if(!local)for(const r of catalog){
    const name=badge(r)+r.name
    const subtitle=(r.isEvent?textDate(r.start):r.kind||'Grupo')+' · '+r.home.label
    append(r.isEvent?'Eventos':'Grupos',name,subtitle,()=>visit(r.home.street,r.home,r),r.search)
  }
  function display(){
    const tokens=normalize(query.value).split(/\s+/)
    const found=rows.filter(a=>(kind==='Todo'||a.tab===kind)&&tokens.every(token=>a.search.includes(token)))
    results.innerHTML=found.map((a,i)=>'<button data-row="'+i+'"><span>'+esc(a.name)+'<small>'+esc(a.sub)+'</small></span>'+icon('right')+'</button>').join('')||'Sin coincidencias'
    results.scrollTop=0
    results.onclick=e=>{
      const btn=e.target.closest('button')
      if(btn)found[btn.dataset.row].fn()
    }
    query.onkeydown=e=>{
      if(e.key==='Enter'&&found.length)found[0].fn()
      if(e.key==='ArrowDown')results.querySelector('button')?.focus()
    }
  }
  function change(tab){
    kind=tab
    for(const el of $('#tabs').children){
      el.className=el.textContent===kind?'black':''
      el.setAttribute('aria-pressed',el.textContent===kind)
    }
    display()
  }
  query.hidden=false;$('#tabs').hidden=local
  $('#tabs').replaceChildren(...tabs.map(tab=>{
    const el=document.createElement('button');el.textContent=tab;el.onclick=()=>change(tab);return el
  }))
  query.oninput=display;change(kind);dialog.showModal();query.focus()
}
button('search',()=>browse());button('list',()=>browse('Eventos'))
button('province',()=>browse('Provincias'));button('building',()=>browse('Edificios',true))
button('close',()=>dialog.close())
dialog.onclick=e=>{if(e.target===dialog){
  const r=dialog.getBoundingClientRect()
  if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)dialog.close()
}}
let wheelAt=0,touchStart,ignoreClick=0
addEventListener('wheel',e=>{
  if(mode!=='tour'||dialog.open||e.ctrlKey||Math.abs(e.deltaY)<3)return
  if(now()-wheelAt>.24&&!ride){
    if(!inside&&e.deltaY<0)pullBack()
    else moveTo(inside?level+Math.sign(e.deltaY):0)
  }
  if(Math.abs(e.deltaY)>8)wheelAt=now()
},{passive:true})
$('main').addEventListener('pointerdown',e=>{
  if(mode==='tour'&&!e.target.closest('nav,aside,a,button'))touchStart=[e.clientX,e.clientY]
})
addEventListener('pointerup',e=>{
  if(!touchStart||mode!=='tour')return
  const dx=e.clientX-touchStart[0],dy=e.clientY-touchStart[1]
  touchStart=null
  if(Math.max(Math.abs(dx),Math.abs(dy))<36)return
  ignoreClick=now()+.3
  if(Math.abs(dx)>Math.abs(dy))other(-Math.sign(dx))
  else if(!inside&&dy>0)pullBack()
  else if(!ride)moveTo(inside?level-Math.sign(dy):0)
})
addEventListener('keydown',e=>{
  if(e.target===alias&&e.key!=='Escape')return
  if(dialog.open||e.altKey||e.ctrlKey||e.metaKey)return
  if(e.key==='Escape'){
    if(transition||ride)skip()
    else if(mode==='tour')outside()
    else if(mode==='create'&&entered)enter()
  }
  if(e.key==='/'){e.preventDefault();browse()}
  if(mode!=='tour'||ride||e.target.tagName==='SELECT')return
  const actions={ArrowUp:()=>inside?moveTo(level-1):pullBack(),ArrowDown:()=>moveTo(inside?level+1:0),ArrowLeft:()=>other(-1),ArrowRight:()=>other(1),
    Home:()=>moveTo(0),End:()=>moveTo(floors.length-1),PageDown:()=>moveTo(level+3),PageUp:()=>moveTo(level-3)}
  if(actions[e.key]){e.preventDefault();actions[e.key]()}
  if(e.key==='Enter'&&e.target===document.body&&current)moveTo(level,chosen||floors[level][0])
})
function restore(){
  const link=snapshot()
  if(link){entered=true;arrive(link.st,link.b,link.r,true);return}
  const st=streets.find(s=>s.name==='Barcelona')||streets.find(s=>s.buildings.length)
  const b=st.buildings.find(b=>!b.university&&b.city===st.name)||st.buildings[0]
  street=st;current=b;inside=false;chosen=null;level=0;layout()
  if(saved)enter()
}
Promise.all(['../datos.json','../../fuentes/municipios.json'].map(url=>fetch(url).then(response=>response.json()))).then(([data,regions])=>{
  loadCatalogue(data,Object.keys(regions))
  distribute();restore();addEventListener('hashchange',restore)
}).catch(error=>{
  console.error(error)
  $('#enter').textContent='Recargar';button('enter',()=>location.reload())
  $('#quick').textContent='No se ha podido abrir el catálogo'
})


const rooms=$('#rooms')
let hall=[],wallTop=0,wallBottom=0,rail=0,visitCount=0
function layout(){
  floors=[];hall=[];back=null
  if(current){
    for(const e of current.events)floors.push([e])
    for(let i=0;i<current.groups.length;i+=2)floors.push(current.groups.slice(i,i+2))
  }
  $('aside').hidden=!current||!inside
  $('#empty').hidden=!!current
  $('#province').innerHTML=icon('pin')+'<span>'+esc(street.name)+'</span>'
  if(current){
    $('#building').innerHTML='<span>'+esc(current.label)+'<small>'+count(current.events.length,'evento')+' · '+count(current.groups.length,'grupo')+'</small></span>'
    $('#building').title='Ver todos los edificios'
    $('#prev').disabled=$('#next').disabled=street.buildings.length<2
  }
  decorate()
}
function enter(){
  save()
  if(!street){$('#enter').textContent='Entrando…';return}
  entered=true;setMode('tour');decorate();address(chosen);bell()
}
function arrive(st,b,r,direct=false){
  if(transition?.views)streetView=transition.views[1]
  street=st;current=b;ride=transition=chosen=null;level=0;inside=false
  setMode('tour');layout();address()
  if(r)moveTo(floors.findIndex(f=>f.includes(r)),r,direct)
}
function visit(st,b=st.buildings[0],r){
  if(dialog.open)dialog.close()
  if(!entered){save();entered=true}
  ride=transition=null
  if(st===street&&b===current){
    setMode('tour')
    if(r)moveTo(floors.findIndex(f=>f.includes(r)),r)
    else outside(true)
    return
  }
  if(reduced.matches||!street)return arrive(st,b,r,true)
  const trainRide=street!==st
  transition={st,b,r,direction:1,start:now(),duration:trainRide?2.05:1.45,vehicle:transport(street,st)}
  $('#travel h1').hidden=!trainRide
  $('#travel h1').textContent=trainRide?street.name+' → '+st.name:b.label
  setMode(trainRide?'train':'street');bell(510)
}
function other(delta){
  const a=street.buildings,i=a.indexOf(current)
  if(a.length>1){
    visit(street,a[(i+delta+a.length)%a.length])
    if(transition)transition.direction=delta
  }
}
function outside(all=false){
  if(!all&&chosen&&!chosen.isEvent&&floors[level].length>1)chosen=null
  else{inside=false;chosen=null;level=0}
  ride=null;$('#skip').hidden=true
  address(chosen);decorate();invalidate()
}
function moveTo(index,r=null,direct=false){
  if(!current||ride||!floors.length)return
  const dest=clamp(index,0,floors.length-1)
  if(inside&&dest===level&&!r)return
  const from=inside?level:floors.length
  const next=r||(floors[dest].length===1?floors[dest][0]:null)
  if(direct||reduced.matches){
    ride={dest,next};skip();return
  }
  ride={start:now(),from,dest,next,duration:from===dest?.44:Math.min(1.48,.78+Math.abs(dest-from)*.083)}
  rooms.hidden=true;$('#blocks').hidden=true;$('aside').hidden=true;$('#entrance').hidden=true;$('#skip').hidden=false
  back=null;invalidate();bell(215)
}
function skip(){
  if(transition){
    const {st,b,r}=transition
    return arrive(st,b,r,true)
  }
  if(ride){
    inside=true;level=ride.dest;chosen=ride.next;ride=null;visitCount++
    arrived=now();$('#skip').hidden=true;address(chosen)
    decorate();bell()
  }
  invalidate()
}
function dateProp(r){
  if(!r.isEvent)return r.nextEventAt?['Próximo evento',textDate(r.nextEventAt,true)]:r.lastActivityAt?['Última actividad',textDate(r.lastActivityAt,true)]:['Colectivo',r.network||r.kind||'Grupo']
  if(!r.start)return ['Fecha','Por confirmar']
  const d=new Date(r.start+'T12:00Z')
  const same=r.end&&r.end!==r.start&&r.start.slice(0,7)===r.end.slice(0,7)
  const range=same?'–'+Number(r.end.slice(8)):''
  const time=r.startAt&&r.timezone?eventTime(r).split(' · ')[1]?.split(' – ')[0]:''
  if(r.end&&r.end!==r.start&&!same)return ['Fecha',eventTime(r)]
  return [d.toLocaleDateString('es-ES',{month:'long',year:'numeric',timeZone:'UTC'}),d.getUTCDate()+range+(time?' · '+time:'')]
}
const sourceIcons=[
 'M3 5h18v14H3zM3 6l9 7 9-7M3 19l7-7m4 0 7 7',
 'M4 3h16v13H4zM1 20h22M8 16v4m8-4v4M10 12l4-5',
 'M3 5l4-2 4 5-3 3q2 4 6 6l3-3 5 4-2 4Q6 21 3 5Z'
]
function decor(r){
  const event=r.isEvent,org=groups.get(r.organizationId)
  const family=['mailLink','laptopLink','phoneLink'].indexOf(forms[r.layout][5])
  const location=event?(r.modality==='online'?'En línea':[r.venue,r.city].filter(Boolean).join(' · ')||unknown):
    (r.cityBasis==='university'?'≈ ':'')+(r.cities?.join(' · ')||r.city||unknown)+(r.cityBasis==='university'?' (aproximada)':'')
  const owner=event?r.organizer||org?.name||'Sin confirmar':r.university||r.network||r.kind||'Grupo'
  const state=event?(r.eventState==='confirmed'?'Confirmado':'Sin confirmar'):
    r.activity==='confirmed'?'Actividad confirmada':r.activity==='listed'?'? Solo figura en el censo':'? Actividad sin confirmar'
  const [month,day]=dateProp(r)
  let source=''
  try{
    const url=new URL(r.url)
    icons.source=sourceIcons[family]
    if(['https:','http:'].includes(url.protocol))source='<a class="source" target="_blank" rel="noopener noreferrer" href="'+esc(url.href)+'">'+icon('source')+' Ver fuente&nbsp;↗</a>'
  }catch{}
  return '<div class="decor"><h1>'+esc(r.name)+'</h1>'+
    '<div class="date"><small>'+esc(month)+'</small><b>'+esc(day)+'</b></div>'+
    '<div class="where">'+icon('pin')+'<span>'+esc(location)+'</span></div>'+
    '<div class="host"><small>'+esc(event?'Organiza':r.university?'Universidad':'Comunidad')+'</small>'+esc(owner)+'</div>'+
    '<div class="stamp">'+esc(state)+'</div></div>'+source
}
function decorate(){
  overview=0;tour.classList.remove('far')
  back=null;hall=[];rooms.replaceChildren()
  rooms.hidden=!current||!inside
  $('#entrance').hidden=!current||inside
  $('#outside').hidden=!inside
  $('#blocks').hidden=!current||inside
  $('aside').hidden=!current||!inside
  if(!current||mode!=='tour')return
  wallTop=0;wallBottom=height
  rail=width<690?Math.max(62,width*.18):clamp(width*.165,115,280)
  if(height<465&&width>height)rail=Math.max(rail,160)
  tour.style.setProperty('--shaft',rail+'px')
  $('#outside').hidden=!inside
  $('#up').disabled=!inside||level===0
  $('#down').disabled=inside&&level===floors.length-1
  $('#directory b').textContent=inside?fmt(floors.length-level):'PB'
  $('aside').className=inside?'panel':'intercom'
  $('aside').classList.toggle('wood',current.style===0)
  if(!inside){placeControls();return}
  const group=chosen?[chosen]:floors[level]
  rooms.className=chosen?'one':'several'
  $('#status').textContent='Planta '+(floors.length-level)+' · '+group.map(r=>r.name).join(' · ')
  for(const r of group){
    const el=document.createElement('section')
    el.className='set'
    if(chosen)el.innerHTML=decor(r)
    else{
      const b=document.createElement('button');b.className='door'
      b.innerHTML='<span>'+esc(badge(r)+r.name)+'</span>'+icon('right')
      b.onclick=()=>{if(now()>ignoreClick)moveTo(level,r)}
      el.append(b)
    }
    rooms.append(el)
  }
  hall=group.map((r,i)=>{
    const el=rooms.children[i]
    const x=rail+el.offsetLeft,y=wallTop+el.offsetTop,w=el.clientWidth,h=el.clientHeight
    return stageGeometry(r,el,x,y,w,h,!!chosen)
  })
}
button('prev',()=>other(-1));button('next',()=>other(1))
button('outside',()=>outside(true));button('entrance',()=>moveTo(0))
button('up',()=>moveTo(level-1));button('down',()=>moveTo(inside?level+1:0))

button('skip',skip)
button('directory',()=>{
  if(ride)return
  dialog.className='controls';$('#heading').textContent='Ascensor'
  const results=$('#results'),query=$('#query')
  $('#tabs').hidden=true;query.hidden=true;query.value=''
  const display=()=>{
    results.innerHTML='<button data-floor="-1"><b>PB</b><span>Calle · '+esc(street.name)+'</span></button>'+floors.map((f,i)=>
      '<button data-floor="'+i+'" aria-pressed="'+(inside&&level===i)+'"><b>'+fmt(floors.length-i)+'</b><span>'+esc(f.map(r=>r.name).join(' · '))+'</span></button>').join('')
    results.scrollTop=0
  }
  results.onclick=e=>{
    const b=e.target.closest('button')
    if(b){dialog.close();+b.dataset.floor<0?outside(true):moveTo(+b.dataset.floor)}
  }
  query.oninput=display;query.onkeydown=e=>{if(e.key==='Enter')results.querySelector('button')?.click()}
  display();dialog.showModal();(results.querySelector('[aria-pressed=true]')||results.firstChild).focus()
})
function drawTour(t){
  if(transition){
    const elapsed=t-transition.start
    if(reduced.matches)return skip()
    if(elapsed>=transition.duration)return arrive(transition.st,transition.b,transition.r)
    const p=elapsed/transition.duration
    if(mode==='street')return walkStreet(t,p)
    if(!back)back=surface(width,height,dpr,()=>{
      town(width,height)
    })
    c.drawImage(back,0,0,width,height)
    journey(transition.vehicle,p)
    return
  }
  if(ride){
    const p=(t-ride.start)/ride.duration
    if(p>=1){skip();return drawTour(t)}
    return inTransit(p,t)
  }
  if(!inside&&current)return facade(t)
  if(!current){
    if(!back)back=surface(width,height,dpr,()=>town(width,height))
    c.drawImage(back,0,0,width,height)
    {
      box(0,height*.68,width,height*.4,light,3)
      for(const dir of [-1,1])box(width/2+dir*Math.min(140,width*.13),height*.45,12,height*.25,hatch)
      at(width/2,height*.78,1,()=>person(avatar,t));cat(width/2+90,height*.78,1,t)
    }
    return
  }
  if(!back)back=surface(width,height,dpr,()=>{
    box(0,0,width,height,K,0)
    shaft(0,wallTop,rail,wallBottom-wallTop,0)
    for(const area of hall){
      const {x,y,w,h}=area
      clip(x,y,w,h,()=>{
        interior(area)
        box(x,y,w,h,null,6)
      })
    }
  })
  c.drawImage(back,0,0,width,height)
  const elapsed=reduced.matches?5:t-arrived
  for(const {r,x,y,w,h,logical,scale,sy,sx} of hall){
    clip(x,sy,w,264*scale,()=>at(sx,sy,scale,()=>{
      scene(r,logical,t)
      if(elapsed<1.3)signal(r,logical,t)
      if(elapsed<1.6)for(let j=0;j<4;j++)sparkle(40+j*26,131+sin(t*5+j)*21,sin(PI*elapsed/1.6)*1.25)
    }))
  }
  lift(t,elapsed)
  if(!reduced.matches)surprise(t,elapsed)
}
