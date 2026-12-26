function createCalendar(params){
  const el=id=>document.getElementById(id)
  const make=(tag,cls,text)=>{
    const node=document.createElement(tag)
    node.className=cls
    node.textContent=text
    return node
  }
  const format=(date,opts)=>new Intl.DateTimeFormat('es-ES',{timeZone:'UTC',...opts}).format(new Date(date))
  const iso=d=>new Date(d).toISOString().slice(0,10)
  const start=key=>Date.parse(key+'-01T00:00:00Z')
  const today=()=>new Date().toLocaleDateString('sv-SE',{timeZone:'Europe/Madrid'})
  const currentMonth=()=>today().slice(0,7)
  const allowedMonth=key=>key>=currentMonth()?key:currentMonth()
  const shift=n=>{
    const d=new Date(start(month))
    d.setUTCMonth(d.getUTCMonth()+n)
    return iso(d).slice(0,7)
  }
  const fields=['locationFilter','region','province','city']
  const placeholders=['Todas las ubicaciones','Todas las comunidades','Todas las provincias','Todos los municipios']
  const categories=['Hackathons','Charlas','Talleres','Conferencias','Meetups','CTF','Competiciones']
  const value=(e,k)=>k==='locationFilter'?(e.town?'Con municipio':e.city):k==='city'?e.town:e[k]
  let area=null
  let active=params.get('vista')==='calendario',loaded=false
  let month=params.get('mes')||'',day=params.get('dia')||''
  if(!/^20\d\d-(0[1-9]|1[0-2])$/.test(month))month=today().slice(0,7)
  month=allowedMonth(month)
  if(day!=='pendientes'&&(!day.startsWith(month+'-')||!Number.isFinite(Date.parse(day))||iso(day)!==day))day=''
  for(const type of params.getAll('tipo'))if(categories.includes(type))kinds.add(type)
  el('query').value=params.get('q')||''
  const matches=(e,keys=fields)=>keys.every(k=>!el(k).value||value(e,k)===el(k).value)
  function options(from=0){
    fields.forEach((key,i)=>{
      if(i<from)return
      const input=el(key),selected=loaded?input.value:params.get(key)
      const rows=agenda.filter(e=>matches(e,fields.slice(0,i)))
      const values=[...new Set(rows.map(e=>value(e,key)).filter(Boolean))].sort((a,b)=>a.localeCompare(b,'es'))
      input.replaceChildren(new Option(placeholders[i],''))
      for(const v of values)input.add(new Option(v,v))
      input.value=values.includes(selected)?selected:''
      input.disabled=!values.length
    })
  }
  function write(id){
    if(!loaded||!location.protocol.startsWith('http'))return
    const url=new URLSearchParams()
    if(tab!=='events')url.set('tab',tab)
    if(active)url.set('vista','calendario')
    if(active||month!==today().slice(0,7))url.set('mes',month)
    for(const key of fields)if(el(key).value)url.set(key,el(key).value)
    for(const type of kinds)url.append('tipo',type)
    if(el('query').value)url.set('q',el('query').value)
    if(day&&active)url.set('dia',day)
    if(id)url.set('evento',id)
    const target=location.pathname+(url.size?'?'+url:'')+(id?'#'+id:'')
    if(target!==location.pathname+location.search+location.hash)history.replaceState(null,'',target)
  }
  function panel(open){
    el('geo').hidden=!open
    el('zone').setAttribute('aria-expanded',open)
  }
  function switchView(show){
    if(!show){
      day=''
      panel(false)
    }
    active=show
    el('zone').hidden=!active
    document.body.classList.toggle('calendar-mode',active)
    el('mapView').setAttribute('aria-pressed',!active)
    el('calView').setAttribute('aria-pressed',active)
    el('calendar').hidden=!active
    el('map').parentElement.inert=active
    document.title=(active?'Calendario':'Mapa')+' de eventos tecnológicos en España · OSIX Action'
  }
  switchView(active)
  function dismiss(){
    if(showing)closeEvent(false)
  }
  el('mapView').onclick=()=>{dismiss();switchView(false);map?.resize();refresh()}
  el('calView').onclick=()=>{
    dismiss()
    if(active)return
    area=map&&map.getZoom()>map.getMinZoom()+.01?map.getBounds():null
    switchView(true)
    refresh()
  }
  el('areaOnly').onclick=()=>{dismiss();area=null;refresh()}
  el('zone').onclick=()=>panel(el('geo').hidden)
  el('done').onclick=()=>panel(false)
  document.addEventListener('click',e=>{if(!e.target.closest('#zone,#geo'))panel(false)})
  document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!el('geo').hidden){panel(false);el('zone').focus()}})
  function clearGeo(){
    area=null
    fields.forEach(k=>el(k).value='')
    options()
  }
  el('allSpain').onclick=()=>{dismiss();clearGeo();panel(false);refresh()}
  fields.forEach((key,i)=>el(key).onchange=()=>{
    dismiss()
    area=null
    fields.slice(i+1).forEach(k=>el(k).value='')
    options(i+1)
    refresh()
  })
  function showMonth(key){
    dismiss()
    day=''
    month=allowedMonth(key)
    refresh()
  }
  function choose(date){
    if(showing)closeEvent(false)
    day=day===date?'':date
    refresh()
    el('grid').querySelector('[data-day="'+date+'"] .number')?.focus({preventScroll:true})
  }
  el('prev').onclick=()=>showMonth(shift(-1))
  el('next').onclick=()=>showMonth(shift(1))
  el('today').onclick=()=>showMonth(today().slice(0,7))
  el('pending').onclick=()=>choose('pendientes')
  for(const type of categories){
    const button=make('button','',type)
    button.dataset.type=type
    button.onclick=()=>selectKind(type)
    el('legend').append(button)
  }
  const overlaps=(e,d)=>e.start?e.start<=d&&(e.end||e.start)>=d:e.expectedStart<=d&&e.expectedEnd>=d
  const rows=list=>list.filter(e=>day==='pendientes'?!e.start:day?overlaps(e,day):
    !e.start?e.expectedMonth===month:e.start<shift(1)+'-01'&&(e.end||e.start)>=month+'-01')
  function draw(list){
    if(month<currentMonth()){month=currentMonth();day=''}
    el('prev').disabled=month===currentMonth()
    if(!showing)write()
    const zone=fields.map(k=>el(k).value).filter(Boolean).pop()
    el('zone').lastElementChild.textContent=zone||'Zona'
    el('zone').title=zone||'Filtrar por territorio'
    el('zone').classList.toggle('chosen',!!zone)
    if(!active)return
    el('areaOnly').hidden=!area
    for(const b of el('legend').children)b.setAttribute('aria-pressed',kinds.has(b.dataset.type))
    const first=start(month),ms=86400000
    const label=format(first,{month:'long',year:'numeric'}).replace(' de ',' ')
    el('month').textContent=label[0].toUpperCase()+label.slice(1)
    const grid=el('grid')
    grid.replaceChildren()
    for(const d of ['Lun','Mar','Mié','Jue','Vie','Sáb','Dom'])grid.append(make('div','weekday',d))
    const offset=(new Date(first).getUTCDay()+6)%7
    const count=7*Math.ceil(((start(shift(1))-first)/ms+offset)/7)
    const current=today()
    const pendingMonth=list.filter(e=>!e.start&&e.expectedMonth===month)
    const notices=el('monthPending')
    notices.replaceChildren()
    notices.hidden=!pendingMonth.length
    for(const event of pendingMonth){
      const button=make('button','',event.name+' · '+event.expected+' ↗')
      button.onclick=e=>openEvent(e,event)
      notices.append(button)
    }
    let any=!!pendingMonth.length
    for(let n=0;n<count;n++){
      const date=iso(first+(n-offset)*ms)
      if(!date.startsWith(month)){grid.append(make('div','out',''));continue}
      const events=list.filter(e=>overlaps(e,date))
      if(events.length)any=true
      const box=make('div','day'+(day===date?' selected':''),'')
      box.dataset.day=date
      const number=make('button','number',Number(date.slice(8)))
      number.setAttribute('aria-label',format(date,{dateStyle:'long'})+' · '+events.length+' eventos')
      number.setAttribute('aria-pressed',day===date)
      if(date===current)number.setAttribute('aria-current','date')
      box.append(number)
      for(const event of events.slice(0,2)){
        const label=event.town?event.name:event.city+' · '+event.name
        const button=make('button',event.start?'entry':'entry tentative',label)
        button.dataset.type=event.type
        button.title=event.name+' · '+event.city+(event.start?'':' · Fecha prevista')
        button.onclick=e=>{e.stopPropagation();openEvent(e,event)}
        box.append(button)
      }
      if(events.length>2)box.append(make('button','more','+'+(events.length-2)))
      box.onclick=()=>choose(date)
      grid.append(box)
    }
    const pending=list.filter(e=>!e.start).length
    el('pending').hidden=!pending
    el('pending').textContent='Fecha por confirmar ('+pending+')'
    el('pending').setAttribute('aria-pressed',day==='pendientes')
    const next=list.filter(e=>e.start>=shift(1)+'-01').map(e=>e.start).sort()[0]
    el('jump').hidden=any||!next
    if(next){
      el('jump').textContent='Ir a '+format(next,{month:'long',year:'numeric'})+' →'
      el('jump').onclick=()=>showMonth(next.slice(0,7))
    }
  }
  setInterval(()=>{if(active&&month<currentMonth())showMonth(currentMonth())},60000)
  return {draw,write,rows,
    matches:e=>!active||matches(e)&&(!area||e.xy&&area.contains(e.xy)),
    forEvent(e){
      if(!active){
        area=null
        day=overlaps(e,day)?day:e.start||e.expectedStart||''
        month=allowedMonth(day.slice(0,7)||e.expectedMonth)
        if(day&&!day.startsWith(month))day=''
      }
      switchView(!active)
    },
    load(){options();loaded=true},
    get day(){return day},get active(){return active},
    filtered:()=>active&&(fields.some(k=>el(k).value)||day||area),
    label:()=>day==='pendientes'?'Fecha por confirmar':day?format(day,{day:'numeric',month:'long'}):'',
    clearDay:()=>showMonth(month),reset(){clearGeo();day=''}}
}
