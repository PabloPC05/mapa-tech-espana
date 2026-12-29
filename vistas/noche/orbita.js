// Coordenadas locales en Mercator, en km a la latitud del centro del encuadre.
const unit = 40075 * Math.cos(40 * Math.PI / 180) / 32768
export function point([lon,lat]) {
  const x = (lon + 180) * 32768 / 360
  const y = (1 - Math.asinh(Math.tan(lat * Math.PI / 180)) / Math.PI) * 16384
  return {x:x*unit, y:-y*unit}
}
export const origin = point([-3,39.85])
export const clamp = (x,lo=0,hi=1) => Math.min(hi,Math.max(lo,x))
export function smooth(a,b,x) {
  const u = clamp((x-a)/(b-a))
  return u*u*(3-2*u)
}
export const mix = (a,b,t) => a+(b-a)*t
export function noise(seed) {
  return () => {
    seed = Math.imul(1664525,seed) + 1013904223 | 0
    return (seed >>> 0) / 4294967296
  }
}

function surface(w,h) {
  const canvas = document.createElement('canvas')
  canvas.width=w
  canvas.height=h
  return canvas.getContext('2d',{willReadFrequently:true})
}
async function pixels(path) {
  const img = new Image()
  img.src=path
  await img.decode()
  const {width:w,height:h}=img
  const ctx=surface(w,h)
  ctx.drawImage(img,0,0)
  const data=ctx.getImageData(0,0,w,h).data
  const map=new Uint8Array(w*h)
  for(let i=0;i<map.length;i++) map[i]=data[i*4]
  return map
}

// La cámara mira al origen del plano tangente. Curvatura exagerada para
// conservar el limbo en un encuadre que abarca solo la península.
export function camera(view,w,h) {
  const portrait=w/h<.85
  const scale=Math.min(w/1330,h/953) * 2**view.z * (1+smooth(4,7,view.z)*clamp(h/w-.7,0,.98))
  const near=smooth(0,4,view.z)
  const radius=portrait?1900:2000
  const tilt=mix(portrait?.57:.898,.72+.35*smooth(4,7,view.z),near)
  const cos=Math.cos(tilt),sin=Math.sin(tilt)
  const f=Math.min(w/1330,h/953)*1880 + smooth(4,7,view.z)*Math.max(0,1000-w)
  const distance=f/scale
  const cx=w/2,cy=h*mix(portrait?.493:.438,.49,near)
  const s=Math.sin(view.roll||0),c=Math.cos(view.roll||0)

  function project(p,height=0) {
    const dx=p.x-view.x,dy=p.y-view.y
    const x=dx*c-dy*s,y=dy*c+dx*s
    const r2=radius*radius-x*x-y*y
    if(r2<0) return null
    const top=Math.sqrt(r2)
    if((radius+distance*cos)*top-distance*sin*y<radius*radius) return null
    const lift=top-radius+height
    const depth=distance+y*sin-lift*cos
    if(depth<=0) return null
    const k=f/depth
    return {x:cx+x*k,y:cy-(y*cos+lift*sin)*k,k}
  }
  function unproject(x,y) {
    const u=(x-cx)/f,v=(cy-y)/f
    const b=distance+radius*(cos-v*sin)
    const l=distance*(distance+2*radius*cos)
    const delta=b*b-(1+u*u+v*v)*l
    if(delta<0 || b<0) return null
    const t=l/(b+Math.sqrt(delta))
    const dx=t*u,dy=t*(sin+v*cos)-distance*sin
    return {x:view.x+c*dx+s*dy,y:view.y+c*dy-s*dx}
  }
  return {project,unproject,cx,cy,scale,s,c,f,distance,radius,sin,cos,view,w,h}
}

// tierra.jpg es un sombreado local de cotas Terrarium de Mapzen (SRTM y
// GMTED2010 del USGS, ETOPO1 de NOAA). Mosaico z7 x54–68 y43–55 con detalle
// z8 x120–132 y91–103, iluminación oblicua y máscara de espana.geojson.
// vapor.jpg es ruido multiescala. Ninguna textura contiene luces urbanas.
// Fuentes y créditos en https://github.com/tilezen/joerd/blob/master/docs/attribution.md
export async function landscape() {
  const [ground,cloud] = await Promise.all([pixels('tierra.jpg'),pixels('vapor.jpg')])
  const rand=noise(187)
  const grain=Int8Array.from({length:65536},()=>Math.round((rand()+rand()-1)*8))
  const stamp=surface(1,1)
  let frame,lastView,lastSize
  // Intersección rayo/esfera. El mismo modelo proyecta las luces y permite
  // anclar el zoom al cursor, incluso en los bordes curvos del planeta.
  return (ctx,cam,fast) => {
    const {w,h,cx,cy,f,distance:d,radius:r,cos,sin,view,s,c}=cam
    const res=Math.min(fast ? .74 : 1.55,Math.sqrt((fast?120000:2073600)/(w*h)),devicePixelRatio)
    const W=Math.round(w*res),H=Math.round(h*res)
    if(view===lastView&&lastSize===W+'x'+H) {
      ctx.drawImage(stamp.canvas,0,0,w,h)
      return
    }
    lastView=view
    lastSize=W+'x'+H
    if(stamp.canvas.width!==W||stamp.canvas.height!==H) {
      stamp.canvas.width=W
      stamp.canvas.height=H
      frame=stamp.createImageData(W,H)
    }
    const rgba=new Uint32Array(frame.data.buffer)
    const l=d*(d+2*r*cos),rr=r*r
    const ox=view.x/unit-54*256,oy=-view.y/unit-43*256
    const horizon=1-smooth(.2,2.4,view.z)
    const close=smooth(3,6,view.z)
    const cloudWeight=.52*(1-smooth(1.5,5,view.z))
    for(let j=0,i=0;j<H;j++) {
      const v=(cy-(j+.5)*h/H)/f
      const b=d+r*(cos-v*sin)
      const disc=b*b-(1+v*v)*l
      const vy=sin+v*cos
      const lower=smooth(.73,1,j/H)
      for(let k=0;k<W;k++,i++) {
        const u=((k+.5)*w/W-cx)/f
        const delta=disc-u*u*l
        let light
        if(delta<=0||b<=0) {
          const a=Math.max(0,-delta/rr)
          light=1+(151/(1+100*a+500*a*a)+21/(1+8*a))*(1+u*.88)
        } else {
          const root=Math.sqrt(delta)
          const t=l/(b+root)
          const dx=t*u/unit,dy=(t*vy-d*sin)/unit
          const x=ox+c*dx+s*dy,y=oy-c*dy+s*dx
          const m=root/r
          let base=6
          if(x>=0&&x<3839&&y>=0&&y<3327) {
            const ix=x|0,iy=y|0,n=iy*3840+ix
            const a=x-ix,bb=y-iy
            base=(ground[n]*(1-a)+ground[n+1]*a)*(1-bb)+(ground[n+3840]*(1-a)+ground[n+3841]*a)*bb
          }
          const vapor=cloud[((y*1.12|0)+15360)%1536*1536+((x*1.12|0)+15360)%1536]
          if(close>0) {
            const fog=cloud[((y*75|0)+15360)%1536*1536+((x*75|0)+15360)%1536]
            base+=close*(fog*.6+60*(1-clamp(m*1.5)))
          }
          const haze=1/(1+36*m*m)
          const limb=1/(1+1150*m*m)
          light=base*(.81-.52*close)*(1-.68*haze)+cloudWeight*vapor*(.66+haze)
            +horizon*((102*haze+130*limb)*(1+u*.88))
        }
        const edge=(k/W-.5)**2
        light=light*(1-.84*edge-.67*lower)+grain[i&65535]*(light>6?1:.27)
        rgba[i]=0xff000000|Math.max(0,Math.min(255,light|0))*65793
      }
    }
    stamp.putImageData(frame,0,0)
    ctx.drawImage(stamp.canvas,0,0,w,h)
  }
}
