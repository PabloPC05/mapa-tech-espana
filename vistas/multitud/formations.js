export function random(n) {
  n = Math.imul(n ^ n >>> 16, 0x7feb352d)
  n = Math.imul(n ^ n >>> 15, 0x846ca68b)
  return ((n ^ n >>> 16) >>> 0) / 4294967296
}

export function group(items,key) {
  const groups = new Map()
  for (const item of items) {
    for (const name of new Set([key(item)].flat().filter(Boolean))) {
      if (!groups.has(name)) groups.set(name,[])
      groups.get(name).push(item)
    }
  }
  return new Map([...groups].sort((a,b)=>b[1].length-a[1].length))
}

function bounds(points) {
  const xs=points.map(p=>p[0]), ys=points.map(p=>p[1])
  return [Math.min(...xs),Math.min(...ys),Math.max(...xs),Math.max(...ys)]
}

// Fill a polygon by scan lines, adjusting the pitch to the exact census.
function fill(ring,n) {
  const [left,top,right,bottom] = bounds(ring)
  let lo=0, hi=Math.max(right-left,bottom-top), pitch=hi, result=[]
  for(let k=0;k<15;k++) {
    const d=(lo+hi)/2, points=[]
    for(let row=0,y=top+d*.32;y<bottom;y+=d*.76,row++) {
      const crossings=[]
      for(let i=1;i<ring.length;i++) {
        const [x0,y0]=ring[i-1], [x1,y1]=ring[i]
        if ((y0>y)!==(y1>y)) crossings.push(x0+(y-y0)*(x1-x0)/(y1-y0))
      }
      crossings.sort((a,b)=>a-b)
      for(let i=0;i<crossings.length;i+=2) {
        const x0=left+(row%2)*d/2
        for(let x=x0+Math.ceil((crossings[i]-x0)/d)*d;x<crossings[i+1];x+=d) {
          points.push([x+(random(points.length+21)-.5)*d*.45,y+(random(points.length+352)-.5)*d*.42])
        }
      }
    }
    if(points.length>=n) {
      lo=d
      if(!result.length || points.length<=result.length) { result=points; pitch=d }
    } else hi=d
  }
  return {pitch, points:Array.from({length:n},(_,i)=>result[Math.floor(i*result.length/n)])}
}

// A cartogram: exchange places to minimise squared displacement from city centres.
// No extra people are made to fill empty territory.
function distribute(items,points,project) {
  const home=items.map(p=>project(p.coords))
  for(let pass=0;pass<2;pass++) for(let i=0;i<items.length;i++) {
    const [x,y]=home[i]
    for(let j=0;j<i;j++) {
      const [a,b]=home[j]
      if((x-a)*(points[i][0]-points[j][0])+(y-b)*(points[i][1]-points[j][1])<0)
        [points[i],points[j]]=[points[j],points[i]]
    }
  }
  items.forEach((p,i)=>{[p.tx,p.ty]=points[i]})
}

function ellipse(items,x,y,rx,ry,h,inner=0) {
  items.forEach((p,i)=>{
    const a=2.39996323*i
    const radius=items.length===1 ? 0 : Math.sqrt(inner*inner+(1-inner*inner)*(i+.5)/items.length)
    p.tx=x+Math.cos(a)*rx*radius
    p.ty=y+Math.sin(a)*ry*radius
    p.th=h
    p.facing=Math.cos(a)>0?-1:1
  })
}

export function country(people,rings,places,cities,w,h) {
  const small=w<700
  const width=Math.min(w*(small?.91:.77),h*1.52)
  const height=Math.min(width*(small?.83:.67),h*(small?.68:.91))
  const left=(w-width)*(small?.5:.78), top=(h-height)*(small?.29:.46)+15
  const inset={x:w*.04,y:h-(small?114:122),w:Math.min(w*(small?.44:.2),260),h:small?76:99}
  const land=rings.reduce((a,b)=>a.length>b.length?a:b)
  const [west,,east,north]=bounds(land)
  const south=Math.min(...rings.filter(r=>r[0][1]>32).map(r=>bounds(r)[1]))
  const maxEast=Math.max(east,...rings.map(r=>bounds(r)[2]))
  const project=([lon,lat])=> lat<32
    ? [inset.x+inset.w*(.08+(lon+18.2)*.17),inset.y+inset.h*(.15+(29.4-lat)*.42)]
    : [left+(lon-west)/(maxEast-west)*width,top+(north-lat)/(north-south)*height]
  const waiting=people.filter(p=>!p.coords)
  const islands=rings.filter(r=>r!==land).map(r=>[r,...bounds(r)])
  const groups=group(people,p=>{
    if(!p.coords) return null
    const [x,y]=p.coords
    return [islands.find(([,l,t,a,b])=>{
      return x>=l-.02 && x<=a+.02 && y>=t-.02 && y<=b+.02
    })?.[0] || land]
  })
  // Map keys are polygons, so keep them as single entries.
  const flags=[], lines=[]
  let size=Math.min(w,h)*.04
  for(const [ring,items] of groups) {
    const path=ring.map(project)
    const {pitch,points}=fill(path,items.length)
    if(ring!==land && items.length>1 && pitch<size*.42) {
      const [left,top,right,bottom]=bounds(path)
      const cx=(left+right)/2,cy=(top+bottom)/2
      const spread=Math.min(3,size*.42/pitch)
      for(const pt of points) {
        pt[0]=cx+(pt[0]-cx)*spread
        pt[1]=cy+(pt[1]-cy)*spread
      }
    }
    distribute(items,points,project)
    if(ring===land) size=pitch*1.52
  }
  for(const ring of rings) if(ring!==land && ring.length>10) lines.push(ring.map(project))
  for(const p of people) {
    p.th=size
    p.facing=p.id%2 ? 1 : -1
  }
  if(waiting.length) {
    const x=small?w*.76:w*.844, y=small?h-56:h-90
    ellipse(waiting,x,y,Math.min(w*.17,size*3.4),size*1.45,size)
    flags.push({x,y:y-size*1.7,name:'Sin municipio',count:waiting.length,mode:'sin'})
  }
  for(const [name,list] of cities) if(places[name]) {
    const [x,y]=project(places[name])
    flags.push({name,x,y,count:list.length,mode:'ciudad'})
  }
  return {flags,lines,inset}
}

// Row packing minimises the taller of the rows while preserving area by count.
function pack(groups,w,h) {
  const widths=groups.map(([,list])=>Math.max(3,Math.sqrt(list.length)))
  let best=0, result
  for(let limit=Math.max(...widths);limit<widths.reduce((a,b)=>a+b,0)+1;limit+=.5) {
    const rows=[]
    for(let i=0;i<groups.length;i++) {
      const d=widths[i]
      let row=rows.find(r=>r.total+d<=limit)
      if(!row) { row={total:0,max:d,items:[]}; rows.push(row) }
      row.items.push({d,i})
      row.total+=d
    }
    const scale=Math.min(w/Math.max(...rows.map(r=>r.total)),(h-rows.length*32)/rows.reduce((v,r)=>v+r.max*.65,0))
    if(scale>best) { best=scale;result=rows }
  }
  return {rows:result,unit:best}
}

export const affiliation=p=>p.org.university || (p.org.kind==='Comunidad tecnológica'?'Comunidades':'Otros grupos')

export function circles(people,selected,w,h) {
  const groups=[...group(selected,affiliation)]
  const flags=[]
  const margin=w<700?8:w*.045
  const {rows,unit}=pack(groups,w-margin*2,Math.max(80,h-32))
  const total=rows.reduce((v,r)=>v+r.max*.65*unit+32,0)
  let y=(h-total)/2+10
  for(const row of rows) {
    const gap=(w-margin*2-row.total*unit)/row.items.length
    let x=margin
    for(const {d,i} of row.items) {
      const [name,list]=groups[i]
      const cx=x+(d*unit+gap)*.5, cy=y+32+row.max*.325*unit
      const rx=d*unit*.44, ry=rx*.63
      const size=Math.min(80,unit*1.36)
      ellipse(list,cx,cy,rx,ry,size,list.length>6?.35:0)
      flags.push({x:cx-(list.length<4?size*.54:0),y:cy-Math.max(ry*.68,size*.82),name,count:list.length,mode:'grupo',list})
      x+=d*unit+gap
    }
    y+=row.max*.65*unit+32
  }
  scatter(people,selected,w,h)
  return {flags}
}

export function scatter(people,selected,w,h) {
  const focus=new Set(selected)
  for(const p of people) if(!focus.has(p)) {
    const a=random(p.id+212)*Math.PI*2
    const r=(.57+random(p.id)*.28)/Math.max(Math.abs(Math.cos(a)),Math.abs(Math.sin(a)))
    p.tx=w*(.5+r*Math.cos(a))
    p.ty=h*(.5+r*Math.sin(a))
    p.th=20
  }
}

// Search pulls every match to the floor. No placeholders for an empty result.
export function gathering(people,list,w,h) {
  const size=Math.min(148,Math.sqrt((w*.85)*(h*.7)/Math.max(1,list.length))*1.3)
  const radius=Math.min(.38*w,Math.sqrt(list.length)*size*.38)
  ellipse(list,w*.5,h*.5+size*.45,radius,Math.min(.37*h,radius*.7),size)
  scatter(people,list,w,h)
  return {flags:[]}
}

// The entire catalogue forms the same amphitheatre for each date.
// Only a linked organiser steps forward.
export function theatre(people,lead,w,h,index) {
  const others=people.filter(p=>p!==lead)
  const size=Math.min(42,Math.sqrt(w*h/Math.max(others.length,1))*1.55)
  others.forEach((p,i)=>{
    const a=2.39996323*i+index*.17
    const radius=.49+.24*i/others.length
    p.tx=w*(.5+radius*Math.cos(a))
    p.ty=h*(.51+radius*Math.sin(a))
    p.th=size
    p.facing=Math.cos(a)<0?1:-1
  })
  if(lead) {
    lead.tx=w*.5; lead.ty=h*.84; lead.th=Math.min(145,h*.31);lead.facing=1
  }
  return {flags:[]}
}
