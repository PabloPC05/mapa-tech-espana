'use strict'
// Cada nombre identifica una acción dibujada, no un dato del catálogo.
const titles={
  hack:'Pizza orbital',robot:'Fuga del robot',car:'El coche no cabe',cloud:'Nube privada',
  talk:'Siesta colectiva',rocket:'¡Despegue!',code:'Bicho en el código',press:'Editor rebelde',
  papers:'Avalancha de papeles',music:'Solo de batería',game:'Fuera de pantalla',debate:'¡Pido la palabra!',
  med:'Corazón saltarín',lab:'Reacción en cadena',phone:'El teléfono levita',plant:'Selva en una maceta',
  book:'Lectura voladora',idea:'Se enciende la bombilla',parcel:'Malabares',coffee:'Café a presión',
  photo:'Flash cegador',sport:'Balón perdido',club:'El gato y el avión',
  ticker:'Cotización desbocada',wave:'Ola de volatilidad',balance:'Cartera en equilibrio',
  domino:'Efecto dominó',vault:'La caja fuerte estornuda',peak:'Una cima diminuta',
  pendulum:'Péndulo de Newton',dice:'Dados de fortuna',pig:'Hucha sin fondo',bridge:'Puente levadizo',
  circuit:'Chip saltarín',radio:'Antena receptora',flag:'A la caza de la bandera',
  shield:'El escudo rebota',conveyor:'Banco de pruebas',printer:'La impresora de plástico',dna:'Hélice rebelde'
}
const stageNames=Object.keys(titles)
const sets=[
  'hack shield', 'robot circuit car conveyor', 'debate talk music flag', 'ticker photo',
  'lab med pendulum dna', 'book press', 'coffee pig idea club', 'rocket peak cloud wave',
  'parcel vault dice printer papers', 'game sport domino', 'plant bridge balance', 'phone radio code'
].map(names=>names.split(' '))
const layoutOf=Object.fromEntries(sets.flatMap((list,i)=>list.map(name=>[name,i])))
const neutral='book phone idea plant parcel coffee club photo papers music code bridge radio printer domino pendulum'.split(' ')
const groupThemes=[
  [/caminos|civil|obra publica|arquitect/,'bridge'],[/fisi(c|k)|matematic/,'pendulum'],
  [/radio|teleco|comunicacion/,'radio'],[/biotec|genetic|biocien/,'dna'],[/finanz|inversion|bolsa/,'ticker'],
  [/3d|fabricaci|maker/,'printer'],[/electroni|electri/,'circuit'],[/robot/,'conveyor'],[/montana|escalad/,'peak'],
  [/ciber|seguridad/,'shield'],[/economi|empresa/,'pig'],[/ajedrez|estrategia/,'domino']
]
function candidates(r){
  const n=normalize([r.name,r.network,r.kind].join(' '))
  if(/politic|religio|socialist|comunista|cristian|catolic|islam|musulm|judai|evangel|sindicat|activis|feminis|reivindica|lgtb|derechos humanos|inclusi|discapacidad|igualdad|orgullo|antifa|provida|liberal|progresist|nacionalist|solidari|cooperacion|voluntari|diversidad|ecologis/.test(n))return neutral
  return [...groupThemes.filter(([re])=>re.test(n)).map(([,s])=>s),r.scene]
}
function distribute(){
  const endings=new Map()
  for(const b of allBuildings){
    b.style=architecture(b)
    const ordered=[...b.events,...b.groups]
    const recent=[],used=new Set()
    for(const [j,r] of ordered.entries()){
      if(used.size===stageNames.length)used.clear()
      const before=recent.slice(r.isEvent?-1:-(2+(j-b.events.length)%2))
      const avoid=new Set(before.map(name=>layoutOf[name]))
      if(r.isEvent){
        r.scene=eventArt.get(r.id)?.[0]||(/hackathon/i.test(r.type)?'hack':r.scene)
      }else{
        const favorites=candidates(r)
        const rank=s=>{
          const i=favorites.indexOf(s)
          return (i===-1?neutral.includes(s)?180:260:i*7)+seedFor(s+r.id)%37
        }
        const available=stageNames.filter(s=>!avoid.has(layoutOf[s])&&!recent.slice(-5).includes(s))
        // Si el último hueco de la ronda exige cambiar de decorado, se
        // intercambia con otro grupo sin tocar las decisiones de los eventos.
        const first=available.filter(s=>!used.has(s)).sort((a,b)=>rank(a)-rank(b))[0]
        if(first)r.scene=first
        else{
          const missing=stageNames.find(s=>!used.has(s))
          const k=ordered.findIndex((other,i)=>i>=j-used.size&&i<j-6&&!other.isEvent&&available.includes(other.scene)
            &&recent.slice(Math.max(0,i-3),i+4).every(s=>layoutOf[s]!==layoutOf[missing])
            &&!recent.slice(Math.max(0,i-5),i+6).includes(missing))
          if(k<0)r.scene=available.sort((a,b)=>rank(a)-rank(b))[0]
          else{
            r.scene=ordered[k].scene
            ordered[k].scene=recent[k]=missing
            used.add(missing)
          }
        }
      }
      used.add(r.scene);recent.push(r.scene)
    }
    for(const r of ordered){
      r.layout=layoutOf[r.scene]
      const key=(r.isEvent?'evento':'grupo')+r.scene
      const next=endings.get(key)??seedFor(key)%3
      r.ending=next
      endings.set(key,(next+1)%3)
    }
  }
}
function eventTable(){
  return catalog.filter(r=>r.isEvent).map(r=>({evento:r.name,fecha:r.start,escena:titles[r.scene],motivo:eventArt.get(r.id)?.[1]}))
}
function auditVariety(){
  const unique=a=>new Set(a).size
  const report=allBuildings.map(b=>{
    const seq=[...b.events,...b.groups]
    const row={building:b.label,groups:b.groups.length,events:b.events.length,early:0,adjacent:0,screen:0,layout:0}
    for(let j=0;j<seq.length;j+=stageNames.length){
      const part=seq.slice(j,j+stageNames.length)
      row.early+=part.length-unique(part.map(r=>r.scene))
    }
    const f=b.events.map(e=>[e])
    for(let j=0;j<b.groups.length;j+=2)f.push(b.groups.slice(j,j+2))
    f.forEach((rooms,i)=>{
      const local=f.slice(i,i+3).flat(),pair=f.slice(i,i+2).flat()
      row.adjacent+=local.length-unique(local.map(r=>r.scene))
      row.screen+=rooms.length-unique(rooms.map(r=>r.scene))
      row.layout+=pair.length-unique(pair.map(r=>r.layout))
    })
    return row
  })
  const events=catalog.filter(r=>r.isEvent)
  return {report,scenes:unique(catalog.map(r=>r.scene)),events:events.length,
    repeatedEvents:events.length-unique(events.map(r=>r.scene+r.ending)),
    styles:unique(allBuildings.map(b=>b.style)),conflicts:report.filter(r=>r.early||r.adjacent||r.screen||r.layout)}
}
