import {mural} from './mural.js';
import {print,assignLayouts} from './tinta.js';

const $=selector=>document.querySelector(selector);
const stage=$('#stage'), canvas=$('canvas'), screen=canvas.getContext('2d',{alpha:false});
const query=$('#query'), scrub=$('#scrub');
const reduced=matchMedia('(prefers-reduced-motion: reduce)');
let events=[], orgs=[], index=0, frame, sheet, wall;
const number=n=>String(n).padStart(2,'0');
const dateKey=d=>[d.getFullYear(),number(d.getMonth()+1),number(d.getDate())].join('-');
const today=dateKey(new Date());
function status(e) {
  if(!e.start) return '';
  if((e.end||e.start)<today) return 'Pasado · ';
  if(e.start===today) return 'Hoy · ';
  return e.start<today?'En curso · ':'';
}
const displayDate=date=>new Date(date+'T12:00:00').toLocaleDateString('es-ES',{day:'numeric',month:'short',year:'numeric'}).replaceAll(' de ',' ');
const count=n=>new Intl.NumberFormat('es-ES',{useGrouping:'always'}).format(n);

function source(item) {
  const a=document.createElement('a');
  if(!/^https?:\/\//i.test(item.url)) return document.createTextNode('Sin enlace');
  a.href=item.url;
  a.target='_blank';
  a.rel='noopener noreferrer';
  a.innerHTML='Ver fuente <svg viewBox="0 0 32 32" aria-hidden="true"><path d="M3 29 28 4M5 4H28V27"/></svg>';
  return a;
}
function setText(id,text) {
  $('#'+id).textContent=text;
}
function details(e) {
  setText('title',e.name);
  setText('kind',e.type);
  setText('state',status(e)+(e.eventState==='confirmed'?'Confirmado':'Sin confirmar'));
  setText('date',e.start?displayDate(e.start)+(e.end&&e.end!==e.start?' – '+displayDate(e.end):''):'Fecha por confirmar');
  const hour=e.startAt && e.timezone && new Date(e.startAt).toLocaleTimeString('es-ES',{timeZone:e.timezone,hour:'2-digit',minute:'2-digit',timeZoneName:'short'});
  setText('time',hour||'Hora por confirmar');
  setText('city',e.city||(e.modality==='online'?'En línea':'Ciudad por confirmar'));
  setText('venue',e.venue||(e.modality==='online'?'':'Sede por confirmar'));
  const org=orgs.find(o=>o.id===e.organizationId);
  setText('org',e.organizer||org?.name||'Sin confirmar');
  if(org){
    const button=document.createElement('button');
    button.textContent=$('#org').textContent+' →';
    button.title='Ver en el mural';
    button.onclick=()=>openWall('city',org);
    $('#org').replaceChildren(button);
  }
  $('#source').replaceChildren(source(e));
  $('output').textContent=number(index+1)+' / '+number(events.length);
  scrub.max=events.length;
  scrub.value=index+1;
}

function ruler(dark) {
  const ticks=document.createElement('canvas');
  ticks.width=scrub.clientWidth*2;
  ticks.height=76;
  const c=ticks.getContext('2d');
  c.fillStyle=dark?'white':'black';
  events.forEach((e,i)=>{
    const height=i%5?20:36;
    c.fillRect(Math.round(5+i*(ticks.width-12)/Math.max(1,events.length-1)),38-height/2,2,height);
  });
  scrub.style.setProperty('--ticks','url('+ticks.toDataURL()+')');
}

// La misma tira se pliega sobre su eje y se despliega mostrando el reverso.
// Ondas distintas según el sentido de corte. El último fotograma es la impresión original.
function turn(before,after,style,dir) {
  stopLens();
  cancelAnimationFrame(frame);
  frame=null;
  const w=after.width,h=after.height;
  if (reduced.matches || before===after) return screen.drawImage(after,0,0);
  const start=performance.now(), n=style===0?32:21, horizontal=style!==1;
  // Corte en onda: cada franja que sale arrastra la del cartel entrante.
  function wave(a,len,t,u) {
    const k=(1-Math.cos(Math.PI*u))/2;
    const seam=Math.round(w*(dir===1?1-k:k));
    const stretch=1+.44*Math.sin(Math.PI*u)*(.5+.5*Math.cos(t*7));
    function piece(src,left,right,origin) {
      if(right<=left) return;
      screen.save();
      screen.beginPath();
      screen.rect(left,a,right-left,len);
      screen.clip();
      screen.drawImage(src,0,a*src.height/h,src.width,len*src.height/h,origin,a,w*stretch,len);
      screen.restore();
    }
    const width=w*stretch;
    if(dir===1) {
      piece(before,0,seam,seam-width);
      piece(after,seam,w,seam);
    } else {
      piece(after,0,seam,seam-width);
      piece(before,seam,w,seam);
    }
  }
  function tick(now) {
    const p=Math.min(1,(now-start)/(before?700:720));
    if(p>=1) {frame=null;screen.drawImage(after,0,0);return;}
    screen.fillStyle='black';
    screen.fillRect(0,0,w,h);
    for(let i=0;i<n;i++) {
      const t=i/(n-1), span=horizontal?h:w;
      const a=Math.round(i*span/n), len=Math.round((i+1)*span/n)-a;
      const delay=style===0?t:style===1?Math.abs(t-.5)*2:.5+.5*Math.sin(t*7);
      const u=Math.max(0,Math.min(1,p*1.52-delay*.52));
      if(before&&style===2) {
        wave(a,len,t,u);
        continue;
      }
      const phase=before?Math.PI*u:Math.PI*(.5+u*.5);
      const scale=Math.abs(Math.cos(phase)), shift=Math.sin(phase)*dir;
      const src=before && u<.5?before:after;
      screen.save();
      if(horizontal) {
        screen.translate(w/2+w*shift*(style===2?(t-.5)*.8:Math.sin(t*6)*.14),a+len/2);
        screen.scale(scale,1);
        screen.drawImage(src,0,a*src.height/h,src.width,len*src.height/h,-w/2,-len/2,w,len);
      } else {
        screen.translate(a+len/2,h/2+shift*h*.24*(i%2?1:-1));
        screen.scale(1,scale);
        screen.drawImage(src,a,0,len,src.height,-len/2,-h/2,len,h);
      }
      screen.restore();
    }
    frame=requestAnimationFrame(tick);
  }
  frame=requestAnimationFrame(tick);
}
function show(next,instant=false,dir=1) {
  if(!events.length) return;
  $('#clear').hidden=true;
  if(!$('#mural').hidden) {
    sheet=null;
    query.value='';
    query.blur();
  }
  tabs(false);
  index=(next+events.length)%events.length;
  const e=events[index], {layout,dark}=e;
  $('#message').hidden=$('#mural').hidden=true;
  $('#poster').hidden=false;
  document.body.classList.toggle('dark',dark);
  details(e);
  ruler(dark);
  const old=sheet;
  sheet=document.createElement('canvas');
  const dpr=Math.min(devicePixelRatio,2);
  sheet.width=Math.round(stage.clientWidth*dpr);
  sheet.height=Math.round(stage.clientHeight*dpr);
  print(sheet,e,layout,dark);
  if(canvas.width!==sheet.width || canvas.height!==sheet.height) {
    canvas.width=sheet.width;
    canvas.height=sheet.height;
  }
  turn(instant?sheet:old,sheet,(dir===1?index:index+1)%3,dir);
  history.replaceState(null,'','#evento='+encodeURIComponent(e.id));
}
function step(n) {
  if(!$('#poster').hidden) show(index+n,false,n);
}
$('#prev').onclick=()=>step(-1);
$('#next').onclick=()=>step(1);
scrub.oninput=()=>show(Number(scrub.value)-1,true);
let last=-Infinity;
window.addEventListener('wheel',e=>{
  if($('#poster').hidden||e.ctrlKey||Math.abs(e.deltaY)<4||$('#poster').scrollHeight>$('#poster').clientHeight+1) return;
  e.preventDefault();
  if(performance.now()-last>630) {
    last=performance.now();
    step(Math.sign(e.deltaY));
  }
},{passive:false});
// Lente de tipos. Solo recalcula las tiras afectadas mientras se mueve el puntero.
let lens, center=.5, target=.5, strength=0, goal=0;
function stopLens() {
  cancelAnimationFrame(lens);
  lens=null;
  strength=goal=0;
}
function bend() {
  const {width:w,height:h}=sheet;
  center+=(target-center)*.25;
  strength+=(goal-strength)*.25;
  const resting=Math.abs(center-target)<.002 && Math.abs(goal-strength)<.01;
  lens=resting?null:requestAnimationFrame(bend);
  if(resting&&!goal) return screen.drawImage(sheet,0,0);
  const mid=center*w, radius=w*.24;
  let left=Math.max(0,Math.floor(mid-radius));
  const end=Math.min(w,Math.ceil(mid+radius)), step=Math.ceil(w/350);
  let edge=left;
  if(left) screen.drawImage(sheet,0,0,left,h,0,0,left,h);
  while(left<end){
    const right=Math.min(left+step,end), d=(right-mid)/radius;
    const dest=right===end?end:Math.round(right+strength*radius*.26*d*(1-d*d)**2*Math.min(1,center*5,(1-center)*5));
    screen.drawImage(sheet,left,0,right-left,h,edge,0,dest-edge,h);
    left=right;
    edge=dest;
  }
  if(end<w) screen.drawImage(sheet,end,0,w-end,h,end,0,w-end,h);
}
stage.onpointermove=e=>{
  if(frame||reduced.matches||e.pointerType!=='mouse'||e.buttons) return;
  target=e.offsetX/stage.clientWidth;
  if(!strength) center=target;
  goal=1;
  lens??=requestAnimationFrame(bend);
};
stage.onpointerleave=()=>{
  goal=0;
  if(strength) lens??=requestAnimationFrame(bend);
};
let touch;
stage.onpointerdown=e=>{
  touch=e;
  stage.setPointerCapture(e.pointerId);
};
stage.onpointerup=e=>{
  if(!touch) return;
  const dx=touch.clientX-e.clientX,dy=touch.clientY-e.clientY;
  if(Math.max(Math.abs(dx),Math.abs(dy))>35) step(Math.sign(Math.abs(dx)>Math.abs(dy)?dx:dy));
  touch=null;
};
document.addEventListener('keydown',e=>{
  if(!wall || e.altKey||e.ctrlKey||e.metaKey) return;
  if(e.key==='Escape') {
    e.preventDefault();
    query.blur();
    if(!$('#mural').hidden&&wall.clearSelection()) return;
    if(query.value) {
      query.value='';
      openWall();
    } else if(!$('#mural').hidden) show(index);
    return;
  }
  if(e.target===query) {
    if(e.key==='Enter'&&query.value) {e.preventDefault();query.blur();wall.first();}
    return;
  }
  if(e.target===scrub) return;
  if(e.key==='/') {e.preventDefault();query.focus();return;}
  if($('#poster').hidden) return;
  if(['ArrowRight','ArrowDown','PageDown'].includes(e.key)) step(1);
  if(['ArrowLeft','ArrowUp','PageUp'].includes(e.key)) step(-1);
});
window.onresize=()=>{
  if (!$('#poster').hidden) show(index,true);
};

function tabs(wallActive) {
  $('#posters').setAttribute('aria-pressed',!wallActive);
  $('#wall').setAttribute('aria-pressed',wallActive);
}
function openWall(by,org) {
  cancelAnimationFrame(frame);
  stopLens();
  tabs(true);
  $('#clear').hidden=!query.value;
  wall.draw(by,org);
}
function restore() {
  const params=new URLSearchParams(location.hash.slice(1));
  if(params.has('mural') || !events.length) {
    query.value=params.get('q')||'';
    openWall(params.get('mural'),orgs.find(o=>o.id===params.get('grupo')));
  } else show(Math.max(0,events.findIndex(e=>e.id===params.get('evento'))));
}

async function load() {
  const [data]=await Promise.all([
    fetch('../datos.json').then(r=>r.json()),
    document.fonts.load('800 160px Jakarta')
  ]);
  orgs=data.organizations;
  const group=e=>!e.start?1:(e.end||e.start)<today?2:0;
  events=data.events.sort((a,b)=>group(a)-group(b)||(a.start||'').localeCompare(b.start||'')*(group(a)===2?-1:1));
  $('#posters sup').textContent=count(events.length);
  $('#wall sup').textContent=count(orgs.length);
  assignLayouts(events);
  wall=mural(orgs,events,{source,displayDate,count,show,query,status});
  $('#posters').disabled=!events.length;
  $('#posters').onclick=()=>show(index);
  $('#wall').onclick=()=>openWall();
  query.oninput=()=>openWall();
  $('#clear').onclick=()=>{query.value='';openWall();query.focus();};
  window.onhashchange=restore;
  restore();
}
load().catch(error=>{
  console.error(error);
  $('#message').hidden=false;
  setText('message','No se pudo cargar el catálogo.');
});
