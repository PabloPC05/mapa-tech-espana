"""Secciones estudiantiles de agendas de facultad. El listado da pistas, la ficha acredita."""
from collections import defaultdict
from datetime import timedelta
import re
from urllib.parse import urlsplit
import charlas,descubrir,estilos,geografia,panorama,programas,rastreo,symposium

AUDIENCE=re.compile(r'(?:actividades|eventos|agenda|activitats|actos) (?:para |per a |para o )?(?:preuniversitari[oa]s|estudiantes|alumnado|estudiants|estudantes)',re.I)
SCHOOL=re.compile(r'\b(?:alumn[oa]s?|estudiantes|alumnado|estudiantado|estudiants|alumnat)\b',re.I)
EXCLUDE=re.compile(r'\b(?:profesionales|profesorado|egresados|empresas|docentes|público general|alumni|amigos)\b',re.I)
ROOM=re.compile(r'(?:complejo|edificio|pabellón|aulario|biblioteca|auditorio|centro) [\w .·-]{6,80}',re.I)
POSTAL=re.compile(r'\b(\d{5})\s*[-– ]\s*([^\d,@()]+)')


def sections(page,base):
    from student import plain
    result={}
    for a in page.select('a[href]'):
        if not AUDIENCE.fullmatch(plain(a)):continue
        url=descubrir.public_url(a['href'],base)
        if not url or estilos.host(url)!=estilos.host(base):continue
        p=urlsplit(url)
        if p.query or p.fragment or not re.search(r'/(?:categorias|categories|category|categoria)/[^/]+/?$',p.path):continue
        result[url]=dict(url=url,adapter='school_section',anchor=str(a),_listing=base)
    return list(result.values())[:2]


def blocks(box):
    from student import plain
    for node in box.select('[data-widget_type^="ucaddon_bloque_texto"]'):
        heading=node.find_previous(['h2','h3','h4'])
        if heading and box in heading.parents:yield estilos.norm(plain(heading)),node


def details(c,source,doc):
    from student import plain,each
    url,_,page=doc
    if url!=source['url'] or not any(AUDIENCE.fullmatch(plain(h)) for h in page.select('h1,h2')):
        raise ValueError('Sección de estudiantes sin acreditar')
    pending={}
    for a in page.select('article.elementor-post a[href]'):
        label=plain(a)
        if len(label)<6 or a.find_parent(['aside','nav','footer','header']):continue
        target=descubrir.public_url(a['href'],url)
        if not target or estilos.host(target)!=estilos.host(url) or target in (url,source['_listing']):continue
        p=urlsplit(target)
        if p.query or p.fragment or not p.path.startswith(urlsplit(source['_listing']).path.rstrip('/')+'/'):continue
        if not re.search('olimp[ií]ad|concurso|taller|hackat|conferencia',label,re.I) and not charlas.TALK.search(label):continue
        rank=-int(bool(charlas.AI.search(label)))-int(bool(charlas.TALK.search(label)))
        pending[target]=(rank,dict(id=url,url=target,adapter='school_detail',title=label,anchor=str(a)))
    collected=[]
    def parse(c,src,doc):
        record=read(c,src,doc)
        if record:collected.append(record)
    each(c,rastreo.batch(c,{url:pending},limit=8),parse,nested=True)
    save(c,source,collected)


def read(c,src,doc):
    from student import key,plain
    url,_,page=doc
    if src['url']!=url:raise ValueError('Cambio de destino')
    boxes=page.select('[data-elementor-type="single-post"]')
    if len(boxes)!=1:return
    box=boxes[0]
    headings=box.select('h1')
    if len(headings)!=1 or estilos.norm(plain(headings[0]))!=estilos.norm(src['title']):return
    title=plain(headings[0])
    ident=key('school_section',url)
    fields=list(blocks(box))
    audience=[plain(n) for h,n in fields if h in {'paraquien','destinatarios','aquienvadirigido','peraqui'}]
    if (len(audience)!=1 or not SCHOOL.search(audience[0]) or EXCLUDE.search(audience[0])
            or re.search(r'\bno (?:se )?(?:dirig|podr|admit)',audience[0],re.I)
            or symposium.EXCLUDE.search(title) or re.search(r'\b(cancelad[ao]|aplazad[ao]|suspendid[ao])\b',plain(box),re.I)):
        if c.execute("SELECT 1 FROM events WHERE id=? AND status='active'",(ident,)).fetchone():
            rastreo.review_status(c,url,None,ident=ident,reason='school_listing_changed')
        return
    widgets=box.select('[data-widget_type="text-editor.default"]')
    if len(widgets)<2:return
    date_label=plain(widgets[0])
    day=programas.day(date_label)
    if not day or not descubrir.today()<=day<=descubrir.today()+timedelta(days=400):return
    rooms=[t for t in widgets[1].stripped_strings if ROOM.fullmatch(t)]
    if len(rooms)!=1 or symposium.EXCLUDE.search(plain(widgets[1])):return
    room=rooms[0]
    # Un domicilio de contacto no es una sede. Debe identificar el mismo edificio
    # que la ficha nombra en el campo del evento, con municipio y CP compatibles.
    addresses=[]
    for h,node in fields:
        if h not in {'lugar','sede','contacto','ubicacion','lugaryfechadelaprueba'}:continue
        parts=list(node.stripped_strings)
        for i,line in enumerate(parts[:-1]):
            if line!=room:continue
            if match:=POSTAL.search(parts[i+1]):
                city=geografia.canonical_city(match[2].strip())
                if city and geografia.postal_matches(city,match[1]):
                    addresses.append((city,match[2].strip(),room+' '+parts[i+1]))
    return src,ident,title,room,day,date_label,audience[0],addresses


def save(c,source,records):
    """Compartir solo edificios idénticos y no ambiguos en el mismo listado y lectura."""
    from student import hold,save_event
    locations=defaultdict(dict)
    for src,_,_,room,_,_,_,addresses in records:
        for city,literal,proof in addresses:
            locations[room][city]=(src['url'],literal,proof)
    for src,ident,title,room,day,label,audience,_ in records:
        url=src['url']
        if len(locations[room])!=1:
            hold(c,'event',url,'venue_unresolved',dict(name=title,start=str(day),venue=room))
            continue
        city,(reference,literal,proof)=next(iter(locations[room].items()))
        place=dict(venue=room,source=url)
        category='Competiciones' if re.search(r'\bolimp[ií]ada\b',title,re.I) else panorama.category(title)
        item=dict(name=title,type=category,city=city,place=place,start=str(day),url=url)
        evidence=dict(name=(title,title),start=(str(day),label),place=(place,room),eligibility=('audience',audience))
        extra=[((reference,proof,None),'city',city,literal),
               ((source['url'],src['anchor'],'article a[href]'),'listing',url,src['anchor']),
               ((source['_listing'],source['anchor'],'a[href]'),'section',source['url'],source['anchor'])]
        if save_event(c,ident,item,None,(url,' '.join([title,label,room,audience]),None),evidence,
                      reschedule=True,extra_proofs=extra):
            c.execute("DELETE FROM review_queue WHERE source=? AND reason='venue_unresolved'",(url,))
