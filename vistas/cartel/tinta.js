// Cada línea ocupa su caja de tinta real, incluidos acentos y descendentes.
const {sin, cos, PI, abs, round, min, max} = Math;
const tau = PI * 2;
function type(c) {
  c.font = '800 160px Jakarta, sans-serif';
  c.letterSpacing = '-6px';
  c.wordSpacing = '13px';
  c.textBaseline = 'alphabetic';
  c.lineJoin = 'round';
}
function line(c, text, x, y, w, h, outline = 0) {
  const box = c.measureText(text);
  c.save();
  c.translate(x, y);
  c.scale(w / (box.actualBoundingBoxLeft + box.actualBoundingBoxRight),
    h / (box.actualBoundingBoxAscent + box.actualBoundingBoxDescent));
  c.lineWidth = outline;
  const args = [text, box.actualBoundingBoxLeft, box.actualBoundingBoxAscent];
  if (outline) c.strokeText(...args);
  else c.fillText(...args);
  c.restore();
}

// Minimiza el desnivel de anchura entre renglones sin separar las palabras.
function balance(c, name, n) {
  const words = name.split(/\s+/);
  if (words.length>1 && /^[IVX]+$/.test(words.at(-1))) {
    const suffix=words.pop();
    words[words.length-1]+=' '+suffix;
  }
  if (words.length===1 && n>1) return Array(n).fill(name);
  const target = c.measureText(name).width / n;
  const memo = new Map();
  function best(i, count) {
    if (count === 1) return score(words.slice(i).join(' '));
    const key = i + ':' + count;
    if (!memo.has(key)) {
      let pick = {cost:Infinity};
      for (let j=i+1; j<=words.length-count+1; j++) {
        const a = score(words.slice(i,j).join(' ')), b = best(j,count-1);
        if (a.cost+b.cost < pick.cost) pick = {cost:a.cost+b.cost, rows:a.rows.concat(b.rows)};
      }
      memo.set(key, pick);
    }
    return memo.get(key);
  }
  function score(s) {
    return {cost:(c.measureText(s).width-target)**2, rows:[s]};
  }
  return best(0,min(words.length,n)).rows;
}

function stack(c, rows, x, y, w, h, options={}) {
  const unit=h/rows.length, gap=unit*(options.gap ?? .075);
  rows.forEach((s,i)=>{
    const offset=options.shift?.(i) || 0;
    line(c,s,x+max(0,offset),y+i*unit+gap/2,w-abs(offset),unit-gap,options.stroke?.(i));
  });
}

function star(c,x,y,r,arms,turn=0) {
  c.save();
  c.translate(x,y);
  c.rotate(turn);
  for (let i=0;i<arms;i++) {
    c.rotate(PI/arms);
    c.fillRect(-r,-r*.68/arms,2*r,r*1.36/arms);
  }
  c.restore();
}

// Trébol proyectado. Los seis arcos se pintan de atrás hacia delante.
// Cada cinta sigue la normal de la curva y se estrecha en los bordes.
function knot(c,x,y,w,h,ink,paper,angle) {
  const arcs=[];
  let left=Infinity,top=Infinity,right=-Infinity,bottom=-Infinity;
  for(let a=0;a<6;a++){
    const path=[];
    for(let i=0;i<=100;i++){
      const t=(a+i/100)*PI/3;
      const u=sin(t)+2*sin(2*t), v=cos(t)-2*cos(2*t);
      const dx=cos(t)+4*cos(2*t), dy=-sin(t)+4*sin(2*t);
      const nx=-dy/Math.hypot(dx,dy), ny=dx/Math.hypot(dx,dy);
      const radius=.83+.09*cos(3*t+.8);
      const X=u*cos(angle)-v*sin(angle), Y=u*sin(angle)+v*cos(angle);
      const A=radius*(nx*cos(angle)-ny*sin(angle)), B=radius*(nx*sin(angle)+ny*cos(angle));
      left=min(left,X-abs(A));right=max(right,X+abs(A));
      top=min(top,Y-abs(B));bottom=max(bottom,Y+abs(B));
      path.push({X,Y,A,B,t});
    }
    arcs.push(path);
  }
  c.save();
  c.translate(x,y);
  c.scale(w/(right-left),h/(bottom-top));
  c.translate(-left,-top);
  for (const a of [0,2,4,1,3,5]) {
    const path=arcs[a];
    function edge(start,end,step,offset) {
      for (let i=start;i!==end;i+=step) {
        const p=path[i], q=offset(p.t);
        c.lineTo(p.X+p.A*q,p.Y+p.B*q);
      }
    }
    function band(lo,hi) {
      c.beginPath();
      edge(0,path.length,1,lo);
      edge(path.length-1,-1,-1,hi);
      c.closePath();
      c.fill();
    }
    c.fillStyle=ink;
    band(()=>-1,()=>1);
    c.fillStyle=paper;
    const N=32;
    for(let j=1;j<N;j++){
      const stripe=(t,d)=>cos(PI*(j+d)/N + .27*sin(4*t+j*PI/N)*sin(j*PI/N));
      band(t=>stripe(t,0),t=>stripe(t,.49+.22*cos(t*5+j*.13)));
    }
  }
  c.restore();
}

export function print(canvas,event,layout,dark) {
  const c=canvas.getContext('2d',{alpha:false}), w=canvas.width, h=canvas.height;
  const ink=dark?'white':'black', paper=dark?'black':'white';
  const name=event.name.toLocaleUpperCase('es'), tall=h>w*.92;
  const rows=n=>balance(c,name,n);
  c.fillStyle=paper;
  c.fillRect(0,0,w,h);
  c.fillStyle=c.strokeStyle=ink;
  type(c);
  switch(layout) {
    case 0: {
      const r=rows(max(2,round(name.length/11)));
      if (tall) {
        knot(c,w*.075,0,w*.85,h*.51,ink,paper,.47);
        stack(c,r,0,h*.535,w,h*.465);
      } else {
        stack(c,r,0,0,w*.514,h);
        knot(c,w*.53,0,w*.47,h,ink,paper,.47);
      }
      break;
    }
    case 1: {
      const r=rows(3), base=h*.63;
      stack(c,r,0,0,w,base);
      const n=tall?7:10;
      let y=base;
      for(let i=0;i<n;i++) {
        const s=(1-i/n)**1.5, width=w*(.18+.82*s);
        const bottom=h-(h-base)*(1-(i+1)/n)**1.7;
        line(c,r.at(-1),(w-width)/2,y,width,(bottom-y)*.87,i%3?4:0);
        y=bottom;
      }
      break;
    }
    case 2: {
      const r=rows(tall?5:3);
      c.save();
      c.transform(1,-.28*h/w,0,1,0,h*.28);
      stack(c,r,0,0,w,h*.72);
      c.restore();
      const radius=min(h*.102,w*.095);
      star(c,radius,radius,radius,10);
      star(c,w-radius,h-radius,radius,10);
      break;
    }
    // Inicial partida en positivo y negativo.
    case 3: {
      const W=tall?w:w*.46,H=tall?h*.48:h;
      line(c,name[0],-2,-2,W+4,H+4);
      c.globalCompositeOperation='difference';
      c.fillStyle='white';
      c.fillRect(0,0,W*.5,H);
      c.globalCompositeOperation='source-over';
      c.fillStyle=ink;
      stack(c,rows(3),tall?0:w*.49,tall?h*.5:0,tall?w:w*.51,tall?h*.5:h);
      break;
    }
    // El título se imprime en una banda ondulada de ancho constante.
    case 4: {
      const temp=document.createElement('canvas');
      temp.width=w;temp.height=h;
      const ctx=temp.getContext('2d');
      type(ctx);
      ctx.fillStyle=ink;
      stack(ctx,rows(tall?4:2),0,0,w,h);
      const n=min(w,720);
      for(let i=0;i<n;i++) {
        const x=round(w*i/n), width=round(w*(i+1)/n)-x;
        const shift=.085*h*sin(tau*i/n);
        c.drawImage(temp,x,0,width,h,x,.21*h+shift,width,h*.58);
        for(let j=0;j<7;j++){
          c.fillRect(x,.10*h+shift-j*.015*h,width,h*.008);
          c.fillRect(x,.90*h+shift+j*.015*h,width,h*.008);
        }
      }
      break;
    }
    case 5: {
      const r=rows(tall?5:3), step=h/r.length;
      r.forEach((s,i)=>{
        const x=w*.29*i/max(1,r.length-1);
        c.fillStyle=ink;
        c.fillRect(x,i*step,w*.71,step+1);
        c.fillStyle=paper;
        line(c,s,x+w*.014,(i+.08)*step,w*.682,step*.84);
      });
      break;
    }
    // Día de la convocatoria en el centro de un disco de tipos.
    case 6: {
      const R=min(h*(tall?.248:.49),w*(tall?.48:.232)), d=event.start.slice(-2);
      c.save();
      c.translate(tall?w/2:R,tall?R:h/2);
      c.fillStyle=ink;
      c.beginPath();c.arc(0,0,R,0,tau);c.fill();
      c.fillStyle=paper;
      line(c,d,-R*.53,-R*.37,R*1.06,R*.74);
      for(let i=0;i<120;i++){
        c.rotate(tau/120);
        c.fillRect(R*.69,-R*.01,R*(i%5?.21:.3),R*.02);
      }
      c.restore();
      stack(c,rows(tall?3:4),tall?0:R*2+w*.04,tall?R*2+h*.04:0,
        tall?w:w*.96-2*R,tall?h*.96-2*R:h);
      break;
    }
    // Sombra tipográfica de bordes repetidos.
    case 7: {
      const r=rows(max(tall?3:2,round(name.length/(tall?11:16))));
      for(let i=14;i>=0;i--){
        const t=i/14;
        c.fillStyle=i?paper:ink;
        c.save();
        c.translate(w*.15*t,h*.24*(1-t));
        c.transform(1,0,-.1*w/h,1,w*.076,0);
        r.forEach((s,k)=>{
          const args=[s,0,(k+.04)*h*.76/r.length,w*.774,h*.69/r.length];
          if(!i) {
            c.strokeStyle=paper;
            line(c,...args,8);
          }
          line(c,...args);
          if(i) line(c,...args,1.9);
        });
        c.restore();
      }
      break;
    }
    case 8: {
      const r=rows(tall?4:3), unit=h/r.length;
      r.forEach((s,i)=>{
        const right=i%2;
        line(c,s,right?w*.24:0,(i+.035)*unit,w*.76,unit*.93);
        const X=right?0:w*.78;
        for(let j=0;j<15;j++){
          const a=j/15;
          c.fillRect(X+w*.22*a,(i+.035)*unit,w*.014*(right?a:1-a),unit*.93);
        }
      });
      break;
    }
    case 9: {
      const r=rows(tall?4:3);
      stack(c,r,0,0,w,h);
      c.fillStyle='white';
      c.globalCompositeOperation='difference';
      c.beginPath();
      c.ellipse(w/2,h/2,w*.37,h*.49,0,0,tau);c.fill();
      c.globalCompositeOperation='source-over';
      break;
    }
    case 10: case 11: {
      // Titulares extensos, con franjas alternas de margen variable.
      const r=rows(max(4,round(name.length/(tall?14:21)))), dy=h/r.length;
      r.forEach((s,i)=>{
        const alternate=(i+layout)%2, inset=(i%3)*w*.04;
        c.fillStyle=alternate?ink:paper;
        c.fillRect(inset,i*dy,w-inset,dy+1);
        c.fillStyle=alternate?paper:ink;
        line(c,s,inset+w*.012,(i+.083)*dy,w*.976-inset,dy*.834);
      });
      break;
    }
    case 12: case 13: case 14: case 15: {
      // Sin fecha o sin municipio: trama de puntos impresa a partir del signo
      // de interrogación o de la inicial, sin sustituir el dato ausente.
      const glyph=layout<14?'?':name[0];
      const size=54, mask=document.createElement('canvas');
      mask.width=mask.height=size;
      const ctx=mask.getContext('2d');
      type(ctx);line(ctx,glyph,1,1,size-2,size-2);
      const pixels=ctx.getImageData(0,0,size,size).data;
      const W=tall?w*.85:w*.43,H=tall?h*.49:h;
      c.save();
      c.translate(tall?w*.075:(layout%2?w-W:0),0);
      c.scale(W/size,H/size);
      c.beginPath();
      for(let i=0;i<size*size;i++){
        const x=i%size+.5,y=Math.floor(i/size)+.5;
        const radius=pixels[i*4+3]>100?.56:.13;
        c.moveTo(x+radius,y);c.arc(x,y,radius,0,tau);
      }
      c.fill();
      c.restore();
      stack(c,rows(3),tall||layout%2?0:w*.46,tall?h*.51:0,tall?w:w*.54,tall?h*.49:h);
      break;
    }
  }
}

export function assignLayouts(events) {
  let pool=[], opening=0, previous=-1;
  for(const e of events) {
    const seed=Array.from(e.type+'|'+e.start+'|'+e.name).reduce((a,ch)=>(a*31+ch.codePointAt(0))>>>0,0);
    const special=!e.start?12:!e.city?14:e.name.length>68?10:null;
    let layout;
    if(special) {
      layout=special+seed%2;
      if(layout===previous) layout=special+1-seed%2;
    } else if(opening<3) {
      layout=opening++;
      pool=[3,4,5,6,7,8,9];
    } else {
      if(!pool.length) pool=Array.from({length:10},(_,i)=>i);
      let at=seed%pool.length;
      if(pool[at]===previous) at=(at+1)%pool.length;
      layout=pool.splice(at,1)[0];
    }
    e.layout=previous=layout;
    e.dark=[1,3,6,8,11,13,15].includes(layout);
  }
}
