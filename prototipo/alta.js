const proposal=document.querySelector('#alta form')
proposal.addEventListener('submit',async e=>{
  e.preventDefault()
  const send=proposal.querySelector('button'),notice=proposal.querySelector('small')
  send.disabled=true
  try{
    const response=await fetch(proposal.action,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(Object.fromEntries(new FormData(proposal)))})
    if(response.status===202){
      const {id}=await response.json()
      notice.textContent='Propuesta recibida para revisión. Referencia '+id
      proposal.reset()
    }else{
      notice.textContent=response.status===400?'Comprueba el enlace público HTTPS.':'Ahora no se puede registrar tu propuesta. Inténtalo más tarde.'
    }
  }catch{notice.textContent='No hemos confirmado la recepción. Comprueba tu conexión.'}
  finally{send.disabled=false}
})
