// Posición visual de Canarias. Las coordenadas de las fuentes y enlaces siguen siendo WGS84.
// El desplazamiento en Mercator se expresa en teselas de nivel 9 hacia el este y el norte.
// Al trasladar las teselas completas se conservan calles, rótulos y geometrías locales.
const GeoES = (() => {
  const RAD = Math.PI / 180
  const EAST = 9, NORTH = 11, LEVEL = 9
  const STEP = 360 / 2**LEVEL
  const real = [-18.35, 27.5, -13.27, 29.48]
  const contains = ([x, y], [w, s, e, n]) => x >= w && x <= e && y >= s && y <= n
  function move([lng, lat], direction = 1) {
    const y = Math.asinh(Math.tan(lat * RAD))
    return [lng + direction * EAST * STEP, Math.atan(Math.sinh(y + direction * NORTH * STEP * RAD)) / RAD]
  }
  const display = [...move(real.slice(0, 2)), ...move(real.slice(2))]
  const inset = [display[0] - .26, display[1] - .25, display[2] + .24, display[3] + .48]
  const bounds = [[inset[0], inset[1]], [4.5, 44]]
  const project = point => contains(point, real) ? move(point) : point
  const unproject = point => contains(point, display) ? move(point, -1) : point

  // Solo se sustituyen teselas que intersectan el recuadro de las islas.
  const tileX = lng => (lng+180)/360
  const tileY = lat => (1-Math.asinh(Math.tan(lat*RAD))/Math.PI)/2
  const tiles = [tileX(display[0]),tileY(display[3]),tileX(display[2]),tileY(display[1])]
  function transformRequest(url, type) {
    if (type !== 'Tile') return {url}
    const tile = /^(https:\/\/tiles\.openfreemap\.org\/planet\/(?:[^/]+\/)?)(\d+)\/(\d+)\/(\d+)(\.pbf(?:\?.*)?)$/
    return {url: url.replace(tile, (original, root, z, tx, ty, suffix) => {
      if (+z < LEVEL) return original
      const scale = 2 ** (z - LEVEL), size = 2 ** z
      const x = Number(tx), y = Number(ty)
      if (x+1 <= tiles[0]*size || x >= tiles[2]*size || y+1 <= tiles[1]*size || y >= tiles[3]*size) return original
      return root + z + '/' + (x-EAST*scale) + '/' + (y+NORTH*scale) + suffix
    })}
  }

  async function style(design, country) {
    const polygons = country.geometry.coordinates
    const islands = polygons.filter(([ring]) => contains(ring[0], real))
      .map(polygon => polygon.map(ring => ring.map(project)))
    const peninsula = polygons.filter(([ring]) => !contains(ring[0], real))
    const territory = [...peninsula, ...islands]
    const globe = [[-179,84],[179,84],[179,-84],[-179,-84],[-179,84]]
    const source = (type, coordinates) => ({type:'geojson', data:{type,coordinates}, tolerance:0.1})
    design.sources.spain = source('MultiPolygon',territory)
    design.sources.outside = source('Polygon',[globe,...territory.map(p=>p[0])])
    // La costa generalizada de Natural Earth puede cortar muelles y barrios costeros.
    // En detalle, dejamos que el agua de las teselas dibuje el límite real de las islas.
    const [w,s,e,n]=display
    const sea=[[w,s],[e,s],[e,n],[w,n],[w,s]]
    design.sources.outsideDetail = source('Polygon',[globe,...peninsula.map(p=>p[0]),sea])
    design.sources.mainland = source('MultiPolygon',peninsula)
    design.sources.archipelago = source('MultiPolygon',islands)
    const [left,bottom,right,top] = inset
    const frame = [[left,bottom],[right,bottom],[right,top],[left,top],[left,bottom]]
    design.sources.canariasFrame = source('LineString',frame)
    design.sources.canariasLabel = source('Point',[(left+right)/2,top-.10])
    const paper = design.layers.find(l=>l.type==='background')?.paint?.['background-color'] || '#282828'
    design.layers.push(
      {id:'canarias-low',source:'archipelago',maxzoom:LEVEL,type:'fill',paint:{'fill-color':paper}},
      {id:'outside',source:'outside',maxzoom:10,type:'fill',paint:{'fill-color':'#080808'}},
      {id:'outside-detail',source:'outsideDetail',minzoom:10,type:'fill',paint:{'fill-color':'#080808'}},
      {id:'mainland-detail',source:'mainland',minzoom:10,type:'line',paint:{'line-color':'#aaa','line-width':0.8}},
      {id:'outline-es',source:'spain',maxzoom:10,type:'line',paint:{
        'line-color':'#aaa',
        'line-width':['interpolate',['linear'],['zoom'],4,0.8,8,1.3,14,0.6]
      }},
      {id:'canarias-frame',source:'canariasFrame',type:'line',maxzoom:7.5,
        paint:{'line-color':'#bcbcbc','line-width':1.4}},
      {id:'canarias-label',source:'canariasLabel',type:'symbol',maxzoom:7.5,
        layout:{'text-field':'CANARIAS','text-font':['Noto Sans Regular'],'text-size':10,
          'text-letter-spacing':0.16,'text-anchor':'top','text-allow-overlap':true},
        paint:{'text-color':'#d7d7d7','text-halo-width':1.5,'text-halo-color':'#080808'}}
    )
  }
  return {style, bounds, project, unproject, transformRequest}
})()
