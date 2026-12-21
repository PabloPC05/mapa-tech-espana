'use strict'
const $ = id => document.getElementById(id)
const svg = tag => document.createElementNS('http://www.w3.org/2000/svg',tag)
async function load(path) {
  const response = await fetch(path)
  if (!response.ok) throw Error(path)
  return response.json()
}
function button(parent,label,action,selected=false) {
  const el=document.createElement('button')
  el.textContent=label
  el.onclick=action
  el.setAttribute('aria-pressed',String(selected))
  parent.append(el)
}
async function start() {
  const [atlas,directory,towns]=await Promise.all([load('territorios.json'),load('organizaciones.json'),load('fuentes/municipios.json')])
  const provinceOf=new Map()
  for (const [province,rows] of Object.entries(towns)) for (const [name] of rows) {
    provinceOf.set(name,provinceOf.has(name)?null:province)
    provinceOf.set(name+' ('+province+')',province)
  }
  const aliases={Valencia:'València',Alicante:'Alacant',Vitoria:'Vitoria-Gasteiz','San Vicente del Raspeig':'Sant Vicent del Raspeig'}
  const profiles=[{name:'Miguel Dario Garcia Quintas',city:'A Coruña',region:'Galicia',kind:'perfil · GDG A Coruña',url:'https://www.miguelddev.com/es'}]
  const entries=[...directory.organizations,...profiles]
  function go(region='',province='') {
    const url=new URL(location.href)
    url.search=''
    url.hash='comunidades'
    if(region) url.searchParams.set('zona',region)
    if(province) url.searchParams.set('provincia',province)
    history.pushState(null,'',url)
    render()
  }
  function render() {
    const query=new URLSearchParams(location.search)
    const region=atlas.regions.find(r=>r.name===query.get('zona'))?.name
    const areas=atlas.provinces.filter(p=>p.region===region)
    const province=areas.length>1 && areas.find(p=>p.name===query.get('provincia'))?.name
    const shapes=region?areas:atlas.regions
    const level=province||region||'España'
    const map=$('map'), crumbs=$('crumbs'), groups=$('groups')
    for(const node of [map,crumbs,groups]) node.replaceChildren()
    $('zone').textContent=level
    groups.scrollTop=0
    $('status').textContent = !region ? 'Elige una comunidad' :
      areas.length > 1 ? 'Elige una provincia' : 'Comunidad seleccionada'
    button(crumbs,'España',()=>go(),!region)
    if(region) button(crumbs,region,()=>go(region),!province)
    if(province) button(crumbs,province,()=>go(region,province),true)
    let view=[0,0,740,590]
    if(region) {
      const boxes=areas.map(s=>s.box)
      const x=Math.min(...boxes.map(b=>b[0])), y=Math.min(...boxes.map(b=>b[1]))
      const w=Math.max(...boxes.map(b=>b[2]))-x,h=Math.max(...boxes.map(b=>b[3]))-y
      const pad=Math.max(w,h)*.15
      view=[x-pad,y-pad,w+2*pad,h+2*pad]
    }
    map.setAttribute('viewBox',view.join(' '))
    map.setAttribute('aria-label','Mapa de '+(region||'España'))
    const positions = {
      'Canarias': [96,575], 'Ceuta': [246,555], 'Melilla': [336,555],
      'Illes Balears': [642,327], 'País Vasco': [366,47],
      'Comunidad Valenciana': [526,305], 'Navarra': [430,84],
      'La Rioja': [362,117], 'Cantabria': [298,47]
    }
    const names = {'Castilla-La Mancha':['Castilla-La','Mancha'],
      'Comunidad Valenciana':['Comunidad','Valenciana'], 'País Vasco':['País','Vasco']}
    const labels = svg('g')
    labels.setAttribute('aria-hidden','true')
    for(const shape of shapes) {
      const select=()=>region?go(region,areas.length>1?shape.name:''):go(shape.region)
      const active=shape.name===province || Boolean(region && areas.length===1)
      const group=svg('g'), path=svg('path'), label=svg('text')
      group.setAttribute('class','territory'+(active?' active':''))
      group.setAttribute('role','button')
      group.setAttribute('tabindex','0')
      group.setAttribute('aria-label',shape.name)
      group.setAttribute('aria-pressed',String(active))
      path.setAttribute('d',shape.d)
      const [x,y] = (!region && positions[shape.name]) || shape.center
      const lines = shape.name==='Santa Cruz de Tenerife' ? ['Santa Cruz','de Tenerife'] :
        (!region && names[shape.name]) || [shape.name]
      const size = region ? Math.max(view[2],view[3]) * .037 : 15
      label.style.fontSize = size+'px'
      for (const [index,line] of lines.entries()) {
        const span=svg('tspan')
        span.setAttribute('x',x)
        span.setAttribute('y',y+size*(index-(lines.length-1)/2+.34))
        span.textContent=line
        label.append(span)
      }
      group.append(path)
      label.onclick=select
      label.classList.toggle('active',active)
      label.onpointerenter=()=>group.classList.add('highlight')
      label.onpointerleave=()=>group.classList.remove('highlight')
      group.onpointerenter=group.onfocus=()=>label.classList.add('highlight')
      group.onpointerleave=group.onblur=()=>label.classList.remove('highlight')
      labels.append(label)
      group.onclick=select
      group.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();select()}}
      map.append(group)
    }
    map.append(labels)
    const local=entries.filter(item=>(!region || item.region===region) && (!province || provinceOf.get(aliases[item.city]||item.city)===province))
    const ordered=local.sort((a,b)=>Number(b.kind!=='organizador')-Number(a.kind!=='organizador') || (b.eventIds?.length||0)-(a.eventIds?.length||0))
    for (const item of ordered) {
      const link=document.createElement('a')
      const title=document.createElement('strong')
      const meta=document.createElement('span')
      link.href=item.url
      link.className='row'
      title.textContent=item.name
      meta.className='meta'
      meta.textContent=[item.city,item.kind,item.eventIds?.length?item.eventIds.length+' en agenda':''].filter(Boolean).join(' · ')
      link.append(title,meta)
      groups.append(link)
    }
    if (!local.length) {
      const empty=document.createElement('p')
      empty.className='empty'
      empty.textContent='Todavía no hay perfiles o comunidades documentados en '+level+'.'
      groups.append(empty)
    }
  }
  window.addEventListener('popstate',render)
  render()
}
if(new URLSearchParams(location.search).has('evento')) location.replace('campus.html'+location.search+location.hash)
else start().catch(()=>{$('status').textContent='No se ha podido cargar el atlas. Recarga la página para volver a intentarlo.'})
