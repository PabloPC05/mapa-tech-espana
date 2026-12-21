const osixLink=document.querySelector('.by-osix')
const mark=new Image()
mark.src='propios/osix-mark.webp'
mark.alt=''
let intro,redirect
function cancelIntro(){
  clearTimeout(redirect)
  intro?.remove()
  intro=null
}
osixLink.addEventListener('click',event=>{
  if(event.ctrlKey||event.metaKey||event.altKey||event.shiftKey||
     !mark.naturalWidth||matchMedia('(prefers-reduced-motion: reduce)').matches)return
  event.preventDefault()
  if(intro)return
  intro=document.createElement('div')
  intro.className='osix-intro'
  intro.append(mark)
  document.body.append(intro)
  redirect=setTimeout(()=>location.assign(osixLink.href),1150)
})
window.addEventListener('pagehide',cancelIntro)
window.addEventListener('keydown',e=>{if(e.key==='Escape')cancelIntro()})

const contact=document.querySelector('#contacto form')
if(contact){
  const {correo,telefono,mensaje}=contact.elements
  const send=contact.querySelector('button')
  const status=contact.querySelector('[role=status]')
  function validate(){
    const phone=telefono.value.trim()
    const email=correo.value.trim()
    correo.setCustomValidity(!email&&!phone?'Indica tu correo o teléfono.':
      email&&!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)?'Revisa el correo electrónico.':'')
    const validPhone=/^\+?[0-9 ().-]+$/.test(phone)&&/^\d{7,15}$/.test(phone.replace(/\D/g,''))
    telefono.setCustomValidity(phone&&!validPhone?'Escribe un teléfono con entre 7 y 15 dígitos.':'')
    mensaje.setCustomValidity(mensaje.value&&!mensaje.value.trim()?'Escribe un mensaje.':'')
  }
  contact.addEventListener('input',()=>{
    status.textContent=''
    validate()
  })
  contact.onsubmit=async event=>{
    event.preventDefault()
    if(send.disabled)return
    validate()
    if(!contact.reportValidity())return
    const data=new FormData(contact)
    send.disabled=true
    send.textContent='Enviando…'
    status.textContent=''
    try{
      const response=await fetch(contact.action,{
        method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify(Object.fromEntries(data))
      })
      if(response.status===204){
        if([...data].every(([key,v])=>contact.elements[key].value===v))contact.reset()
        status.textContent='Mensaje enviado. ¡Gracias por escribirnos!'
      }else if(response.status===429){
        status.textContent='Espera unos segundos antes de volver a enviar.'
      }else if(response.status===400){
        status.textContent='Revisa el nombre, el correo o teléfono y el mensaje.'
      }else throw new Error()
    }catch{
      status.textContent='No se ha podido confirmar el envío. Puedes escribir a action@osix.tech.'
    }finally{
      send.disabled=false
      send.textContent='Enviar'
    }
  }
}
if(matchMedia('(hover:hover) and (prefers-reduced-motion:no-preference)').matches){
  osixLink.addEventListener('pointerenter',async()=>{
    try{
      const THREE=await import('https://cdn.jsdelivr.net/npm/three@0.169.0/build/three.module.min.js')
      const renderer=new THREE.WebGLRenderer({alpha:true,antialias:true})
      renderer.setSize(272,160,false)
      renderer.domElement.setAttribute('aria-hidden','true')
      osixLink.append(renderer.domElement)
      const scene=new THREE.Scene()
      const camera=new THREE.OrthographicCamera(-19,19,11.2,-11.2,.1,100)
      camera.position.z=45
      const half=new THREE.Shape()
      half.moveTo(-12.7,-6.25)
      half.lineTo(-12.7,2.1)
      half.lineTo(-5.4,6.25)
      half.lineTo(1.95,2.1)
      half.closePath()
      const geometry=new THREE.ExtrudeGeometry(half,{depth:2.6,bevelThickness:.14,bevelSize:.14,bevelSegments:3})
      geometry.translate(0,0,-1.3)
      const group=new THREE.Group()
      const first=new THREE.Mesh(geometry,new THREE.MeshStandardMaterial({color:0xffffff,roughness:.36,metalness:.18}))
      const second=first.clone()
      second.rotation.z=Math.PI
      group.add(first,second)
      const light=new THREE.DirectionalLight(0xffffff,3.4)
      light.position.set(1,3,5)
      scene.add(group,light,new THREE.AmbientLight(0xffffff,1.1))
      let frame=0,x=0,y=0,progress=0
      function draw(){
        const on=osixLink.matches(':hover')
        progress=Math.max(0,Math.min(1,progress+(on?.045:-.08)))
        group.rotation.y+=((1-progress)*Math.PI+x-group.rotation.y)*.15
        group.rotation.x+=(y-group.rotation.x)*.15
        group.position.y=-4*(1-progress)
        renderer.domElement.style.opacity=progress
        renderer.render(scene,camera)
        frame=progress?requestAnimationFrame(draw):0
      }
      osixLink.addEventListener('pointermove',event=>{
        const box=osixLink.getBoundingClientRect()
        x=((event.clientX-box.left)/box.width-.5)*1.6
        y=((event.clientY-box.top)/box.height-.5)*1.2
      })
      osixLink.addEventListener('pointerenter',()=>{if(!frame)draw()})
      draw()
    }catch{/* La marca plana y el enlace funcionan sin WebGL. */}
  },{once:true})
}
