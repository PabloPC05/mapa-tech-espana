const ActionArt=(()=>{
  const styles={'impacthon.osix.tech':'impact','vixia.osix.tech':'vixia'}
  const kind=e=>{
    try{return styles[e.origin||new URL(e.url).hostname]}
    catch{return undefined}
  }
  const has=e=>Boolean(kind(e))
  const description=e=>kind(e)==='impact'?'36 horas para crear software en equipo y convertir una idea en un proyecto.':'Cuatro días de tecnología aplicada a la defensa y las emergencias, con una prueba final sobre el terreno.'
  function poster(event,detail=false){
    const impact=kind(event)==='impact'
    const art=document.createElement('div')
    art.className='art '+kind(event)
    const scene=document.createElement('div')
    scene.className='scene'
    scene.setAttribute('aria-hidden','true')
    if(impact){
      scene.innerHTML='<div class="pixel-grid"></div><div class="sprite">'+
        ['laptop','idle','wave','cheer'].map(pose=>'<img alt="" src="propios/pose-'+pose+'.svg">').join('')+
        '</div><div class="sparks">✦</div><div class="boot"></div>'
    }else{
      scene.innerHTML='<div class="drone"></div><div class="sweep"></div><div class="finder"></div>'
    }
    const label=document.createElement('div')
    label.className='art-label'
    const year=(event.start||event.expectedMonth||event.expected?.match(/20[0-9]{2}/)?.[0]||'').slice(0,4)
    label.textContent=impact?'ETSE  /  USC   ·   '+year+'   ·   36 H':'GALICIA  /  DEFENSA Y EMERGENCIAS'
    const name=document.createElement(detail?'h2':'strong')
    name.className='art-title'
    if(detail)name.id='title'
    name.setAttribute('aria-label',event.name)
    name.textContent=impact?'Impacthon':event.name
    if(impact){
      const cursor=document.createElement('span')
      cursor.setAttribute('aria-hidden','true')
      cursor.textContent='_'
      name.append(cursor)
    }
    const caption=document.createElement('div')
    caption.className='art-caption'
    caption.textContent=impact?'Código y emprendimiento':'Hackathon de tecnología'
    const stamp=document.createElement('div')
    stamp.className='art-stamp'
    if(impact&&event.specialPartners?.includes('Lovable')){
      stamp.innerHTML='<img alt="" src="propios/lovable.svg"><b>Lovable</b><span>Partner especial</span>'
    }else if(!impact){
      stamp.innerHTML='<svg viewBox="0 0 32 32" width="23" height="23" aria-hidden="true"><path d="M29 16 5 28l5-12L5 4z" fill="currentColor"/></svg>'
      stamp.append('VIXÍA  /  '+year)
    }
    art.append(scene,label,name,caption,stamp)
    return art
  }
  return {kind,has,description,poster}
})()
