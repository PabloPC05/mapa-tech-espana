// Referencia de ciudad OSM 84550790. No representa la sede del evento.
const cityVigo=[-8.7247,42.2377]
function hackVigoCard(card){
  card.className='hackvigo'
  // Logotipo oficial de https://hackvigo.com/marca/hackvigo_fichas-4x2_color.svg
  const tiles=Array.from({length:8},(_,i)=>'<span style="background-position:'+i%4*100/3+'% '+(i<4?0:100)+'%"></span>').join('')
  card.innerHTML=`
    <div id="poster">
      <small>HACK · BUILD · SHIP</small>
      <button type="button" id="close" aria-label="Cerrar evento">${symbol('Cerrar')}</button>
      <h2 id="title" aria-label="HackVigo">${tiles}</h2>
      <svg class="rande" preserveAspectRatio="none" viewBox="0 0 400 72" aria-hidden="true">
        <path fill="#206ea8" d="M0 29L45 42 74 40 170 56 230 51 300 44 380 28 400 30V72H0Z"/>
        <path fill="#2ec4b6" d="M0 56H400V72H0Z"/>
        <g stroke="#fff" fill="none" stroke-width="1.2">
          <path d="M14 41L91 6 172 41M40 41L91 6 145 41M65 41L91 6 117 41M227 41L308 6 389 41M254 41L308 6 363 41M280 41L308 6 336 41"/>
          <path stroke-width="4" d="M91 61V4M308 61V4M0 42H400"/>
          <path d="M40 65h56m52-4h39m19 6h62m37-3h39"/>
        </g>
      </svg>
    </div>
    <div id="stub">
      <time datetime="2027-03"><b>MAR</b><span><strong>Marzo de 2027</strong><small>Fin de semana · Fecha por confirmar</small></span></time>
      <hr>
      <small>Vigo · Sede por anunciar</small>
      <h3>El hackathon de Vigo</h3>
      <p>Crea un proyecto en equipo y preséntalo al final del fin de semana. Puedes venir con tu equipo o formarlo allí.</p>
      <div id="actions"><a href="https://hackvigo.com/registro" target="_blank" rel="noopener">Preinscribirme ↗</a><button id="save">☆ Favorito</button></div>
      <small id="notice" role="status">Preinscripción en la web oficial</small>
      <a class="source" href="https://hackvigo.com/" target="_blank" rel="noopener">Fuente y logotipo · HackVigo ↗</a>
    </div>`
}
