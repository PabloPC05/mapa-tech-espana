const modal=$('#newsletter')
const near=$('#near'), radius=$('#radius')
let postcodes
try{
  const prefs=JSON.parse(localStorage.getItem('osix-resumen'))
  if(prefs?.postalCode)near.value=prefs.postalCode
  if([...radius.options].some(o=>o.value===prefs?.radius))radius.value=prefs.radius
}catch{}
function distance([x,y],[u,v]){
  const rad=Math.PI/180
  return 12742*Math.asin(Math.sqrt(Math.sin((v-y)*rad/2)**2+Math.cos(y*rad)*Math.cos(v*rad)*Math.sin((u-x)*rad/2)**2))
}
function preview(){
  const center=postcodes?.[near.value]
  $('#feedback').textContent=''
  $('#digest').replaceChildren()
  $('#prefs').disabled=!center
  $('#postalHint').textContent=!postcodes?'Cargando zonas…':center||!near.value?'':/^\d{5}$/.test(near.value)?'Código postal sin cobertura.':'Introduce cinco cifras.'
  if(!center)return
  const nearby=agenda.filter(a=>a.xy).map(a=>({event:a,km:distance(center,a.site.slice(3,5))}))
    .filter(a=>a.km<=Number(radius.value)).sort((a,b)=>a.km-b.km)
  const count=document.createElement('small')
  count.textContent=near.value+' · '+radius.value+' km · '+nearby.length+(nearby.length===1?' evento':' eventos')
  $('#digest').append(count)
  for(const {event:a,km} of nearby.slice(0,3)){
    const row=document.createElement('button')
    row.textContent=a.name+' · '+a.date+' · '+(km<1?'<1':Math.round(km))+' km'
    row.onclick=()=>{modal.close();openEvent(null,a)}
    $('#digest').append(row)
  }
}
$('#mail').onclick=async()=>{
  modal.showModal()
  near.focus()
  preview()
  if(!postcodes)try{
    postcodes=await (await fetch('postales.json')).json()
    preview()
  }catch{$('#postalHint').textContent='No se han podido cargar los códigos postales.'}
}
near.oninput=radius.onchange=preview
$('#prefs').onclick=()=>{
  if(!postcodes?.[near.value])return
  try{
    localStorage.setItem('osix-resumen',JSON.stringify({postalCode:near.value,radius:radius.value}))
    $('#feedback').textContent='Preferencias guardadas en este navegador.'
  }catch{$('#feedback').textContent='No se ha podido guardar la selección.'}
}
