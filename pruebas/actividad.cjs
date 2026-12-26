// Ejecutar con node pruebas/actividad.cjs [ruta a organizaciones/index.html].
// Mide el filtrado sobre nodos en memoria, sin red ni motor de maquetación.
const assert=require('node:assert/strict')
const fs=require('node:fs')
const path=require('node:path')
const vm=require('node:vm')
const script=name=>fs.readFileSync(path.join(__dirname,'../prototipo',name+'.js'),'utf8')

function filters(cards,source){
  const input={value:'',addEventListener(key,fn){this.update=fn}}
  const selects=['status','kind','city'].map(name=>({...input,name}))
  const find={querySelector:()=>input,querySelectorAll:()=>selects}
  const status={}
  const document={querySelector:q=>q==='.find'?find:status,querySelectorAll:()=>cards}
  const start=performance.now()
  vm.runInNewContext(source,{document,window:{addEventListener(){}}})
  const init=performance.now()-start
  function select(text,state='',kind='',city=''){
    input.value=text
    selects[0].value=state
    selects[1].value=kind
    selects[2].value=city
    input.update()
  }
  return {init,select,status,selects}
}

function card(name,kind,city,status,upcoming,search=''){
  const children=[kind,name,city].map(textContent=>({textContent}))
  return {dataset:{status,city,search},hidden:false,children,firstElementChild:children[0],
          hasAttribute:key=>key==='data-upcoming'&&upcoming}
}

const cards=[card('Linux UPC','Asociación','Barcelona','confirmed',false),
             card('IE Robotics','Club','','listed',true,'IE University'),
             card('WordPress Zamora','Comunidad','Zamora','',true)]
const {select,status,selects}=filters(cards,script('fichas'))
const visible=()=>cards.map(c=>!c.hidden)
select('asociacion','confirmed','Asociación','Barcelona')
assert.deepEqual(visible(),[true,false,false])
select('ie university','listed')
assert.deepEqual(visible(),[false,true,false])
selects[2].value='Segovia'
selects[2].update()
assert.equal(status.textContent,'No hay coincidencias.')
select('','unconfirmed')
assert.deepEqual(visible(),[false,true,true])
select('','upcoming','Comunidad')
assert.deepEqual(visible(),[false,false,true])
select('')
assert.equal(status.textContent,'3 de 3 organizaciones')

const shared=card('IE Book Club','Club','Madrid|Segovia','listed',false)
const campuses=filters([shared],script('fichas'))
for(const city of ['Madrid','Segovia','Sego','Barcelona']){
  campuses.select('','listed','Club',city)
  assert.equal(shared.hidden,!['Madrid','Segovia'].includes(city))
}

const home=script('portada')
const groups=vm.runInNewContext(home.slice(home.indexOf('function upcomingGroups'),home.indexOf('function showGroup'))+';upcomingGroups')
const event=(id,start,state)=>({organizationId:id,organizer:id,eventState:'confirmed',start,organizerActivityStatus:state})
const items=groups([event('a','2027-01-03'),event('b','2027-01-04','confirmed'),event('b','2027-01-02','confirmed'),
  event('c','2026-01-01','confirmed'),event('d',null,'confirmed')],'2026-12-26')
assert.deepEqual(Array.from(items,i=>[i.organizationId,i.start]),[['b','2027-01-02'],['a','2027-01-03']])

const map=script('campus')
const install=map.slice(map.indexOf('function install('),map.indexOf('const snapshotKey'))
const env={stamp:'previous',saved:new Set(),GeoES:{project:x=>x},calendar:{load(){}},
  localDay:()=> '2026-12-26',dates:{formatRange:()=>''},render(){},$:()=>({open:false})}
vm.runInNewContext(install,env)
const row={name:'Encuentro',city:'Segovia',region:'Castilla y León',province:'Segovia',coords:[-4.1,40.9]}
env.install({data:{events:[{...row,cityBasis:'university'},{...row,cityBasis:'evidence'}]},logos:{}})
for(const key of ['xy','town','region','province','coords'])assert.equal(env.agenda[0][key],null)
assert.equal(env.agenda[1].town,'Segovia')
assert.deepEqual(env.agenda[1].xy,row.coords)
console.log('Filtros, portada y mapa OK')

if(process.argv[2]){
  const html=fs.readFileSync(process.argv[2],'utf8')
  const rows=Array.from(html.matchAll(/<a ([^>]*data-search[^>]*)>(.*?)<\/a>/gs),([_,attrs,body])=>{
    const value=name=>attrs.match(new RegExp('data-'+name+'="([^"]*)"'))?.[1]||''
    return card(body.replace(/<[^>]*>/g,' '),body.match(/<small>([^<]*)/)[1],value('city'),value('status'),
                attrs.includes('data-upcoming'),value('search'))
  })
  assert.ok(rows.length)
  const {init,select}=filters(rows,process.argv[3]?fs.readFileSync(process.argv[3],'utf8'):script('fichas'))
  const times=[]
  for(let n=0;n<200;n++){
    const start=performance.now()
    select(['','m','má','madrid','madrid club'][n%5])
    times.push(performance.now()-start)
  }
  times.sort((a,b)=>a-b)
  console.log({rows:rows.length,initMs:init,medianMs:times[100],p95Ms:times[190]})
}
