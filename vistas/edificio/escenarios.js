'use strict'
// Cada decorado tiene su propia cámara y sus puntos de anclaje en porcentajes.
// Centro y ancho de acción, nombre, fecha, lugar, organización, estado y fuente.
const roomsPlan=[
  [49,91,[23,6,54,23],[4,9,16,19],[4,33,24,13],[80,21,16,19],[38,33,22,7],[79,86,18,10]],
  [64,69,[5,9,55,22],[69,6,24,18],[4,61,23,14],[4,36,23,19],[69,29,23,7],[5,81,20,12]],
  [48,92,[18,12,63,21],[4,38,19,17],[75,37,22,14],[29,37,41,15],[3,7,14,10],[78,84,19,12]],
  [36,72,[4,7,64,18],[75,11,20,21],[73,39,23,14],[73,59,23,20],[6,33,23,9],[74,84,20,11]],
  [61,72,[31,6,64,22],[6,7,19,21],[5,34,21,15],[4,55,22,21],[46,33,25,8],[5,83,19,11]],
  [50,79,[6,9,64,23],[76,9,19,19],[8,37,26,13],[59,36,34,14],[36,38,20,8],[79,86,18,10]],
  [40,76,[7,14,55,21],[70,16,23,16],[71,57,25,14],[70,37,26,16],[9,39,21,8],[75,80,21,13]],
  [61,70,[34,10,60,21],[6,12,22,19],[5,59,22,15],[5,36,22,18],[68,35,23,8],[5,81,20,12]],
  [37,73,[6,8,57,23],[69,8,24,18],[70,33,26,16],[72,55,24,20],[23,36,21,9],[74,82,21,12]],
  [54,84,[23,5,55,24],[4,8,16,17],[73,33,24,14],[4,33,28,16],[80,9,17,11],[79,85,18,11]],
  [54,78,[10,10,61,23],[76,12,18,19],[9,38,26,13],[60,37,33,14],[37,38,20,9],[78,85,19,11]],
  [58,72,[30,9,64,23],[5,7,20,22],[5,35,23,16],[4,57,24,19],[44,36,26,8],[6,82,20,12]]
]
// En vertical los objetos de escena rodean la acción por arriba y por abajo.
function portraitPlan(r){
  const name=[5,5,90,17],lowName=[5,22,90,17]
  const owner=[6,79,51,17],stamp=[60,78,36,6],go=[62,86,34,9]
  const arrangements=[
    [name,[5,27,40,13],[49,26,46,15],[6,82,49,14],stamp,go],
    [name,[55,27,40,13],[5,26,46,15],[45,79,50,17],[5,79,36,6],[6,87,34,9]],
    [lowName,[5,5,42,13],[51,5,44,13],owner,stamp,go],
    [[5,5,90,14],[5,24,46,14],[45,80,51,15],[55,24,40,15],[5,79,36,6],[6,87,34,9]],
    [name,[5,25,40,14],[49,25,46,15],owner,stamp,go],
    [lowName,[55,5,40,13],[5,5,46,13],[45,79,50,17],[5,79,35,6],[5,87,35,9]],
    [[5,10,90,15],[56,30,39,11],[5,28,46,13],[6,82,49,14],stamp,go],
    [name,[6,26,43,14],[45,79,50,17],[53,26,42,15],[5,79,36,6],[6,87,34,9]],
    [lowName,[5,5,43,13],[52,5,43,13],owner,stamp,go],
    [name,[56,27,39,13],[5,26,46,15],owner,stamp,go],
    [lowName,[54,6,41,12],[5,5,45,14],[6,82,49,14],stamp,go],
    [lowName,[5,5,42,13],[51,5,44,13],[45,79,50,17],[5,79,36,6],[6,87,34,9]]
  ]
  return [50,100,...arrangements[r.layout]]
}
const forms=[
  ['monitor','tear','road','mug','led','phoneLink'],
  ['beam','punch','crate','coat','stampInk','laptopLink'],
  ['cloth','tear','ticket','pass','led','phoneLink'],
  ['ticker','punch','road','pass','led','laptopLink'],
  ['scope','vial','crate','coat','stampInk','phoneLink'],
  ['folio','tear','ticket','bookplate','stampInk','mailLink'],
  ['awning','cake','crate','mug','led','phoneLink'],
  ['capsule','punch','road','pass','led','laptopLink'],
  ['parcel','tear','crate','bookplate','stampInk','mailLink'],
  ['score','punch','ticket','coat','led','laptopLink'],
  ['cloth','cake','road','mug','stampInk','mailLink'],
  ['dial','punch','ticket','pass','led','phoneLink']
]
function stageGeometry(r,el,x,y,w,h,single){
  const vertical=h>w*1.14
  const [center,span,...rects]=vertical?portraitPlan(r):roomsPlan[r.layout]
  if(single){
    el.classList.toggle('upright',vertical)
    const parts=[...el.querySelectorAll('.decor>*,.source')]
    parts.forEach((node,i)=>{
      const [a,b,d,f]=rects[i]
      node.classList.add(forms[r.layout][i])
      Object.assign(node.style,{left:a+'%',top:b+'%',width:d+'%',height:f+'%'})
      const start=i===0?Math.min(h*.074,w*(vertical?.086:.046)):i===1?Math.min(h*.038,w*.05):Math.min(h*.026,w*(vertical?.045:.018))
      node.style.fontSize=Math.max(i===0?17:12,Math.floor(start))+'px'
    })
    // Ajuste sobre las cajas tipográficas reales, incluidos nombre y sede largos.
    for(const node of parts){
      let size=parseFloat(node.style.fontSize)
      while(size>9&&(node.scrollHeight>node.clientHeight+1||node.scrollWidth>node.clientWidth+1))
        node.style.fontSize=--size+'px'
    }
  }
  const logical=single&&!vertical&&w/h>1.06&&['hack','talk'].includes(r.scene)?718:360
  const cap=single?(vertical?.36:[.56,.61,.535,.64,.59,.53,.55,.57,.60,.53,.54,.56][r.layout]):.72
  const scale=Math.min(w*(single?span:97)/100/logical,h*cap/264)
  const bottom=single&&vertical?.774:.99
  return {r,x,y,w,h,logical,scale,sy:y+h*bottom-264*scale,sx:x+w*(single?center:50)/100-logical*scale/2,vertical,rects,single}
}
function prop(x,y,w,h,kind){
  const cx=x+w/2,cy=y+h/2
  // Objetos con profundidad. El texto se compone en el DOM por encima.
  at(cx,cy,1,()=>{
    const a=w/2,b=h/2
    if(['monitor','scope','score','dial','capsule','ticker'].includes(kind)){
      if(kind==='monitor'){
        box(-a*.16,b,a*.32,b*.49,hatch,3);box(-a*.38,b*1.44,a*.76,9,W,3,3)
      }
      box(-a-5,-b+5,w+14,h+7,K,3,14)
      box(-a-6,-b-6,w+12,h+12,W,3,14)
      for(let j=0;j<3;j++)oval(a-11-j*9,b+3,2.4)
      if(kind==='dial')for(const d of [-1,1])oval(d*(a+5),0,9,16,dots,2)
      if(kind==='score')for(let j=0;j<17;j++)oval(-a+j*w/16,-b-1,2.5)
    }
    if(['cloth','beam','folio','pass'].includes(kind)){
      for(const d of [-1,1]){
        const end=d*a*.86
        link(end,-b+3,end*.83,kind==='pass'?Math.max(-cy,-b-30):-cy,2.6)
        oval(end,-b,5,6,W,2)
        if(kind==='cloth')at(d*a,b*.24,Math.min(w/522,h/115),()=>ink('M-16 -23L56 -31 36 2 62 37 -13 40Z',hatch,3),0,d)
      }
      if(kind==='beam'){
        box(-a-5,-b-4,w+10,9,hatch,3)
        box(-a-6,b-4,w+12,9,hatch,3)
      }
    }
    if(kind==='tear'){
      for(let j=3;j>0;j--)box(-a-j*2,-b+4*j,w,h,W,1.8,4)
      for(let i=0;i<5;i++)box(-a*.7+i*w*.175,-b-8,5,16,W,2,3)
    }
    if(kind==='cake'){
      for(let i=-1;i<=1;i++)at(i*w*.26,-b,.85,()=>{
        box(-4,-21,8,22,hatch,2);ink('M0 -21Q-11 -24 0 -38Q11 -24 0 -21Z',W,2)
      })
      oval(0,b+2,a*1.09,8,W,2)
    }
    if(kind==='mug'){
      box(-a-8,b,w*1.14,9,W,2,3)
      oval(a-2,0,w*.135,h*.31,W,3);oval(a,0,w*.079,h*.21,dots,2)
      oval(0,-b+1,a,9,W,2);oval(0,-b+1,a*.84,6)
      at(-13,-b-10,.81,()=>line('M0 0Q-16 -9 -6 -18T-3 -39M18 0Q9 -5 19 -15T25 -26',2))
    }
    if(kind==='road'&&y<height*.69){
      box(-5,b,10,Math.min(89,2*b),hatch,2);link(-a+12,b+3,a-12,b+3,3)
    }
    if(kind==='coat'){
      at(0,-b,Math.min(w/165,h/99),()=>{line('M-65 0L0 -22 65 0M0 -21Q-13 -33 0 -41Q12 -43 10 -32',3)})
      for(const d of [-1,1])at(d*a*.77,-b,1,()=>{
        ink('M0 0L17 -3 42 21 29 44 14 35 0 57Z',dots,2)
      },0,d)
    }
    if(kind==='laptopLink'){
      box(-a-8,b,w+16,7,hatch,2,3)
      box(-16,b,32,4,W,1)
    }
    if(kind==='punch'){box(-a*.6,-b-9,a*1.2,9,hatch,2);box(-a*.43,-b-18,a*.86,17,W,2);for(let i=-2;i<=2;i++)oval(i*a*.15,-b-12,2)}
    if(kind==='phoneLink')for(const d of [-1,1])at(d*(a+4),-b*.14,.83,()=>line('M0 -12Q10 0 0 13M6 -19Q22 -1 6 19',2.4),0,d)
  })
}

function rack(x,y,z,rows=5){
  at(x,y,z,()=>{
    box(-48,-14,99,rows*33+29,K,3,6)
    for(let i=0;i<rows;i++)at(0,i*33,1,()=>{
      box(-44,0,87,28,W,2,3);box(-39,4,43,20,dots,1.6)
      for(let j=0;j<7;j++)link(-34+5*j,7,-34+5*j,21,1.6)
      for(let j=0;j<3;j++)oval(14+j*10,12,3,3,(i+j)%3?K:W,1.5)
      link(9,20,36,20,1.6)
    })
    line('M-34 -12C-43 -91 18 -38 22 -99M-1 -13Q-19 -48 32 -62',4)
  })
}
function spotlight(x,y,z){
  at(x,y,z,()=>{
    line('M0 -162V-18',3)
    box(-8,-27,16,24,hatch,2,5)
    oval(0,5,11,15,W,2)
    ink('M-37 6Q-27 -17 0 -18Q27 -17 37 6Z',K,2.4)
    line('M-20 1L-14 -7M-10 -4L-6 -9',2,W)
    line('M-25 16l-7 11M-13 22l-5 13M21 15l7 10',2)
  })
}
function shelf(x,y,z,style){
  at(x,y,z,()=>{
    box(-101,0,204,8,W,2);line('M-87 9V35L-59 8M88 8V35L58 9',3)
    for(let j=0;j<5;j++)at(-74+37*j,0,1,()=>{
      if(style==='lab'){
        const h=35+j*13%25
        box(-13,-h,26,h,W,2,5)
        box(-8,-h-9,16,11,hatch,1.8);box(-10,-h*.55,20,h*.5,j%2?dots:K,1)
        link(-8,-h+6,-8,-h+14,2)
      }else if(style==='pack'){
        box(-18,-31+j%2*4,35,30-j%2*4,j%2?W:dots,2)
        box(-3,-29+j%2*4,8,11,hatch,1);link(-13,-7,4,-7,2)
      }else at(0,0,.33+j*.026,()=>plant(0,0,1))
    })
  })
}
function workshop(x,y,z){
  at(x,y,z,()=>{
    box(-92,-59,184,114,light,2,6)
    for(let j=0;j<6;j++)at(j*28-70,0,1,()=>{
      oval(0,-39,3)
      if(j%2){
        ink('M-5 34V-11Q-19 -21 -7 -31L-5 -19 5 -19 7 -31Q19 -21 5 -11V34Z',W,2)
        oval(0,28,2)
      }else{box(-4,-13,8,46,hatch,2,3);box(-12,-25,24,12,W,2,3)}
    },j%2?.15:-.07)
  })
}
function setDressing(r,w,h,vertical){
  const n=r.layout,z=Math.min(w/734,h/480),u=vertical?w/364:z
  const floor=vertical?h*.72:h*[.82,.77,.79,.87,.8,.82,.83,.76,.8,.74,.79,.8][n]
  const dark=[0,3,7,9].includes(n)
  box(0,0,w,h,dark?K:W,0)
  if(dark&&n!==7){
    for(let j=0;j<18;j++)link(0,j*h/21,w,j*h/21,1,'#444')
  }
  if(!dark&&n!==2){
    box(0,floor*.7,w,floor*.3,light,0)
    link(0,floor*.7,w,floor*.7,2)
    for(let j=0;j<13;j++)bricks((j*193)%w,(j*91)%floor,2)
  }
  const vanish=[.5,.76,.48,.26,.56,.14,.67,.5,.84,.37,.45,.9][n]
  box(0,floor,w,h-floor,n===2?hatch:W,2)
  for(let i=-16;i<=16;i++){
    const x=(vanish+i/11)*w,xx=(vanish+i/6)*w
    link(x,floor,xx,h,1.45)
    if([6,9,3].includes(n)&&i%2===0){
      c.beginPath();c.moveTo(x,floor);c.lineTo(x+w/11,floor);c.lineTo(xx+w/6,h);c.lineTo(xx,h);c.closePath();c.fillStyle=dots;c.fill()
    }
  }
  for(const f of [.18,.47,.86])link(0,floor+f*(h-floor),w,floor+f*(h-floor),1.2)
  box(0,floor-12,w,13,W,2)
  const middle=vertical?h*.5:h*.47
  switch(n){
    case 0:
      for(const d of [-1,1]){
        const x=d<0?w*.073:w*.93
        rack(x,middle,u*.86,vertical?7:6)
        at(x,0,u,()=>line('M-25 0Q-48 109 34 134T12 328M-12 0C-42 156 78 79 42 261',2.2,W))
      }
      at(w*.51,h*.57,u,()=>{
        line('M-183 -51Q-46 -108 0 -43T194 -76M-182 -79Q-88 -122 -16 -68T171 -96',2,W)
        for(let j=-4;j<=4;j++)oval(j*41,-63+20*sin(j),3,3,W)
      })
      break
    case 1:
      box(0,0,w,22,hatch,3)
      for(let j=0;j<4;j++)pipe(w*.75+j*18,16,floor,11)
      workshop(w*.51,middle,u*.86)
      for(let i=0;i<11;i++)at(w*.81,h*.56,i%2?u*.68:u*.73,()=>ink('M-11 -64L-12 -103H12L10 -64Z',hatch,1.9),i*2*PI/11)
      oval(w*.81,h*.56,u*56,u*56,W,4);oval(w*.81,h*.56,u*23,u*23,hatch,3)
      spotlight(w*.61,h*.32,u*.85)
      break
    case 2:
      box(0,0,w,floor,K,1)
      for(const d of [-1,1])at(d<0?0:w,0,1,()=>{
        c.scale(w/730,floor/420)
        ink('M0 0H199Q175 175 66 242Q131 307 98 419H0Z',dots,3)
        line('M122 0Q112 148 52 230M69 0Q61 168 39 230M31 0Q37 131 20 229M51 255Q87 312 77 400M25 260Q40 314 22 394',4)
        ink('M0 231L77 225 72 256 0 249Z',W,2.5)
        for(let i=0;i<4;i++)oval(83+i*88,1,111,40+i*6,W,3)
      },0,-d)
      for(let j=0;j<16;j++)oval((j+.5)*w/16,floor+21,6,6,W,2)
      break
    case 3:
      for(let i=0;i<19;i++){
        const x=(i+.45)*w/19,cy=floor*(.79-.013*i+.11*sin(i*7.71))
        link(x,cy-57,x,cy+74,2,W);box(x-8,cy-25,16,50,i%2?dots:W,2)
      }
      box(0,h*.285,w,29,shade,2)
      for(let j=0;j<11;j++)at(j*w/10,h*.285+14,.6,()=>line('M-35 3l11 -14 15 18 11 -7 8 9 23 -19M23 -11l12 -1 1 11',3,W))
      break
    case 4:
      for(let i=0;i<6;i++)link(0,middle+i*h*.064,w,middle+i*h*.064,1.3)
      for(let i=0;i<18;i++)link(i*w/17,h*.39,i*w/17,floor,1)
      shelf(w*.8,middle,u,'lab');shelf(w*.43,middle+55*u,u*.76,'lab')
      at(w*.58,h*.17,u,()=>line('M-49 80h32l10 -26 15 56 11 -30h80',3))
      break
    case 5:
      for(let j=0;j<(vertical?4:8);j++){
        const z=w/(vertical?365:730)
        bookcase(j*92*z,floor-127*z,z,r.seed+j)
        bookcase(j*92*z,floor-254*z,z,r.seed+j*3)
      }
      box(w*.27,floor-186*u,w*.46,188*u,'#ffffff8a',0)
      for(const x of [.09,.91])spotlight(w*x,h*.3,u)
      break
    case 6:
      windowPane(w*.32,h*.35,u*1.35,r.seed%2===1)
      for(let i=0;i<15;i++)box(i*w/15,-5,w/15,h*.13,i%2?K:W,2,[0,0,w/30,w/30])
      shelf(w*.85,h*.72,u,'plants')
      box(0,floor-42,w,40,hatch,3);box(0,floor-52,w,12,W,3)
      break
    case 7:
      for(let j=0;j<84;j++)oval((j*123)%w,(j*79)%floor,1+j%3,1+j%3,W)
      if(r.scene==='wave'){
        for(let i=0;i<5;i++)at(w*.62,middle+32*i,u,()=>line('M-196 0q20 -28 40 0t40 0t40 0t40 0t40 0t40 0t40 0t40 0t40 0',1.3,W))
        break
      }
      at(w*.68,middle,u,()=>{
        oval(0,0,97,97,dots,3);oval(-28,-20,20,15,shade,2);oval(23,39,14,9,shade,2)
        oval(41,-37,25,18,shade,2)
        at(0,0,1,()=>{oval(0,0,151,23,null,10,W);oval(0,0,151,23,null,2,K)},-.27)
      })
      break
    case 8:
      for(let i=0;i<3;i++)shelf(w*.18,middle+i*53*u,u,'pack')
      for(let j=0;j<12;j++)oval(j*w/11,floor-24,18*u,18*u,hatch,2)
      box(0,floor-52*u,w,9*u,K,2)
      break
    case 9:
      for(let i=0;i<5;i++){
        const y=floor*.61+i*floor*.077
        link(0,y,w,y,5,W)
        for(let j=0;j<22;j++)oval(j*w/21,y-12,9,10,i%2?W:dots,1)
      }
      for(const d of [-1,1])at(d===1?w:0,0,u,()=>ink('M-15 0H27L184 285 -12 286Z','#ffffff55',0),0,-d)
      break
    case 10:
      for(let j=0;j<10;j++){link(w*.5,-12,j*w/9,h*.31,2);link(j*w/9,h*.31,j*w/9,floor,2)}
      link(0,h*.31,w,h*.31,3)
      for(let j=0;j<8;j++)plant((j+.5)*w/8,floor,1.07*u)
      shelf(w*.5,middle,u,'plants')
      break
    case 11:
      for(let j=0;j<16;j++){
        const x=(j+.5)*w/16
        const v=(.08+.07*cos(j*22))*h
        box(x-w/49,middle-v,w/24,2*v,j%3?hatch:K,1,8)
      }
      for(const x of [.11,.89])at(w*x,floor-61*u,u,()=>{
        box(-47,-110,94,161,K,3,6)
        for(const y of [-70,0]){oval(0,y,31,31,dots,3,W);oval(0,y,14)}
      })
      break
  }
  propsForScene(r,w,h,vertical)
  if(vertical)box(0,h*.765,w,h*.245,light,3)
}
function interior(area){
  const {r,x,y,w,h,vertical,rects,single}=area
  at(x,y,1,()=>{
    setDressing(r,w,h,vertical)
    if(single)rects.forEach(([a,b,d,f],i)=>{
      if(i!==5||r.url)prop(a*w/100,b*h/100,d*w/100,f*h/100,forms[r.layout][i])
    })
    else{
      link(w*.18,0,w*.18,37,3);link(w*.82,0,w*.82,37,3)
    }
  })
}

// El último plano de utilería pertenece al gag, incluso si comparte escenario.
function propsForScene(r,w,h,vertical){
  const z=Math.min(w/440,h/380),cy=h*(vertical?.51:.56)
  const x=w*roomsPlan[r.layout][0]/100
  switch(r.scene){
    case 'photo':
      box(0,h*.30,w,h*.48,K,0)
      for(let j=0;j<2;j++)at(w*.33,cy+(j-.5)*95*z,z,()=>{
        line('M-174 -23Q0 22 161 -21',1.8,W)
        for(let i=-2;i<=2;i++)at(i*56,-i*i*3.1,.85,()=>{
          box(-24,-4,48,53,W,1.8);box(-20,1,39,37,dots,1.2)
          oval(0,20,10,10);oval(-6,13,5,4);oval(-3,19,3,2,W)
          box(-3,-8,6,16,hatch,1.3)
        },sin(i*4+j)*.2)
      })
      break
    case 'music':
      for(const d of [-1,1])at(w*(.5+d*.33),cy+40*z,z*.9,()=>{
        box(-37,-67,74,136,hatch,3,4)
        for(const y of [-31,32]){oval(0,y,28,28,K,3);oval(0,y,18,18,dots,1);oval(0,y,8)}
      })
      break
    case 'car':
      at(w*.6,cy-26*z,z,()=>{
        line('M-94 65V-47H94V65',5)
        for(let i=-5;i<5;i++)for(let j=0;j<2;j++)box(i*19,-45+j*19,19,19,(i+j)%2?K:W,1)
      })
      break
    case 'flag':
      for(let i=0;i<5;i++)at(w*(.26+i*.12),cy,.44*z,()=>{
        ink('M-33 0H33V39L0 64 -33 39Z',i%2?dots:W,2)
        line('M-13 12l-8 9 8 9M12 12l8 9 -8 9M-6 34L6 10',3)
      })
      break
    case 'pig':case 'coffee':
      at(w*.13,cy+18*z,.6*z,()=>{
        box(-53,-82,115,133,hatch,3,10);box(-46,-72,102,33,W,2,6)
        for(const x of [-21,16]){oval(x,-55,12,12,W,2);link(x,-55,x+6,-62,2)}
        box(-44,-27,96,59,K,2);box(-8,-27,19,14,W,2);cup(0,28,0)
        box(-53,32,115,10,W,2)
      })
      break
    case 'med':
      at(w*.62,cy,.69*z,()=>{
        box(-133,-39,266,82,K,3,8)
        line('M-111 5H-66L-51 -9 -43 4 -30 -27 -16 29 -6 3H38L52 -5 61 4 76 -27 87 30 95 5H119',3,W)
      })
      break
    case 'talk':case 'debate':
      for(const d of [-1,1])at(w*(.5+d*.22),cy-27*z,z*.75,()=>{
        ink('M-18 0L18 0 105 170 -104 170Z','#ffffff21',0)
        oval(0,0,18,6,W,2)
      },d*.26)
      break
    case 'press':
      at(x,cy,.7*z,()=>{
        box(-144,-31,289,61,W,2,6)
        for(let i=-2;i<=2;i++){box(i*54-23,-23,46,46,i===0?K:light,2,4);lettering(['B','/','+','¶','T'][i+2],i*54,11,29,i===0?W:K)}
      })
      break
    case 'phone':
      for(let j=0;j<3;j++)at(w*(.42+.18*j),cy-22*z,.74*z,()=>{
        line('M0 -140V-48',4);ink('M-29 -48H30L38 -7 -36 -7Z',W,2)
        for(let i=-2;i<=2;i++)link(i*9,-37,i*9,-17,2)
      })
      break
    case 'dna':
      at(w*.61,cy-.025*h,z*.68,()=>{
        for(let i=-2;i<=2;i++){
          const d=cos(i*3)*12
          link(i*49,d,i*49+49,-d,5);oval(i*49,d,13,13,i%2?W:dots,3)
          link(i*49,d,i*49-8,d*2,2)
        }
      })
      break
    case 'sport':
      at(w*.57,cy,z*.77,()=>{
        box(-139,-24,277,121,null,7,5,W)
        for(let i=-6;i<=6;i++)link(i*20,-21,i*20,94,1,W)
        for(let j=0;j<6;j++)link(-138,j*20-14,138,j*20-14,1,W)
      })
      break
  }
}
