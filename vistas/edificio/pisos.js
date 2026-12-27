'use strict'
// La escena se elige con el tema publicado. La semilla solo cambia el decorado.
function sceneFor(r){
  const n=normalize([r.network,r.name,r.type,r.kind].join(' '))
  for(const [scene,match] of [
    ['robot',/robot|eurobot|robolid/],['car',/formula|motorsport|racing|automovil|motostudent|del motor/],
    ['hack',/hackathon|hack\w+|ctf|ciber|cyber/],['press',/wordpress|bloc|editor/],
    ['music',/music|baile|danza|audio|coro\b|orquest|banda|tuna\b|rock|jazz/],['med',/ifmsa|medic|salud|nurs|enfermer|clinic/],
    ['cloud',/cloud|nube|aws\b|devops/],['game',/juego|gaming|games|esport|videoj|ajedrez|rol\b/],
    ['debate',/debate|oratori|derecho|mun\b|elsa\b|parlament/],['papers',/delegaci|consejo|represent|asamblea|creup/],
    ['rocket',/aero|euroavia|espaci|venture|emprend|startup|cohete|satelite/],
    ['talk',/confer|charla|congres|talks|ponencia/],['lab',/taller|quimic|fisica|biolog|ciencia/],
    ['code',/gdg|python|\bai\b|ieee|softwar|linux|informati|inteligencia|\bia\b|comput|program|datos|tecnol/],
    ['plant',/agro|ecolo|medio ambien|ambiental|forest|botani|bonsai|naturaleza|sostenib/],
    ['book',/lectura|revista|letras|libro|literat|escritura|poesia/],
    ['idea',/teatro|teatral|arte\b|creativ|innovaci|dise[nñ]o/],
    ['sport',/deport|montana|sport|futbol|balon|rugby|vole|atlet/],['photo',/cine|foto|video|audiovisual/]
  ])if(match.test(n))return scene
  return ['club','phone','book','idea','plant','parcel','coffee'][seedFor(r.id)%7]
}
function bookcase(x,y,z,seed){
  at(x,y,z,()=>{
    box(-4,0,92,126,K,3);box(0,0,91,122,dots,2)
    for(let i=0;i<3;i++)at(3,38+i*39,1,()=>{
      for(let j=0;j<6;j++){
        const h=21+(seed+j*7+i*3)%14
        at(10+j*12,0,1,()=>{
          box(-5,-h,11,h,j%3===0?K:W,1.3,1)
          link(-3,-8,3,-8,1,j%3===0?W:K);link(-3,-11,3,-11,1,j%3===0?W:K)
        },j===0?-.2:0)
      }
      box(-5,0,95,5,W,2)
    })
  })
}
function windowPane(x,y,z,night){
  at(x,y,z,()=>{
    box(-5,5,131,117,K,2);box(0,0,132,118,W,2.4)
    box(6,5,119,107,night?K:light,1.5)
    if(night){
      oval(88,31,17,17,W);oval(96,25,16)
      for(let i=1;i<=16;i++)oval(8+i*7,10+i*53%43,i%3?1:2,1.2,W)
    }else ink('M12 42Q11 31 24 31Q25 12 48 20Q62 5 76 31Q95 31 93 42Z',W,1)
    for(let j=0;j<4;j++)at(7+j*29,109,1,()=>{
      const h=32+(j*17)%30
      box(0,-h,29,h,night?shade:dots,1.3)
      for(let i=0;i<3;i++)box(3+i*8,6-h,4,9,night?W:K,1)
    })
    box(60,4,7,108,W,2);box(5,48,121,6,W,2);box(-7,116,146,7,W,2)
    line('M15 38l14 -22M24 33l8 -13M98 84l12 -19',2,W)
  })
}
function table(x,y,w){
  at(x,y,1,()=>{
    for(const i of [-1,1])at((w/2-16)*i,0,1,()=>{
      ink('M-6 0H10L7 65H-5Z',dots,2.2);box(-6,4,15,12,K,0);link(-1,15,-1,62)
    })
    box(-w/2+7,2,w-14,23,hatch,2)
    box(-w/2,0,w,10,W,2.7,2);link(-w/2+4,10,w/2-6,10,3)
    link(-w/2+7,5,-w/2+29,5,1.1)
  })
}
function laptop(x,y,z){
  at(x,y,z,()=>{
    ink('M-42 -47Q-43 -51 -38 -51H31L41 -4H-33Z',K,3)
    ink('M-38 -50L34 -50 43 -3 -28 -3Z',dots,2)
    box(-52,-5,98,6,W,2,2)
    ink('M-3 -38L-12 -21 -2 -22 -5 -11 11 -29 1 -28 6 -38Z',K,1)
    line('M23 -45l7 9M19 -45l6 8')
  })
}
function cup(x,y,t){
  at(x,y,1,()=>{
    oval(10,-10,6,6,W,2);box(-10,-23,21,22,W,2,4);oval(0,-21,10,3,K,1)
    line('M-6 -16v11M-3 -16v6')
    at(0,-29,1,()=>line('M0 0q7 -6 0 -12t0 -12M-6 -9q-5 -3 -1 -9',1.5),sin(t*5)*.24)
  })
}
function stack(x,y,n,pizza=false){
  for(let i=0;i<n;i++)at(x+sin(i*3)*6,y-i*(pizza?13:7),1,()=>{
    box(-43,pizza?-14:-7,86,pizza?14:7,i%3?W:dots,1.7)
    if(pizza){lettering('PIZZA',0,-2,12);line('M-35 -7h8M23 -7h10')}
    else line('M-34 -4h25M13 -3h22',.85)
  },sin(i)*.07)
}
function robot(x,y,z,t){
  at(x,y,z,()=>{
    oval(0,0,55,5)
    for(const i of [-1,1])at(16*i,-20,1,()=>{
      box(-7,-12,14,24,hatch,2);box(-14,8,33,12,K,2,4)
    },sin(t*15)*i*.6,i)
    box(-28,-65,56,46,dots,3,7)
    box(-16,-51,32,19,K,2,4);line('M-8 -47v10M0 -47v10M8 -47v10',3,W)
    for(const i of [-1,1])at(i*26,-52,1,()=>{
      box(0,-7,31,14,hatch,2);oval(31,0,8,8,K,1)
      ink('M33 -5L46 -14 57 -9 45 -6 44 6 57 8 52 14 33 7Z',W,2.8)
    },sin(t*7+i*3)*1.3,i)
    at(0,-84,1,()=>{
      link(0,-20,7,-41,3);oval(7,-41,6,6,W,2)
      box(-39,-11,78,18,K,2,5);box(-32,-22,64,43,W,3,8)
      box(-27,-16,54,23,K,1,5)
      for(const i of [-1,1])oval(i*12,-4,6,6,W)
      line('M-13 13h26',3)
    },sin(t*10)*.17)
  })
}
function rocket(x,y,t,p){
  at(x,y,1,()=>{
    if(p>.03){
      ink('M-13 -6L-27 21 -10 17 2 50 10 18 21 24 16 -6Z',W,3)
      line('M-5 2l6 23 5 -19',4)
      for(let i=0;i<10;i++){
        const drift=(t*96+i*11)%105
        const dx=(i%2?1:-1)*drift*(.42+.14*sin(i))
        oval(dx,31+drift,10+drift*.22,10+drift*.2,i%3?W:dots,1.7)
      }
    }
    ink('M-20 -58Q-51 -41 -46 -2L-15 -19 13 -17 47 -1Q47 -52 15 -55Z',hatch,3)
    ink('M-14 -7C-39 -46 -23 -103 0 -126Q45 -75 16 -7Z',W,3)
    ink('M-17 -98L0 -127 16 -98Q0 -91 -17 -98Z',K)
    oval(0,-66,17,17,dots,3);oval(0,-66,12);line('M-7 -67l7 -8M-5 -62l9 -12',2,W)
    box(-18,-16,36,11,K,2)
  },sin(t*17)*.025)
}
function scene(r,w,t,close=false){
  const {seed,scene:s}=r,large=w>450, m=w/2
  const p=(t/(4.8+seed%5*.42)+seed%37/37)%1
  const rise=(a,b)=>ease((p-a)/(b-a))
  const act=rise(.34,.44)-rise(.71,.91),jump=sin(PI*rise(.34,.62))
  const hit=rise(.38,.43)-rise(.64,.74)
  const speed=t+seed%50
  function actor(x,y,z,side=1,mood=0,pose=.1,angle=0,k=1){
    const n=(seed>>>3)+k*17, shape=(n+r.ending)%4
    const hair=(seed+7*k)%11,acc=hair>5?4:[4,0,4,2,4,1,4,3][(seed+k*3)%8]
    // El hiyab (8) no se combina con barba ni bigote.
    const trait=(n+2*k)%8,detail=hair===8&&[1,5,7].includes(trait)?0:trait
    const a=[n%4,hair,[1,0,1,2,1][(seed+k*2)%5],(seed+3*k)%7,acc,4,detail,shape]
    const swing=sin(speed*2+k)*.028
    const recoil=sin(PI*rise(.52,.81))
    if(r.ending===1){angle-=side*recoil*.18;pose+=recoil*.47}
    if(r.ending===2){y-=recoil*13;pose+=recoil*.69}
    at(x,y,z,()=>{
      c.scale([.84,.97,1.14,.91][shape],[1.08,.94,.87,1][shape])
      person(a,speed+k*.65,{mood,pose})
    },angle+swing,side)
  }
  const left=large?m-135:m-84,right=large?m+131:m+87
  if(newAction(r,{actor,m,w,large,t,act,jump,hit,p,rise}))return
  switch(s){
  case 'hack':case 'code':{
    if(s==='code'){
      actor(right,236,.93,-1,act>.34?2:0,.35+act*1.55,0,3)
      table(m-38,173,170)
      laptop(m-55,172,1.58)
      at(m-9,131-act*55,1,()=>{
        oval(0,0,18,23,dots,2.5)
        oval(0,-18,14,12,K,2)
        for(const i of [-1,1])at(0,0,1,()=>{
          line('M6 -28l11 -14M16 -6l16 -9M17 3l20 1M14 13l16 11',3)
          oval(6,-19,3,5,W)
        },sin(t*12)*.08,i)
      })
      if(r.ending===1)for(let i=0;i<4;i++)at(m-103+i*31,157-act*(44+i*14),act*.44,()=>{oval(0,0,18,21,K);line('M-23 -16l5 22 -6 15M23 -16l-5 22 6 15',4);oval(-6,-8,3,4,W);oval(6,-8,3,4,W)},sin(t*13+i))
      if(r.ending===2)at(m-48,183-act*51,.7*act,()=>gadget(2,t),jump*PI)
      burst(m+57,57,hit*.55,'¡BUG!')
      break
    }
    const desk=large?393:258
    if(large&&!close){
      line('M49 233C49 171 169 274 176 215S263 233 299 238S504 208 563 243S670 174 691 246',5)
      line('M50 233C63 267 154 200 195 237S290 198 365 233S442 246 496 214',2)
      actor(w-119,231,.68,-1,hit>.15?2:0,.3+act*1.8,.07,5)
      stack(w-97,237,4,true)
      stack(105,244,3,true)
    }
    actor(left+13,223,.86,1,act>.4?2:0,.21+act*1.9,-.08*act)
    actor(right-3,233-jump*18,.92,-1,jump>.2?2:0,.3+jump*2,.09*act,2)
    table(m,183,desk)
    laptop(left+32,182,.92);laptop(right-18,182,.82)
    cup(m+24,182,t);if(large)stack(m-21,181,2,true)
    line(large?'M243 174C217 217 287 220 278 179Q256 262 319 240T414 220Q453 232 461 178':'M71 176C88 224 155 223 165 186Q180 273 222 224T258 176',3.3)
    if(s==='hack'){
      const servings=r.ending===1?3:1
      for(let j=0;j<servings;j++)at(m+(j-(servings-1)/2)*act*54+sin(p*PI)*24,143-act*36-jump*(40-j*16),.84,()=>{
        ink('M-29 -19L33 -21 0 25Z',W,2.8)
        line('M-31 -20q28 4 63 -2',7);oval(-11,-9,5);oval(13,-8,4);oval(0,6,4)
      },jump*PI*2+j*.4)
      if(r.ending===2)cat(m+43,257-116*jump,.77,t)
    }
    burst(m,64,hit*(large ? 0.85:.58),'¡ÑAM!')
    break
  }
  case 'rocket':
    actor(left,235,.86,1,act>.3?2:0,.18+act*1.7,-.15*act)
    actor(right,230,.86,-1,act>.3?2:0,.25+act*1.6,.18*act,3)
    table(m,195,129);rocket(m,195-act*(large?59:27),t,act)
    if(large&&!close) {table(w-130,172,140);laptop(w-124,172,.92);cup(w-180,171,t)}
    burst(m+59,large?104:96,hit*(large ? 0.75:.55),'¡FSSS!')
    break
  case 'robot':
    actor(left-8,232,.88,1,act>.2?2:0,act*2,.03)
    actor(right+15,225-jump*36,.8,-1,2,.8+jump,.14,3)
    robot(m-32+act*79,243-24*jump,1,t)
    if(r.ending===1&&act)robot(m+8-82*act,244-34*jump,.46*act,t)
    if(r.ending===2&&act)at(m+32,177-jump*105,act,()=>gadget(2,t),jump*PI*2)
    burst(m,88,hit*.78,'¡BIP!')
    break
  case 'car':
    actor(left-23,227,.84,1,act>.2?2:0,act*1.8)
    for(let i=0;i<6;i++)box(9+i*21,233,21,11,i%2?K:W,1)
    box(w-58,53,53,181,dots,3);box(w-49,65,45,169,K,2);oval(w-36,162,5,5,W)
    at(m-46+act*(m-96),217,1,()=>{
      ink('M-97 -8L-84 -61 -50 -57 -22 -29 59 -25 115 -7 116 5 -100 5Z',W,3)
      box(-104,-66,50,8,K);box(90,-12,32,8,K)
      lettering('01',-9,-3,25)
      ink('M-74 -23L-41 -27 -30 -19 -61 -13Z',hatch,1.5)
      line('M24 -15L56 -11 73 -4M-46 -35l-25 -5M25 -9l17 3',1.8)
      for(const i of [-65,69])at(i,0,1,()=>{
        oval(0,0,27);oval(0,0,17,17,W);oval(0,0,8);line('M0 -15v30M-15 0h30',3)
      },act*8)
    },-.06*jump)
    burst(w-76,133,hit*.83,'¡ÑIC!')
    break
  case 'cloud':
    if(r.ending===2){
      actor(left-10,230,.81,1,act>.17?2:0,act*1.72)
      actor(right+14,227-jump*23,.78,-1,0,.4+act*1.23,0,4)
      // El servidor se toma lo de la nube al pie de la letra.
      at(m,224-act*74,1,()=>{
        for(let i=0;i<3;i++){
          box(-45,-91+i*23,90,23,dots,2.4,4)
          box(-38,-86+i*23,42,12,K,1,2)
          for(let j=0;j<3;j++)oval(16+j*10,-81+i*23,3,3,sin(7*t+i+j)>0?W:K,1.3)
        }
        ink('M-51 -5Q-73 -27 -50 -35Q-34 -55 -13 -36Q-6 -45 15 -35Q34 -51 47 -30Q74 -29 57 -4Z',W,2.6)
        line('M-9 -28v4M9 -28v4M-6 -19q6 8 12 0',2.4)
      })
      for(let j=0;j<3;j++)link(m-30+j*28,227-act*41,m-30+j*28,227-act*9,2*act+.1)
      break
    }
    actor(left,232,.8,1,act>.3?2:0,.45+act*1.5)
    actor(right,231,.83,-1,0,.32,0,3)
    table(m,173,large?300:239);laptop(m+41,172,1)
    at(m+sin(t*2)*28,86,1,()=>{
      if(act>.16)for(let i=0;i<17;i++){
        const b=(t*140+i*41)%114
        link(i*7-58,b+12,i*7-62,b+22,2)
      }
      ink('M-58 21C-83 12 -72 -17 -43 -12Q-24 -61 14 -28Q49 -38 55 -9C89 -4 73 25 51 24Z',W,3)
      line('M-13 -9v8M17 -8v8M-5 10q8 -6 14 0',3)
    })
    if(act>.65)line('M167 102l-18 28h20l-23 27',5)
    break
  case 'med':

    actor(left,225,.86,1,act>.1?2:0,act*1.2)
    actor(right+12,223,.78,-1,1,.1,0,3)
    table(m,177,200)
    at(m,144-jump*58,1,()=>{
      ink('M0 25C-85 -25 -21 -68 0 -31C25 -70 82 -22 0 25Z',K,3)
      line('M-27 -12h13l6 -13 9 27 9 -20 6 6h12',3,W)
    })
    if(r.type==='Hackathons')laptop(m+86,232,.94)
    burst(m+51,86,hit*.63,'¡PUM!')
    break
  case 'music':{
    actor(left,236,.91,1,1,act*1.4)
    actor(right,233,.88,-1,act>.15?2:0,act*1.8,0,3)
    at(m,184,1,()=>{
      oval(0,0,48,48,K,2);oval(0,0,39,39,W,2);lettering('♪',0,16,58)
      for(const side of [-1,1])at(0,-39,1,()=>link(0,0,53,-43+32*act,5),.3*sin(t*12),side)
    })
    for(let i=0;i<5;i++)lettering(i%2?'♫':'♪',m-81+i*40,90+16*sin(t*4+i)-21*jump,26+act*16)
    burst(m,113,hit*.67,'¡PAM!')
    break
  }
  case 'game':
    actor(left-26,233,.85,1,act>.1?2:0,act*1.7)
    actor(right+22,232,.84,-1,1,.4,0,3)
    table(m,178,180)
    box(m-69,79,138,97,W,4,9);box(m-61,88,122,74,K,1,6)
    box(m-52,103+20*sin(t*5),7,30,W,0);box(m+45,115+15*cos(t*5),7,30,W,0)
    box(m-44+act*128,123-25*jump,10,10,W,2,0,dots)
    burst(m+63,90,hit*.67,'+1')
    break
  case 'talk':
    actor(left-14,214,.98,1,act>.2?2:0,.2+act*1.7)
    table(left-11,164,122);cup(left+31,163,t)
    at(left+22,162,1,()=>{line('M0 0L-8 -35 7 -41',3);oval(-9,-36,8,5,K,1,W)})
    for(let i=0;i<(large?4:2);i++){
      const x=right+(large?75:33)-i*74
      actor(x,246-(i%2)*13,.68,-1,act>.45?2:1,act*1.6,-.19+.23*act,7+i)
      box(x-26,199-(i%2)*13,62,47,dots,3,7);link(x-24,212-(i%2)*13,x+33,212-(i%2)*13,2)
      if(act<.5)lettering('Z',x-24,111-24*((p*3+i*.3)%1),25)
    }
    burst(m,83,hit*.75,'¡EH!')
    break
  case 'debate':
    for(const i of [-1,1]){
      actor(m+i*90,229,.86,-i,0,.2+(i===1?act:1-act)*1.6,0,i===1?3:2)
      table(m+i*89,164,92)
      const turn=i===1?act:1-act
      if(turn>.2)burst(m+i*31,55,.61*turn,i===1?'!?':'?!')
    }
    break
  case 'press':
    publishingDesk(r,actor,m,t,act,hit,jump)
    break
  case 'papers':
    actor(m,227,.85,1,act>.35?2:0,.22+act*2)
    table(m,172,257);stack(m-84,172,7);stack(m+87,172,11)
    for(let i=0;i<14;i++){
      const fall=rise(.21+i*.024,.58+i*.024)
      if(fall&&p<.94)at(m+sin(i*18)*61,-70+fall*(221-i*3),1,()=>{
        box(-27,-20,54,40,W,1.8)
        line('M-19 -12h29M-19 -5h38M-19 2h23M-19 9h30',1)
      },sin(i)*(.39+1-fall))
    }
    break
  case 'sport':
    actor(left,225,.9,1,0,jump*2)
    actor(right,234,.86,-1,act>.4?2:0,act*1.8,0,5)
    oval(m-50+act*119,209-jump*133,25,25,W,3);oval(m-50+act*119,208-jump*133,11)
    burst(right,125,hit*.71,'¡PLOF!')
    break
  case 'lab':
    actor(left,233,.89,1,act>.3?2:0,.15+act*1.83,-act*.16)
    actor(right,238-jump*27,.9,-1,act>.3?2:0,.45+act*1.6,.1*act,3)
    table(m,179,large?309:221)
    at(m,177,1,()=>{
      ink('M-11 -64H11V-42L38 -7Q39 0 25 0H-26Q-41 0 -35 -10L-11 -42Z',W,3)
      ink('M-21 -23Q-6 -31 19 -28L33 -6H-31Z',dots,1.5)
      for(let i=0;i<5;i++)oval(sin(t*4+i)*7,-31-(i*13+t*30)%58,3+i%3,4,W,1.5)
      if(act>.05)for(let i=0;i<8;i++)oval(sin(i*12)*i*12*act,-57-i*5,act*(16+i*3),act*23,i%2?dots:W,2)
    })
    burst(m,98,hit,'¡PUF!')
    break
  case 'phone':
    actor(left-6,227,.84,1,act>.2?2:0,act*1.35)
    actor(right+7,230,.88,-1,0,act*1.9,0,4)
    table(m,185,217)
    at(m,181,1,()=>{
      ink('M-42 0L-29 -42H27L42 0Z',K,3)
      oval(0,-20,17,16,W,2);oval(0,-20,8)
      for(let i=0;i<9;i++)oval(12*sin(.7*i),-20+12*cos(.7*i),2)
      line('M-35 -49Q-67 -38 -48 -4T-67 27T-5 41',2)
      at(-43*act,-48-jump*44-act*9,1,()=>{
        ink('M-48 0C-51 -30 51 -30 48 0L29 4 22 -6Q0 -11 -22 -6L-27 4Z',dots,3)
      },-act*1.2)
    })
    burst(m,77,hit*.78,'¡RIN!')
    break
  case 'plant':
    actor(left-20,227,.84,1,act>.4?2:0,act*1.52)
    actor(right+19,230,.78,-1,1,.32+act*1.42,0,5)
    plant(m,239,.58+act*1.29)
    for(let i=0;i<4;i++)sparkle(m-53+i*31,165-act*(76+sin(i*4)*33),act*.9)
    burst(m+51,112,hit*.56,'¡POP!')
    break
  case 'book':
    actor(m-87,227,.85,1,act>.35?2:0,.14+act*2)
    table(m,173,221)
    stack(m+83,172,3)
    at(m+12,170-45*jump,1,()=>{
      for(const side of [-1,1])at(0,0,1,()=>{
        ink('M0 0L0 -47Q19 -61 59 -51L58 -3Q34 -14 0 0Z',W,3)
        line('M9 -42q14 -9 39 -5M9 -36q14 -9 39 -5M9 -30q13 -9 32 -6M10 -21q14 -9 39 -5M10 -16q10 -8 19 -6')
      },side*jump*.48,side)
    })
    for(let i=0;i<3;i++)at(m+(i-1)*act*102,148-act*(i===1?98:62),act||.01,()=>{
      ink('M-20 1L0 -16 20 1 1 16Z',W,2)
      line('M-16 0L8 1 19 0')
    },sin(i+t*6))
    break
  case 'idea':
    actor(m-31,240,.9,1,act>.25?1:0,.31+act*1.9)
    if(r.type==='Hackathons'){table(m-61,191,143);laptop(m-79,189,1.08)}
    at(m+74,108, .75+act*.29,()=>{
      ink('M-9 20C-10 4 -29 8 -29 -14C-29 -52 28 -52 28 -14C28 4 10 5 10 20Z',act>.12?W:dots,3)
      box(-10,19,21,14,hatch,2,4);line('M-4 19l-5 -27 8 6 9 -7 -5 27',2)
      if(act>.3)for(let i=-3;i<=3;i++)at(0,-15,1,()=>link(0,-39,0,-52-5*sin(t*9),3),i*.71)
    })
    if(r.ending===1&&act)for(let i=0;i<4;i++)sparkle(m+88+cos(i*3)*35,135-jump*(75+14*i),act)
    if(r.ending===2&&act)at(m-74,182-jump*101,act*.88,()=>gadget(2,t),jump*.45)
    burst(m-79,59,hit*.68,'¡AJÁ!')
    break
  case 'parcel':
    actor(right+5,232,.84,-1,act>.15?2:0,.26+act*1.61,0,6)
    actor(left,232,.82,1,act>.3?1:0,.22+act*1.3)
    for(let i=0;i<3;i++)at(m+(i-1)*31+act*(i-1)*48,211-i*49-jump*(76-i*22),1,()=>{
      ink('M-37 -19L14 -23 34 -12 34 21 -17 25 -37 11Z',W,2)
      ink('M-37 -19L-17 -7 -17 25 -37 11Z',hatch,1.6)
      line('M-17 -7L34 -12M-15 -21L6 -10V4L13 3V-11L-8 -21')
      link(7,15,27,13,3)
    },(i-1)*jump*1.3)
    break
  case 'coffee':

    actor(left,236,.83,1,0,act*1.4)
    actor(right,233-jump*23,.81,-1,act>.1?2:0,.22+act*1.23,0,2)
    table(m,179,210);at(m,177,1.9,()=>cup(0,0,t))
    for(let i=0;i<18;i++)oval(m+sin(i*16)*act*i*5,134-act*65+act*(i-8)**2,act*(3+i%3),act*8)
    if(r.type==='Hackathons')laptop(m-105,237,.99)
    if(r.ending===2&&act)at(m+41,181-92*jump,act*1.1,()=>cup(0,0,t),jump*6)
    burst(m,83,hit*.67,'¡PLOP!')
    break
  default:
    actor(left,227,.84,1,jump>.5?2:0,.24+act*1.64)
    actor(right,231,.81,-1,act>.3?2:0,act*1.48,0,3)
    table(m,185,221);cup(m-66,184,t);stack(m+57,183,3)
    if(s==='photo'){
      box(m-42,127,83,55,K,2,9);oval(m,155,22,22,W);oval(m,155,16);box(m-32,117,25,14,W)
      burst(m,113,hit,'¡FLASH!')
    }else{
      cat(m,183-jump*64,.93,t)
      at(m+act*38,132-jump*73,1,()=>ink('M-22 8L34 -12 0 12 -3 25 -10 11Z',W,2),act)
      burst(m+23,87,hit*.61,'¡MIAU!')
    }
  }
}

function shaft(x,y,w,h,t){
  box(x,y,w,h,K,0)
  for(const off of [8,17,w-16,w-8])link(x+off,y,x+off,y+h,off===17?3:1.6,W)
  for(let i=0;i<h;i+=71){
    box(x+3,y+i,w-6,9,shade,1)
    link(x+16,y+i,x+w-15,y+i+68,1,W)
    link(x+w-16,y+i,x+16,y+i+68,1,W)
  }
  for(const dx of [-5,0,5])link(x+w/2+dx,y,x+w/2+dx,y+h,2.4,W)
  const offset=(t*137)%(h+75)
  box(x+5,y+h-offset,22,75,dots,2)
  for(let i=0;i<5;i++)link(x+7,y+h-offset+11*i+8,x+24,y+h-offset+11*i+8,2)
}
function cabin(w,n,open){
  box(0,0,w,243,dots,3,5)
  box(6,7,w-12,228,W,3)
  box(11,38,w-22,193,hatch,2)
  ink('M12 38L29 54H113L130 38Z',K,1)
  box(22,52,w-44,164,light,2)
  box(12,9,w-24,28,K,1,3)
  lettering('▲ '+fmt(n)+' ▼',w/2,30,18,W,w-30)
  link(12,184,w-12,184,5)
  for(const x of [6,w-6])for(const y of [6,236])oval(x,y,2.6)
  if(open<1){
    const d=(1-open)*(w/2-9)
    for(const side of [1,-1])at(side===1?10:w-10,39,1,()=>{
      clip(0,0,d,194,()=>{
        box(0,0,w/2,194,dots,1)
        for(let i=0;i<4;i++)link(i*16,0,i*16,195,1.3)
      })
      link(d,0,d,194,2)
    },0,side)
  }
  box(-3,236,w+6,10,W,3)
}
function extraFloor(w,t){
  box(0,0,w,267,light,3)
  box(0,224,w,43,hatch,2)
  at(74,38,.96,()=>mail(0,0))
  plant(290,240,1.5)
  if(w>480){
    box(345,24,219,179,K,4)
    at(465,272,.92,()=>person([2,5,0,2,3,4],t,{pose:.6+sin(t*3)*.35}))
    box(334,175,245,80,dots,4)
    box(355,188,198,45,W,3)
    lettering('PORTERÍA',453,219,26)
    cat(635,244,1.19,t)
  }else cat(72,244,1.1,t)
}
function fireEscape(x,y,t,k){
  at(x,y,1,()=>{
    box(-3,239,90,13,hatch,2)
    for(let i=0;i<9;i++){
      const l=i*10
      link(l,245-i*13,l+16,245-i*13,4)
      link(l+12,245-i*13,l+12,230-i*13,2)
    }
    if(k%3===0){
      const x=45+29*sin(t*1.1)
      at(x,240-x*1.16,.52,()=>person([1,1,1,1,4,4],t,{pose:.35,walk:.7}),.04,cos(t*1.1)>0?1:-1)
    }
    else if(k%3===1)cat(52,176,.65,t)
    line('M1 121h91v-16L2 14M88 128v-63L1 -28M1 241L92 126M1 187L90 74M1 244v-61M90 123V70',3.3)
    for(let j=0;j<7;j++)link(10+j*12,230-j*15,10+j*12,177-j*15,1.8)
  })
}
function gate(open){
  for(const side of [1,-1])at(side===1?10:130,42,1,()=>{
    const edge=36*(1-open)
    clip(0,0,edge,189,()=>{
      for(let j=0;j<4;j++)at(0,j*48,1,()=>{
        line('M0 0L38 48M38 0L0 48',5,W)
        line('M0 0L38 48M38 0L0 48',2.4)
      })
    })
    link(edge,0,edge,189,5,W)
    link(edge,0,edge,189,2.4)
  },0,side)
}
