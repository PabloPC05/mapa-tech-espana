const paper=document.querySelector('#paper');
const groups=document.querySelector('#groups');
const reduce=matchMedia('(prefers-reduced-motion: reduce)');
const missing={city:'Sin ciudad registrada',university:'Sin universidad registrada',network:'Sin red registrada'};
const fold=s=>s.toLocaleLowerCase('es').normalize('NFD').replace(/\p{M}/gu,'').replace(/[^\p{L}\p{N}]+/gu,' ').trim();
const towns=o=>[...new Set([o.city,...(o.cities||[])].filter(Boolean))];

function el(tag,cls,text) {
  const node=document.createElement(tag);
  if(cls) node.className=cls;
  if(text) node.textContent=text;
  return node;
}

export function mural(orgs,events,{source,displayDate,count,show,query,status}) {
  const linked=new Map(), names=new Map();
  for(const o of orgs) names.set(o.name,(names.get(o.name)||0)+1);
  for(const o of orgs) {
    linked.set(o.id,[]);
    o.search=fold([o.name,o.kind,o.university,...towns(o),o.province,o.region,o.network].join(' '));
  }
  for(const e of events) {
    linked.get(e.organizationId)?.push(e);
    e.search=fold([e.name,e.type,e.organizer,e.venue,e.city,e.province,e.region,e.start,e.modality].join(' '));
  }

  let key='city', selected, scroll=0, focusName;
  function route(id) {
    const params=new URLSearchParams({mural:key});
    if(query.value) params.set('q',query.value);
    if(id) params.set('grupo',id);
    return '#'+params;
  }
  function entry(o) {
    const a=el('a','name',o.name);
    a.href=route(o.id);
    a.dataset.id=o.id;
    const marks=(o.cityBasis==='university'?'≈':'')+(o.activity==='confirmed'?'':'○');
    if(marks) a.append(el('sup','',marks));
    if(names.get(o.name)>1) {
      const context=key==='university'?towns(o).join(' · '):o.university||towns(o).join(' · ');
      if(context) a.append(el('span','context',' ('+context+')'));
    }
    a.onclick=e=>{
      if(e.metaKey||e.ctrlKey||e.shiftKey) return;
      e.preventDefault();
      select(o,a);
    };
    return a;
  }
  function poster(e,cls) {
    const a=el('a',cls);
    a.href='#evento='+encodeURIComponent(e.id);
    const date=e.start?displayDate(e.start):'Fecha por confirmar';
    a.append(el('time','',status(e)+date),document.createTextNode(e.name+'\u00a0↗'));
    a.onclick=ev=>{
      if(ev.ctrlKey||ev.metaKey||ev.shiftKey) return;
      ev.preventDefault();
      show(events.indexOf(e));
      document.querySelector('#next').focus({preventScroll:true});
    };
    return a;
  }
  function select(o,from) {
    if(!selected) scroll=paper.scrollTop;
    selected=o;
    focusName=from;
    paper.querySelector('.details')?.remove();
    paper.querySelector('.current')?.classList.remove('current');
    from?.classList.add('current');
    const box=el('section','details'), head=el('div','mono'), close=el('button','','×');
    close.setAttribute('aria-label','Cerrar organización');
    close.onclick=clearSelection;
    head.append(el('span','',o.kind),close);
    const cities=towns(o).join(' · ')||'Ciudad sin confirmar';
    const where=(o.cityBasis==='university'?'≈ ':'')+cities;
    const activity=o.activity==='confirmed'?'Actividad confirmada':'○ Actividad sin confirmar';
    const recent=o.lastActivityAt?' · Última actividad '+displayDate(o.lastActivityAt):'';
    box.append(head,el('h1','',o.name),
      el('p','',[where,o.university,o.network].filter(Boolean).join(' · ')),
      el('p','',activity+recent),source(o));
    const agenda=linked.get(o.id);
    if(!agenda.length) box.append(el('p','','Sin eventos en el catálogo'));
    for(const event of agenda) box.append(poster(event,'event'));
    paper.prepend(box);
    paper.scrollTop=0;
    close.focus({preventScroll:true});
    history.replaceState(null,'',route(o.id));
  }
  function clearSelection() {
    if(!selected) return false;
    selected=null;
    paper.querySelector('.details')?.remove();
    focusName?.classList.remove('current');
    paper.scrollTop=scroll;
    (focusName||paper).focus({preventScroll:true});
    history.replaceState(null,'',route());
    return true;
  }

  function section(label,items,render) {
    const section=el('section'), heading=el('h2','',label);
    heading.append(el('sup','',count(items.length)));
    section.append(heading);
    items.forEach((item,i)=>{
      if(i) section.append(el('span','separator'));
      section.append(render(item));
    });
    return section;
  }
  function draw(by=key,org=null) {
    key=Object.hasOwn(missing,by)?by:'city';
    selected=null;
    document.body.classList.remove('dark');
    document.querySelector('#poster').hidden=true;
    document.querySelector('#message').hidden=true;
    document.querySelector('#mural').hidden=false;
    for(const button of groups.children) button.setAttribute('aria-pressed',button.dataset.key===key);
    const q=fold(query.value), words=q.split(' ');
    const matches=item=>words.every(word=>item.search.includes(word));
    const hits=orgs.filter(matches), found=q?events.filter(matches):[];
    document.querySelector('#total').textContent=count(hits.length)+' '+(hits.length===1?'organización':'organizaciones');
    const fragment=document.createDocumentFragment(), columns=new Map();
    if(found.length) fragment.append(section('Carteles',found,e=>poster(e,'name')));
    for(const o of hits) {
      const keys=key==='city'?towns(o):[o[key]].filter(Boolean);
      if(!keys.length) keys.push(missing[key]);
      for(const name of keys) {
        if(!columns.has(name)) columns.set(name,[]);
        columns.get(name).push(o);
      }
    }
    const ordered=[...columns].sort(([a,x],[b,y])=>
      Number(a===missing[key])-Number(b===missing[key])||y.length-x.length||a.localeCompare(b,'es'));
    if(org){
      const at=ordered.findIndex(([,items])=>items.includes(org));
      if(at>0) ordered.unshift(...ordered.splice(at,1));
    }
    for(const [name,items] of ordered) fragment.append(section(name,items,entry));
    if(!found.length&&!hits.length) fragment.append(el('p','','Sin resultados para «'+query.value+'»'));
    paper.replaceChildren(fragment);
    paper.scrollTop=0;
    if(paper.firstChild?.tagName==='P') paper.firstChild.id='empty';
    if(org) select(org,paper.querySelector('.name[data-id="'+CSS.escape(org.id)+'"]'));
    else history.replaceState(null,'',route());
    if(!reduce.matches&&!org) {
      const limit=paper.clientHeight;
      paper.firstElementChild?.animate([
        {transform:'translateX(-1.5vw) scaleX(.95)'},{transform:'none'}
      ],{duration:360,easing:'cubic-bezier(.16,1,.3,1)'});
      let i=0;
      for(const a of paper.querySelectorAll('.name')){
        if(a.offsetTop>limit+180 || i>=55) break;
        a.animate([{opacity:0},{opacity:1}],
          {duration:320,delay:i*9,fill:'backwards',easing:'cubic-bezier(.16,1,.3,1)'});
        i++;
      }
    }
  }
  for(const button of groups.children) button.onclick=()=>draw(button.dataset.key,selected);
  return {draw,clearSelection,first:()=>paper.querySelector('.name')?.click()};
}
