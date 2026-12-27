'use strict'
function bricks(x,y,n=3){
  at(x,y,1,()=>{
    line('M-6 2l31 -2 1 11 19 1M-3 12l29 -1M6 2v9M-2 12v10l23 1M16 13v9',1.2)
    if(n===3)ink('M26 0l19 -1 1 11 -19 1Z',hatch,1)
  })
}
function scratches(w,h,count,seed=1){
  const rand=()=>((seed=seed*16807%2147483647)/2147483647)
  for(let i=0;i<count;i++){
    const x=rand()*w,y=rand()*h
    link(x,y,x+rand()*12,y+rand()*2-1,.5+rand())
    if(i%4===0)link(x-3,y+3,x+4,y+3,1)
  }
}
function plant(x,y,s){
  at(x,y,s,()=>{
    oval(0,0,42,4)
    for(let i=-3;i<=3;i++)at(0,-29,(i%2 ? 0.72:1),()=>{
      ink('M0 0Q-26 -45 -3 -72Q13 -60 8 -45L3 -39 9 -41Q15 -23 0 0Z',i%2?K:dots,2)
      line('M0 0Q-5 -39 -2 -58M-2 -26l7 -8M-3 -38l-6 -7',1.4,i%2?W:K)
    },i*.42)
    ink('M-26 -37L26 -36 18 -1 -18 0Z',W,2.4)
    ink('M-23 -31L-8 -25 -5 -1 -18 -1Z',dots,0)
    box(-29,-41,57,11,W,2.3,2);line('M-26 -34h17M12 -5l5 -15M18 -17l1 -7')
  })
}
function pipe(x,y,h,w=16){
  box(x,y,w,h,W,2);box(x+w*.6,y,w*.4,h,hatch,1)
  for(let j=40;j<h;j+=156){
    box(x-3,y+j,w+6,10,W,2,2)
    link(x-2,y+j+11,x+w+2,y+j+11,3);oval(x+3,y+j+5,1.8)
  }
}
function mail(x,y){
  at(x,y,1,()=>{
    box(-4,7,164,203,K,3)
    box(0,0,164,200,dots,3)
    for(let j=0;j<4;j++)for(let i=0;i<2;i++)at(5+i*78,5+j*48,1,()=>{
      box(0,0,74,45,W,2);box(6,7,60,7,K,1,2)
      box(8,23,34,11,light,1.5);oval(59,29,5,5,W,2);link(59,28,59,32,2)
      if((j+i)%3===1){
        ink('M8 11L4 -11 56 -16 61 11Z',W,1.7)
        line('M5 -10L33 4 56 -15M6 -3l7 3M5 0l8 3')
      }
    })
  },-.025)
}
function dial(x,y,s){
  at(x,y,s,()=>{
    ink('M-86 4A86 86 0 0 1 86 4Z',K,4)
    ink('M-75 0A75 75 0 0 1 75 0Z',W,2.5)
    for(let i=-5;i<=5;i++)at(0,0,1,()=>link(0,-68,0,i%2?-58:-54,i%2?2:4),i*.25)
    ink('M-7 0L40 -43 6 0Z',K);oval(0,0,12,12,W,3);oval(0,0,6)
    box(-94,0,188,10,W,3,2)
  })
}
function portal(){
  box(-1600,-900,3200,1800,light,0)
  box(-1300,-460,2600,74,W,3)
  for(let i=-2;i<3;i++)box(-1200,-384+625*i,2400,13,W,3)
  for(let i=-9;i<10;i++){
    box(i*135,-382,135,620,i%4?W:light,1)
    for(let j=-4;j<4;j++)link(i*135,64*j-54,(i+1)*135,64*j-54,.6)
    for(let j=0;j<4;j++)box(i*135,249+37*j,135,37,j%2?light:W,1.4)
  }
  box(-1100,310,2200,600,W,0)
  for(let i=0;i<10;i++){
    const y=310+i*i*8+23*i,yy=y+31+i*16
    for(let j=-14;j<14;j++){
      const a=j*(80+i*27),b=j*(107+i*27)
      c.beginPath();c.moveTo(a,y);c.lineTo(a+80+i*27,y);c.lineTo(b+107+i*27,yy);c.lineTo(b,yy)
      c.closePath();c.fillStyle=(i+j)%2?dots:W;c.fill();c.strokeStyle=K;c.lineWidth=1.8;c.stroke()
    }
  }
  at(-960,-370,1,()=>scratches(1940,670,300))
  for(const i of [-1,1])at(0,0,1,()=>{
    pipe(551,-600,910,31);pipe(589,-600,910,13)
    for(let j=0;j<4;j++)bricks(288+((j*93)%202),-246+j*143)
    mail(329,-45);plant(435,320,1.85)
    box(231,-365,40,686,hatch,3)
    for(let j=0;j<10;j++)box(217,-368+69*j,47,66,W,2.6)
    box(196,244,85,80,dots,3);box(192,244,94,15,W,3)
    box(205,-290,28,541,W,4);box(204,-265,16,508,dots,1.8)
    box(188,-309,85,48,W,3);box(183,-312,97,17,K)
    box(184,-341,100,30,dots,3)
    // Aplique de hierro y cristal.
    at(352,-199,1,()=>{
      box(-12,-44,24,80,K,3,8)
      line('M0 12Q-58 10 -44 -28Q-38 -44 -26 -30Q-21 -23 -32 -19',7)
      at(-49,2,1,()=>{
        ink('M-32 -36L-19 27 17 26 33 -36Z',W,3)
        ink('M-40 -35L0 -66 38 -36Z',K)
        line('M-14 -34l9 61M13 -34l-8 60',2);oval(0,-65,6);oval(0,32,9)
        line('M-22 8l8 -16M17 7l5 -12M-34 -40l19 -14',1.4)
        line('M-61 -38l-14 -6M-57 -21l-23 2M-52 -3l-12 8M31 17l16 11M24 28l5 8',3)
      })
    })
  },0,i)
  box(-207,-288,414,601,K,5)
  box(-187,-244,374,552,shade,2)
  ink('M-180 -245L-134 -185V224L-183 301Z',hatch,3)
  ink('M181 -245L131 -185V224L182 302Z',hatch,3)
  box(-135,-190,267,416,dots,3)
  ink('M-134 226L132 226 183 305 -185 305Z',light,4)
  for(const x of [-171,152]){
    box(x,-234,15,510,W,2);box(x+3,-211,6,451,K,0)
    for(let i=0;i<7;i++)oval(x+7,-190+i*63,3,3,W)
  }
  line('M-177 170L-132 154H131L179 172',7);line('M-177 168L-132 152H131L179 170',2,W)
  box(-252,-354,504,70,W,4);box(-224,-350,448,53,K,2)
  lettering('ASCENSOR',0,-310,39,W)
  for(const x of [-190,190])at(x,-325,1,()=>ink('M-16 8L0 -10 16 8Z',W,0),x<0?0:PI)
  box(-267,-370,534,20,dots,4)
  dial(0,-371,1.28)
  box(-271,307,542,19,W,4);box(-283,327,566,12,hatch,4)
  box(-314,340,626,22,W,4);box(-316,357,637,10,K,0)
  box(249,-37,43,99,W,4,8);for(const y of [-12,34]){
    oval(271,y,16,16,W,2.4)
    at(271,y,1,()=>ink('M-8 4L0 -5 8 4Z',K,1.7),y<0?0:PI)
  }
}
function laundry(x,y,z,t){
  at(x,y,z,()=>{
    line('M-400 -89Q-195 46 0 -18M-384 -90Q-89 16 0 -23',2.4)
    for(let i=1;i<=5;i++)at(-i*54, -18+i*16-i*i*3.6,.88,()=>{
      ink(i%2?'M-10 0H9V29Q32 38 17 47L-5 41Z':'M-14 0L-30 5 -25 26 -18 23 -19 60 18 58 16 21 24 24 33 8 13 0Q3 14 -14 0Z',i===4?dots:W,2)
      line('M-6 -5v11M7 -6v10',4)
      if(i%2)line('M-9 12h17M-9 16H8')
      else lettering(i===4?'?':'!',0,41,26)
    },sin(i+t*2)*.14)
  })
}
function roof(w,t){
  box(-14,-18,w+28,20,W,4);box(-10,-6,w+20,10,K,2)
  box(10,-67,152,48,hatch,3);box(6,-77,161,13,W,3)
  pipe(44,-123,47);box(36,-128,32,10,W,2)
  at(176,-18,1,()=>{line('M0 0v-121M-45 -95h101M-27 -77h55',3)
    for(let i=-38;i<50;i+=17)link(i,-108,i,-83,2)
  })
  const small=w<600
  if(!small){
    at(w-160,-16,.72,()=>{
      box(-75,-51,132,51,dots,3)
      at(-13,-91,1,()=>portrait([3,5,1,0,4],t),.08*sin(t*3),-1)
      at(-28,-87+24*(.5+.5*cos(t*2)),1,()=>{
        for(const x of [-23,21]){
          oval(x+5,-6,20,20,K,2,W);oval(x,0,18,18,W,3);oval(x,0,14)
          link(x-9,1,x+1,-9,3,W);link(x-3,4,x+4,-3,2,W)
        }
        line('M-42 6l-9 12M40 4l8 13',12)
        oval(-49,17,11,14,W,3);oval(43,18,11,14,W,3)
        line('M-59 13l11 4M-58 20l10 3M41 16l12 -4M42 22l10 -4')
      })
      box(-80,-34,147,13,W,3)
    })
  }
  plant(w-54,-19,.87)
  cat(w*(small ? 0.44:.376),-20,small ? 0.82:1,t)
  if(small){line('M226 -18v-91M365 -19v-104',3);laundry(365,-78,.44,t)}
  else{line('M384 -18v-93M650 -19v-100',4);laundry(650,-91,.75,t)}
}
function train(t,avatar,w,h){
  const s=Math.min(w/800,h/517)
  at(w/2,h*.57,s,()=>{
    for(let i=0;i<2;i++){
      link(-1100,137+i*25,1100,137+i*25,9)
      for(let j=0;j<32;j++)link(j*72-1100-(t*960)%72,137,j*72-1120-(t*960)%72,166,10)
    }
    for(let i=0;i<24;i++){
      const x=450-((t*830+i*131)%1400)
      link(x,-100+i*9,x-75-i%4*29,-100+i*9,i%3+1)
    }
    at(-38+60*t,3*sin(t*24),1,()=>{
      box(-318,40,568,60,K,4,28)
      for(const x of [-245,-175,114,184])at(x,103,1,()=>{
        oval(0,0,33,33,K,3);oval(0,0,25,25,W,2);oval(0,0,12,12,dots,3);line('M-18 -9l4 -6M-15 -6l6 -11M14 13l4 -6',2)
      },10*t)
      ink('M-350 71L-350 -102Q-349 -164 -268 -165L104 -165C221 -171 258 -58 322 1Q365 48 314 68Q97 92 -350 71Z',W,5)
      ink('M-348 -112L171 -112Q207 -114 267 -26L-349 -24Z',K,4)
      ink('M-349 49L310 29Q352 22 317 60L-349 67Z',dots,3)
      ink('M146 -106L190 -105Q230 -89 262 -31L159 -33Z',hatch,3)
      for(let i=-1;i<=1;i++)at(i*162-90,-128,1,()=>{
        box(-62,0,129,130,W,4,24);box(-54,8,113,113,dots,3,18)
        clip(-52,10,109,108,()=>{if(!i)at(5,178,.86,()=>person(avatar,t*2,{pose:1.75+sin(18*t)*.4}))
          else if(i===1)cat(0,116,1.1,t)
          else at(4,178,.84,()=>person([2,1,3,1,4,4],t))
        })
        line('M-41 47l17 -23M-40 56l10 -14',3,W)
      })
      for(let i=0;i<4;i++)link(-61,15+i*5,130,12+i*5,2)
      lettering('OSIX',222,14,30)
      oval(304,8,16,12,W,4);line('M-331 -141q16 -12 54 -13H95M-302 -135h61M-316 -128h35M147 -136l13 11M156 -136l13 11',2)
    })
  })
}
