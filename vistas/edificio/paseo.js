'use strict'
// En la calle se dibuja en centímetros de tebeo. 100 = altura del visitante.
// El origen está en el umbral. Toda la fachada comparte el eje de la puerta.
const streetScale={actor:100,door:158,storey:186,opening:118,window:55,rail:45,cat:28,lamp:237,tree:294}
let overview=0,streetView=null
function visitor(x,y,t,z=1,walk=0){
  at(x,y,z*100/193,()=>{
    person(avatar,t,{pose:.32+sin(t*3)*.1,walk})
    at(-1,-55,1,()=>{
      box(-24,-8,50,16,W,1.5,2);lettering(nameTag(),1,4,10,K,46)
    },-.06)
  })
}
function stone(x,y,w,h){
  box(x,y,w,h,W,1.8)
  for(let i=0;i<Math.floor(h/18);i++){
    const u=y+i*18
    link(x,u,x+w,u,.62)
    for(let j=x+18+(i%2)*26;j<x+w-4;j+=57)link(j,u,j,u+18,.65)
  }
}
function scrollwork(x,y,z=1){
  at(x,y,z,()=>{
    for(const dir of [-1,1])at(0,0,1,()=>{
      ink('M0 0C11 -17 18 -11 31 -21Q28 -11 17 -8Q33 -9 36 -15Q34 -6 22 -6Q9 -9 0 0Z',K,.45)
      line('M7 -1Q20 -8 34 -3T50 -11Q48 -20 41 -14Q38 -10 44 -10M0 -3Q2 -23 13 -25Q20 -26 18 -20Q16 -17 13 -21',1.25)
    },0,dir)
    flower(0,-6,.51)
  })
}
function balconyWall(span,k,principal){
  const half=span/2
  box(-half,-45,span,45,'#ffffffaa',0)
  for(let x=-half+1;x<half;x+=12)at(x,0,1,()=>{
    if(k===0||k===21){
      line('M0 0C-8 -14 11 -24 0 -45M6 -45Q10 -31 2 -24T1 -10Q8 -7 7 -14Q5 -16 3 -13M5 -1Q11 -7 9 -15',1.1)
    }else{
      line('M0 0V-45M5 -3V-41M0 -11Q13 -21 0 -32',1.1)
      oval(5,-23,1.75)
    }
  })
  for(const yy of [-45,-42,-6,0])link(-half,yy,half,yy,yy===-45?2.45:1.55)
  box(-half-2,0,span+4,5,W,1.5,2)
  box(-half,5,span,2,K,0)
  for(const x of [-half+8,half-8])at(x,7,principal?1:.7,()=>{
    ink('M-6 0H7L5 7 -2 14 -6 15Z',hatch,1.3);oval(2,3,2.4)
  })
}
function lookout(x,y,k,id,principal,occupied,t=0){
  at(x,y,principal?1:.94,()=>{
    const curved=k===0||k===21
    if(!occupied){
      box(-32,-124,64,126,hatch,1.45,curved?[32,32,1,1]:0)
      box(-28,-119,56,120,W,2,curved?[27,27,0,0]:0)
      box(-25,-115,50,114,id%3?W:K,1.3,curved?[25,25,0,0]:0)
      if(curved){
        line('M-26 -91Q-17 -104 0 -89Q19 -104 26 -91M-24 -90Q-13 -77 0 -89Q-9 -111 0 -114Q10 -110 0 -89Q13 -78 25 -90',1.25)
        flower(0,-91,.4)
        scrollwork(0,-117,.83)
      }else{
        ink('M-37 -122H37L0 -139Z',W,1.45);scrollwork(0,-121,.57)
      }
      if(id%3===0)line('M-23 -86Q-15 -54 -24 -34M24 -86Q14 -54 22 -28M-19 -73l8 -11M-15 -66l11 -14',1.8,W)
      else{
        line('M0 -86V-8M-26 -86H26',2)
        for(let i=0;i<6;i++)link(4,-79+i*5,21,-79+i*5,.8)
      }
      for(const d of [-1,1])at(d*31,-1,1,()=>{
        link(0,0,0,-89,2);box(-3,-93,6,6,W,1)
      })
    }else{
      clip(-27,-89,55,89,()=>{
        box(-26,-88,52,89,K,0)
        ink('M-25 -85Q-11 -62 -22 -12L-27 0Z',dots,1)
        at(0,-5,1,()=>{
          ink('M-16 -23Q-23 -60 0 -57Q23 -63 15 -23Z',W,1.3)
          at(0,-65,.22,()=>portrait([id%4,(id+1)%6,id%3,id%4,4],t),sin(t*2+id)*.14)
          line('M-11 -51l-6 9M12 -51l6 9',6,W)
          line('M-9 -52l4 10M9 -52l-4 10M-4 -52l4 3 4 -3',1)
          oval(-17,-41,4,3,W,1);oval(18,-41,4,3,W,1)
        })
      })
    }
    balconyWall(principal?80:73,k,principal)
    if(!occupied&&id%3===1)plant(14,-2,.34)
    if(occupied){oval(-17,-44,4,3,W,1);oval(18,-44,4,3,W,1)}
  })
}
function bay(x,y,k){
  at(x,y,1,()=>{
    ink('M-46 -148Q0 -174 46 -148V1L25 14H-23L-46 1Z',W,2.25)
    for(const dir of [-1,1])at(0,0,1,()=>{
      ink('M24 -142L45 -149V-4L24 8Z',hatch,1.2)
      line('M27 -99L43 -104M29 -26L44 -36M35 -145V0',1.45)
    },0,dir)
    box(-23,-139,46,142,light,1.5,[20,20,0,0])
    line('M-21 -95H21M-21 -26H21M0 -136V-29M-20 -123Q0 -93 20 -123M-21 -107Q0 -84 21 -107',1.1)
    line('M-16 -64l11 -16M-12 -57l7 -12M8 -42l11 -19',3,W)
    ink('M-49 -147Q-27 -186 0 -160Q27 -186 49 -147L24 -135Q0 -150 -24 -135Z',W,2)
    scrollwork(0,-141,.72)
    ink('M-47 -7L-24 0H24L46 -7V4L24 17H-24L-47 4Z',W,2)
    line('M-46 -2l23 11h45l24 -10',2)
    grille(-23,-22,.46*100,k===0)
    ink('M-38 10Q-3 27 38 10Q11 36 0 35Q-18 29 -38 10Z',hatch,1.8)
    flower(0,23,.66)
  })
}
function groundDoor(k){
  ink('M-68 0V-112C-67 -188 65 -188 68 -112V0Z',K,2.5)
  ink('M-63 0V-112C-61 -182 59 -182 62 -112V0Z',W,2)
  ink('M-54 0V-108Q-52 -157 0 -158Q52 -157 54 -108V0Z',light,2)
  for(const d of [-1,1])at(0,0,1,()=>{
    ink('M3 -2V-103H49V-2Z',K,1.7)
    box(7,-96,37,62,W,1.4,[17,17,1,1])
    box(8,-30,35,23,dots,1.5,3);box(12,-26,27,15,W,1)
    line('M12 -94V-38M26 -97V-38M39 -95V-38M13 -85Q26 -68 39 -85M12 -58Q24 -74 40 -58',1.2)
    if(k===0)line('M0 -111Q52 -119 31 -133C18 -143 9 -125 22 -123Q28 -121 26 -128M3 -153Q20 -144 0 -112',2)
    else for(let j=1;j<=4;j++)at(0,-107,1,()=>link(0,0,0,-46,1.9),j*.345)
    oval(9,-42,3.8,3.8,W,1.4)
    line('M59 -2V-99M54 -113H65M53 -109H65',1.8)
    box(52,-38,12,39,hatch,1.4);flower(59,-117,.48)
  },0,d)
  flower(0,-112,.65)
  box(-69,-2,138,4,W,1.6);box(-76,2,152,5,W,2)
}
function streetFront(b,stories){
  const k=b.style,high=200+(stories*186)
  box(-214,-high,428,high,W,3.7)
  ink('M214 0V-192L232 -207V-5Z',hatch,2)
  stone(-212,-201,424,199)
  for(const d of [-1,1])at(d*141,-3,1,()=>{
    box(-52,-163,104,161,K,2.4,[49,49,1,1])
    box(-47,-157,94,153,W,2,[44,44,0,0])
    box(-40,-148,80,113,light,2,[36,36,0,0])
    for(let j=-1;j<=1;j++)link(19*j,-139,19*j,-38,1.7)
    if(k===0){
      line('M-39 -110Q0 -137 40 -110M-36 -119Q1 -86 37 -118M-37 -95Q-6 -132 0 -95Q-6 -125 38 -95',1.5)
      scrollwork(0,-143,.9)
    }else line('M-38 -108H38M-37 -98H37',2)
    box(-44,-36,88,7,W,2)
    grille(-39,-69,78,k===0)
    box(-40,-26,80,16,hatch,1.3)
    flower(0,-18,.45)
  })
  for(const x of [-202,-78,78,202])at(x,0,1,()=>{
    box(-6,-179,12,178,W,2)
    line('M-2 -28V-162M2 -28V-162',1)
    box(-10,-29,20,27,dots,1.6)
    ink('M-12 -183H12L6 -164H-6Z',W,2)
    flower(0,-176,.58)
  })
  groundDoor(k)
  box(-221,-206,442,10,W,2.4);box(-217,-197,434,5,K,0)
  for(let i=0;i<stories;i++){
    const y=-222-i*186
    for(const d of [-1,1]){
      at(d*203,y,1,()=>{
        line('M-4 0v-180M4 -2v-160',1)
        for(let j=0;j<4;j++)flower(0,-23-41*j,.48)
      })
    }
    for(let j=-2;j<=2;j++){
      if(Math.abs(j)===2&&i<stories-1&&[0,1,21].includes(k))bay(j*76,y-11,k)
      else lookout(j*77,y,k,(i+2)*7+j,i===0,false)
    }
    if(i===0)frieze(-210,y-171,420,k,15)
    else link(-211,y-164,211,y-164,.9)
  }
  at(0,-high,.7,()=>cornice(k,420))
}
function planeTree(x,y,u){
  at(x,y,u/100,()=>{
    ink('M-15 0Q1 -43 -8 -106L-49 -174 -43 -182 -6 -139 -11 -222 1 -229 8 -139 47 -202 56 -197 11 -99Q7 -61 16 0Z',hatch,2.5)
    line('M-10 -1Q1 -41 0 -101M-3 -94l-13 -34M5 -143l18 -25',2.2)
    for(let i=0;i<18;i++){
      const a=i*2.7
      at(55*cos(a)*sin(i*.28),-214+sin(a)*43,1,()=>{
        ink('M-29 17Q-49 -3 -28 -15Q-27 -48 1 -32Q35 -43 34 -17Q58 2 33 12Q22 45 -6 27Q-27 37 -29 17Z',i%3?W:dots,1.8)
        line('M-20 1q8 -11 15 -6q6 -9 12 -5M-4 13l6 -5M3 14l6 -5',1.2)
      })
    }
    box(-38,-2,76,6,W,2,2)
  })
}
function lampBench(x,y,u,k){
  at(x,y,u/100,()=>{
    box(-6,-180,12,180,K,1);line('M0 -179V-12',2,W)
    box(-13,-63,26,62,hatch,2);box(-19,-8,38,10,K,2)
    if(k===0||k===21){
      for(const d of [-1,1])at(0,0,1,()=>{
        line('M0 -176C63 -193 62 -232 40 -226Q26 -221 34 -214Q44 -210 43 -218M1 -161Q56 -174 47 -217M12 -177Q7 -192 22 -195Q34 -200 28 -186Q22 -181 20 -190',3)
        ink('M33 -187H59L55 -153 47 -144 38 -154Z',W,2.8)
        line('M30 -188h33l-16 -16 -17 16M46 -184v36M46 -208v-16',2.5)
        ink('M0 -60Q16 -44 40 -38L49 -31 38 -21H5Z',dots,3)
        line('M4 -30l42 1M30 -20l7 19',4)
      },0,d)
      flower(0,-189,.91)
    }else{
      ink('M-18 -218H19L15 -185 0 -173 -15 -185Z',W,3)
      ink('M-19 -215Q0 -253 19 -215Z',K)
      line('M1 -218v40M0 -232v-8M-11 -183h22',2.6)
    }
  })
}
function panot(y,w,h,u,k){
  box(-30,y,w+60,h-y,W,2)
  const step=u*.43
  for(let j=0;j<4;j++){
    const yy=y+j*u*.21
    link(-30,yy,w+30,yy,1.4)
    for(let i=-1;i<w/step+1;i++){
      const x=i*step
      link(x,yy,x,yy+u*.21,1)
      if(k===0||k===21||k===22)at(x+step*.5,yy+u*.1,u/100,()=>{
        c.scale(1,.48);oval(0,0,4,4,null,1)
        for(let n=0;n<4;n++)at(0,0,1,()=>oval(0,-10,5.2,6.1,null,1.2),n*PI/2)
      })
    }
  }
}

function viewUnits(){
  const portrait=width<height*.9
  const u=portrait?Math.min(height*.219,width*.455):height*.235
  return {x:width*(portrait?.603:.5),y:height*.881,u,z:u/streetScale.actor}
}
function clearSky(w,h){
  box(0,0,w,h,W,0)
  for(const [x,y,z] of [[.06,.23,.85],[.83,.12,.58],[.87,.51,.98],[.02,.64,.59]])at(x*w,y*h,z,()=>{
    ink('M-51 8Q-44 -12 -15 -10C-5 -57 62 -54 71 -17Q96 -20 99 0Q126 -3 133 11Z',W,1.3,'#bbb')
    line('M-8 17h70M71 17h22M-23 23h41',1.3,'#bbb')
  })
}
function streetLayers(b){
  const {u,z,y}=viewUnits()
  const n=b.street.buildings.indexOf(b)
  const stories=4+n%3, H=stories*streetScale.storey+328
  const layer=draw=>surface(width,height,dpr,draw)
  return {b,stories,H,width,height,
    sky:layer(()=>clearSky(width,height)),
    facade:surface(478,H,Math.min(2.4,z*dpr),()=>at(238,H-12,1,()=>streetFront(b,stories))),
    ground:layer(()=>panot(y,width,height,u,b.style)),
    objects:layer(()=>{
      if(width/u>5.2){
        planeTree(width-u*.29,y+u*.16,u*.9)
        lampBench(u*.66,y+u*.18,u,b.style)
      }
    })}
}
function pullBack(){
  if(!current||inside)return
  overview=overview?0:now()
  invalidate()
}
function placeControls(){
  const {x,y,u}=viewUnits()
  for(const [key,val] of Object.entries({x,y,u}))tour.style.setProperty('--'+key,val+'px')
}
function facade(t){
  if(!streetView||streetView.b!==current||streetView.width!==width||streetView.height!==height)
    streetView=streetLayers(current)
  const {H,sky,ground,objects,facade:art}=streetView
  const {x,y,u,z}=viewUnits()
  const dt=t-overview
  if(overview&&dt>3.9&&!reduced.matches)overview=0
  const zoom=overview?(reduced.matches?1:ease(dt/.82)-ease((dt-3.08)/.82)):0
  const s=z+(Math.min(height*.862/H,width/482)-z)*zoom
  const cx=x+(width/2-x)*zoom
  tour.classList.toggle('far',!!overview)
  c.drawImage(sky,0,0,width,height)
  for(let i=0;i<4;i++)at((width+t*21+i*37)%(width+80)-40,74+i*21+sin(t+i)*12,.9,()=>{
    line(sin(t*4+i)<0?'M-10 -5Q-4 -5 0 0Q4 -6 11 -7':'M-10 2Q-4 -4 0 0Q4 -3 11 1',1.8)
  })
  if(zoom>0){box(0,y,width,height-y,W,0);link(0,y,width,y,1.5)}
  c.globalAlpha=1-zoom;c.drawImage(ground,0,0,width,height);c.globalAlpha=1
  c.drawImage(art,cx-238*s,y-(H-12)*s,478*s,H*s)
  at(cx,y,s,()=>{
    for(let j=0;j<2;j++)lookout(j?77:-77,-222-j*186,current.style,j+3,!j,true,t)
    if(zoom>.4)laundry(-84,-222-186*2,.46,t)
    oval(-102,18,33,3)
    visitor(width/u>3?-108:-Math.min(96,width/u*60-34),17,t)
    if(width/u>3)cat(98,25,.35,t)
    else cat(-53,30,.35,t)
    if(zoom>.5){
      box(-101,-197,202,31,W,2);lettering(current.label,0,-174,18,K,189)
    }
  })
  if(zoom<1){c.globalAlpha=1-zoom;c.drawImage(objects,0,0,width,height);c.globalAlpha=1}
  if(zoom>0&&width/u>5.2){
    c.globalAlpha=zoom
    lampBench(cx-302*s,y+18*s,100*s,current.style)
    planeTree(cx+318*s,y+16*s,90*s)
    c.globalAlpha=1
  }
}

function walkStreet(t,p){
  if(!transition.views){
    transition.views=[streetView?.b===current?streetView:streetLayers(current),streetLayers(transition.b)]
    $('#travel h1').hidden=true
  }
  const [a,b]=transition.views
  const {x,y,z,u}=viewUnits()
  const dir=transition.direction
  const dx=dir*ease(p)
  const span=Math.max(width,488*z),dest=span*(dir-dx)
  box(0,0,width,height,W,0)
  for(const [key,factor] of [['sky',.15],['ground',1.22]]){
    const shift=width*dx*factor
    c.drawImage(a[key],-shift,0,width,height)
    c.drawImage(b[key],width*dir-shift,0,width,height)
    if(factor>1)c.drawImage(b[key],2*width*dir-shift,0,width,height)
  }
  for(const [obj,pos] of [[a,x-dx*span],[b,x+dest]]){
    c.drawImage(obj.facade,pos-238*z,y-(obj.H-12)*z,478*z,obj.H*z)
    at(pos,y,z,()=>{
      box(-110,-199,220,32,W,1.8,4);lettering(obj.b.label,0,-177,15,K,207)
    })
  }
  const stride=sin(p*PI)
  at(x-u*(width/u>3?1.08:.96)+dir*u*.72*stride,y+17*z,z,()=>{
    visitor(0,0,t,1,stride)
  },0,dir)
  cat(x+u*(1-stride*1.6),y+u*.25,.35*z,t)
  for(const [obj,off] of [[a,-1.23*dx],[b,dir-1.23*dx]])
    c.drawImage(obj.objects,width*off,0,width,height)
}
