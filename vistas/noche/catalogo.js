import {point,noise} from './orbita.js'

export const norm=s=>(s||'').normalize('NFD').replace(/\p{M}/gu,'').toLowerCase().trim()
export const day=d=>[d.getFullYear(),String(1+d.getMonth()).padStart(2,'0'),String(d.getDate()).padStart(2,'0')].join('-')
export const date=s=>s?new Date(s+'T12:00:00').toLocaleDateString('es',{day:'numeric',month:'short',year:'numeric'}):'Fecha por confirmar'
export const marks=o=> (o.cityBasis==='university'?'≈ ':'')+(o.activity==='confirmed'?'':'○ ')

// Empaquetado de los barrios. Sus posiciones son relativas al centro municipal,
// no coordenadas de las sedes. Se conservan al filtrar y al cambiar de escala.
function districts(city) {
  const groups=new Map()
  for(const item of city.orgs) {
    const name=item.university||(item.kind==='Comunidad tecnológica'?'Comunidades':item.kind||'Sin universidad')
    if(!groups.has(name)) groups.set(name,{name,city,items:[]})
    groups.get(name).items.push(item)
  }
  city.groups=Array.from(groups.values()).sort((a,b)=>b.items.length-a.items.length)
  const packed=[]
  for(const g of city.groups) {
    g.size=Math.sqrt(g.items.length)+1.85
    let x,y
    for(let i=0;;i++) {
      const r=Math.sqrt(i)*.68
      x=r*Math.cos(i*2.4)
      y=r*Math.sin(i*2.4)*1.22
      if(packed.every(p=>Math.hypot(x-p.dx,y-p.dy)>p.size+g.size)) break
    }
    g.dx=x
    g.dy=y
    packed.push(g)
  }
  const radius=Math.max(9,...packed.map(p=>Math.hypot(p.dx,p.dy)+p.size))
  const factor=3.25/radius
  const rand=noise(Math.floor(city.x*1000))
  city.lamps=[]
  for(const g of packed) {
    g.x=city.x+g.dx*factor
    g.y=city.y+g.dy*factor
    g.items.forEach((item,i)=>{
      const a=i*2.4+rand()*.1,r=Math.sqrt(i)*factor
      const x=g.x+Math.cos(a)*r*1.04+(rand()-.5)*factor*.88
      const y=g.y+Math.sin(a)*r+(rand()-.5)*factor*.88
      // Un único destello por ficha y municipio. Ligera dispersión óptica
      // en órbita para poder distinguir las luces aun a escala nacional.
      const t=rand()*6.28,spread=Math.sqrt(city.orgs.length)*3.25
      const length=(rand()**.88)*spread
      city.lamps.push({item,g,x,y,a:Math.cos(t)*length,b:Math.sin(t)*length,
        energy:.4+rand()*.89})
    })
  }
}

export function catalog(data) {
  const byCoords=new Map(),places=new Map()
  for(const [name,coords] of Object.entries(data.places)) {
    const key=coords.join()
    if(!byCoords.has(key)) byCoords.set(key,{name,...point(coords),coords,orgs:[],events:[],aliases:[]})
    const city=byCoords.get(key)
    city.aliases.push(name)
    places.set(name,city)
  }
  const events=data.events,orgs=data.organizations
  for(const item of [...orgs,...events]) {
    const names=[item.city,...(item.cities||[])].filter(Boolean)
    item.locations=item.modality==='online'?[]:[...new Set(names.map(n=>places.get(n)).filter(Boolean))]
    item.isEvent='eventState' in item
    item.terms=norm([item.name,item.kind,item.type,item.university,item.network,item.organizer,item.region,
      item.province,...names,item.venue,item.modality].join(' '))
    for(const city of item.locations) (item.isEvent?city.events:city.orgs).push(item)
  }
  const cities=[...byCoords.values()].filter(c=>c.orgs.length+c.events.length)
    .sort((a,b)=>b.orgs.length-a.orgs.length)
  for(const city of cities) {
    city.terms=norm(city.aliases.join(' '))
    city.islands=city.coords[1]<31
    districts(city)
  }
  return {cities,places,orgs,events,all:[...events,...orgs]}
}
