"""Escuelas del centro y sur con fichas que no son bloques genéricos."""
from collections import Counter
import re
from urllib.parse import urlsplit

import ciudades
import directorio as dr
import redes_estudiantiles
import estilos
import student
from registros_cs import INVALID
from student import plain

# En estas escuelas las delegaciones de Teleco ya llegan por CEET.
CENTRES = re.compile(r'informática|industriales|arquitectura|ciencias del mar|'
                     r'economía|económicas|empresariales|física|química|'
                     r'ingeniería de caminos|ingeniería de edificación|^facultad de ciencias$',re.I)
SKIP = re.compile(r'\b(?:IEEE|EUROAVIA|GDG|rugby|tuna|teatro|deportivo|alumni|'
                  r'deporte|egresados|inactiv[ao]|extint[ao]|patrocinadores)\b|antiguos alumnos',re.I)


def instagram(a,base):
    url=dr.target(a,base)
    if not url or dr.kind(url)!='instagram':return False
    label=plain(a).lower()
    return label in ('','instagram','@'+urlsplit(url).path.strip('/').lower(),
                     url.lower(),url.lower().split('://')[1].removeprefix('www.'))


def delegations(src,root,header):
    # La cabecera es el nombre del centro, la condición de delegación la da el índice.
    granada=src['campusIndex']=='granada'
    for title in root.select('.paragraph--type--pregunta > button' if granada else 'h2'):
        if title.find_previous('h1') is not header:continue
        centre=plain(title)
        if not re.match(r'^(?:facultad|escuela|e\.t\.s\.)',centre,re.I) or re.search('telecomunicaci',centre,re.I):continue
        links=[]
        if granada:
            for field in title.parent.select('.field--name-field-respuesta li'):
                if not field.strong or not (a:=field.find('a',href=True)):continue
                key=plain(field.strong).upper()
                if key=='INSTAGRAM' and instagram(a,src['url']):links.append(a)
                url=dr.target(a,src['url'])
                if key=='WEB' and url and dr.kind(url)=='website' and dr.web_field(a,plain(a),centre,url,False):
                    links.append(a)
        else:
            for panel in title.find_all_next(role='tabpanel'):
                if panel.find_previous('h2') is not title:break
                tab=root.find(id=panel.get('aria-labelledby',''))
                if not tab or plain(tab)!='REDES SOCIALES' or tab.find_previous('h2') is not title:continue
                links.extend(a for a in panel.select('a[href]') if instagram(a,src['url']))
        if links:yield 'Delegación de Estudiantes · '+centre,centre,links


def details(src,root,header):
    # El consejo de Alcalá repite la cuadrícula por campus. En Sevilla el enlace
    # visible es una ruta, el nombre se encuentra junto a ella en la tarjeta.
    if src['campusIndex']=='alcala':
        for a in root.select('.listadodelegaciones .main-ul article a[href^="/quienes-somos/delegacion/"]'):
            if not a.h3 or a.find_previous('h2') is not header:continue
            name=plain(a.h3)
            if name.startswith('Delegación de ') and CENTRES.search(name) and not SKIP.search(name):yield name,a
    else:
        for card in root.select('.bloque-degradado-negro-contenido'):
            title=card.select_one('.field-name-field-titulo')
            a=card.select_one('.field-name-field-enlace a[href^="/estudiantes/asociaciones/"]')
            if title and a and title.find_previous('h1') is header and not SKIP.search(plain(title)):
                yield plain(title),a


def detail_links(src,name,doc):
    base,_,soup=doc
    main=soup.main
    if not main:return
    if src['campusIndex']=='alcala':
        title=dr.heading(main,name)
        if not title:return
        for label in main.select('h5'):
            if label.find_previous('h2') is not title or plain(label)!='Redes sociales':continue
            links=label.find_next_sibling()
            if links and links.name=='ul':
                yield [a for a in links.select('a[href]') if instagram(a,base)]
        return
    if not main.h1:return
    title=plain(main.h1).casefold()
    if title!=name.casefold() and not title.startswith(name.casefold()+' - '):return
    if not re.search(r'\b(?:alumnos|estudiantes)\b',plain(main),re.I):return
    links=[]
    for p in main.select('p'):
        a=p.find('a',href=True)
        if not a or not (url:=dr.target(a,base)):continue
        if re.match(r'^(?:página )?web(?: local)?\s*:',plain(p),re.I) and dr.web_field(a,plain(a),name,url,False):
            links.append(a)
        for profile in p.select('a[href]'):
            if 'instagram' in plain(p).lower() and instagram(profile,base):links.append(profile)
    yield links


def complutense(src,root,header,faculties):
    # Título, descripción y lista de contacto son hermanos. La UCM publica
    # también enlaces erróneos repetidos en dos clubes distintos.
    occurrences=Counter(dr.canonical(u) for a in root.select('ul a[href]') if (u:=dr.target(a,src['url'])))
    acronyms=set()
    for title in root.select('h5 > strong, p > strong'):
        centre=title.find_previous('h3')
        if not centre or centre.find_previous('h2') is not header:continue
        name=plain(title)
        desc=title.parent.find_next_sibling()
        if (not desc or len(title.parent.find_all('strong'))!=1 or not name
                or name.startswith('No figuran') or dr.excluded(title)
                or re.search(r'\b(?:inactiv[ao]|sin actividad|disuelta)\b',plain(desc),re.I)):continue
        contacts=desc if desc.name=='ul' else desc.find_next_sibling() if desc.select_one('.fa-info') else None
        if not contacts or contacts.name!='ul' or not plain(contacts) or 'actualización' in plain(contacts):continue
        faculties.setdefault(estilos.norm(name),set()).add(plain(centre))
        # Puede figurar en varias facultades con una ampliación de las siglas.
        short=re.match(r'^([A-Z]{4,}) \(',name)
        if short:
            if short[1] in acronyms:continue
            acronyms.add(short[1])
        yield name,name,[a for a in contacts.select('a[href]') if (instagram(a,src['url']) or
                         (plain(a)=='Web' and a['href'].startswith(('http://','https://'))
                          and not re.search(r'/author/|jornada-|congreso',a['href'],re.I)))
                         and (u:=dr.target(a,src['url'])) and occurrences[dr.canonical(u)]==1]


def cartagena(src,root,header):
    # Completar el índice de logos sin dar otra vez de alta sus fichas.
    known=dict(dr.web_blocks(src,root,header))
    directory=header.find_previous('h1')
    for card in root.select('.ficha'):
        title=card.select_one('.ficha-titulo')
        image=card.select_one('.ficha-img[alt]')
        section=card.find_previous('h2')
        if not title or not image or not section or section.find_previous('h1') is not directory:continue
        name=plain(title)
        if name in known or image['alt'].strip()!=name:continue
        category=plain(section).upper()
        # La página mezcla servicios universitarios, competiciones y asociaciones.
        # Una actividad abierta a estudiantes no demuestra quién la organiza.
        text=plain(card)
        if re.search(r'\b(?:inactiv[ao]|sin actividad|competición regional)\b',text,re.I):continue
        led=re.search(r'(?:asociación|agrupación) (?:estudiantil|de estudiantes)|'
                      r'(?:formad[ao]|gestionad[ao]|impulsad[ao]) por (?:grupos de |una red de )?(?:estudiantes|alumnos)',text,re.I)
        if (category!='MOTOR UPCT' and re.search(
                r'(?:estudiantes|alumnos)(?:,| y) (?:profesores|personal|miembros de la comunidad)',text,re.I)):continue
        if not led and re.search('concurso nacional',text,re.I):continue
        if category in ('ASOCIACIONES CULTURALES','ASOCIACIONES RECREATIVAS',
                        'ASOCIACIONES DEPORTIVAS','ASOCIACIONES DE ESTUDIANTES EXTRANJEROS'):
            if led or category=='ASOCIACIONES DE ESTUDIANTES EXTRANJEROS':
                yield name,name,[a for a in card.select('a[href]') if instagram(a,src['url'])]
            continue
        if category not in ('ASOCIACIONES EDUCATIVAS','ASOCIACIONES EMPRESA',
                'ASOCIACIONES TECNOLÓGICAS','EQUIPOS UPCT','MOTOR UPCT'):continue
        if not re.search(r'\b(?:estudiantil|estudiantes|alumnos|equipo universitario|equipo de competición)\b',plain(card),re.I):continue
        links=[]
        for a in card.select('a[href]'):
            url=dr.target(a,src['url'])
            if not url:continue
            if instagram(a,src['url']):
                account=estilos.norm(urlsplit(url).path)
                if any(estilos.norm(token) in account for token in re.findall(r'\w{4,}',name)
                       if token.upper()!='UPCT'):links.append(a)
            elif category in ('MOTOR UPCT','EQUIPOS UPCT') and dr.web_field(a,plain(a),name,url,False):
                links.append(a)
        if led or links or (category in ('MOTOR UPCT','EQUIPOS UPCT') and re.search('cohetes|solar',name,re.I)):
            yield name,name,links


def cards(src,root,header,teams=None,faculties=None):
    layout=src['campusIndex']
    if layout=='complutense':
        yield from complutense(src,root,header,faculties if faculties is not None else {})
    elif layout=='cartagena':
        yield from cartagena(src,root,header)
    elif layout in ('granada','palmas'):
        yield from delegations(src,root,header)
    elif layout=='eps':
        listing=header.find_next_sibling()
        if not listing:return
        for item in listing.select('li > p'):
            # Solo buzones funcionales de asociaciones, nunca personas como canales.
            if not item.select_one('a[href^="mailto:"][href*=".asociacion"][href$="@uam.es"]'):continue
            name,sep,_=plain(item).partition(':')
            if sep:yield name,name,[]
    elif layout=='laguna':
        for title in root.select('.stk-block-content h3'):
            if title.find_previous('h2') is not header or not plain(title).startswith('Delegación de Estudiantes de '):continue
            contact=title.find_next('a',href=re.compile(r'^mailto:del\w+@ull\.(?:edu\.)?es$'))
            if contact and contact.find_previous('h3') is title:yield plain(title),plain(title),[]
    elif layout=='cadiz':
        for panel in root.select('#accordion .panel'):
            title=panel.select_one('h3.panel-title')
            if not title or title.find_previous('h2') is not header:continue
            name=plain(title)
            if re.search('fórmula gades|uca indev|leem cádiz',name,re.I):continue
            links=[a for a in panel.select('.row a[href]') if instagram(a,src['url'])]
            if links:yield name,name,links
    elif layout=='malaga':
        for card in root.select('.card-contacto-interna'):
            if not card.h4 or card.find_previous('h2') is not header:continue
            links=[a for a in card.select('a[href]') if instagram(a,src['url'])]
            if links:yield plain(card.h4),plain(card.h4),links
    elif layout=='sociedades':
        section=header.find_parent('section')
        if not section or not dr.heading(root,'Sociedades y Clubes'):return
        for a in root.select('section a[href^="/vida-universitaria-sociedades-de-alumnos/"]'):
            # Las demás áreas también tienen fichas propias, en la misma cuadrícula.
            if a.find_parent('section') is not section and (
                    a.get('data-gtm-module')!='grid-direct-access-group' or a.get('title','').casefold()!=plain(a).casefold()
                    or a.find_previous('h1') is not header.find_previous('h1')):continue
            if a.p and plain(a.p)==plain(a):yield plain(a),plain(a),[]
    elif layout=='steam':
        section=header.find_parent(class_='vertical-tabs')
        if not section:return
        for tab in section.select('.tab-pane-vertical[role=tabpanel]'):
            title=tab.select_one('.mobile_tab_pane_collaps')
            if not title or not re.search(r'\b(?:club|equipo)\b',plain(tab),re.I):continue
            if re.search('actividad docente|voluntariado social',plain(tab),re.I):continue
            if not re.search(r'\b(?:estudiantes|alumnos)\b',plain(tab),re.I):continue
            if teams is not None:teams[plain(title)]=redes_estudiantiles.team_domain(tab)
            links=[a for a in tab.select('.asessor__rrss-link[href]') if instagram(a,src['url'])]
            yield plain(title),plain(title),links
    elif layout=='navales':
        for card in root.select('.flex-container_asociacionesAlumnos .flex-item'):
            if not card.h3 or card.find_previous('h2') is not header:continue
            a=card.select_one('.enlace a[href]')
            if not a or plain(a)!='Más información' or not re.search('informática|modelismo|3D',plain(card.h3),re.I):continue
            yield plain(card.h3)+' · ETSIN',plain(card.h3),[a]
    elif layout=='teleco':
        for title in header.find_all_next('h2'):
            if title.find_previous('h1') is not header:break
            a=title.find_next('a',href=True)
            if a and a.find_previous('h2') is title and plain(a)=='Acceso a la web':
                yield plain(title),plain(title),[a]
    elif layout=='olavide':
        for box in root.select('.textoBloqueContenido'):
            if box.find_previous('h2') is not header:continue
            active=False
            for line in box.select('p'):
                if not line.strong:continue
                name=plain(line.strong)
                if name.startswith('ASOCIACIONES UNIVERSITARIAS'):
                    active=name.endswith(' - ACTIVAS')
                    continue
                if not active or not name.startswith('Asociación '):continue
                links=[]
                for field in line.find_next_siblings('p'):
                    if field.strong:break
                    if plain(field).startswith('Instagram:') and field.a and field.a.get('href') and instagram(field.a,src['url']):
                        links.append(field.a)
                yield name,name,links
    elif layout=='uax':
        if 'clubes de estudiantes UAX' not in plain(root):return
        for line in root.select('p'):
            if line.find_previous('h2') is not header or not line.strong or not line.br:continue
            if not line.select_one('a[href^="mailto:"][href$="@myuax.com"], a[href="mailto:formulastudent@uax.es"]'):continue
            name=plain(line.strong)
            if re.search('aeroespacial|formula student|videojuegos|ciberseguridad|emprendimiento|finanzas',name,re.I):
                yield name,name,[]
    elif layout=='named':
        if src.get('listSelector'):
            for item in root.select(src['listSelector']):
                if item.find_previous(header.name) is not header or dr.excluded(item):continue
                name=re.split(r'\s+–\s+|\s+correo\b',plain(item),maxsplit=1)[0].strip()
                if name!=src['label'] and not re.search(r'@|\d{3}|://',name):
                    yield name,name,[]
        for a in root.select(src['selector']):
            if a.find_previous(header.name) is not header or plain(a)!=src['label']:continue
            if a.find_parent(['aside','footer','header','nav']) or a.find_parent(hidden=True):continue
            # Una relación de representantes identifica la delegación, no es su web.
            if src.get('roster'):
                if a['href']==src['roster']:yield plain(a),plain(a),[]
            elif dr.target(a,src['url']):yield plain(a),plain(a),[a]


def conflict(c,ident,uid,name,site):
    # No publicar una segunda ficha ni fusionar por siglas ambiguas.
    def acronyms(label):
        return set(re.findall(r'(?:^|\()([A-Z][A-Z0-9]{2,})(?:\)|$| \()',label))
    short=acronyms(name)
    for old,web in c.execute('SELECT name,website FROM organizations WHERE university_id=? AND id!=?',
                             (uid,ident)):
        if site and web and dr.canonical(site)==dr.canonical(web):return True
        if short & acronyms(old):return True
    return False


def ingest(c,src,doc,header):
    base,_,soup=doc
    # La UFV cierra main antes de las secciones de sociedades.
    root=soup if src['campusIndex']=='sociedades' else soup.main or soup
    header=header or dr.heading(root,src['scope'])
    if not header or dr.canonical(base)!=dr.canonical(src['url']):raise ValueError('Ámbito de escuela ausente')
    scope=header
    if src['campusIndex']=='cartagena':
        scope=dr.heading(root,'Asociaciones Universitarias')
        if not scope or header.find_previous('h1') is not scope:raise ValueError('Índice UPCT sin ámbito')
    groups=[]
    teams={}
    faculties={}
    if src['campusIndex'] in ('sevilla','alcala'):
        targets=dict(details(src,root,header))
        if len(targets)>16:raise ValueError('Demasiadas fichas de escuela')
        for name,a in targets.items():
            url=dr.target(a,base)
            if not url or estilos.host(url)!=estilos.host(base):continue
            try:detail=student.document(url)
            except Exception:
                student.hold(c,'organization',url,'channel_unavailable',{'name':name})
                continue
            if dr.canonical(detail[0])!=dr.canonical(url):continue
            for links in detail_links(src,name,detail):
                groups.append((name,name,links,detail[0],a))
    else:
        groups=[(name,quote,links,base,None) for name,quote,links in cards(src,root,header,teams,faculties)]

    def channels(links,url):
        for a in links:
            link=dr.target(a,url)
            if link and dr.kind(link) in ('website','instagram','github'):yield link,a

    frequency=Counter(dr.canonical(link) for _,_,links,url,_ in groups for link,_ in channels(links,url))
    sites=[]
    ids=set()
    uni=src['university']
    uid=student.university(c,uni)
    for name,quote,links,url,detail in groups:
        if not 2<=len(name)<=170 or '://' in name:continue
        if src.get('allSubjects'):
            if INVALID.search(name):continue
        elif SKIP.search(name) or (dr.OFFTOPIC.search(name) and not dr.TECHNICAL.search(name)):continue
        usable=[(u,a) for u,a in channels(links,url) if frequency[dr.canonical(u)]==1]
        site=next((u for u,_ in usable if dr.kind(u)=='website'),None)
        location=src.get('city')
        if src['campusIndex']=='granada':
            location=next((x for x in ('Melilla','Ceuta') if x.upper() in quote),None)
        ident=dr.identity(c,name,uid,student.town(c,location),site,student.key(src['kind'],uni,estilos.norm(name)),team_domain=teams.get(name))
        if conflict(c,ident,uid,name,site):continue
        # No guardar la relación de teléfonos y correos del registro.
        evidence=(base,quote,None) if src.get('allSubjects') else doc
        if quote not in doc[1] or plain(scope) not in doc[1]:raise ValueError('Registro sin cita')
        student.organization(c,evidence,name,src['kind'],quote,uni,location,ident=ident)
        redes_estudiantiles.prove_domain(c,ident,base,teams.get(name))
        if labels:=faculties.get(estilos.norm(name)):
            for label in sorted(labels):
                student.proof(c,'organization',ident,(base,label,None),'faculty',label,label)
            ciudades.faculties(c,ident,base,uni,labels)
        ids.add(ident)
        source=(base,plain(scope),None) if src.get('allSubjects') else doc
        student.proof(c,'organization',ident,source,'scope',plain(scope),plain(scope))
        if detail:student.proof(c,'organization',ident,(base,str(detail),'a[href]'),'detail',url,str(detail))
        if c.execute('SELECT status FROM organizations WHERE id=?',(ident,)).fetchone()[0]!='active':continue
        for link,a in usable:
            if dr.kind(link)=='website':sites.append((ident,link,name,a,url))
            else:dr.attest(c,ident,link,url,a)
    if not ids:raise ValueError('Escuela sin colectivos reconocibles')
    dr.enrich(c,doc,[],'campus',official=sites)
    if src['campusIndex']=='named' and len(ids)==1 and sites and not c.execute(
            "SELECT website FROM organizations WHERE id=? AND website IS NOT NULL",(sites[0][0],)).fetchone():
        raise ValueError('Club individual sin web comprobable')
    return len(ids)
