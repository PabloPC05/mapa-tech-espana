import {group,affiliation} from './formations.js'
export function normal(s) {
  return String(s||'').normalize('NFD').replace(/\p{M}/gu,'').toLowerCase().trim()
}
const words=s=>normal(s).split(/\s+/)
function initials(name) {
  return name?.split(' ').filter(x=>/^[A-ZÁÉÍÓÚ]/.test(x)).map(x=>x[0]).join('') || ''
}
export const shortName=name=>name.length>15 ? initials(name)||name : name

export function catalogue(data,people) {
  const cities=group(people,p=>p.towns)
  const provinces=group(people,p=>[p.org.province,...p.towns.map(t=>data.provinces[t])])
  const schools=group(people,p=>p.org.university)
  const networks=group(people,p=>p.org.network)
  const none=people.filter(p=>!p.towns.some(Boolean))
  const events=[...data.events].sort((a,b)=>(a.start||'z').localeCompare(b.start||'z') ||
    (a.startAt||'').localeCompare(b.startAt||''))
  const byId=new Map(people.map(p=>[p.org.id,p]))
  const index=[]
  const categories={ciudad:cities,provincia:provinces,universidad:schools,red:networks}
  for(const [type,groups] of Object.entries(categories)) for(const [name,list] of groups) {
    const short=type==='universidad'?initials(name):''
    index.push({type,name,list,key:normal(name+' '+short),short:normal(short)})
  }
  for(const p of people) {
    const o=p.org
    p.key=normal([o.name,o.kind,o.university,initials(o.university),o.network,o.region,o.province,
      ...p.towns,...p.towns.map(t=>data.provinces[t]),p.towns.some(Boolean)?'':'sin municipio'].join(' '))
  }
  for(const ev of events) ev.key=normal([ev.name,ev.organizer,ev.city,ev.venue,ev.region,ev.type,ev.start,
    ev.modality==='online'?'en línea':''].join(' '))

  function search(query) {
    const terms=words(query)
    const matches=o=>terms.every(t=>o.key.includes(t))
    const list=people.filter(matches)
    const choices=[...index.filter(matches),
      ...events.filter(matches).map(ev=>({type:'evento',name:ev.name,ev})),
      ...list.map(p=>({type:'organización',name:p.org.name,p}))]
    const score=c=>normal(c.name)===normal(query)||c.short===normal(query)?0:
      normal(c.name).startsWith(normal(query))?1:normal(c.name).includes(normal(query))?2:3
    choices.sort((a,b)=>score(a)-score(b))
    return {list,choices}
  }
  function read(params) {
    const city=params.get('ciudad'),province=params.get('provincia')
    const query=params.get('buscar')
    const ev=events.find(e=>e.id===params.get('evento'))
    if(ev)return {mode:'evento',name:ev.name,ev,list:people,lead:byId.get(ev.organizationId)}
    let view={mode:'pais',name:'España',list:people}
    if(query) view={mode:'buscar',name:'Resultados',...search(query)}
    if(params.has('sin')) view={mode:'sin',name:'Sin municipio',list:none}
    for(const [mode,groups] of Object.entries(categories)) {
      const name=params.get(mode)
      if(groups.has(name)) view={mode,name,list:groups.get(name)}
    }
    const groupName=params.get('grupo')
    if(groupName) {
      const list=view.list.filter(p=>affiliation(p)===groupName)
      if(list.length) view={mode:'grupo',name:groupName,list,parent:city||province||view.name}
    }
    const lead=byId.get(params.get('org'))
    if(lead) {
      if(!view.list.includes(lead)) view={mode:'pais',name:'España',list:people}
      view.lead=lead
    }
    return view
  }
  return {cities,events,read}
}

export function today() {
  const d=new Date()
  return [d.getFullYear(),String(d.getMonth()+1).padStart(2,'0'),String(d.getDate()).padStart(2,'0')].join('-')
}
export const past=ev=>Boolean(ev.start&&(ev.end||ev.start)<today())
export function dateText(ev) {
  if(!ev.start) return 'Fecha por confirmar'
  const format=s=>new Date(s+'T12:00:00').toLocaleDateString('es-ES',{day:'numeric',month:'short',year:'numeric'})
  let text=format(ev.start)
  if(ev.end && ev.end!==ev.start) text+=' – '+format(ev.end)
  if(ev.startAt && ev.timezone) text+=' · '+new Date(ev.startAt).toLocaleTimeString('es-ES',
    {hour:'2-digit',minute:'2-digit',timeZone:ev.timezone,timeZoneName:'short'})
  return text+(past(ev)?' · Pasado':ev.start===today()?' · Hoy':'')
}
export const locationText=o=>('university'===o.cityBasis?'≈ ':'')+
  (o.cities?.join(' / ')||o.city||'Sin municipio')
export const activity=o=>o.activity==='confirmed'?'Actividad confirmada':'○ Actividad sin confirmar'
