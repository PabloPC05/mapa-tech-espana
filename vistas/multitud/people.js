// A figure is 100 units high. Its origin is the contact point on the ground.
const ink = '#050505', paper = '#fff', turn = Math.PI * 2
function draw(c, outfit, step, gesture, look) {
  const running = step >= 0
  const phase = step * turn / 12
  const swing = running ? Math.sin(phase) : 0
  const lift = running ? 6 * swing ** 2 : 0
  const shirt = [ink, paper, ink, ink, paper, '#888', ink, paper][outfit % 8]
  const coat = outfit % 5 === 3
  const hair = outfit % 7
  const lean = running ? 9 : gesture === 2 ? 2 : 0
  const head = lean + look * 2
  c.lineJoin = c.lineCap = 'round'
  function line(color, weight, ...points) {
    c.beginPath()
    c.moveTo(points[0], points[1])
    for (let i=2;i<points.length;i+=2) c.lineTo(points[i],points[i+1])
    c.strokeStyle = color
    c.lineWidth = weight
    c.stroke()
  }
  function shape(color, path, w=2.4, stroke=ink) {
    const p = new Path2D(path)
    c.fillStyle = color
    c.fill(p)
    if (w) {
      c.lineWidth = w
      c.strokeStyle = stroke
      c.stroke(p)
    }
  }
  function oval(color,x,y,w,h,edge=0,angle=0) {
    c.beginPath()
    c.ellipse(x,y,w,h,angle,0,turn)
    c.fillStyle = color
    c.fill()
    if (edge) {
      c.lineWidth = edge
      c.strokeStyle = ink
      c.stroke()
    }
  }
  oval('#0004',-13,0,34,5.7,0,-.17)
  c.save()
  c.translate(0,-lift)
  // Opposite legs alternate between toe-off, fold, extension and foot strike.
  for (const side of [-1,1]) {
    const s = swing * side
    const fold = running ? (1 + side * Math.cos(phase)) / 2 : 0
    const hip = side * (running ? 3 : 6)
    const knee = hip + (running ? 9 + s * 12 : side + (outfit % 3 - 1) * 2)
    const ky = -23 - 10 * Math.max(0,s) - 3 * fold
    const x = running ? s*25 - 14*fold : hip*1.35 + (outfit % 2 ? side*3 : 0)
    const y = -5 - (running ? 20*fold*fold + 1.5*Math.abs(s) : side === -1 ? 2 : 0)
    line(paper,13,hip,-42,knee,ky,x,y)
    line(ink,11,hip,-42,knee,ky,x,y)
    if (outfit % 4 === 1) line('#777',6,hip,-42,knee,ky,x,y)
    if (outfit % 4 === 0) line(paper,6,knee,ky,x,y)
    c.save()
    c.translate(x,y)
    c.rotate(running ? -.72 * fold + .18*s : side * -.05)
    if (!running && side<0) c.scale(-1,1)
    shape(ink,'M-5 -3 Q-2 -7 4 -4 L11 0 Q15 5 7 5 L-5 4 Z',1.8,paper)
    line(paper,1.3,-4,2,9,3)
    c.restore()
  }
  function arm(side) {
    const waving = !running && side===1 && gesture>=3
    const s = -side * swing
    const sx = lean + side*10
    let ex = lean + side * 19, ey = -51, x = ex + side*2, y = -38
    if (running) {
      ex = lean - 6 + s*20
      ey = -53 - Math.abs(s)*5
      x = ex + 12 + s*5
      y = ey - 12*s - 2
    } else if (waving) {
      ex = 24; ey = -74; x = gesture===3 ? 31 : 21; y = -91
    } else if ((gesture===1 && side===1) || (side<0 && outfit%3===0)) {
      ex += side*3; x = side*11; y = -46
    } else if (gesture===2 && side===1) {
      ex += 2; x = 33; y = -61
    }
    line(paper,13,sx,-65,ex,ey,x,y)
    line(ink,10,sx,-65,ex,ey,x,y)
    if (shirt!==ink) line(shirt,5.5,sx,-65,ex,ey,x,y)
    oval(paper,x,y,4.6,5.4,2.1)
    if (waving) {
      line(ink,2.5,x-3,y,x-6,y-3)
      line(ink,2,x+7,y-3,x+11,y-6)
      line(ink,2,x+7,y+2,x+12,y+3)
    }
  }
  arm(1)
  c.save()
  c.translate(0,-41)
  c.transform(1,0,-lean/30,1,0,0)
  if (outfit%3===1) {
    shape(ink,'M-11 -29 Q-23 -30 -23 -17 L-22 -3 Q-19 2 -10 0 Z',2,paper)
    line(paper,1.6,-21,-14,-13,-13)
  }
  const body = coat ? 'M-14 -24 Q-10 -37 11 -29 L19 7 Q0 12 -19 6 Z' :
    'M-14 -24 Q-10 -36 10 -30 Q17 -27 15 0 Q3 4 -15 0 Z'
  shape(shirt,body,4,paper)
  shape(shirt,body)
  if (outfit%4===3) for (let i=0;i<3;i++) line(paper,3,-12,-20+i*7,12,-19+i*7)
  else if (outfit%4===2) {
    line(paper,1.6,-5,-28,0,-22,5,-27)
    line(paper,1.6,-3,-24,-3,-17)
    line(paper,1.6,2,-23,2,-15)
    line(paper,1.6,-7,-5,-4,-10,5,-10,8,-5)
  } else if (outfit%4===1) line(ink,2,-8,-28,6,-1)
  else oval(shirt===ink?paper:ink,7,-18,3,3)
  c.restore()
  arm(-1)
  c.save()
  c.translate(head,-82 + (gesture===1 ? 1.7 : 0))
  c.rotate(running ? .14 : (gesture===2 ? -.15 : 0))
  if (hair===1 || hair===4) {
    oval(ink,-6,-2,14,16)
    oval(ink,-10,7,10,12)
    if (hair===4) oval(ink,-19,2,7,13,0,.7)
  }
  oval(paper,0,0,12.7,14,2.7)
  const eye = look * 2
  oval(ink,2+eye,-.4,1.5,2.8)
  oval(ink,9+eye*.5,-1,1.2,2.5)
  if (outfit%5===1) {
    oval('transparent',2+eye,0,4.2,4,1.5)
    oval('transparent',10,0,3.8,4,1.5)
    line(ink,1.5,-10,-2,-2+eye,-1)
  }
  line(ink,1.7,4,7,7,7,9,5.5)
  if (hair===0) {
    shape(ink,'M-14 -1 Q-17 -17 -2 -17 Q11 -18 13 -7 L21 -4 Q22 -1 9 -3 L-8 -4 L-10 3Z')
    line(paper,1.8,-10,-6,9,-7)
  } else if (hair===2) {
    shape(ink,'M-14 -3 Q-15 -19 -2 -18 Q12 -18 14 -5 L-13 -2Z')
    line(paper,2,-11,-6,11,-8)
    oval(ink,-4,-19,4,4)
  } else if (hair===3) {
    for(let i=0;i<6;i++) oval(ink,-11+i*4.4,-5-7*Math.sin(i*.65),5.5,6.4)
  } else {
    shape(ink,'M-12 5 Q-21 -12 -6 -16 Q6 -21 14 -8 Q11 -3 3 -7 L-3 -4 L-5 -8 L-9 4Z')
    if(hair===5) oval(ink,-10,-15,7,7)
    if(hair===6) line(paper,1.5,-12,-8,-9,-11,-4,-13)
  }
  oval(paper,-10,4,3.6,4.2,1.7)
  c.restore()
  c.restore()
}

// Pre-rasterise individual cels on demand. Only close-ups need vector strokes.
const cells = new Map()
const sheets = new Map()
function allocate(size) {
  let sheet=sheets.get(size)
  const columns=16, height=Math.ceil(size*1.25)
  if(!sheet || sheet.used===columns*8) {
    const atlas=document.createElement('canvas')
    atlas.width=size*columns
    atlas.height=height*8
    sheet={atlas,used:0}
    sheets.set(size,sheet)
  }
  const i=sheet.used++
  return {atlas:sheet.atlas,x:(i%columns)*size,y:Math.floor(i/columns)*height,height}
}
export function person(ctx,x,y,h,id,dir,step,gesture,look,close=false) {
  const size = 80
  const outfit = id%24
  if (close || h>150) {
    ctx.save()
    ctx.translate(x,y)
    ctx.scale(dir*h/100,h/100)
    draw(ctx,outfit,step,gesture,look)
    ctx.restore()
    return
  }
  const key = ((((size+outfit)*2+(dir===1))*14+step+1)*6+gesture)*3+look
  let cel = cells.get(key)
  if (!cel) {
    cel = allocate(size)
    const c = cel.atlas.getContext('2d')
    c.save()
    c.translate(cel.x+size/2,cel.y+1.17*size)
    c.scale(dir*size/100,size/100)
    draw(c,outfit,step,gesture,look)
    c.restore()
    cells.set(key,cel)
  }
  if(!ctx)return
  // A downsampled copy keeps faces legible even at a few pixels per person.
  const small=h<16
  if(small && !cel.atlas.small) {
    const copy=document.createElement('canvas')
    copy.width=cel.atlas.width/4
    copy.height=cel.atlas.height/4
    const c=copy.getContext('2d')
    c.imageSmoothingQuality='high'
    c.drawImage(cel.atlas,0,0,copy.width,copy.height)
    cel.atlas.small=copy
  }
  const scale=small?.25:1
  ctx.drawImage(small?cel.atlas.small:cel.atlas,cel.x*scale,cel.y*scale,size*scale,cel.height*scale,
    x-h/2,y-h*1.17,h,h*cel.height/size)
}
for(let outfit=0;outfit<24;outfit++) for(const dir of [-1,1]) {
  for(let step=0;step<12;step++) person(null,0,0,40,outfit,dir,step,0,0)
  for(let pose=0;pose<5;pose++) person(null,0,0,40,outfit,dir,-1,pose,0)
}
