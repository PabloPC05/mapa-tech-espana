'use strict'
function town(w,h){
  clearSky(w,h)
  box(0,0,w,h,'#ffffffaa',0)
  box(0,h*.84,w,h*.16,light,2)
  for(let i=0;i<18;i++)link(i*w/15,h*.84,i*w/13-w/9,h,1)
  link(0,h*.92,w,h*.92,2)
}
function transport(a,b){
  const islands=/Las Palmas|Tenerife|Balears|Ceuta|Melilla/
  if(islands.test(a.name)||islands.test(b.name))return 4
  return seedFor([a.name,b.name].sort().join(''))%4
}
function journey(vehicle,p){
  if(vehicle===0)train(p,avatar,width,height)
  else{
    const z=Math.min(width/688,height/457)
    const bus=vehicle===2,sea=vehicle===4
    if(bus){
      box(0,0,width,height,'#000b',0)
      for(let i=0;i<45;i++)oval((width+i*317-p*84)%width,(i*39)%height,2,2,W)
      oval(width*.88,112,48,48,W);oval(width*.88+18,95,36)
    }
    at(width/2,height*.58,z,()=>{
      if(!sea){
        box(-1800,111,3600,110,dots,3)
        for(let i=-13;i<14;i++)link(i*127-p*651,146,i*127+65-p*651,146,5,W)
      }
      at(p*83-42,4*sin(p*43),1,()=>{
        if(sea){
          ink('M-235 1L244 -18Q223 73 135 118H-161Z',W,5)
          box(-154,-97,264,95,W,4)
          box(-181,-113,309,18,K)
          box(-138,-171,51,55,hatch,4)
          for(let j=0;j<4;j++)oval(-110-j*32,-177-13*j+sin(p*30+j)*10,20+j*6,18,W,2)
          for(let j=-2;j<3;j++){oval(j*55,39,19,19,K,3);oval(j*55,39,12,12,W)}
          line('M74 -113v-78l51 19 -51 14',4)
          clip(-65,-94,117,91,()=>at(-7,47,.75,()=>person(avatar,p*2,{pose:1.75})))
          cat(155,-12,1,p*2)
          for(let j=-8;j<9;j++)at(j*76-p*210%76,90+9*sin(j+p*24),1,()=>ink('M-45 0Q-25 16 0 -18Q8 10 43 0L45 80H-45Z',light,3))
        }else{
          const moto=vehicle===3
          for(const x of [-151,153])at(x,66,1,()=>{
            oval(0,0,49,49,K);oval(0,0,35,35,W);oval(0,0,13)
            for(let j=0;j<8;j++)at(0,0,1,()=>link(0,12,0,34,2),j*PI/4)
          },p*22)
          if(moto){
            line('M-151 66L-71 -6 15 64 -151 66M151 64L79 -67 40 -68',13)
            ink('M-182 -1Q-140 -39 -57 -16Q17 -66 66 -21L31 30H-70Z',dots,5)
            at(4,28,1,()=>person(avatar,2*p,{pose:.51}))
            cat(-77,24,1.1,p*2)
            ink('M-156 10Q-128 -5 -84 12L19 9 2 65H-118Z',W,4)
            oval(-64,67,39);oval(-64,67,22,22,dots,4)
            oval(111,-23,18,18,W,4)
            line('M-239 -14h67M-281 6h91M-208 23h39',4)
          }else{
            ink(bus?'M-282 58L-280 -135Q-277 -170 -213 -168H202Q257 -168 265 -94L277 54Z':'M-226 54L-224 -83Q-223 -149 -167 -149H88Q123 -150 176 -45L222 -29 232 53Z',W,5)
            for(let j=bus?-2:-1;j<=1;j++)at(j*113,-116,1,()=>{
              box(-48,-9,98,101,bus?K:dots,4,10)
              clip(-47,-7,96,98,()=>{
                if(j===0)at(5,138,.72,()=>person(avatar,p*2,{pose:1.4+sin(p*16)*.55}))
                else if(j===-1)cat(0,91,1,p*2)
                else at(0,141,.73,()=>person([1,1,1,1,4,4],p*2))
              })
            })
            box(-220,6,440,24,K,2);lettering('OSIX',0,26,22,W);oval(211,-9,11,11,dots,3)
            if(bus)for(let i=0;i<6;i++)link(184,-100+i*10,232,-100+i*10,4)
          }
        }
      },sea?.045*sin(p*16):0)
    })
  }
  at(width*.17,height*.8,Math.min(width/790,1.3),()=>{
    box(-83,-23,166,45,W,3,7);lettering(nameTag(),0,6,20,K,142)
    line('M-65 -21v42M65 -21v42')
  },-.12)
}
function lift(t,elapsed){
  const z=Math.min((rail-10)/140,(wallBottom-wallTop)*.76/246)
  const fy=wallBottom-14-245*z
  at((rail-140*z)/2,fy,z,()=>cabin(140,floors.length-level,1,current.style))
  const out=ease((elapsed-.19)/.56)
  const size=Math.min(z*.82,height*.00144,1.63)
  const travel=width<690?rail*.24:rail*.43+size*32
  visitor(rail*.5+out*travel,wallBottom-19,t,size*1.93,out<1?1:0)
}
function inTransit(p,t){
  const position=ride.from+(ride.dest-ride.from)*ease(p)
  const z=Math.min(width/392,height/371,1.94)
  box(0,0,width,height,K,0)
  const dy=height*.61
  const x=width/2-71*z
  if(!ride.structure){
    ride.beam=surface(width,42,dpr,()=>box(0,2,width,37,hatch,4))
    ride.structure=surface(width,height,dpr,()=>{
      for(const d of [-1,1]){
        const px=width*(.5+.26*d)
        pipe(px,-12,height+20,17);pipe(px+24,-32,height+44,9)
      }
      shaft(x-14,0,142*z+28,height,0)
    })
  }
  for(let i=-1;i<=2;i++){
    const y=height*.5+(i-position%1)*dy
    if(y < -35 || y>height+175)continue
    c.drawImage(ride.beam,0,y-20,width,42)
    const txt=fmt(Math.max(0,floors.length-Math.floor(position)-i))
    box(width*.11-29,y-29,58,58,W,4,7)
    lettering(txt,width*.11,y+10,29)
    cat(width*.86,y-20,z*.78,t)
  }
  c.drawImage(ride.structure,0,0,width,height)
  const counter=(position*137)%(height+75)
  box(x-8,height-counter,22,75,dots,2)
  for(let i=0;i<5;i++)link(x-6,height-counter+11*i+8,x+11,height-counter+11*i+8,2)
  at(x,height/2-124*z,z,()=>{
    const open=1-Math.min(ease(p*5),ease((1-p)*5))
    cabin(142,Math.max(0,floors.length-Math.round(position)),open,current.style)
    at(71,229,.88,()=>person(avatar,t,{pose:1.55*sin(PI*Math.min(1,p*4.5))}))
    gate(open)
  })
}
function surprise(t,s){
  if(s<2.4||s>5.6||visitCount%4)return
  const q=(s-2.4)/3.2
  switch(visitCount/4%4){
    case 0:cat(width*(1.15-q*1.3),wallBottom-13+9*sin(q*37),1.2,t);break
    case 1:
      box(0,wallTop,width,wallBottom-wallTop,'#000b',0)
      for(const x of [width*.42,width*.76])for(const d of [-1,1])oval(x+d*10,wallBottom-140,7,10,W)
      break
    case 2:
      for(let i=0;i<4;i++)oval(width*.46,wallTop+((q*2+i*.14)%1)**2*(wallBottom-wallTop),5,12,K,2,W)
      break
    case 3:at(rail+q*(width-rail),wallBottom-92-120*sin(q*PI),1.6,()=>gadget(3,t),q*PI*3)
  }
}


function architecture(b){
  const n=seedFor(b.key)
  if(b.street.name==='Barcelona')return b.university?[0,21,22][n%3]:0
  if(b.street.name==='Madrid')return b.university?[1,2,20][n%3]:1
  return 14
}
function flower(x,y,z){
  at(x,y,z,()=>{
    for(let i=0;i<6;i++)at(0,0,1,()=>oval(0,-8,4,8,W,1.4),i*PI/3)
    oval(0,0,4)
  })
}
function grille(x,y,w,modern){
  at(x,y,w/100,()=>{
    for(let i=0;i<5;i++)at(i*20,0,1,()=>{
      line(modern?'M0 0Q15 8 0 16Q-8 22 3 28T15 17Q4 14 9 23M4 4Q13 -3 19 5Q24 12 13 14Q6 10 14 8':
        'M0 0V30M10 0V30M2 5Q11 3 10 14T18 26M2 24Q10 26 10 14T18 4',1.8)
    })
    line('M-3 -1H103M-2 2H102M0 28H100M0 31H100',2.4)
  })
}
function frieze(x,y,w,k,size=28){
  const n=Math.max(1,Math.round(w/size))
  for(let i=0;i<n;i++)at(x+(i+.5)*w/n,y,w/n/30,()=>{
    if(k===0||k===3){
      ink('M-15 -9L-4 -14 11 -9 15 7 6 14 -14 8Z',i%2?dots:W,1.3)
      ink('M-14 -8L0 -3 6 13 -7 2Z',i%2?K:hatch,1)
      if(i%3===0)flower(1,1,.6)
    }else{
      ink('M-15 0L0 -11 15 0 0 11Z',W,1.6);oval(0,0,5,5,k===1?dots:K,1.4)
    }
  })
}
function windowFrame(k,lit,balcony=true){
  const modern=k===0||k===21
  box(-33,-56,71,91,K,2,modern?[30,30,4,4]:1)
  box(-36,-60,69,90,W,2,modern?[28,28,5,5]:1)
  box(-30,-54,57,79,lit?W:shade,2,modern?[24,24,0,0]:0)
  if(modern){
    line('M-30 -27Q-22 -13 -3 -28Q14 -42 27 -27M0 -27Q-16 -57 0 -52Q18 -49 0 -27M-22 -39Q0 -38 -3 -26M19 -41Q-5 -39 -3 -26',2)
    flower(-3,-29,.5)
  }else{
    line('M-40 -62H36M-37 -56H34M-29 -34H28',3)
    ink('M-36 -64L-2 -78 32 -64Z',dots,2)
    oval(-3,-67,6,6,W,2)
  }
  if(lit){
    oval(1,16,15,15);oval(0,-5,10,12);oval(-9,-5,5,4)
  }else ink('M-28 -27Q-17 -12 -3 -12Q-22 -8 -23 20Z',W,1.4)
  line('M-3 -28V25M12 -19l8 -9M13 -10l11 -12',1.6)
  if(balcony){
    if(modern)ink('M-48 21Q-38 51 0 42Q37 36 48 22Z',hatch,3)
    else box(-47,24,92,11,hatch,2)
    grille(-45,-2,89,modern)
  }else box(-37,25,72,8,W,3)
}
function cornice(k,w){
  if(k===0){
    ink('M-314 6Q-293 -112 -205 -59C-76 9 -67 -124 0 -107C103 -102 83 -18 183 -65Q289 -131 314 6Z',dots,4)
    line('M-310 -6Q-282 -106 -207 -53C-79 13 -63 -115 0 -98C90 -95 81 -13 189 -58Q287 -122 310 -3',7)
    for(const d of [-1,1])at(d*229,-28,1,()=>flower(0,0,1.7))
    oval(0,-48,32,36,K,3);oval(0,-48,25,29,W,2);flower(0,-48,1.5)
    frieze(-300,-9,600,0,22)
  }else if(k===1||k===21){
    for(const d of [-1,1])at(d*218,0,1,()=>{
      box(-53,-52,106,52,W,4);for(let i=0;i<5;i++)box(-43+i*18,-45,15,38,K,1,[7,7,0,0])
      ink(k===1?'M-64 -51Q-59 -106 0 -108Q56 -107 64 -51Z':'M-61 -49Q-58 -77 0 -112Q53 -94 61 -49Z',K)
      line('M-30 -56Q-36 -91 0 -108Q33 -86 32 -55M0 -107v53',2,W)
      link(0,-103,0,-126,4);oval(0,-128,5)
    })
    box(-152,-22,304,20,hatch,3)
    grille(-120,-60,120,false);grille(0,-60,120,false)
  }else if(k===20){
    ink('M-322 4L-251 -61H253L320 4Z',hatch,4)
    for(let x=-241;x<260;x+=85)box(x,-32,37,29,K,3)
  }else{
    ink('M-312 0L-305 -16 0 -97 305 -16 312 0Z',W,4)
    ink('M-242 -19L0 -83 242 -19Z',hatch,3)
    oval(0,-50,28,28,W,3);line('M0 -68v18l12 6',4)
  }
  box(-313,-2,626,12,W,4)
}
function signal(r,w,t){sparkle(w*.5,36+sin(t*5)*5,1.1)}
