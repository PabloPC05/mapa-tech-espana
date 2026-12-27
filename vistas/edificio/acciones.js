'use strict'
// Utilería para los gags. Las monedas y las curvas son dibujos sin cifras.
function coin(x,y,z,angle=0){
  at(x,y,z,()=>{
    oval(2,2,13,14,hatch,2);oval(0,0,13,14,W,2)
    oval(0,0,10,11,null,1);lettering('€',0,5,15)
  },angle)
}
function ingot(x,y,z=1){
  at(x,y,z,()=>{
    ink('M-25 0L-19 -15H15L27 -2 23 3H-18Z',W,2)
    ink('M-18 -14H16L22 -8H-16Z',dots,1.4);line('M-13 -6L-7 -1M-6 -6L0 -1')
  })
}
function cubeDie(x,y,z,rotation,n){
  at(x,y,z,()=>{
    ink('M-30 -22L11 -31 35 -15 31 26 -6 33 -32 17Z',dots,2.7)
    ink('M-30 -22L-7 -7 33 -15 30 25 -7 32 -32 17Z',W,2.2)
    line('M-7 -7L-7 32',2.4)
    for(let i=0;i<3;i++)oval(-24+i*6,-7+10*i,2.5,4)
    for(let i=0;i<n;i++)oval(1+(i%2)*18,3+Math.floor(i/2)*10-(i%2)*3,3,3.8)
    oval(0,-19,5,2.5)
  },rotation)
}
function newAction(r,{actor,m,w,large,t,act,jump,hit,p,rise}){
  const pop=(x,y,text,z=.55)=>burst(x,y,hit*z,text)
  const left=m-118,right=m+117,flip=r.ending===1?-1:1
  const viewer=(x=left,side=1,k=1)=>actor(x,237,.79,side,act>.22?2:0,.28+act*1.6,-side*.1*jump,k)
  switch(r.scene){
  case 'ticker':
    viewer(right,-1)
    at(m-46,219,1,()=>{
      box(-20,-39,40,42,hatch,2);box(-49,0,98,8,W,2)
      box(-102,-162,202,140,dots,3,8);box(-94,-155,185,119,K,2,5)
      for(let j=0;j<6;j++)link(-86,-143+j*19,82,-143+j*19,.8,W)
      line('M-80 -56L-46 -103 -30 -75 2 -126 24 -97',5,W)
      link(24,-97,63+act*61,-134-jump*51,7,K)
      link(24,-97,63+act*61,-134-jump*51,4,W)
      at(63+act*61,-134-jump*51,.88,()=>ink('M-16 -2L7 -7 3 17 -3 4Z',W,2.6))
      for(let i=0;i<5;i++)oval(42+i*10,-29,2.6)
    })
    pop(right,66,'¡ZAS!')
    break
  case 'wave':
    viewer(left,1)
    at(m+34,230,1,()=>{
      ink('M-108 -2Q-90 -41 -60 -26Q-1 0 29 -41T125 -38L129 0Z',dots,2.5)
      at(0,0,.47+act*.6,()=>{
        ink('M-112 -8C-26 -21 -34 -170 32 -175Q102 -197 94 -127Q41 -158 31 -102T107 -7Z',hatch,3)
        ink('M-40 -86Q-7 -176 18 -172Q19 -193 42 -178Q81 -197 88 -166Q122 -151 96 -116Q89 -141 74 -132Q64 -149 39 -130Q8 -146 -40 -86Z',W,2)
        line('M-38 -39Q-2 -111 21 -118M-18 -28Q15 -75 10 -99',3)
      })
      at(-24+act*75,-108-act*73,.84,()=>ink('M-37 -8H39L18 11H-17ZM-25 -9L-4 -28 0 -9 14 -22 27 -9Z',W,2.6),-.55+act)
    })
    pop(m+55,103,'¡GLU!')
    break
  case 'balance':
    viewer(right,-1)
    at(m-26,214,1,()=>{
      ink('M-20 1L0 -119 18 2Z',hatch,3);box(-40,0,80,10,K,2)
      at(0,-110,1,()=>{
        link(-97,0,97,0,6);oval(0,0,9,9,W,3)
        for(const d of [-1,1])at(d*91,0,1,()=>{
          line('M-32 58L0 0 32 58',2)
          ink('M-36 58Q0 91 36 58Z',dots,2.5)
          for(let j=0;j<3;j++)coin(-13+j*13,48-(d===1?jump*j*31:6*(j%2)),.84,jump*j)
        },-.32*flip*(1-2*act))
      },.32*flip*(1-2*act))
    })
    pop(m,56,'¡CLIN!')
    break
  case 'domino':
    viewer(m+94,-1)
    for(let i=6;i>=0;i--){
      const fall=rise(.21+i*.057,.34+i*.057)-rise(.74,.97)
      at(m-146+i*38,225,1,()=>{
        box(-8,-81,24,82,K,2,4);box(-14,-82,25,82,W,2,4)
        link(-14,-41,10,-41,2)
        for(let j=0;j<1+i;j++)oval(-7+10*(j%2),-71+Math.floor(j/2)*12,2.8)
        oval(-2,-22,4)
      },fall*(i===6?1.54:1.04))
    }
    pop(m+42,92,'¡CLAC!')
    break
  case 'vault':
    viewer(left)
    at(m+36,222,1,()=>{
      box(-74,-149,161,153,hatch,3,8);box(-79,-151,153,151,W,3,8)
      box(-68,-140,132,129,K,3,7)
      for(let i=0;i<4;i++)ingot(-29+44*(i%2),-23-18*Math.floor(i/2))
      at(62,-77,1,()=>{
        c.scale(1-1.6*act,1)
        box(-125,-60,125,124,dots,3,6)
        for(let i=0;i<6;i++)at(-68,0,1,()=>link(0,0,0,42,5),PI*i/3+act*3)
        oval(-68,0,18,18,W,3);oval(-68,0,8)
      })
      for(let j=0;j<5;j++)coin(-10-j*21*act,-35-jump*(41+j*21),act*.85,act*j)
    })
    pop(m-49,70,'¡PUM!')
    break
  case 'peak':
    viewer(left)
    at(m+24,235,1,()=>{
      ink('M-103 -1L-62 -91 -49 -83 3 -181 36 -119 49 -125 122 -1Z',W,3)
      ink('M3 -181L36 -119 49 -125 122 -1 34 -35 51 -52 10 -97 23 -112Z',hatch,2)
      line('M-29 -123l12 6 8 -11 17 10 5 -10 19 8M-87 -20l19 -12 12 3 18 -24',2)
      link(3,-181,3,-189-act*29,3)
      at(3,-190-act*29,1,()=>ink('M0 0Q15 -9 29 1L47 -4 42 13Q26 23 10 12L0 15Z',dots,2.4))
      at(2+act*60,-146-jump*62,.35,()=>person([2,4,0,1,1,4],t,{pose:1.6}),act*1.3)
    })
    pop(m+92,94,'¡UY!')
    break
  case 'pendulum':
    viewer(right,-1)
    at(m-28,218,1,()=>{
      box(-96,0,192,10,hatch,3)
      line('M-83 0V-153H85V0',6)
      for(let i=-2;i<=2;i++)at(i*33,-151,1,()=>{
        line('M-9 0L0 109 9 0',1.8)
        oval(0,111,16,16,i===2?K:dots,2)
        oval(-6,105,4,5,W)
      },i===-2?.7*(1-act):i===2?-.96*act:0)
    })
    if(r.ending===2)at(m+63+act*62,166-jump*112,act,()=>{oval(0,0,16,16,W,2);line('M-28 0H-63M-24 8H-47',2)})
    pop(m+15,84,'¡TIC!')
    break
  case 'dice':
    viewer(left)
    at(m+24,210,1,()=>{oval(0,0,111,32,dots,3);oval(0,-4,102,25,W,2)})
    cubeDie(m-18-15*jump,173-jump*97,1.11,act*6.6,6)
    cubeDie(m+63+13*jump,171-jump*118,.91,-act*7,2+r.ending)
    pop(m+21,84,'¡PLAF!')
    break
  case 'pig':
    viewer(right,-1)
    at(m-27,200-jump*23,1,()=>{
      line('M-65 -43Q-85 -54 -94 -39T-81 -34Q-78 -57 -104 -55',3)
      for(const x of [-44,38])box(x-11,-9,21,30,hatch,3,6)
      oval(0,-36,77+act*9,53+act*12,W,3)
      ink('M29 -72L54 -99 61 -58Z',dots,3)
      oval(69,-28,23,17,dots,3);oval(61,-27,3,6);oval(76,-27,3,6)
      oval(37,-48,5,7);line('M-33 -81H5',5)
      for(let j=0;j<4;j++)coin(-19+act*j*27,-101-jump*(24+j*16),.92,j*act)
    })
    pop(m-72,62,'¡CLIN!')
    break
  case 'bridge':
    viewer(m-128)
    for(const d of [-1,1])at(m+d*108,186,1,()=>{
      box(-15,-87,30,133,hatch,3);box(-20,-95,40,13,W,2)
      at(0,0,1,()=>{
        box(-2,-12,111,16,W,3);link(0,-73,89,-10,2)
        if(d===1){
          box(22,-37,37,24,dots,2,4);oval(27,-13,6);oval(56,-13,6)
        }
      },-act*.69)
    },0,-d)
    pop(m,119,'¡ALTO!')
    break
  case 'circuit':
    viewer(left)
    at(m+27,142,1,()=>{
      box(-107,-77,221,162,light,3,11)
      for(let i=-3;i<=3;i++)for(const d of [-1,1])at(0,i*16,1,()=>{
        line('M21 0H63L74 -6H93',2);oval(92,-6,4,4,W,2)
      },0,d)
      at(0,-53*jump,1,()=>{
        for(let i=-2;i<=2;i++){link(-57,15*i,57,15*i,5);link(15*i,-54,15*i,54,5)}
        box(-43,-40,86,80,K,3,6);box(-35,-33,70,66,W,2,4)
        line('M-22 -17L-11 -8M-22 -8L-11 -17M10 -17L22 -8M10 -8L22 -17M-11 13Q0 4 11 13',3)
      },act*.46)
    })
    if(r.ending===1&&act)for(let i=-1;i<=1;i++)at(m+43+i*44,158-jump*(53+i*14),act*.35,()=>gadget(3,t),i*act)
    pop(m-88,80,'¡ZAP!')
    break
  case 'radio':
    viewer(right,-1)
    at(m-38,216,1,()=>{
      link(-44,-58,-87,-157,3);oval(-88,-158,5)
      line('M-47 -78V-101H45V-78',5)
      box(-80,-84,161,90,dots,3,9)
      box(-66,-71,100,21,W,2,3);link(-60+act*80,-68,-60+act*80,-53,3)
      for(let j=0;j<6;j++)link(-59,-39+j*6,27,-39+j*6,2)
      for(const y of [-54,-22]){oval(55,y,12,12,W,2);link(55,y,62,y-8,3)}
      for(let j=0;j<3;j++)at(-87,-157,act*(.65+j*.45),()=>line('M18 -17Q42 1 17 19M-16 -17Q-42 2 -19 20',2))
    })
    pop(m+9,89,'¡PÍ!')
    break
  case 'flag':
    viewer(m-98)
    at(m+48,220,1,()=>{
      box(-39,-17,77,18,hatch,3);link(0,-18,0,-184,5)
      at(0,-79-act*97,1,()=>ink('M0 0Q26 -13 50 0T99 0L94 49Q77 62 47 49T0 52Z',dots,3),sin(t*4)*.1)
    })
    table(m-41,184,139);laptop(m-41,181,1.1)
    pop(m+21,75,'¡CTF!')
    break
  case 'shield':
    viewer(left)
    table(m-57,180,165);laptop(m-61,180,1.24)
    at(m+43-23*jump,146,1,()=>{
      ink('M-53 -53L0 -77 52 -53Q58 39 0 69Q-59 31 -53 -53Z',hatch,3)
      ink('M-42 -46L0 -65 41 -46Q44 35 0 56Q-45 26 -42 -46Z',W,3)
      line('M-13 -16V-29Q0 -52 14 -29V-16',5);box(-21,-18,43,38,K,2,4);oval(0,-3,6,6,W);link(0,0,0,10,4,W)
    },-.16*act)
    for(let j=0;j<4;j++)at(m+158-act*67,88+j*26,.59,()=>ink('M-13 -11L17 0 -13 12 -5 0Z',K,2),PI+act*PI)
    if(r.ending===2)for(let i=0;i<4;i++)sparkle(m+109+sin(i*31)*36,150-jump*(52+i*18),act*.6)
    pop(m+76,66,'¡PON!')
    break
  case 'conveyor':
    viewer(left)
    at(m+24,206,1,()=>{
      box(-127,-15,254,36,hatch,3,17)
      for(let i=0;i<8;i++)at(-108+i*31,3,1,()=>{oval(0,0,13,13,W,2);line('M0 -9V9M-9 0H9',2)},t*4)
      robot(-42+86*act,-14-41*jump,.9,t)
    })
    if(r.ending===1&&act)at(m+29+act*96,138-jump*67,.71*act,()=>gadget(3,t),act*3)
    if(r.ending===2)cat(m-95+act*202,251-jump*17,.65,t)
    pop(m+90,61,'¡BIP!')
    break
  case 'printer':
    viewer(right,-1)
    at(m-32,218,1,()=>{
      box(-87,-179,174,187,hatch,3,6);box(-74,-167,148,142,W,3)
      box(-58,-17,79,15,K,1);oval(58,-9,7)
      for(let i=0;i<12*act;i++)box(-36+i,-31-i*6,72-i*2,6,i%2?dots:W,1.4,2)
      at(24*sin(t*9),-53-act*74,1,()=>{
        box(-100,-19,155,8,dots,2);ink('M-16 -27H17V0L0 21 -16 0Z',K,2)
        oval(0,-12,7,7,W)
      })
    })
    if(r.ending===2&&act)at(m-31,182-act*62,.8*act,()=>gadget(2,t))
    pop(m+63,60,'¡TAC!')
    break
  case 'dna':
    viewer(left);viewer(right,-1,4)
    at(m,234,1,()=>{
      for(let i=0;i<22;i++){
        const d=(31+14*act)*sin(i*.46+t*3),y=-i*(7+act*2)
        link(-d,y,d,y,3)
        oval(d,y,7,7,K,1);oval(-d,y,7,7,W,2)
      }
    },.15*jump)
    pop(m+38,58,'¡ZIP!')
    break
  default:return false
  }
  return true
}

function publishingDesk(r,actor,m,t,act,hit,jump){
  actor(m-102,233,.89,1,act>.34?2:0,.25+act*1.43)
  table(m,182,285)
  at(m+24,182,1,()=>{
    box(-18,-29,36,29,hatch,2);box(-39,-6,78,6,W,2)
    box(-81,-143,162,120,K,3,9)
    box(-74,-136,148,104,W,2,6)
    box(-73,-134,146,17,dots,1,4)
    for(let j=0;j<3;j++)oval(-63+10*j,-125,3,3,W,1.5)
    box(-61,-107,29,60,hatch,1.6)
    for(let j=0;j<4;j++)link(-23,-98+j*12,56-j*7,-98+j*12,2)
    at(-2+act*24,-83-jump*28,.73,()=>ink('M-11 -15L-7 19 1 11 8 25 17 20 9 6 21 3Z',W,3),-.16-act*.4)
    for(let j=0;j<3;j++)at(12+act*(65+j*21),-64-act*(64-j*35),act*.76,()=>{
      box(-24,-17,48,34,W,2,4)
      if(j===0)lettering('</>',0,5,17)
      if(j===1)line('M-18 10L-9 -6 1 6 13 -9 18 10Z',2)
      if(j===2)for(let i=0;i<3;i++)link(-15,-7+i*8,13-i*4,-7+i*8,2)
    },jump*PI*2+j*.18)
  })
  if(r.ending===2)at(m-55,201-act*88,act*.75,()=>ink('M-11 -15L-7 19 1 11 8 25 17 20 9 6 21 3Z',W,3),jump*PI)
  burst(m-55,48,hit*.56,'¡CLIC!')
}
