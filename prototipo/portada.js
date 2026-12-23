(()=>{
  const $=selector=>document.querySelector(selector)
  const frame=$('#eventos iframe'),input=$('#findAll'),features=$('#features')
  const modes=[...document.querySelectorAll('[data-mode]')]
  const today=()=>new Date().toLocaleDateString('sv-SE',{timeZone:'Europe/Madrid'})
  const fmt=(value,options)=>new Date(value).toLocaleDateString('es-ES',{timeZone:'Europe/Madrid',...options})
  const normal=value=>value.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase()
  const make=(tag,value,cls)=>{
    const el=document.createElement(tag)
    if(value)el.textContent=value
    if(cls)el.className=cls
    return el
  }
  let data,revision,loading=false,limit=6,newsLimit=3,mode='list',ready=false,pending
  const topics=new Set()
  function switchMode(next,after){
    mode=next
    const list=next==='list'
    frame.hidden=list
    $('#dates').hidden=!list
    for(const button of modes)button.setAttribute(button.tagName==='BUTTON'?'aria-pressed':'aria-current',button.dataset.mode===mode)
    pending=after
    if(list)return
    if(!frame.hasAttribute('src')){
      frame.src='campus.html'+(mode==='calView'?'?vista=calendario':'')
    }else if(ready)applyMode()
  }
  function applyMode(){
    const doc=frame.contentDocument
    if(!doc||frame.hidden)return
    const control=doc.getElementById(mode)
    if(control?.getAttribute('aria-pressed')!=='true')control?.click()
    frame.contentWindow.dispatchEvent(new Event('resize'))
    const action=pending
    pending=null
    if(action)action(doc)
  }
  frame.addEventListener('load',()=>{
    if(!frame.hasAttribute('src'))return
    ready=true
    for(const id of ['mapView','calView']){
      frame.contentDocument?.getElementById(id)?.addEventListener('click',()=>{
        mode=id
        modes.slice(1).forEach(b=>b.setAttribute('aria-current',b.dataset.mode===id))
      })
    }
    applyMode()
  })
  modes.forEach(b=>b.onclick=e=>{
    if(e.ctrlKey||e.metaKey||e.shiftKey)return
    e.preventDefault()
    switchMode(b.dataset.mode)
  })
  function launch(after){
    switchMode('mapView',after)
    $('#eventos').scrollIntoView({block:'start'})
  }
  $('.subscribe').onclick=e=>{
    if(e.ctrlKey||e.metaKey||e.shiftKey)return
    e.preventDefault()
    launch(doc=>doc.getElementById('mail')?.click())
  }
  if(new URLSearchParams(location.search).has('newsletter'))launch(doc=>doc.getElementById('mail')?.click())

  function poster(event){
    const link=make('a','','spot')
    link.href='campus.html?evento='+encodeURIComponent(event.id)
    const info=make('div','','spot-info')
    info.append(make('span',[event.expected||event.start,event.city].filter(Boolean).join(' · ')),make('b','↗'))
    link.append(ActionArt.has(event)?ActionArt.poster(event):event.name,info)
    link.onclick=e=>{
      if(e.ctrlKey||e.metaKey||e.shiftKey)return
      e.preventDefault()
      launch(()=>frame.contentWindow.postMessage({type:'osix-event',id:event.id},location.origin))
    }
    return link
  }
  function eventRow(e){
    const a=make('a','','entry')
    a.href='agenda/eventos/'+encodeURIComponent(e.id)+'/'
    const date=make('time',e.start?e.start.slice(-2):'—')
    if(e.start)date.dateTime=e.start
    date.append(make('small',e.start?fmt(e.start,{month:'short'}).replace('.',''):'S/F'))
    const badge=make('span','','badge')
    badge.setAttribute('aria-hidden','true')
    const brand=data.brands[e.id]
    if(brand?.logo){
      const img=make('img')
      img.alt=''
      img.src=brand.logo
      if(brand.dark)badge.classList.add('dark')
      badge.append(img)
    }else badge.textContent=({Hackathons:'</>',CTF:'⚑',Competiciones:'⌘',Conferencias:'◎'})[e.type]||'✳'
    const body=make('div')
    const type=e.type==='Hackathons'?'Hackathon':e.type
    body.append(make('em',[type,e.modality==='online'?e.region:e.city].filter(Boolean).join(' · ')),make('strong',e.name))
    const range=e.start&&e.end&&e.end!==e.start?new Intl.DateTimeFormat('es-ES',{day:'numeric',month:'short',timeZone:'UTC'}).formatRange(new Date(e.start),new Date(e.end)):''
    const extra=[e.expected||range,e.place?.venue||(e.organizer!==e.name?e.organizer:'')].filter(Boolean).join(' · ')
    if(extra)body.append(make('small',extra))
    a.append(date,badge,body,make('b','↗'))
    return a
  }
  function render(){
    if(!data)return
    const terms=normal(input.value.trim()).split(/\s+/)
    const matches=(...parts)=>terms.every(t=>normal(parts.join(' ')).includes(t))
    const events=data.agenda.events.filter(e=>(!e.end||e.end>=today())&&(!topics.size||topics.has(e.type))
      &&matches(e.name,e.city,e.region,e.province,e.place?.venue,e.organizer,e.type,e.expected))
    $('#rows').replaceChildren(...events.slice(0,limit).map(eventRow))
    if(!events.length)$('#rows').append(make('p','No hay eventos con esa búsqueda. Prueba otra ciudad o categoría.'))
    $('#moreEvents').hidden=events.length<=limit
    const day=today()
    const community=(data.agenda.community||[]).filter(n=>!n.end||n.end>=day)
    const requests=community.filter(n=>n.kind==='Visita bajo reserva')
    const updates=[...community.filter(n=>n.kind!=='Visita bajo reserva'),...data.agenda.headlines]
    // Reservar sitio para las noticias aunque haya decenas de visitas disponibles.
    const news=[]
    for(let i=0;i<requests.length||i*2<updates.length;i++){
      news.push(...updates.slice(i*2,i*2+2))
      if(requests[i])news.push(requests[i])
    }
    const sections=[
      ['press',news.filter(n=>matches(n.source,n.title,n.city,n.kind||'')),newsLimit],
      ['clubs',data.orgs.organizations.filter(o=>matches(o.name,o.kind,o.city,o.university?.name,o.region)),4],
      ['ventures',data.startups.startups.filter(o=>matches(o.name,o.programOrHackathon,o.university?.name)),4]
    ]
    for(const [id,items,max] of sections){
      const target=$('#'+id)
      if(id==='press')$('#moreNews').hidden=items.length<=max
      target.replaceChildren(...items.slice(0,max).map(o=>{
        const link=make('a')
        const press=id==='press'
        if(press){
          link.href=o.url
          link.target='_blank'
          link.rel='noopener noreferrer'
        }else link.href=(id==='clubs'?'organizaciones/':'startups/')+encodeURIComponent(o.id)+'/'
        let note=[o.city||o.university?.name,o.kind||o.programOrHackathon]
        if(press){
          note=o.kind==='Visita bajo reserva'
            ? [o.source,o.city,'Fecha a acordar']
            : [o.source,o.start&&o.city,fmt(o.start||o.published,{day:'numeric',month:'short'})]
        }
        link.append(make('small',note.filter(Boolean).join(' · ')),make('strong',(o.title||o.name)+' ↗'))
        return link
      }))
      if(!items.length)target.append(make('p','Sin coincidencias.'))
    }
  }
  function filters(){
    const types=[...new Set(data.agenda.events.map(e=>e.type))]
    for(const type of topics)if(!types.includes(type))topics.delete(type)
    const group=$('.topics')
    const buttons=['',...types].map(type=>{
      const b=make('button',type||'Todos')
      b.onclick=()=>{
        if(!type)topics.clear()
        else if(topics.has(type))topics.delete(type)
        else topics.add(type)
        limit=6
        sync()
        render()
      }
      return b
    })
    function sync(){buttons.forEach((b,i)=>b.setAttribute('aria-pressed',i===0?!topics.size:topics.has(types[i-1])))}
    sync()
    group.replaceChildren(...buttons)
  }
  input.oninput=()=>{
    if(mode!=='list')switchMode('list')
    limit=6
    render()
  }
  $('#moreEvents').onclick=()=>{limit+=6;render()}
  $('#moreNews').onclick=()=>{newsLimit+=4;render()}
  async function get(url,fallback){
    let response=await fetch(url,{cache:'no-cache'})
    if(response.status===404 && fallback && url.startsWith('versiones/')){
      response=await fetch(fallback,{cache:'no-cache'})
    }
    if(!response.ok)throw Error('Datos no disponibles')
    return response.json()
  }
  async function load(){
    if(loading)return
    loading=true
    try{
      const meta=await get('manifest.json')
      const key=meta.revision+today()
      if(revision===key)return
      const [agenda,brands,orgs,startups]=await Promise.all(['agenda','marcas','organizaciones','startups'].map(name=>get(meta.files[name+'.json'].path,name+'.json')))
      if([agenda,orgs,startups].some(x=>x.revision!==meta.revision))throw Error('Actualización en curso')
      data={agenda,brands,orgs,startups}
      const own=[...agenda.events,...(agenda.featured||[])].filter(e=>e.osixAction&&(!e.end||e.end>=today()))
      features.replaceChildren(...own.map(poster))
      $('#propios').hidden=!own.length
      filters()
      render()
      revision=key
    }catch(error){console.warn('Se conserva la agenda anterior',error)}
    finally{loading=false}
  }
  load()
  setInterval(()=>{if(!document.hidden)load()},60000)
  window.addEventListener('online',load)
})()
