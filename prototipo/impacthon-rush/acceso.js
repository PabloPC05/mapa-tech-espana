// El juego y sus recursos solo se cargan al descubrir uno de los dos accesos.
;(() => {
  const input = document.querySelector('#query')
  input?.addEventListener('keydown', (event) => {
    if (
      event.key !== 'Enter' ||
      event.isComposing ||
      event.repeat ||
      input.value.trim().toLowerCase() !== 'thony'
    )
      return
    event.preventDefault()
    input.blur()
    input.value = ''
    input.dispatchEvent(new Event('input', { bubbles: true }))

    openRush(true)
  })

  let lastSprite, taps = 0, timeout
  document.addEventListener('click', (event) => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || event.button !== 0) return
    const sprite = event.target.closest('.art.impact .sprite')
    clearTimeout(timeout)
    if (!sprite) {
      taps = 0
      return
    }
    event.preventDefault()
    event.stopPropagation()
    taps = lastSprite === sprite ? taps + 1 : 1
    lastSprite = sprite
    if (taps === 5) {
      taps = 0
      openRush(false)
      return
    }
    // Solo se aplaza el enlace si se ha pulsado directamente sobre Thony.
    timeout = setTimeout(() => {
      taps = 0
      if (sprite.isConnected) sprite.closest('a.spot')?.click()
    }, 550)
  }, true)

  function openRush(locked) {
    if (document.querySelector('dialog.rush')) return
    const overlay = document.createElement('dialog')
    overlay.className = 'rush'
    overlay.setAttribute('aria-label', 'Impacthon Rush')
    const trigger = locked ? input : lastSprite.closest('a.spot') || document.querySelector('#ticket #close')
    const destination = locked
      ? (document.querySelector('#calView[aria-pressed="true"]') ? 'al calendario' : 'al mapa')
      : (trigger?.matches('a.spot') ? 'a la portada' : 'a la ficha')
    const close = document.createElement('button')
    close.type = 'button'
    close.className = 'rush-back'
    close.innerHTML = '<svg aria-hidden="true" viewBox="0 0 18 18"><path d="M7 1h3v2H7v2H5v2H3v1h14v2H3v1h2v2h2v2h3v2H7v-2H5v-2H3v-2H1V7h2V5h2V3h2z"/></svg>'
    close.append('Volver ' + destination)
    const game = document.createElement('iframe')
    game.title = 'Impacthon Rush'
    game.src = 'impacthon-rush/index.html' + (locked ? '#secreto' : '')
    game.addEventListener('load', () => game.focus({preventScroll:true}), {once:true})
    overlay.addEventListener('keydown', (event) => event.stopPropagation())
    close.onclick = () => overlay.close()
    overlay.onclose = () => {
      overlay.remove()
      if (!locked || matchMedia('(pointer: fine)').matches) trigger?.focus({preventScroll:true})
    }
    overlay.append(close, game)
    document.body.append(overlay)
    overlay.showModal()
  }
})()
