function isHackUDC(a){
  return /^https:\/\/(?:www\.)?hackudc\.com(?:\/|$)/i.test(a.url)
}
// Cada pieza se dibuja con geometría local. Solo se aceptan colores hexadecimales.
function applyBrand(el,id){
  el.classList.remove('branded','grid','orbit','waves')
  for(const name of ['--brand','--shade','--contrast'])el.style.removeProperty(name)
  const palette=palettes[id]
  if(!palette||!/^#[0-9a-f]{6}$/i.test(palette.accent)||!['grid','orbit','waves'].includes(palette.layout))return
  const rgb=palette.accent.slice(1).match(/../g).map(c=>parseInt(c,16))
  const [r,g,b]=rgb.map(n=>n<11?n/3294.6:((n/255+.055)/1.055)**2.4)
  const lum=.2126*r+.7152*g+.0722*b
  el.style.setProperty('--brand',palette.accent)
  el.style.setProperty('--shade','rgb('+rgb.map(n=>Math.round(n*.24)).join(',')+')')
  el.style.setProperty('--contrast',lum>.179?'#080808':'#fff')
  el.classList.add('branded',palette.layout)
}

function logoFor(id,art){
  if(id==='hackasturias2027oviedo'&&!art){
    const img=new Image()
    img.loading='lazy'
    img.src='marcas/asturias-8d97da44d08ec77e.webp'
    img.alt='HackAsturIAs'
    img.className='brand-art'
    return img
  }
  const asset=brands[id]
  const source=asset?.logo||art
  if(!source||!(/^(https:\/\/|marcas\/|marcas-eventos\/)/.test(source)))return
  const img=document.createElement('img')
  img.loading='lazy'
  img.decoding='async'
  img.referrerPolicy='no-referrer'
  img.src=source
  img.alt=''
  img.className='brand-art'
  return img
}
function decorateThumb(thumb,a){
  if(a.id==='hackvigo')return
  function fallback(){
    thumb.className='thumb'
    if(a.type!=='Hackathons'){
      thumb.innerHTML=symbol(a.type)
      return
    }
    const token=a.name.split(/[^\p{L}\p{N}]+/u).filter(word=>word&&!/^hackathon$/i.test(word))
    thumb.textContent=(token.length>1?token.slice(0,2).map(word=>word[0]).join(''):token[0]?.slice(0,2)||'H').toUpperCase()
    thumb.classList.add('event-initials')
  }
  const img=logoFor(a.id,a.art)
  if(!img){fallback();return}
  thumb.classList.add('logo-box')
  thumb.classList.toggle('event-art',Boolean(a.art&&!brands[a.id]?.logo))
  thumb.classList.toggle('inverse',Boolean(brands[a.id]?.logo&&brands[a.id]?.dark))
  img.onerror=fallback
  thumb.replaceChildren(img)
}
function designTicket(el,a){
  const img=logoFor(a.id,a.id==='hackasturias2027oviedo'?null:a.art)
  applyBrand(el,img?a.id:'')
  if(a.id==='hackvigo')return
  const title=$('#title')
  const details=$('#stub p')
  const address=$('#stub h3')
  const place=a.location
  address.textContent=place?.venue||a.city
  details.textContent=a.modality==='online'?'Participación a distancia. Consulta los requisitos en las bases.':!a.xy?'Localidad pendiente de confirmación.':place?.point?'La sede está señalada en el mapa.':a.coordinateSource?'Ubicación orientativa del mapa de WordPress. Confirma la sede en la convocatoria.':'El marcador indica el centro de '+a.city+', no la sede exacta.'
  if(place?.point){
    const directions=document.createElement('a')
    directions.href='https://maps.apple.com/?daddr='+place.point[1]+','+place.point[0]
    directions.target='_blank'
    directions.rel='noopener'
    directions.textContent='Cómo llegar ↗'
    details.replaceChildren(directions)
  }
  if(place?.address && !place.venue?.includes(place.address)){
    const line=document.createElement('p')
    line.textContent=[place.address,place.postalCode&&!place.address.includes(place.postalCode)?place.postalCode:''].filter(Boolean).join(' · ')
    details.before(line)
  }
  function fallback(){
    el.className='conference standard'
    applyBrand(el,'')
    $('#poster .logo-box')?.remove()
    title.insertAdjacentHTML('beforebegin','<div class="fallback-icon">'+symbol(a.type)+'</div>')
  }
  if(a.id==='hackasturias2027oviedo'){
    el.className='conference asturias'
    title.replaceChildren(img)
    title.setAttribute('aria-label',a.name)
    img.onerror=()=>{title.textContent=a.name;fallback()}
    return
  }
  if(!img)return fallback()
  if(isHackUDC(a)){
    el.className='conference udc'
    title.textContent=''
    title.setAttribute('aria-label',a.name)
    title.append(img)
    $('#poster small').textContent=['GPUL',a.city.toUpperCase(),a.start?.slice(0,4)].filter(Boolean).join('   /   ')
    title.insertAdjacentHTML('afterend',`<div class="udc-sea" aria-hidden="true"><svg viewBox="0 0 360 112">
      <g fill="none" stroke="#396783" stroke-width=".8" opacity=".58">
      ${[20,30,39,44,55,72].map(r=>'<circle cx="266" cy="61" r="'+r+'"/>').join('')}
      <path d="M266 0V111M180 61h172M203 1l119 114M207 116L325 2"/></g>
      <g fill="#163a5a"><path d="M263 60l3-49 4 49 40 1-40 4-4 38-4-38-36-4z"/>
      <path d="M266 20l5 36 27-25-23 27 33 3-33 3 22 24-26-20-5 32-5-32-24 19 20-23-30-3 30-3-19-24 23 22Z" opacity=".65"/></g>
      <circle cx="266" cy="61" r="5" fill="#fe6b46"/>
      <path fill="#45889b" d="M0 94Q33 74 68 93T139 90T212 94T285 87T360 86V112H0Z"/>
      <path fill="#153753" d="M0 94Q33 110 72 97T146 98T220 100T293 96T360 92V112H0Z"/>
      <path fill="none" stroke="#153753" stroke-width="2.5" d="M95 38q9-4 17 4 4-10 15-10m4 23q6-3 11 2 3-7 11-7"/>
    </svg><b>36 h</b><span>DE CÓDIGO ABIERTO</span></div>`)
    details.prepend('Hackathon de software libre organizado por GPUL. Equipos de hasta cuatro personas. ')
    img.onerror=()=>{title.textContent=a.name}
    return
  }
  const box=document.createElement('div')
  box.className='logo-box'+(brands[a.id]?.dark?' inverse':'')
  box.append(img)
  title.before(box)
  img.onerror=fallback
}
