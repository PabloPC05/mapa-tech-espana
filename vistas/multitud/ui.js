import {activity,locationText,dateText,past} from './catalogue.js'

const $=s=>document.querySelector(s)
const query=$('#query'),banner=$('#banner'),legend=$('#legend')
const originalLegend=legend.cloneNode(true)
function button(text,onClick) {
  const b=document.createElement('button')
  b.textContent=text
  b.onclick=onClick
  return b
}
function element(tag,text) {
  const el=document.createElement(tag)
  el.textContent=text
  banner.append(el)
  return el
}

export function link(params,replace=false) {
  const hash=new URLSearchParams(params).toString()
  if(!replace) location.hash=hash
  else {
    history.replaceState(null,'','#'+hash)
    dispatchEvent(new HashChangeEvent('hashchange'))
  }
}
export const params=()=>new URLSearchParams(location.hash.slice(1))
export function add(key,value,replace=false) {
  const p=params()
  p.set(key,value)
  link(p,replace)
}
export function back() {
  const p=params()
  const key=['org','grupo'].find(k=>p.has(k))
  if(key) {p.delete(key);link(p)}
  else link({})
}
function showBanner(view,events) {
  const ev=view.ev, o=view.lead?.org
  banner.replaceChildren()
  banner.hidden=!ev&&!o
  if(banner.hidden) return
  banner.classList.toggle('long',(ev||o).name.length>60)
  if(ev) {
    element('small',ev.type+' · '+(ev.eventState==='confirmed'?'Confirmado':'Sin confirmar'))
    element('h2',ev.name)
    element('p',[ev.modality==='online'?'En línea':ev.city||'Sin municipio',ev.venue].filter(Boolean).join(' · '))
    element('p','Organiza '+(ev.organizer||o?.name||'· Sin confirmar'))
    if(o) banner.append(button('Ver organización',()=>link({org:o.id})))
  } else {
    element('small',o.kind+' · '+locationText(o))
    element('h2',o.name)
    element('p',[o.university,o.network,activity(o)].filter(Boolean).join(' · '))
    for(const town of view.lead.towns.filter(Boolean))
      banner.append(button(town,()=>link({ciudad:town})))
    for(const e of events.filter(e=>e.organizationId===o.id))
      banner.append(button('Evento · '+dateText(e),()=>link({evento:e.id})))
  }
  if(/^https?:\/\//i.test((ev||o).url)) {
    const source=element('a','Fuente ↗')
    source.href=(ev||o).url
    source.target='_blank'
    source.rel='noopener noreferrer'
  }
}

function pager(view,events) {
  const choices=view.ev?events:view.lead?view.list:view.choices||[]
  $('#picker').hidden=!choices.length
  if(!choices.length) return
  let i=Math.max(0,choices.indexOf(view.ev||view.lead))
  const choice=$('#choice')
  const refresh=()=>{
    const c=choices[i]
    $('#place').textContent=(i+1)+' / '+choices.length
    choice.textContent=view.ev?dateText(c):view.lead?'Volver':c.type+' · '+c.name+' ↗'
    choice.title=choice.textContent
    choice.onclick=()=>{
      if(view.ev||view.lead) return back()
      if(c.ev)link({evento:c.ev.id})
      else if(c.p)add('org',c.p.org.id)
      else link({[c.type]:c.name})
    }
  }
  function advance(d) {
    i=(i+d+choices.length)%choices.length
    if(view.ev)link({evento:choices[i].id},true)
    else if(view.lead)add('org',choices[i].org.id,true)
    else refresh()
  }
  $('#prev').onclick=()=>advance(-1)
  $('#next').onclick=()=>advance(1)
  $('#prev').disabled=$('#next').disabled=choices.length===1
  refresh()
}

export function render(view,events,count) {
  document.body.classList.toggle('country',view.mode==='pais')
  document.body.classList.toggle('closeup',Boolean(view.lead||view.ev))
  $('#back').hidden=view.mode==='pais'
  $('#back').textContent='← '+(view.parent||'España')
  $('h1').textContent=view.name
  $('#count').textContent=count
  if(view.choices) {
    const n=view.choices.filter(c=>c.ev).length
    $('#count').textContent+= ' · '+n+(n===1?' evento':' eventos')
  }
  if(view.ev) legend.textContent='Organizaciones del catálogo · Sin datos de asistencia'
  else {
    legend.replaceChildren(...originalLegend.cloneNode(true).childNodes)
    if(view.mode!=='pais'||view.lead)legend.firstChild.remove()
  }
  if(document.activeElement!==query || !params().has('buscar')) query.value=params().get('buscar')||''
  showBanner(view,events)
  pager(view,events)
}

export function controls(events) {
  $('#agenda span').textContent=events.length
  $('#agenda').disabled=!events.length
  $('#agenda').onclick=()=>{
    const ev=events.find(e=>e.start&&!past(e))||events.find(e=>!e.start)||events.at(-1)
    if(ev)link({evento:ev.id})
  }
  $('#home').onclick=()=>link({})
  $('#back').onclick=back
  query.oninput=()=>{
    const q=query.value.trim()
    link(q?{buscar:q}:{},params().has('buscar'))
  }
  query.onkeydown=e=>{
    if(e.key==='ArrowDown'||e.key==='ArrowUp') {
      e.preventDefault()
      if(!$('#picker').hidden) $(e.key==='ArrowDown'?'#next':'#prev').click()
    }
  }
  $('form').onsubmit=e=>{
    e.preventDefault()
    // El cambio de dirección se atiende después; así Intro no se adelanta a los resultados.
    setTimeout(()=>{ if(!$('#picker').hidden) {query.blur();$('#choice').click()} },80)
  }
}
