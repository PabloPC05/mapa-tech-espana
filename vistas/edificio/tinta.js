// Taller de tinta. Coordenadas locales en cada dibujo, con los pies en y = 0.
'use strict'
const K='#080808', W='#fff', {sin,cos,PI}=Math
let c
const paths=new Map()
function pen(fill,width,stroke=K,p) {
  if(fill){c.fillStyle=fill;c.fill(p)}
  if(width){c.strokeStyle=stroke;c.lineWidth=width;c.stroke(p)}
}
function ink(d,fill=W,w=2.4,s=K){
  if(!paths.has(d))paths.set(d,new Path2D(d))
  pen(fill,w,s,paths.get(d))
}
function line(d,w=1.6,s=K){ink(d,null,w,s)}
function link(x,y,x2,y2,w=1.5,s=K){
  c.beginPath();c.moveTo(x,y);c.lineTo(x2,y2);c.strokeStyle=s;c.lineWidth=w;c.stroke()
}
function oval(x,y,rx,ry=rx,f=K,w=0,s=K){
  c.beginPath();c.ellipse(x,y,rx,ry,0,0,2*PI)
  if(f){c.fillStyle=f;c.fill()}
  if(w){c.lineWidth=w;c.strokeStyle=s;c.stroke()}
}
function box(x,y,a,b,f=W,w=2,r=0,s=K){
  if(!w&&!r){c.fillStyle=f;c.fillRect(x,y,a,b);return}
  c.beginPath();c.roundRect(x,y,a,b,r)
  if(f){c.fillStyle=f;c.fill()}
  if(w){c.lineWidth=w;c.strokeStyle=s;c.stroke()}
}
function at(x,y,z,draw,angle=0,flip=1){
  c.save();c.translate(x,y);if(angle)c.rotate(angle);c.scale(z*flip,z);draw();c.restore()
}
function clip(x,y,w,h,draw){
  c.save();c.beginPath();c.rect(x,y,w,h);c.clip();draw();c.restore()
}
function lettering(t,x,y,size,color=K,max=800){
  c.fillStyle=color;c.font='italic 1000 '+size+'px Jakarta, sans-serif';c.textAlign='center'
  c.fillText(t,x,y,max)
}
function texture(gap,radius,slash=false){
  const tile=document.createElement('canvas')
  tile.width=tile.height=gap*2
  c=tile.getContext('2d');box(0,0,gap*2,gap*2,W,0)
  for(let i=0;i<2;i++){
    if(slash){link(-1,1+gap*(i+1),1+gap*(i+1),-1,radius);link(gap-1,2*gap+1,2*gap+1,gap-1,radius)}
    else oval(gap*(i+.5),gap*(i+.5),radius)
  }
  const p=c.createPattern(tile,'repeat');p.setTransform(new DOMMatrix().scale(.5));return p
}
const light=texture(7,1.35), dots=texture(6,2.1), shade=texture(6,3.35), hatch=texture(8,2,true)
function surface(w,h,scale,draw){
  const old=c, el=document.createElement('canvas')
  el.width=Math.ceil(w*scale);el.height=Math.ceil(h*scale)
  c=el.getContext('2d');c.scale(el.width/w,el.height/h);c.lineCap=c.lineJoin='round'
  draw();c=old;return el
}
function sparkle(x,y,z=1){
  at(x,y,z,()=>ink('M0 -16 Q1 -1 11 0 Q1 2 0 16 Q-2 2 -11 0 Q-1 -2 0 -16Z',W,1.8))
}
function burst(x,y,z,text){
  if(z<=0)return
  at(x,y,z,()=>{
    ink('M-54 2L-81 -14 -44 -12 -51 -34 -19 -20 -10 -41 4 -23 40 -40 32 -17 69 -23 49 -6 78 7 44 12 51 35 18 21 9 44 -6 23 -39 38 -34 17 -69 27Z',W,3)
    lettering(text,0,10,29,K,100)
    line('M-65 -30l-12 -9M-80 -23l-19 -5M62 19l17 11M52 32l7 9',3)
  },-.13)
}
function cat(x,y,z,t){
  at(x,y,z,()=>{
    oval(0,0,48,5)
    at(-20,-8,1,()=>ink('M0 5C-40 7 -55 -13 -50 -35C-47 -50 -36 -44 -40 -31Q-42 -3 0 -7Z',K),sin(t*3)*.22)
    ink('M-29 -2Q-34 -21 -16 -22Q-24 -44 -1 -48L16 -40Q27 -25 20 -4Z',K)
    ink('M1 -40Q17 -34 15 -7L9 -4 -1 -18Z',W,0)
    for(const i of [-5,11])oval(i,-3,8,4,W,2)
    at(6,-53,1,()=>{
      ink('M-27 5L-29 -27 -12 -15Q2 -19 13 -15L28 -26 25 0Q35 21 1 22Q-25 21 -27 5Z',K,2)
      line('M-24 8l-17 -5M-24 11l-20 1M21 7l19 -5M22 10l21 3',1.8)
      for(const i of [-9,10]){oval(i,0,8,cos(t*3)>.98?1:9,W);oval(i+2,-1,2,6)}
      ink('M-3 9L5 9 1 13Z',W,0);line('M1 12q-2 6 -7 2M1 12q1 6 6 2',1,W)
    },sin(t*2)*.09)
  })
}
const attributes=[
 ['Cara','Redonda','Alargada','Cuadrada','Ancha'],
 ['Pelo','Alborotado','Rizos','Melena','Moño','Cresta','Al ras'],
 ['Gafas','Redondas','Sin gafas','De pasta','De sol'],
 ['Ropa','Sudadera','Rayas','Cazadora','Camiseta'],
 ['Accesorio','Cascos','Mochila','Pañuelo','Gorra','Ninguno'],
 ['Objeto','Consola','Portátil','Minibot','Cubo','Ninguno']
]
function portrait(a,t,mood=0){
  const [face,hair,specs,,acc]=a
  const open=mood===2,detail=a[6],tone=detail===2||detail===6?light:W
  if(hair===2)ink('M-48 -20Q-63 7 -55 31L-65 53Q-36 71 50 52L44 -19Z',K)
  ink([
    'M-44 1C-54 -64 42 -71 45 -7Q62 39 15 44Q-41 53 -44 1Z',
    'M-37 5C-54 -56 32 -72 40 -14Q45 12 51 25C55 59 -22 60 -27 26Z',
    'M-44 12L-48 -17Q-50 -43 -19 -43L21 -44Q49 -46 47 -12L52 28Q55 47 28 46L-20 44Q-46 43 -44 12Z',
    'M-40 -8C-35 -65 41 -52 44 -4Q77 31 34 41Q-23 56 -48 22Z'
  ][face],tone,3.3)
  ink('M-35 5C-59 -18 -68 26 -36 24',tone,2.8)
  line('M-49 14q-1 -12 8 -2l-4 3',1.6)
  if(hair===3){oval(-35,-43,26,22,K,2);line('M-53 -48q3 -11 19 -12M-48 -44l6 -9',1.4,W)}
  ink([
    'M-37 6Q-47 -7 -56 -2L-51 -15Q-64 -16 -67 -31L-53 -28Q-63 -39 -57 -51Q-49 -39 -34 -44Q-47 -50 -43 -64Q-31 -53 -13 -56Q1 -70 15 -66L9 -59Q43 -70 58 -45Q42 -49 38 -44Q54 -42 56 -26Q47 -33 32 -28Q19 -12 2 -14L10 -27Q-7 -14 -21 -19L-17 -25Q-31 -24 -34 6Z',
    'M-36 5C-42 -12 -66 6 -58 -16Q-77 -33 -52 -41Q-54 -66 -29 -56Q-22 -76 0 -59Q19 -78 32 -57Q56 -61 52 -43Q71 -27 45 -20Q32 -8 19 -23Q3 -10 -7 -23Q-23 -7 -29 -20Z',
    'M-38 12Q-60 -4 -49 -33C-40 -66 50 -70 49 -17Q36 -15 25 -34Q10 -15 -30 -11L-35 12Z',
    'M-37 10C-69 -20 -38 -57 0 -52Q44 -53 46 -20Q20 -17 10 -32Q-9 -14 -31 -15Z',
    'M-42 -24Q-33 -48 -42 -60L-23 -53 -28 -71 -7 -57 7 -74 11 -58 38 -65 27 -47 52 -49 42 -24Q22 -11 11 -26Q-11 -34 -42 -24Z',
    'M-41 -1Q-55 -48 -6 -47Q29 -50 39 -29Q-10 -43 -31 -22L-37 0Z',
    'M-40 6Q-71 -20 -42 -34L-36 -30 -45 -42Q-28 -52 -20 -43L-32 -19Z',
    'M-38 2Q-72 -7 -61 -37Q-52 -66 -20 -57Q12 -80 45 -68Q76 -43 42 -26Q23 -19 -7 -32Q-35 -32 -38 2Z',
    'M-42 -7Q-62 -41 -36 -60C-22 -80 31 -75 46 -53Q75 -20 48 30L45 -8Q37 -39 7 -39Q-18 -16 -37 -19L-36 21Z',
    'M-38 2Q-57 -6 -49 -18Q-64 -34 -44 -36Q-47 -54 -29 -49Q-28 -64 -10 -54Q6 -69 12 -52Q35 -61 36 -46Q61 -50 50 -30Q65 -24 48 -16Q34 -9 22 -21Q5 -15 -3 -23Q-32 -14 -38 2Z',
    'M-41 0Q-63 -16 -50 -38L-55 -58 -34 -50Q-9 -71 18 -53L38 -65 41 -46Q58 -35 51 -17Q40 -23 27 -21L13 -37Q-4 -18 -28 -26Z'
  ][hair],[2,5,8,10].includes(hair)?dots:hair===6?W:K,3)
  line('M-43 -29q7 -10 19 -11M-35 -29l10 -6M-29 -28l6 -4',1.4,hair===2||hair===5?K:W)
  if(hair===6)line('M-17 -32q8 -7 25 -4M-8 -28q9 -5 22 -2M-40 -15l-6 -6M-36 -21l-5 -7',1.5)
  if(hair===8){
    ink('M-41 -18Q-36 39 5 45Q28 51 49 24L41 58Q-2 77 -60 49Q-46 18 -50 -15Z',dots,2.4)
    line('M-47 15Q-29 54 11 54M-45 33Q-30 52 -20 53',1.7)
  }
  if(hair===7)line('M-24 -44Q14 -37 39 -58M-27 -50Q-3 -42 17 -54',2,W)
  if(hair===10)for(const d of [-1,1])at(d*44,-47,.74,()=>{
    oval(0,0,23,22,K,2);line('M-13 3Q-11 -17 12 -9M-6 7Q-12 0 2 -4',2,W)
  })
  if(detail===1||detail===5){
    ink('M-34 7Q-26 32 -1 22Q27 13 40 22L48 7Q56 54 24 57L13 63 8 56 -4 59Q-30 49 -34 7Z',detail===1?K:hatch,2)
    oval(12,28,21,13,W,1.3)
    line('M-11 38l4 9M-15 33l1 7M21 45l-1 6M28 42l2 5',1.3,W)
  }
  if(detail===3)line('M-30 19l7 -1M-29 16l6 1M-24 13l-9 -2M34 28l9 -3M1 -26Q17 -31 26 -26',1.5)
  if(acc===3){
    ink('M-51 -22Q-54 -62 -5 -62Q31 -64 41 -35L-16 -23Z',W,3)
    ink('M-13 -23Q44 -47 70 -30Q65 -19 16 -20Z',K)
    line('M-14 -59q-13 9 -9 31M-40 -42l4 -6M-39 -37l6 -9')
    oval(-9,-63,6,3)
  }
  const blink=(t%3.3)<.12
  for(const i of [-9,31]){
    at(i,1,1,()=>{
      ink(open?'M-10 -17Q-4 -26 9 -19Q0 -20 -10 -17Z':'M-11 -14Q-2 -21 9 -16Q-4 -16 -11 -14Z',K,1.5)
      if(specs===0)oval(0,2,18,18,null,3.8)
      if(specs>1)box(-17,-10,34,26,specs===3?K:null,4,7)
      if(specs===3)line('M-10 4l6 -8M-5 5l7 -9',2,W)
      else if(blink||mood===1)line('M-6 3q5 -7 11 0',3)
      else{oval(3,2,open?3:4.7,open?4:8);oval(4,-1,1.5,2,W)}
    })
  }
  if(specs!==1)line('M8 0q3 -3 6 0M-27 -1l-12 -3',3)
  ink('M9 5C17 3 26 15 12 14',W,2.2)
  line('M-24 22l3 -4M-18 24l3 -5M-12 24l2 -3M37 21l2 -3M42 20l2 -3',1.3)
  if(face===1||face===3){for(const x of [-25,-19,-13,36,43])oval(x,14+(x*x%5),.95)}
  if(open)oval(13,28,8,10)
  else if(detail===3||mood===3)line('M-4 30Q9 20 30 27M-6 28L-7 32M31 25L33 29',3)
  else if(detail===4)line('M0 26Q19 37 32 19M30 19l6 1',3)
  else{
    ink('M-4 22Q10 26 29 18Q24 37 10 36Q1 35 -4 22Z',K,2)
    ink('M0 24Q14 26 26 20L22 26Q8 30 3 28Z',W,0)
    ink('M8 34Q14 29 19 32Q14 36 8 34Z',W,0)
    line('M-6 24l3 -4M17 25l-.5 2',1.25)
  }
  if(detail===7){
    ink('M12 19Q28 13 31 21T48 20Q46 35 23 30L12 24Q-1 36 -22 26Q-11 27 -7 21Q-1 14 12 19Z',K,1.35)
    line('M-9 24l9 -4M23 20l5 4',1,W)
  }
  if(acc===0){
    line('M-51 -3Q-51 -66 -4 -62Q30 -62 41 -41',8)
    line('M-52 -4Q-52 -64 -7 -62Q25 -63 39 -43',2.4,W)
    oval(-46,7,14,21,K,2,W);oval(-50,7,11,18,W,3);oval(-51,7,7,13,dots,1.6)
    ink('M-49 -2l-7 11 5 -1 -1 7 6 -12 -4 1Z',K,1)
  }
}
function gadget(id,t){
  if(id===0){
    box(-18,-31,39,58,K,2,6);box(-21,-32,37,56,W,2.7,6)
    box(-17,-27,29,25,K,1,4);box(-13,-23,21,16,light,0)
    line('M-8 -14v-3M3 -14v-3M-5 -12h5',2)
    line('M-11 5v10M-16 10h10',3.4);oval(8,6,2.7);oval(2,11,2.7)
    line('M4 20l2 -4M8 20l2 -5M12 19l1 -4',1)
  }else if(id===1){
    box(-32,-32,64,61,K,2,5);box(-33,-33,61,57,dots,3,5);lettering('</>',-2,1,18)
  }else if(id===2){
    link(0,-29,4,-43,3);oval(4,-43,4);box(-16,-11,32,31,dots,3)
    box(-24,-33,48,30,W,3,7);box(-20,-27,40,17,K,1,6)
    for(const x of [-10,10])oval(x,-18,3,4,W)
    link(-6,4,7,4,3);line('M-16 -1l-12 7 -5 -14M16 0l11 6 5 -18',4)
  }else if(id===3){
    ink('M-23 -19L5 -28 24 -18 24 11 -6 23 -23 11Z',W,3)
    ink('M-23 -19L-6 -9 24 -18 24 11 -6 23 -23 11Z',dots)
    line('M-6 -9v32M-23 -9l17 10 30 -10M-23 1l17 10 30 -10M-12 -12l30 -9M-18 -16l30 -9M4 18v-30l-18 -10M14 15v-30l-16 -10M-17 -15v30M-12 -12v30')
  }
}
// Guarda las piezas de tinta, no fotogramas completos. Las articulaciones
// conservan sus propios ejes de giro incluso al ampliar una habitación.
const pieces=new Map()
function sprite(key,x,y,w,h,draw){
  const matrix=c.getTransform()
  const scale=Math.hypot(matrix.a,matrix.b)
  const resolution=scale>1.3?Math.min(4,Math.ceil(scale*1.25)):1.5
  const id=key+'-'+resolution
  let image=pieces.get(id)
  if(!image){
    if(pieces.size>=180)pieces.delete(pieces.keys().next().value)
    image=surface(w,h,resolution,()=>{c.translate(-x,-y);draw()})
    // Filete de reserva alrededor de cada silueta para separarla del telón.
    if(key.startsWith('cast')){
      const body=image
      const mask=surface(w,h,resolution,()=>{
        c.drawImage(body,0,0,w,h)
        c.globalCompositeOperation='source-in';box(0,0,w,h,W,0)
      })
      image=surface(w,h,resolution,()=>{
        for(let i=0;i<8;i++)c.drawImage(mask,cos(i*PI/4)*2.1,sin(i*PI/4)*2.1,w,h)
        c.drawImage(body,0,0,w,h)
      })
    }
    pieces.set(id,image)
  }
  c.drawImage(image,x,y,w,h)
}
function person(a,t,{walk=0,mood=0,pose=0}={}){
  const [,hair,,shirt,acc,item,detail,shape]=a
  const cast=detail===undefined?'':'cast'
  const step=sin(t*13)*walk, bob=2*sin(t*3)+Math.abs(step)*4
  oval(1,0,51,5)
  for(const side of [1,-1]){
    at(side*13,-51,1,()=>sprite(cast+'legs'+(shirt===2),-19,-12,58,71,()=>{
      ink('M-14 -6L11 -6 17 26 13 27 15 37 -9 37 -11 29 -15 27Z',shirt===2?dots:K,2.5)
      line('M-11 29l22 1M-7 26l5 -3',1.6,W)
      ink('M-10 35L10 34Q14 42 23 40Q36 39 34 51Q17 56 -11 52Z',W,3)
      line('M-10 48Q24 51 33 46M7 38l4 4M12 37l4 4M-5 39v5',1.6)
    }),-side*.115-step*.61,side)
  }
  at(0,-bob,1,()=>{
    const cloth=[W,W,K,dots,W,hatch,W][shirt]
    sprite(cast+'coat'+shirt+acc,-69,-116,126,100,()=>{
      if(acc===1){box(-57,-95,44,58,dots,3,12);box(-62,-72,21,29,W,2,6);line('M-62 -63h18M-49 -63v6',2)}
      ink('M-23 -94Q-9 -108 21 -98Q31 -90 31 -48L34 -40Q21 -31 -29 -37L-33 -43Z',cloth,3)
      if(shirt===1)for(let i=0;i<4;i++)link(-26,-47-i*12,28,-49-i*12,6)
      if(!shirt){
        ink('M-23 -86Q-44 -99 -31 -108L28 -105Q41 -97 26 -85L4 -78Z',dots)
        line('M-5 -83l-2 18M11 -84l2 13M-18 -53l6 -8h24l7 7M-31 -44q20 4 60 -1',1.7)
        oval(-7,-65,2);oval(13,-71,2)
      }
      if(shirt===2)line('M-21 -85L-8 -66 -11 -42M22 -89L7 -60 8 -40M-8 -77l15 3',2,W)
      if(shirt===4){
        ink('M-23 -91L0 -72 22 -92 14 -64 0 -71 -12 -62Z',dots,2)
        ink('M-6 -70L4 -72 9 -49 1 -40 -6 -49Z',K,1.5)
        box(12,-64,15,12,W,1.5,2)
      }
      if(shirt===5)ink('M-26 -53L30 -52 44 -26Q0 -17 -41 -28Z',hatch,3)
      if(shirt===6){
        line('M-20 -87L-18 -69H18L21 -86',7)
        box(-22,-67,45,29,K,2,4);box(-12,-63,23,15,dots,2)
      }
      if(acc===2){ink('M-35 -92L-63 -76 -44 -75 -56 -66Q-34 -64 -24 -85L12 -65 32 -92Z',dots,3)}
    })
    const key=cast+'face'+[a[0],hair,a[2],acc,mood,detail,t%3.3<.12].join('.')
    at(0,-126,cast?[.93,1,.89,.97][shape]:1,()=>sprite(key,-78,-82,157,156,()=>portrait(a,t,mood)),.035*sin(t*2)+step*.06-(mood===1 ? 0.11:0))
    for(const side of [-1,1]){
      const hold=side===1&&item!==4
      at(23*side,-81,1,()=>sprite(cast+'arm'+shirt+(hold?item:4),-12,-36,84,96,()=>{
        ink(hold?'M-3 -5Q15 -15 19 15L33 8 39 30Q11 46 3 29L-3 16':'M-4 -6Q21 -17 20 33L-1 35 -5 9',cloth,2.8)
        if(hold)at(29,13,1,()=>gadget(item,t),.12)
        else line('M0 27l19 -2',1.8,shirt===2?W:K)
        at(hold?24:9,hold?28:39,1,()=>{
          ink('M-9 1Q-10 -11 1 -8Q11 -15 12 -5Q19 0 12 5Q10 12 3 11Q-8 12 -9 1Z',W,2.5)
          line('M2 -1Q2 -7 11 -5M13 4l-6 1M10 9l-5 -1',1.5)
        })
      }),side===1&&hold?-.1+sin(t*3)*.06:step*.63-side*(pose+.14)+(cast&&side===1?.26*sin(t*4+shape):0),side)
    }
  })
}
