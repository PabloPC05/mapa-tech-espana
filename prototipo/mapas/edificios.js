// Cada modelo se construye en coordenadas locales (u,v,altura).
const Art=(()=>{
let out='',night=false,seed=12
const rng=()=>((seed=seed*16807%2147483647)/2147483647)
const pt=([a,b,z=0])=>[a-b,(a+b)*.48-z]
const points=p=>p.map(v=>v.map(n=>+n.toFixed(2)).join(',')).join(' ')
function poly(p,c,line='none',w=1){out+='<polygon points="'+points(p)+'" fill="'+c+'" stroke="'+line+'" stroke-width="'+w+'" stroke-linejoin="round"/>'}
function face(p,c,l,w){poly(p.map(pt),c,l,w)}
function line(p,c,w=1,dash=''){out+='<polyline points="'+points(p)+'" fill="none" stroke="'+c+'" stroke-width="'+w+'" stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="'+dash+'"/>'}
function rail(p,...args){line(p.map(pt),...args)}
function circle(x,y,rx,ry,c,l='none',w=1){out+='<ellipse cx="'+x+'" cy="'+y+'" rx="'+rx+'" ry="'+ry+'" fill="'+c+'" stroke="'+l+'" stroke-width="'+w+'"/>'}
function shade(hex,k){return '#'+hex.slice(1).match(/../g).map(v=>Math.max(0,Math.min(255,Math.round(parseInt(v,16)*k))).toString(16).padStart(2,'0')).join('')}
function box(x,y,z,w,d,h,c,s=0){
 const a=x-w/2,b=y-d/2,r=a+w,t=b+d,q=z+h
 const [roof,left,right]=Array.isArray(c)?c:[c,shade(c,.82),shade(c,.62)]
 if(h){
 face([[a,t,z],[r,t,z],[r,t,q],[a,t,q]],left)
 face([[r,b,z],[r,t,z],[r,t,q],[r,b,q]],right)
 }
 face([[a,b,q],[r,b,q],[r,t,q],[a,t,q]],roof,s||'none',1)
}
function local(x,y,f,scale=1){out+='<g transform="translate('+x+' '+y+') scale('+scale+')">';f();out+='</g>'}
function disk(x,y,z,r,h,c){
 const [a,b]=pt([x,y,z])
 for(let i=0;i<16;i++){
 const p=t=>[a+r*Math.cos(t*Math.PI/16),b+r*.48*Math.sin(t*Math.PI/16)]
 const u=p(i),v=p(i+1)
 poly([u,v,[v[0],v[1]-h],[u[0],u[1]-h]],shade(c,.48+i*.025))
 }
 circle(a,b-h,r,r*.48,c)
}
function tree(x,y,h=1){
 const [a,b]=pt([x,y])
 local(a,b,()=>{
 circle(6,1,13,5,'#153f4e32')
 box(0,0,0,4,4,15,'#87554a')
 const green=['#58c588','#2eac91','#89d36d','#49bca0'][Math.floor(rng()*4)]
 if(rng()<.5){
 for(let j=0;j<2;j++){
 let t=-7-j*10,w=13-j*3
 poly([[-w,t],[0,t-29],[0,t+6]],green);poly([[w,t],[0,t-29],[0,t+6]],shade(green,.69))
 }
 }else{
 box(0,0,10,15,15,17,green)
 box(0,0,27,11,11,5,green)
 }
 },h)
}
const inks=['#ff8853','#9487ff','#ffc54a','#39b9fa','#60e99a','#ff6199']
const electric=['#ff7552','#ba90ff','#ffdb62','#38e6ff','#4dffa1','#ff64cd']
function building(i,mode){
 const c=night?electric[i]:inks[i],w=night?'#5361a1':'#fff9e7',glass=night?'#303481':'#528cad'
 const panel=night?['#282e61','#25264d','#181b42']:['#eff4ea','#e6e5d6','#adbace']
 const belt=(x,y,z,a,b,h,col)=>box(x,y,z,a,b,h,col,night?c:0)
 function floor(x,y,z,a,b,h){
 box(x,y,z,a,b,h,glass)
 const col=night?c:'#c6f7ff'
 for(let k=5;k<a-2;k+=9)rail([[x-a/2+k,y+b/2+.1,z+2],[x-a/2+k,y+b/2+.1,z+h-2]],night&&rng()<.4?'#5e61a6':col,night?2:1.6)
 for(let k=5;k<b-2;k+=9)rail([[x+a/2+.1,y-b/2+k,z+2],[x+a/2+.1,y-b/2+k,z+h-2]],night&&rng()<.4?c:night?'#666dc0':'#8bd3e1',2)
 }
 function mast(x,y,z,h){
 box(x,y,z,4,4,h,w)
 const [u,v]=pt([x,y,z+h]);circle(u,v,3,3,night?c:'#ff4e3c')
 if(night)circle(u,v,9,9,c+'40')
 }
 function tower(x,y,z,a,b,n){
 for(let j=0;j<n;j++){
 floor(x,y,z+j*17,a,b,15)
 belt(x,y,z+15+j*17,a+4,b+4,3,j===n-1?c:w)
 }
 box(x,y,z+n*17+2,a*.58,b*.56,6,panel)
 }
 function pixels(rows,x,y,z,size,color){
 rows.forEach((s,j)=>[...s].forEach((b,k)=>{if(b==='1')box(x+size*(k-(s.length-1)/2),y,z-j*size,size+.1,1,size+.1,color)}))
 }
 if(mode!=='atlas'){
 box(6,3,-.1,129,114,.2,night?'#333467':'#c3d6c9')
 for(let j=3;j>0;j--)box(9,53+j*5,0,42,6,9-j*2,w)
 }
 belt(0,0,0,121,102,7,panel)
 if(i===0){ // Hornos, silos y dientes de sierra
 for(const x of [-35,3]){
 disk(x,-30,7,13,night?108:89,night?'#565093':'#b95139')
 for(const j of [0,1,2])disk(x,-30,(night?113:94)-j*15,14,6,j===0?c:w)
 }
 for(let k=0;k<3;k++){
 const x=(k-1)*38
 box(x,7,7,37,77,43,night?'#3e305a':'#d96f50')
 face([[x-18,46,50],[x+18,46,50],[x+18,46,72]],night?'#44356e':'#f98b5f')
 face([[x-18,46,50],[x+18,46,72],[x+18,-32,72],[x-18,-32,50]],c)
 face([[x+18,46,50],[x+18,46,72],[x+18,-32,72],[x+18,-32,50]],glass)
 for(let j=0;j<4;j++)rail([[x+18,41-j*18,53],[x+18,41-j*18,69]],w,1.8)
 for(let j=-1;j<2;j++)box(x+j*9,46,19,6,2,20,night?c:'#628fa3')
 rail([[x-18,-32,51],[x-18,46,51],[x+18,46,73],[x+18,-32,73]],w,2)
 }
 box(0,47,7,23,5,21,glass);box(0,50,28,30,12,4,w)
 }else if(i===1){ // Observatorio
 tower(0,0,7,100,78,night?4:2)
 const z=night?84:50
 disk(0,0,z-8,53,13,c);disk(0,0,z+5,47,6,w)
 const dome=(u,v)=>[45*Math.cos(u)*Math.cos(v),45*Math.sin(u)*Math.cos(v),z+11+42*Math.sin(v)]
 for(let j=0;j<5;j++)for(let k=-2;k<10;k++){
 const u=k*Math.PI/12,v=j*Math.PI/10,a=dome(u,v),b=dome(u+Math.PI/12,v),d=dome(u,v+Math.PI/10),e=dome(u+Math.PI/12,v+Math.PI/10)
 face([a,b,d],shade(c,.62+j*.085+k*.017),w,.8);face([b,d,e],shade(c,.74+j*.08+k*.012),w,.75)
 }
 disk(0,0,z+52,7,3,w);mast(0,0,z+55,16)
 }else if(i===2){ // Dos torres con pasarela
 tower(-32,-13,7,44,55,night?8:6)
 mast(-32,-13,night?151:117,20)
 box(0,6,53,60,27,14,c);box(0,6,67,61,29,3,w)
 tower(32,10,7,43,63,night?6:4)
 box(30,10,night?117:83,12,25,4,c)
 }else if(i===3){ // Puerto de Vigo
 const metal=night?c:'#ffb834'
 for(let j=0;j<2;j++){
 const x=-22+j*44
 box(x,-21,6,9,9,78,metal)
 for(let a=0;a<3;a++)rail([[x,-21,12+a*22],[x,2,24+a*22],[x,-21,34+a*22]],metal,3)
 box(x,2,6,6,6,78,metal)
 }
 belt(1,-10,84,66,34,8,metal)
 box(-13,-10,92,7,7,38,metal)
 rail([[-56,-10,94],[-13,-10,130],[79,-10,94]],night?c:'#374c6e',2)
 box(12,-10,94,152,8,6,metal)
 rail([[73,-10,94],[73,-10,48]],w,2)
 box(73,-10,35,25,19,15,c)
 box(-37,-6,92,21,21,17,glass);box(-37,-6,109,23,23,4,w)
 for(let k=0;k<3;k++)for(let j=0;j<(k===1?2:1);j++){
 const x=-40+k*40,b=[c,'#ee6098',night?c:'#6257c8',metal][k+j]
 box(x,26,7+21*j,37,38,21,b)
 for(let n=0;n<6;n++)box(x-14+n*5.5,45,9+21*j,2,1.4,16,b)
 }
 }else if(i===4){ // Terrazas y cubierta con la marca de Action
 for(let j=0;j<3;j++){
 const z=7+j*24,a=107-13*j,b=89-12*j,x=-6*j,y=-5*j
 floor(x,y,z,a,b,20)
 belt(x,y,z+20,a+9,b+9,5,j===2?c:w)
 box(x+a/2-3,y+b/2-3,z+25,10,10,7,night?c:'#3bbd72')
 }
 box(-13,-10,80,65,49,2,night?'#122633':'#172f35')
 for(const t of [-1,1])face([[-24,-12],[-24,12],[-5,12],[4,-1]].map(([x,y])=>[x*t-13,y*t-10,83]),c)
 box(12,44,7,23,5,18,c);box(12,48,25,30,12,3,panel)
 }else{
 // Recreativa gigante
 box(0,0,7,89,72,35,night?'#743982':'#784483')
 box(0,0,42,100,88,10,c)
 box(0,-12,52,94,59,48,night?'#6c407d':'#bb5598')
 box(0,19,56,81,4,40,'#232449')
 pixels(['001000100','000101000','001111100','011010110','111111111','101111101','101000101','000000000'],0,22,89,4.6,night?c:'#81ffae')
 belt(0,-8,100,104,75,12,c)
 for(let n=0;n<4;n++)disk(3+n*9,32,52,4,4,n%2?w:'#ffb647')
 box(-27,32,52,3,3,10,w);circle(-59,-65,6,6,'#ff4960')
 for(let n=-1;n<=1;n++)box(n*18,37,13,10,2,15,n===0?c:'#423555')
 }
}
const island=[[575,243],[825,363],[1075,483],[325,363],[575,483],[825,603]]
const orbit=[[479,309],[831,256],[1133,460],[238,520],[657,455],[843,669]]
function coast(compact){
 for(let j=0;j<390;j++){
 let x=rng()*1900-200,y=rng()*1100-150
 line([[x,y],[x+5+rng()*17,y]],'#edffff91',1+rng()*2)
 }
 for(const [x,y,s] of [[225,553,1],[1088,232,.8],[1000,670,.63],[414,675,.4]]){
 local(x,y,()=>{
 circle(0,7,31,9,'#469ca977')
 poly([[-31,0],[24,0],[16,10],[-18,10]],'#ff775d')
 line([[-30,0],[23,0]],'#fff',3)
 line([[0,-47],[0,0]],'#486575',2)
 poly([[-3,-44],[-3,-4],[-28,-4]],'#fff')
 poly([[3,-36],[3,-5],[18,-5]],'#fff3cb')
 line([[0,-47],[9,-47]],'#ff5a47',4)
 },s)
 }
 if(compact)return
 local(700,423,()=>{
 for(let j=2;j>0;j--)box(0,0,-38-j*3,747+j*14,497+j*14,1,'#e6ffff66','#feffff')
 box(0,0,-44,744,494,35,['#aec1b3','#4991a5','#41788b'])
 box(0,0,-21,744,494,12,['#fcdd9f','#e7ba8a','#c58866'])
 box(0,0,-10,744,494,9,['#82949e','#fff4d6','#d6cdaf'])
 for(let j=-1;j<=1;j++){
 rail([[-370,j*222,0],[370,j*222,0]],'#fffbe4',1.8,'8 10')
 }
 for(const u of [-348,-125,125,348])rail([[u,-244,0],[u,244,0]],'#fffbe4',1.8,'8 9')
 for(const x of [-125,125])for(let n=-3;n<=3;n++){
 for(const dir of [-1,1]){
 rail([[x+n*4,dir*22,0],[x+n*4,dir*35,0]],'white',2)
 rail([[x+dir*22,n*4,0],[x+dir*35,n*4,0]],'white',2)
 }
 }
 for(const [x,y,c] of [[-247,7,'#ff8368'],[53,-8,'#ffde64'],[295,8,'#67c7fa'],[-50,-230,'#fdf6e4'],[2,230,'#ff7651']]){
 box(x,y,1,25,11,7,c);box(x-1,y,8,15,10,5,'#486084');box(x-1,y,13,13,9,1,c)
 }
 })
}
function park(i){
 box(0,0,0,205,177,6,['#f6edd6','#c2b59b','#b0a891'])
 box(0,0,6,197,169,1,'#a6db8c')
 box(0,0,7,156,132,1,'#e8ebd9')
 for(let j=0;j<7;j++)box(9,53+j*6,7,38,5.6,1,'#fff6db')
 for(let j=0;j<4;j++){
 tree(-88,j*42-64,.8+rng()*.45)
 tree(-48+j*44,-75,.6+rng()*.5)
 }
 for(const x of [-72,72])for(const y of [63,-56])box(x,y,8,19,17,8,'#54b479')
 local(0,-8,()=>building(i,'isla'))
 for(const x of [-86,86]){
 tree(x,66,.96);tree(x,40,.72)
 box(x*.62,73,8,18,8,6,'#f4af62')
 box(x*.36,79,8,3,3,24,'#667579');box(x*.36,79,32,6,6,5,'#ffffd3')
 }
}
function city(compact){
 for(let x=-1600;x<1800;x+=64){
 for(let d of [-1,1])line([[x,-110],[x+2220*d,1000]],'#7980d31c')
 }
 for(let n=0;n<65;n++){
 let x=rng()*1650-110,y=rng()*860
 if(Math.hypot((x-690)/600,(y-414)/340)<1)continue
 local(x,y,()=>{
 let a=10+rng()*18,z=15+rng()*85
 box(0,0,0,a,a,z,['#25294e','#191b3b','#10142e'])
 for(let k=5;k<z;k+=7)if(rng()>.3)rail([[-a*.36,a/2,k],[a*.31,a/2,k]],rng()<.1?'#454e93':'#2c3164',2)
 })
 }
 if(compact)return
 const circuit=[[238,520],[159,482],[518,302],[389,238],[608,128],[831,256],[949,179],[1281,345],[1118,427],[1249,492],[860,687],[238,520]]
 for(const [color,w] of [['#302a7599',27],['#151738',17],['#585ecc',9],['#16183f',6],['#accaff',1.7]])line(circuit,color,w)
 for(const p of [[[238,520],[447,624],[831,432],[1133,460]],[[479,309],[657,397],[905,273]],[[657,455],[560,504],[843,646]]]){
 line(p,'#131938',13);line(p,'#4184c7',5);line(p,'#92f3ff',1.5)
 }
 for(const t of ['0s','-4s','-8s'])out+='<circle r="4" fill="white"><animateMotion dur="15s" begin="'+t+'" repeatCount="indefinite" path="M'+points(circuit)+'"/></circle>'
}
function platform(i){
 const c=electric[i]
 circle(0,40,161,78,'url(#bloom'+i+')')
 for(let r=0;r<3;r++)disk(0,0,-44+12*r,123+r*8,10,r===1?c:'#333564')
 circle(0,-10,136,65,'#201e46',c,2)
 circle(0,-10,118,55,'none','#646596',1)
 for(let n=0;n<22;n++){
 const a=n*Math.PI/11
 line([[128*Math.cos(a),-10+60*Math.sin(a)],[120*Math.cos(a),-10+56*Math.sin(a)]],c,2)
 }
 local(0,-10,()=>building(i,'neon'))
 for(const x of [-96,96])for(let j=1;j<=3;j++){
 box(x+j*5-10,15+j*6,12,4,4,10+j*5,c)
 }
}
function atlas(geo,data){
 const xy=coord=>{const [x,y]=GeoES.project(coord);return [982+x*68,433-(y-40)*54+x*3]}
 const path=geo.geometry.coordinates.map(rings=>'M'+points(rings[0].map(xy))+'Z').join('')
 const land=(y,fill,stroke,width)=>out+='<use href="#peninsula" y="'+y+'" fill="'+fill+'" stroke="'+stroke+'" stroke-width="'+width+'" stroke-linejoin="round"/>'
 out+='<defs><path id="peninsula" d="'+path+'"/><clipPath id="clip"><use href="#peninsula"/></clipPath></defs>'
 for(const i of [24,14,7])land(0,'none','#cccac1',i*.41)
 for(let y=21;y>0;y-=3)land(y,y%2?'#bcbdb4':'#71756e','#53574e',1)
 land(0,'#fffef7','#434841',1.5)
 out+='<g clip-path="url(#clip)">'
 for(let i=0;i<80;i++){
 let x=rng()*1000+120,y=rng()*495+80
 for(let r=1;r<4;r++)circle(x,y,r*19,r*11,'none','#e4e3db',.8)
 }
 for(const [u,v] of [[585,224],[738,238],[865,261],[622,356],[522,432],[712,522],[874,485],[935,293],[1023,242],[665,302]]){
 for(let j=0;j<20;j++){
 const x=u+60*rng(),y=v+30*rng(),h=7+rng()*15
 poly([[x-8,y],[x,y-h],[x,y+3]],'#eeede5','#bcbdb3',.6)
 poly([[x+7,y],[x,y-h],[x,y+3]],'#bbbcab')
 }
 }
 out+='</g>'
 const positions=data.map(e=>xy(e.place?.point||e.coords))
 for(let i=0;i<6;i++)if(i!==2){
 const [x,y]=positions[i], [u,v]=positions[2]
 out+='<path d="M'+x+' '+y+' Q'+(x+u)/2+' '+(Math.min(y,v)-20)+' '+u+' '+v+'" stroke="#8f948b" fill="none" stroke-width="1.7" stroke-dasharray="4 5"/>'
 }
 for(const [s,x,y] of [['ATLÁNTICO',168,517],['MEDITERRÁNEO',1070,606],['CANARIAS',331,761],['BALEARES',1144,489]]){
 out+='<text x="'+x+'" y="'+y+'" style="font:12px monospace;letter-spacing:4px" fill="#827f73">'+s+'</text>'
 }
 for(const [index,dx,dy] of [[3,-122,89],[4,24,17]]){
 const [x,y]=positions[index]
 positions[index]=[x+dx,y+dy]
 line([[x,y],[x+dx,y+dy]],'#141718',1.8)
 circle(x,y,5,5,'#ff582e','#191715',1.5)
 }
 return positions
}
function streets(compact){
 const sites=[[-2,0],[-1,-2],[1,-2],[0,2],[0,0],[2,0]]
 const point=(a,b)=>[700+(a-b)*139,424+(a+b)*67]
 const coords=compact?blocks:sites.map(p=>point(...p))
 // Manzanas en segundo plano, con fachadas, azoteas y pasos de peatones.
 for(let sum=-12;sum<=12;sum++)for(let a=-10;a<11;a++){
 const b=sum-a
 const [x,y]=point(a,b)
 if(x< -350||x>1750||y< -260||y>1150)continue
 if(!compact&&sites.some(([u,v])=>a===u&&b===v))continue
 local(x,y,()=>{
 box(0,0,0,116,116,3,['#282b30','#24272b','#202328'],'#45484c')
 for(const sign of [-1,1]){
 rail([[-66,sign*69,1],[66,sign*69,1]],'#444649',.9,'9 8')
 rail([[sign*69,-66,1],[sign*69,66,1]],'#444649',.9,'9 8')
 }
 for(let d=-3;d<4;d++)rail([[59,43+d*3,0],[79,43+d*3,0]],'#54565a',1.8)
 if(rng()<.13){
 for(let j=0;j<20;j++)box(rng()*84-42,rng()*84-42,3,7,7,6+rng()*9,'#44474a')
 }else for(const u of [-25,25])for(const v of [-26,26]){
 const h=7+Math.floor(rng()*4)*11,dx=24+Math.floor(rng()*20)
 box(u,v,3,dx,42,h,['#40444a','#313439','#22252a'],'#494c51')
 box(u,v,4+h,dx*.64,26,2,'#363a3f')
 box(u+1,v,6+h,dx*.35,14,4,'#505258')
 for(let j=9;j<h;j+=11){
 rail([[u-dx/2+3,v+21,3+j],[u+dx/2-3,v+21,3+j]],'#202225',2)
 }
 }
 },1)
 }
 const route=compact?[coords[0],coords[1],coords[2],coords[5],coords[4],coords[3],coords[0]]:
 [[-8,0],sites[0],[-1,0],sites[1],sites[2],[1,0],sites[5],[2,1],[0,1],sites[4],sites[3],[5,2]].map(p=>point(...p))
 line(route,'#101114',14);line(route,'#ff542a',6)
 out+='<circle r="4" fill="white"><animateMotion dur="12s" repeatCount="indefinite" path="M'+points(route)+'"/></circle>'
 return coords
}
const blocks=[[580,114],[820,164],[820,415],[580,365],[580,616],[820,666]]
function draw(mode,data,geo,compact){
 seed=7;night=mode==='neon';out='<defs>'+electric.map((c,i)=>'<radialGradient id="bloom'+i+'"><stop stop-color="'+c+'" stop-opacity=".85"/><stop offset="1" stop-color="'+c+'" stop-opacity="0"/></radialGradient>').join('')+'</defs>'
 let locations
 if(mode==='trama'){
 out+='<defs><filter id="mono" color-interpolation-filters="sRGB"><feColorMatrix type="saturate" values="0"/><feComponentTransfer><feFuncR type="linear" slope="1.3" intercept=".03"/><feFuncG type="linear" slope="1.3" intercept=".03"/><feFuncB type="linear" slope="1.3" intercept=".03"/></feComponentTransfer></filter></defs>'
 locations=streets(compact)
 }else if(mode==='atlas')locations=atlas(geo,data)
 else if(night){city(compact);locations=orbit}
 else{coast(compact);locations=island}
 if(compact&&mode!=='atlas'&&mode!=='trama'){
 locations=blocks
 for(let i=0;i<6;i++)for(let j=i+1;j<6;j++){
 const [a,b]=locations[i],[x,y]=locations[j]
 if(Math.hypot(x-a,y-b)>256)continue
 line([[x,y],[a,b]],night?'#423d9e':'#f8e7c7',15)
 line([[x,y],[a,b]],night?'#48bbf0':'#b58669',2,'3 4')
 }
 }
 const labels=[]
 const offsets=mode==='atlas'?[[24,-118],[0,-100],[0,-102],[0,-102],[-32,-69],[0,-95]]:night?[[0,-175],[0,-190],[0,-215],[0,-185],[0,-142],[0,-159]]:[[0,-154],[0,-157],[0,-179],[0,-173],[0,-136],[0,-158]]
 locations.map(([x,y],i)=>({x,y,i})).sort((a,b)=>a.y-b.y).forEach(({x,y,i})=>{
 out+='<g class="build" data-i="'+i+'">'
 const size=mode==='trama'?(compact?.73:.82):compact&&mode!=='atlas'?(night?.76:.665):1
 local(x,y,()=>{
 if(mode==='atlas'){
 circle(0,6,51,21,'#37393921')
 local(0,-4,()=>{box(0,0,-8,118,106,10,'#393c3e');building(i,mode)},.55)
 }else if(mode==='trama'){
 box(0,0,-12,146,146,12,'#ff5328','#ff7955')
 box(0,0,0,141,141,7,'#eff0ed')
 out+='<g filter="url(#mono)">'
 local(0,-7,()=>building(i,mode))
 out+='</g>'
 }else if(night)platform(i)
 else {
 if(compact)box(0,0,-13,214,186,14,['#f6edd6','#57aac4','#368399'])
 park(i)
 }
 },size)
 out+='</g>'
 labels[i]=[x+offsets[i][0],y+offsets[i][1]*size]
 })
 return {out,labels,locations,colors:night?electric:inks}
}
return {draw}
})()
