"""Directorios oficiales de colectivos estudiantiles y enlaces de primera mano."""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin, urlsplit
import re

import estilos
import student

HEAD = re.compile('^h[1-6]$')
EXCLUDE = re.compile(
    r'departament|patrocin|sponsor|colaborador|col·laborador|partner|servici|serveis|'
    r'\b(?:ayuda|mapa del sitio|estudios|transparencia|actualidad|informaci[oó]n|destacados|docencia|institucional|administraci[oó]n)\b|'
    r'alumni|antiguos? (?:alumnos?|estudiantes?)|egresad|ex[ _-]?alumn|personal docente|'
    r'\b(?:men[uú]|navegaci[oó]n|inicio|contacto|noticias|agenda|biblioteca|secretar[ií]a|'
    r'profe[s]+or(?:ado)?|directorio|facultades|escuelas|centros|recursos|tr[aá]mites|'
    r'empresa[s]?|enlaces|acceso|formaci[oó]n|oficina|prensa|becas|investigaci[oó]n)\b|'
    r'^(?:facultad|escuela|universidad|universitat|instituto|grado|m[aá]ster|unidad)\b', re.I)
TECHNICAL = re.compile(r'inform[aáà]t|engin|ingenier|tecnol|programaci|rob[oó]t|software|ciberseg|emprend',re.I)
# Los directorios generales mezclan ocio, política y ramas ajenas. Queda la
# técnica, la empresa y la representación general o de escuelas técnicas.
OFFTOPIC = re.compile(
    r'casteller|sindica|esquerres|alternativa universitaria|alianza universitaria|magna universitaria|joves estudiants|'
    r'gastronom|c[oó]mic|fotogr[aá]f|\bMUN\b|\bGBU\b|\bAAUP\b|\bADINU\b|\bESN\b|erasmus|movilidad|debat|neurodivers|legal|'
    r'medicina|enfermer|infermer|farmac|psicol|sociosanit|ciències de (?:la )?salut|derecho|\bdret\b|'
    r'mestres|educació social|filosof|bellas artes|sociales|jur[ií]dic|geolan|euskalnatura|biotecn|life science|\bESG\b',re.I)
SKIP = re.compile(r'menu|nav(?:igation)?\b|breadcrumb|sidebar|patrocin|sponsor|partner|'
                  r'colaborador|servic|departament|share|compartir|author|speaker|personal|staff|ponentes|miembros',re.I)
PROFILES = {'instagram.com':'instagram','github.com':'github','meetup.com':'meetup',
            'luma.com':'luma','lu.ma':'luma','eventbrite.es':'eventbrite','eventbrite.com':'eventbrite'}
OTHER = re.compile(r'(?:^|\.)(?:facebook|twitter|x|youtube|linkedin|tiktok|twitch|pinterest|'
                   r'discord|whatsapp|threads|telegram|google|bsky|linktr|forms|goo|youtu|t)\.[a-z]+$')
CALENDAR = re.compile(r'^(?:(?:nuestro[s]?|pr[oó]ximos?) )?(?:eventos?|actividades|agenda|'
                      r'calendario(?: de eventos)?|eventos propios|calendar|events|activitats|esdeveniments|talleres|asambleas|congresos|jornadas de formaci[oó]n)$',re.I)
WEB = re.compile(r'^(?:(?:p[aá]gina|sitio|nuestra|visita(?:r)?(?: la)?|acceso a la) )?web(?:site)?(?: oficial)?$',re.I)


def kind(url):
    domain=estilos.host(url).removeprefix('www.')
    path=urlsplit(url).path.strip('/')
    # Un perfil federado no es una portada propia. social.profiles acredita
    # los enlaces de identidad únicamente en instancias revisadas.
    if path.startswith('@') and domain not in PROFILES:return None
    if domain in PROFILES:
        platform=PROFILES[domain]
        pattern={'github':r'[\w-]+','instagram':r'[\w.-]+','meetup':r'(?:[a-z]{2}(?:-[A-Z]{2})?/)?[\w-]+',
                 'luma':r'@?[\w.-]+','eventbrite':r'o/[\w-]+'}[platform]
        if re.fullmatch(pattern,path) and path.lower() not in {
                'share','sharing','intent','login','explore','events','p','reels','stories','search','signup','create'}:
            return platform
        return None
    if path.lower().endswith('.ics'):return 'ical'
    if (OTHER.search(domain) and domain!='sites.google.com') or re.search(
            r'(?:^|/)(?:share|sharer|intent|login|author|user|users|profile|people|personal|equipo)(?:/|$)|'
            r'\.(?:png|jpg|svg|pdf|zip|docx?)$',path,re.I):
        return None
    return 'website'


def canonical(url):
    parts=urlsplit(url)
    domain=estilos.host(url).removeprefix('www.')
    query='' if domain in ('instagram.com','github.com') else parts.query
    return (domain,parts.path.rstrip('/'),query)


def identity(c,name,uid,city,site,default,*,team_domain=None):
    """Una web exacta puede unir dos grafías, nunca un dominio compartido."""
    existing=c.execute('SELECT municipality_id FROM organizations WHERE id=?',(default,)).fetchone()
    if existing:
        if not (city and existing[0] and existing[0]!=city):return default
        default=student.key(default,city)
    import redes
    def branch(label):
        if not label.startswith('IEEE · '):return
        campus=label.removeprefix('IEEE · ')
        if '. ' not in campus:return estilos.norm(redes.institution(campus))
    unit=branch(name)
    matches=[]
    acronym=re.search(r'\(([A-Z]{4,})\)$',name)
    site_label=canonical(site)[0].split('.')[0] if site else ''
    for row in c.execute('''SELECT o.id,o.name,o.website,o.university_id,o.municipality_id,m.name city
                           FROM organizations o LEFT JOIN municipalities m ON m.id=o.municipality_id'''):
        if uid and row['university_id'] and uid!=row['university_id']:continue
        if city and row['municipality_id'] and city!=row['municipality_id']:continue
        same=estilos.norm(name)==estilos.norm(row['name']) or (unit and unit==branch(row['name']))
        shared=site and row['website'] and canonical(site)==canonical(row['website'])
        # Evitar fusiones por el portal de la universidad o una federación.
        alias=estilos.norm(name.replace('@','at'))==estilos.norm(row['name'].replace('@','at'))
        # Sigla explícita en la misma universidad, sola o con el municipio ya acreditado.
        expanded=re.fullmatch(r'([A-Z]{4,}) \([^)]+\)',row['name'])
        short=acronym and acronym[1]==row['name']==site_label.upper()
        local=expanded and row['city'] and name.casefold()==(expanded[1]+' '+row['city']).casefold()
        if (uid and uid==row['university_id'] and (same or short or local)) or (shared and (same or alias)):
            matches.append(row['id'])
    if uid and not matches:
        # La red pudo llegar antes que el directorio universitario.
        import redes_estudiantiles
        matches=redes_estudiantiles.from_network(c,uid,name,city,site,team_domain)
        if not matches:
            import censos
            matches=censos.from_census(c,uid,name,city)
    return matches[0] if len(matches)==1 else default


def heading(root,scope):
    """Solo varía la calificación estudiantil de un índice de colectivos."""
    def label(value):
        return ' '.join(value.lower().split()).rstrip(' :.')
    def equivalent(value):
        return re.sub(r'^(asociaciones|clubes|colectivos|grupos) (?:estudiantiles|de (?:alumnos|estudiantes)|del alumnado)$',
                      r'\1',label(value))
    heads=[h for h in root.find_all(HEAD) if not h.find_parent(['nav','aside','footer'])
           and not h.find(['nav','aside','footer']) and not h.has_attr('hidden') and equivalent(student.plain(h))==equivalent(scope)]
    exact=[h for h in heads if label(student.plain(h))==label(scope)]
    if exact:return exact[0] if len(exact)==1 else None
    if len(heads)==1 and label(student.plain(heads[0])) not in ('clubes','colectivos','grupos'):
        return heads[0]


def excluded(node,stop=None):
    while node and node is not stop and node.name not in ('main','body','html'):
        if node.name in ('nav','aside','footer','header','form','script','template'):return True
        attrs=' '.join([node.get('id',''),node.get('role',''),*node.get('class',[])])
        if SKIP.search(attrs.replace('has-breadcrumb','').replace('no-sidebar','')) or node.has_attr('hidden'):return True
        node=node.parent
    return False


def web_field(node,label,name,url,require_field):
    """Una URL visible debe coincidir con el destino del enlace."""
    named=re.fullmatch(r'(?:página )?web (?:de )?(.+)',label,re.I)
    if named:return len(estilos.norm(named[1]))>=3 and estilos.norm(named[1]) in estilos.norm(name)
    visible=label.split('://')[-1].split('/')[0].removeprefix('www.')
    if visible!=estilos.host(url).removeprefix('www.'):return False
    if not require_field:return True
    prefix=student.plain(node.parent).partition(label)[0]
    if re.search(r'(?:^|\s- )(?:(?:sitio|página) )?web(?: de la asociación)?\s*:\s*$',prefix,re.I):return True
    # Campo tras un salto de línea, a veces con un span alrededor del enlace.
    paragraph=node.find_parent('p')
    previous=node.find_previous(string=True)
    return bool(paragraph and previous and previous.find_parent('p') is paragraph and
                re.fullmatch(r'\s*(?:sitio |página )?web\s*:\s*',previous,re.I))


def web_blocks(src,root,header):
    """Índices con web explícita. Los campos de contacto nunca son nombres de grupo."""
    layout=src['webIndex']
    if layout not in ('headings','cells','panels','logos','list'):raise ValueError('Formato de índice desconocido')
    title=header.find_previous('title')
    if layout=='list' and not (title and re.match(r'Estudiantes\b',student.plain(title))):
        raise ValueError('Listado sin ámbito estudiantil')
    if tab:=src.get('tab'):
        # La pestaña debe tener su propia etiqueta visible y estar dentro del índice.
        anchor=next((a for a in header.find_all_next('a',href=True)
                     if a['href'].startswith('#') and student.plain(a)==tab),None)
        if (not anchor or not any(p is root for p in anchor.parents) or excluded(anchor)
                or anchor.find_previous(header.name) is not header):
            raise ValueError('Pestaña de directorio ausente')
        root=anchor.find_parent(id=anchor['href'][1:])
        if not root:raise ValueError('Pestaña sin contenido')
        header=anchor
    rows={}
    # Si el título y el contenido comparten una cuadrícula con barra lateral,
    # limitar el filtro de navegación a la columna que contiene el título.
    column=next((p for p in header.parents if p is not root and p.parent and
                 any('grid--' in cls for cls in p.parent.get('class',[]))),None)
    if column and any(p is root for p in column.parents):root=column
    level=name=card=None
    for node in header.find_all_next(['h1','h2','h3','h4','h5','h6','a','img']):
        if not any(p is root for p in node.parents):break
        if HEAD.fullmatch(node.name):
            if header.name!='a' and node.name<=header.name:break
            if layout=='headings':
                level=level or node.name
                if node.name<level:break
                if node.name==level:
                    name=None if node.has_attr('hidden') or excluded(node.parent,root) else student.plain(node)
                elif student.plain(node).lower()!='contacto':name=None
            continue
        if excluded(node,root):continue
        if layout=='logos' and node.name=='img':
            # El alt corrobora el título visible, nunca lo sustituye.
            name=node.get('alt','').strip()
            card=node.find_parent(['article','li','div'])
            while card and card is not root and not card.find('a',href=True):card=card.parent
            if (not card or card is root or len(card.select('img[alt]'))!=1
                    or next(card.stripped_strings,'')!=name):
                name=None
            continue
        if node.name!='a' or not node.get('href'):continue
        label=student.plain(node)
        url=target(node,src['url'])
        if not url or kind(url)!='website' or estilos.host(url)==estilos.host(src['url']):continue
        if layout=='list':
            item=node.find_parent('li')
            if not item or not item.find('br') or not isinstance(item.contents[0],str):continue
            line=item.contents[0].strip()
            if not re.search(r'\basociación\b|equipo de formula student',line,re.I) or EXCLUDE.search(line):continue
            name=line.split(':')[0]
        elif layout=='cells':
            cell=node.find_parent('td')
            if not cell or not label or student.plain(cell)!=label:continue
            if len(cell.parent.find_all('td',recursive=False,limit=2))<2:continue
            name=label
        elif layout=='logos':
            if not name or not any(p is card for p in node.parents) or student.plain(node.parent)!=label:continue
        elif layout=='panels':
            panel=node.find_parent(role='tabpanel',id=True)
            if not panel:continue
            title=panel.find_previous('a',attrs={'aria-controls':panel['id']},href='#'+panel['id'])
            if not title or excluded(title,root) or title.find_previous(HEAD) is not header:continue
            name=student.plain(title)
        if (not name or not 2<=len(name)<=170 or EXCLUDE.search(name) or WEB.fullmatch(name)
                or re.search(r'://|^@|\bextern[ao]s?\b',name,re.I)):continue
        if layout!='cells' and not web_field(node,label,name,url,layout in ('headings','panels')):continue
        if name in rows:raise ValueError('Varias webs para la misma asociación')
        rows[name]=node
    # Los índices mixtos comprueban el tamaño tras sumar las fichas sin web.
    if len(rows)<2 and not (src.get('registry') or src.get('campusIndex')=='cartagena'):
        raise ValueError('Sin bloques repetidos de organizaciones con web')
    return rows.items()


def blocks(src,soup,header=None):
    """Acotar la sección y agrupar por contenedor y tipo de título repetido."""
    root=soup.find('main') or soup
    header=header or heading(root,src['scope'])
    if not header:raise ValueError('Ámbito de directorio ausente')
    if src.get('webIndex'):return web_blocks(src,root,header)
    groups=defaultdict(list)
    skip=None
    accordion=src.get('layout')=='accordion'
    tags=['h1','h2','h3','h4','h5','h6']+(['button','div'] if accordion else ['li','dd','tr'])
    for node in header.find_all_next(tags):
        if root.name=='main' and node.find_parent('main') is not root:break
        if accordion and not HEAD.fullmatch(node.name) and not (
                node.has_attr('aria-expanded') and (node.name=='button' or node.get('role')=='button')):continue
        if excluded(node):continue
        if HEAD.fullmatch(node.name):
            if node.name<=header.name:break
            if skip and node.name<=skip:skip=None
            if EXCLUDE.search(student.plain(node)):skip=node.name
            if accordion:continue
        if skip:continue
        if accordion or HEAD.fullmatch(node.name):
            block=node.parent
            while block and block is not root and not block.find('a',href=True):
                block=block.parent
            if not block or block is root:continue
            # El contenido desplegable debe estar en el HTML y pertenecer a un único botón.
            titles=block.find_all(attrs={'aria-expanded':True},limit=2) if accordion else block.find_all(HEAD,limit=2)
            if len(titles)!=1:continue
            title=node
        else:
            if node.find(HEAD) or node.find(['li','dd','tr']):continue
            block=node
            title=node.find(['strong','b','th'])
            if not title and node.name=='tr':
                title=next((td for td in node.find_all('td') if student.plain(td)),None)
                if title and title.find('a'):title=title.find('a')
            if not title:title=node.find('a')
            if not title:continue
        name=student.plain(title)
        if (not 2<=len(name)<=170 or EXCLUDE.search(name) or WEB.fullmatch(name) or '://' in name
            or name.lower() in ('instagram','github','twitter','facebook','linkedin','ver más','más información','ficha')):continue
        # Un índice mixto de asociaciones puede incluir alumni y entidades externas.
        if 'asociaciones' in (estilos.norm(src['scope']),estilos.norm(student.plain(header))) and not re.search(
                r'ser estudiante|asociaci[oó]n (?:internacional )?de estudiantes|delegaci[oó]n de estudiantes|'
                r'club de (?:rob[oó]tica|programaci[oó]n)|equipo estudiantil|student branch',
                student.plain(block),re.I):continue
        # Las filas con solo correo también acreditan la estructura de la tabla.
        # En web_only la organización solo se da de alta si hay un enlace web.
        prefixes=('http://','https://','/','./')
        if src.get('web_only') and node.name=='tr':prefixes+=('mailto:',)
        if not any(a['href'].startswith(prefixes) for a in block.select('a[href]')):continue
        # Buscar hermanos, incluso si hay envolturas entre el título y la lista.
        container=block
        while container is not root:
            parent=container.parent
            if not parent:break
            siblings=parent.find_all(container.name,recursive=False,limit=2)
            if len(siblings)==2 and (not src.get('web_only') or not HEAD.fullmatch(node.name) or
                    any(s is not container and s.find(node.name) for s in siblings)):
                groups[id(parent),container.name,node.name].append((name,block))
                break
            container=parent
    rows={name:block for group in groups.values() if len(group)>=2 for name,block in group}
    if len(rows)<2:raise ValueError('Sin bloques repetidos de organizaciones')
    return rows.items()


def target(a,base):
    raw=a['href'].strip()
    if not raw or raw.startswith('#') or re.search(r'[\s\\]',raw):return
    try:
        url=urljoin(base,raw).split('#')[0]
        if url.startswith('http://'):url='https://'+url[7:]
        if canonical(url)==canonical(base) or not kind(url):return
        if re.search(r'(?:^|&)(?:share|url|redirect|redirect_uri)=',urlsplit(url).query,re.I):return
        return url
    except ValueError:return


def backed(doc,links):
    """Comprobar también las semillas y capítulos con enlaces configurados."""
    base,_,soup=doc
    if not links:return {}
    anchors={}
    if soup:
        for a in soup.select('a[href]'):
            url=target(a,base)
            if url in links and not a['href'].startswith('http:'):anchors[url]=a
    return {link:anchors.get(link) for link in links if link in anchors or link.rstrip('/')==base.rstrip('/')}


def linked(block,base,name,mode):
    """En una ficha exigir campo web o contacto. En la web solo su agenda y perfiles."""
    if mode=='card' and block.name=='a':
        url=target(block,base)
        if url and kind(url)=='website':yield 'website',url,block
        return
    domain=estilos.host(base).removeprefix('www.')
    for a in block.select('a[href],link[rel~=alternate][href]'):
        if excluded(a,block) and mode!='web':continue
        label=student.plain(a) or a.get('aria-label','') or a.get('title','')
        url=target(a,base)
        if not url:continue
        host=estilos.host(url).removeprefix('www.')
        platform=kind(url)
        context=student.plain(a.parent) if a.name=='a' and len(a.parent.find_all('a',limit=2))==1 else ''
        classes=' '.join(a.get('class',[]))
        if (SKIP.search(classes.replace('menu-link','') if mode=='web' and CALENDAR.fullmatch(label) else classes) or
            re.search('compartir|share|patrocin|sponsor|autor|ponente|presidente|profesor|contacto personal',label,re.I) or
            (len(context)<160 and re.search(r'presidente|autor:|ponente|profesor|patrocin|compartir|share',context,re.I))):
            continue
        if mode=='web' and any(re.search('sponsor|patrocin|share|compartir|author|speaker|staff|ponente|miembro|team',
                                         ' '.join(p.get('class',[])),re.I) for p in a.parents):continue
        if mode=='upm' and not label and (
                (platform=='instagram' and a.select_one('svg.e-fab-instagram')) or
                (platform=='website' and a.select_one('svg.e-fas-link') and host!=domain)):
            # Los campos específicos del listado UPM son de la asociación.
            yield platform,url,a
            continue
        if platform in ('github','instagram'):
            account=estilos.norm(urlsplit(url).path)
            # Un perfil de persona no se acredita por aparecer junto al grupo.
            if label and label.lower() not in (platform,name.lower()) and not (
                    label.startswith(('https://','http://','@')) or estilos.norm(label)==account):continue
            tokens=[t for t in re.findall(r'\w{4,}',name.lower()) if estilos.norm(t) not in
                    ('universidad','estudiantes','asociacion','club','equipo','grupo','universitat')]
            if mode=='web':tokens.append(domain.split('.')[0])
            if not any(len(t)>=4 and estilos.norm(t) in account for t in tokens) and not (
                    len(account)>=4 and account in estilos.norm(name)):continue
        elif platform=='website':
            if mode=='web':
                if urlsplit(url).path.strip('/').split('/')[0]==host:continue
                if re.search(r'/(?:services?|servicios?|contacto?|tags?)(?:/|$)',urlsplit(url).path,re.I):continue
                if not CALENDAR.fullmatch(label) or not (host==domain or host.endswith('.'+domain)):continue
            elif host==domain:
                if mode=='detail' or not urlsplit(url).path.strip('/'):continue
                if not (label==name or re.fullmatch(r'(?:ver )?ficha|conoce m[aá]s|m[aá]s informaci[oó]n|web',label,re.I)):continue
                platform='detail'
            else:
                visible=label.removeprefix('https://').removeprefix('http://').split('/')[0].removeprefix('www.')
                # Una URL en mitad de un párrafo puede ser una mera mención.
                field=student.plain(a.parent)==label
                if mode=='detail' and visible==host and a.parent.name=='p' and a.parent.select_one('a[href^="mailto:"]'):
                    # Línea de contacto «URL | correo», sin texto de terceros.
                    field=bool(re.fullmatch(r'(?:[^\s|]+@[^\s|]+\s*\|?\s*)?'+re.escape(label)+
                        r'(?:\s*\|?\s*[^\s|]+@[^\s|]+)?',student.plain(a.parent)))
                if not (WEB.fullmatch(label) or label==name or (visible==host and field)):continue
        elif platform=='ical':
            if not (CALENDAR.fullmatch(label) or a.get('type')=='text/calendar'
                    or re.fullmatch(r'(?:iCal(?:endar)?|ICS|suscribirse)',label,re.I)):continue
        elif not (CALENDAR.fullmatch(label) or label==name or
                  (label.lower() in ('',platform) and estilos.norm(name) in estilos.norm(urlsplit(url).path))):continue
        yield platform,url,a


def attest(c,ident,url,base,a):
    # plain() no incluye href. Conservar el fragmento estructurado que permite cotejarlo.
    raw=str(a)
    student.proof(c,'organization',ident,(base,raw,a.name+'[href]'),'channel',url,raw)
    student.channel(c,ident,url,base)


def moved_site(url,final,name,soup):
    """Validar la migración de un blog o de un subdominio a una web propia."""
    old,path,query=canonical(url)
    host,dest,args=canonical(final)
    if path or query or dest or args or not soup.title:return False
    title=estilos.norm(student.plain(soup.title).split(' – ')[0])
    if old.endswith('.blogspot.com.es') and old.removesuffix('.es')==host:
        parts=re.split(r' - | \(',name)
        # Sigla o denominación completa, con distinta forma jurídica o año.
        heading=re.sub(r'^(?:asociacion|activistas)','',re.sub(r'20[0-9]{2}$','',title))
        return any(len(key)>=4 and (key==title or key.removeprefix('club')==heading)
                   for key in map(estilos.norm,parts))
    # No basta una redirección. Tanto el subdominio anterior como el
    # dominio final y el h1 tienen que identificar al mismo colectivo.
    if not old.endswith(('.wordpress.com','.vercel.app')) or not soup.h1:return False
    key=estilos.norm(old.split('.')[0])
    return (len(key)>=8 and host in (key+'.org',key+'.es',key+'.com')
            and key==title==estilos.norm(student.plain(soup.h1))
            and (key==estilos.norm(name) or name.casefold().endswith('('+key+')')))


def recovered_site(c,ident,url):
    import revision
    for ticket, in c.execute("""SELECT 'cola:'||id FROM review_queue q
        WHERE kind='organization' AND reason='directory_mismatch' AND source=?
        AND json_extract(draft,'$.organization')=? AND json_extract(draft,'$.candidate') IS NULL
        AND NOT EXISTS (SELECT 1 FROM decisions WHERE ticket='cola:'||q.id)""",(url,ident)).fetchall():
        revision.close(c,ticket,'recovered','sistema','Identidad verificada en la web del colectivo',ident)


def enrich(c,doc,entries,mode='card',*,official=(),owner=None,follow=True):
    """Una ficha y una web por entidad, sin recurrir a búsquedas ni a enlaces de terceros."""
    counts=Counter()
    tracked={r[0] for r in c.execute("""SELECT DISTINCT organization_id FROM organization_channels
        WHERE enabled AND verified_at IS NOT NULL AND kind NOT IN ('github','instagram')""")}

    def read(items):
        selected=[]
        for item in sorted(items,key=lambda i:i[0] in tracked):
            domain=estilos.host(item[1])
            if counts[domain]>=16 or len(selected)>=40:
                student.hold(c,'organization',item[1],'directory_limit',{'organization':item[0]})
                continue
            counts[domain]+=1
            selected.append(item)
        # Distintos colectivos pueden compartir web, pero cada uno necesita su prueba.
        urls=dict.fromkeys(i[1] for i in selected)
        with ThreadPoolExecutor(4) as pool:
            docs={url:pool.submit(student.document,url) for url in urls}
            for item in selected:
                try:result=docs[item[1]].result()
                except Exception as exc:
                    error=str(exc)[:90] if isinstance(exc,ValueError) else type(exc).__name__
                    student.hold(c,'organization',item[1],'channel_unavailable',{'organization':item[0],'error':error})
                else:yield item,result

    details={}
    websites={item[0]:item for item in official}
    def collect(ident,name,block,base,mode):
        for platform,url,a in linked(block,base,name,mode):
            if platform=='detail':details.setdefault(ident,(ident,url,name,a,base))
            elif platform=='website' and mode!='web':
                websites.setdefault(ident,(ident,url,name,a,base))
            else:attest(c,ident,url,base,a)

    for ident,name,block in entries:
        if c.execute("SELECT status FROM organizations WHERE id=?",(ident,)).fetchone()[0]!='active':continue
        collect(ident,name,block,doc[0],mode)
    for (ident,url,name,a,base),(final,text,soup) in read(details.values()):
        main=soup.find('main') or soup.find('article') or soup
        title=main.find('h1') or main.find('h2') or main
        if (estilos.host(final)!=estilos.host(base) or canonical(final)==canonical(base)
                or estilos.norm(name) not in estilos.norm(student.plain(title))):
            student.hold(c,'organization',url,'directory_mismatch',{'organization':ident})
            continue
        student.proof(c,'organization',ident,(base,str(a),'a[href]'),'detail',url,str(a))
        collect(ident,name,main,final,'detail')
    for (ident,url,name,a,base),(final,text,soup) in read(websites.values()):
        moved=canonical(url)[0]!=canonical(final)[0]
        if (not text or (owner and not owner(name,soup)) or (moved and not moved_site(url,final,name,soup))
                or (soup.body and not student.plain(soup.body) and not soup.body.find('a',href=True))
                or re.search('fora de servei|service unavailable|fuera de servicio|under maintenance|sitio está en mantenimiento',text[:120],re.I)):
            student.hold(c,'organization',url,'directory_mismatch',{'organization':ident})
            continue
        if not owner and a['href'].startswith('http:') and not any(estilos.norm(t) in estilos.norm(text)
                for t in re.findall(r'\w{4,}',name) if estilos.norm(t) not in
                ('club','grupo','universidad','asociacion','estudiantil','estudiantes')):continue
        if owner and canonical(url)!=canonical(final) and c.execute(
                'SELECT 1 FROM organization_channels WHERE organization_id=? AND url=?',(ident,final)).fetchone():
            continue
        recovered_site(c,ident,url)
        if moved:
            raw=str(a)
            student.proof(c,'organization',ident,(base,raw,'a[href]'),'previousUrl',url,raw)
            title=student.plain(soup.title)
            student.proof(c,'organization',ident,(final,title,'title'),'channel',final,title)
            student.channel(c,ident,final,base)
            url=final
        else:
            attest(c,ident,url,base,a)
        c.execute('UPDATE organizations SET website=coalesce(website,?) WHERE id=?',(url,ident))
        # Las páginas alojadas en el propio portal comparten el pie y sus redes.
        if follow and (mode!='campus' or estilos.host(final).split('.')[-2:]!=estilos.host(base).split('.')[-2:]):
            collect(ident,name,soup,final,'web')


def unsupported(node,title,peers):
    """El índice mixto de la UPM también incluye ONG externas y meros contactos."""
    text=student.plain(node)
    if text==title and not node.select_one('a[href]'):return True
    if re.search(r'\b(?:ONG|ONGD|organización sin ánimo de lucro)\b',text,re.I) and not re.search(
            r'(?:asociación|equipo) (?:estudiantil|de (?:estudiantes|alumnos))|'
            r'(?:liderad[ao]|gestionad[ao]|formad[ao]) por (?:estudiantes|alumnos)',text,re.I):
        return True
    # El club remite a la asociación que lo integra y comparte su canal.
    for name,other in peers.items():
        if name!=title and re.search(r'por medio de '+re.escape(name)+r'\b',text,re.I):
            links={a['href'] for a in other.select('a[href^="http"]')}
            if any(a['href'] in links for a in node.select('a[href]')):return True
    return False


def withdraw(c,url,name):
    # Corregir también bases ya rastreadas. Otra acreditación conserva la ficha.
    row=c.execute("""SELECT id FROM organizations o WHERE source_url=? AND name=? AND status='active'
        AND NOT EXISTS (SELECT 1 FROM evidence WHERE organization_id=o.id
                        AND field_path='eligibility' AND source_url!=?)""",(url,name,url)).fetchone()
    if not row:return
    ident=row[0]
    if c.execute("SELECT 1 FROM events WHERE organization_id=? AND status='active'",(ident,)).fetchone():
        student.hold(c,'organization',url,'directory_mismatch',{'organization':ident,'name':name})
        return
    c.execute("""UPDATE organizations SET status='quarantine',status_reason='directory_mismatch',
                 updated_at=? WHERE id=?""",(student.now(),ident))
    c.execute("""INSERT INTO revisions(organization_id,status,reason,actor,payload)
                 VALUES(?,'quarantine','directory_mismatch','student',json_object('name',?))""",(ident,name))


# Un patrocinio, una sección o un grupo de afinidad no identifican una rama.
IEEE_OTHER=re.compile(r'\b(?:cap[ií]tulo|chapter|secci[oó]n|section|afinidad|affinity|professional|'
                      r'profesional|women in engineering|wie|young professionals)\b',re.I)


def ingest(c,src,doc):
    if src.get('census'):
        import censos
        return censos.ingest(c,src,doc)
    if src.get('northeast'):
        import directorio_ne
        return directorio_ne.ingest(c,src,doc)
    url,text,soup=doc
    rows=[]
    adapter=src['adapter']
    extra=0
    previous=c.execute("""SELECT count(DISTINCT organization_id) FROM evidence
        WHERE source_url=? AND field_path='name'""",(url,)).fetchone()[0]
    if adapter=='ieee':
        if 'Ramas de Estudiantes' not in text:raise ValueError('Índice IEEE desconocido')
        for node in soup.select('.tmm_member .tmm_names'):
            name=student.plain(node)
            if IEEE_OTHER.search(name) or not name.startswith(('Universidad','Universitat','Universidade')):continue
            ident=student.organization(c,doc,'IEEE · '+name,'IEEE Student Branch',name,name)
            rows.append((ident,name,node.find_parent(class_='tmm_member')))
    elif adapter=='upm':
        if 'Asociaciones de estudiantes' not in text:raise ValueError('Índice UPM desconocido')
        peers={student.plain(title):node for node in soup.select('.jet-listing-grid__item')
               if (title:=node.select_one('h3.jet-listing-dynamic-field__content'))}
        for name,node in peers.items():
            if EXCLUDE.search(name):continue
            if unsupported(node,name,peers):
                withdraw(c,url,name)
                continue
            ident=student.organization(c,doc,name,'Asociación estudiantil',name,'Universidad Politécnica de Madrid','Madrid')
            rows.append((ident,name,node))
    else:
        header=heading(soup.find('main') or soup,src['scope'])
        if src.get('campusIndex'):
            import directorio_cs
            extra=directorio_cs.ingest(c,src,doc,header)
        if src.get('registry'):
            import registros_cs
            index=blocks(src,soup,header) if src.get('webIndex') else ()
            extra,index=registros_cs.ingest(c,src,doc,header,dict(index))
        else:
            index=blocks(src,soup,header) if not extra or src.get('webIndex') else ()
        for name,block in index:
            if src.get('include') and not re.search(src['include'],student.plain(block),re.I):continue
            uni=src['university']
            site=next((u for k,u,a in linked(block,url,name,'card') if k=='website'),None)
            if src.get('web_only') and not site:continue
            if re.search(r'\bIEEE\b',name,re.I):
                if IEEE_OTHER.search(name):continue
                ident=student.organization(c,doc,'IEEE · '+uni,'IEEE Student Branch',name,uni,src.get('city'))
            else:
                ident=identity(c,name,student.university(c,uni),student.town(c,src.get('city')),site,
                               student.key(src['kind'],uni,estilos.norm(name)))
                student.organization(c,doc,name,src['kind'],name,uni,src.get('city'),ident=ident)
            student.proof(c,'organization',ident,doc,'scope',student.plain(header),student.plain(header))
            if src.get('tab'):student.proof(c,'organization',ident,doc,'campus',src['tab'],src['tab'])
            rows.append((ident,name,block))
    total=len(rows)+extra
    if not total or total*2<previous or (src.get('webIndex') and total<2):
        raise ValueError('Índice sin organizaciones reconocibles o incompleto')
    if rows:enrich(c,doc,rows,'upm' if adapter=='upm' else 'card')


def own(c,ident,name,doc):
    if not c.execute("SELECT 1 FROM organizations WHERE id=? AND status='active'",(ident,)).fetchone():return
    for _,url,a in linked(doc[2],doc[0],name,'web'):
        attest(c,ident,url,doc[0],a)
