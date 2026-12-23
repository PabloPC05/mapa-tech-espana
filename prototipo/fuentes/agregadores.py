"""Índices públicos → enlaces → convocatoria. Solo el último paso puede acreditar."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from urllib.parse import unquote, urlsplit
from uuid import uuid4
import json
import re

from bs4 import BeautifulSoup
from defusedxml import ElementTree
from icalendar import Calendar

import canales
import conectores
import descubrir
import ediciones
import estilos
import evidencia
import geografia
import panorama
import plataformas
import revision
import student

# Presupuesto propio, después de los canales. Incluye las páginas intermedias.
ROOTS = 16
LIMIT = 28
DOMAIN = 5
HACK = re.compile(r'\b(?:hack(?!er\b)\w*|datath[oó]n|game ?jam|femhack|ctfs?)\b',re.I)
MEETING = re.compile(r'\b(?:taller\w*|workshop|encuentro|jornadas?|meetup|concurso|competici[oó]n|'
                     r'olimp[ií]ad\w*|charla|conferencia|seminario|curso|feria|reto)\b',re.I)
TOPIC = re.compile(r'inform[aáà]tica|videojuego|inteligencia artificial|programaci[oó]|emprendimiento|'
                   r'ciberseguridad|rob[oó]tica|rediris|\b(?:ia|ai|python|software|datos)\b',re.I)
REPORT = re.compile(r'graduaci[oó]n|premiados?|ganador|ganan\b|resultados|crónica|éxito de participación|'
                    r'se celebró|ha tenido lugar|clausura de|entrega de premios|recap',re.I)
CANCELLED = re.compile(r'\b(?:cancelad[ao]|aplazad[ao]|pospuest[ao]|se (?:cancela|aplaza|pospone)|postponed|cancelled)\b',re.I)
OFFICIAL = re.compile(r'^(?:sitio web|web (?:oficial|de la hackat[oó])|bases completas|'
                      r'inscripciones|inscríbete|página (?:oficial|del evento))$',re.I)


def relevant(label):
    return not REPORT.search(label) and (HACK.search(label) or panorama.CTF.search(label)
           or MEETING.search(label) and (TOPIC.search(label) or descubrir.COMPUTING_TITLE.search(label)))


def links(src,doc):
    """Los títulos, fechas y lugares del listado solo sirven para seleccionar enlaces."""
    _,raw,soup = doc
    kind = src['adapter']
    if kind=='adabyron':yield from plataformas.regionals(doc)
    elif kind=='luma_calendar':yield from plataformas.upcoming(src,doc,relevant)
    elif kind=='mlh':
        node = soup.select_one('script[type="application/json"][data-page]')
        props = json.loads(node.string)['props'] if node else {}
        for group in ('upcomingEvents','pastEvents'):
            for row in props.get(group,[]):
                if (row.get('venueAddress') or {}).get('country')=='ES':
                    yield row.get('websiteUrl')
        for a in soup.select('a[href]'):
            if re.search(r',\s*(?:ES|Spain|España)\b',student.plain(a)):yield a['href']
    elif kind=='hackathonspain':
        for a in soup.select('a[data-event-end][href^="/calendario/"]'):
            yield a['href']
    elif kind=='mirror':
        # El Event de Hackathon Spain es una ficha del directorio, incluso con fechas y sede.
        for row in panorama.structured(str(soup)):
            offer = row.get('offers')
            if isinstance(offer,dict):yield offer.get('url')
    elif kind=='news':
        body = soup.select_one('article, main, [role=main]')
        if body:
            for a in body.select('a[href]'):
                label = student.plain(a)
                if OFFICIAL.fullmatch(label) or (HACK.search(label) and re.search(r'20\d\d',label)):
                    yield a['href']
    elif kind=='html':
        for a in soup.select(src.get('selector','main a[href]')):
            if relevant(student.plain(a)):yield a['href']
    elif kind=='jsonld':
        for row in panorama.structured(str(soup)):
            if relevant(conectores.clean(row.get('name'))):yield row.get('url')
    elif kind=='ical':
        for row in Calendar.from_ical(raw).walk('VEVENT'):
            if str(row.get('STATUS','')).upper()!='CANCELLED' and relevant(str(row.get('SUMMARY',''))):
                yield str(row.get('URL',''))
    elif kind=='tribe':
        for row in json.loads(raw)['events']:
            if row.get('status','publish')=='publish' and not row.get('hide_from_listings') and relevant(conectores.clean(row.get('title'))):
                yield row.get('url')
    elif kind=='rss':
        for row in panorama.rss_items(raw):
            if relevant(conectores.clean(row.findtext('title'))):yield row.findtext('link')
    elif kind=='sitemap':
        root = ElementTree.fromstring(raw)
        if not root.tag.endswith('urlset'):raise ValueError('Sitemap no reconocido')
        cutoff = str(descubrir.today()-timedelta(days=120))
        for row in reversed(root.findall('{*}url')):
            href = row.findtext('{*}loc') or ''
            stamp = descubrir.iso_day(row.findtext('{*}lastmod'))
            if stamp and stamp<cutoff:continue
            label = unquote(href.rstrip('/').split('/')[-1]).replace('-',' ')
            if relevant(label):yield href
    else:raise ValueError('Índice desconocido')


def candidates(src,doc):
    if src['adapter']=='jsonld' and doc[0] in ('https://luma.com/madrid','https://luma.com/barcelona'):
        yield from plataformas.suggestions(doc,relevant)
        return
    kind = src['adapter']
    child = 'news' if src.get('news') else 'mirror' if kind=='hackathonspain' else 'official'
    for href in links(src,doc):
        url = descubrir.public_url(href,doc[0])
        if not url or len(url)>1024:continue
        host = estilos.host(url).removeprefix('www.')
        if plataformas.RESTRICTED.search(host):continue
        if host in ('docs.google.com','forms.gle','forms.office.com') or host.endswith('.typeform.com'):continue
        if '/forms/' in urlsplit(url).path:continue
        if host in ('mlh.com','mlh.io','hackathonspain.com') and child!='mirror':continue
        if kind in ('sitemap','rss','hackathonspain') and estilos.host(url)!=estilos.host(doc[0]):continue
        if re.search(r'\.(?:pdf|jpg|zip|ics)$',urlsplit(url).path,re.I):continue
        yield url.split('#')[0],child


def structured(soup,url):
    """Tribe también incrusta la agenda del mes en cada ficha. Descartar sus vecinos."""
    found = {}
    other = False
    for node in soup.select('script[type="application/ld+json"]'):
        raw = str(node.string or '')
        try:data = json.loads(raw)
        except ValueError:continue
        for row in descubrir.events(data):
            if row.get('@type')=='EventSeries':continue
            if row.get('url'):
                target = descubrir.public_url(row['url'],url)
                if not target or canales.canonical(target)!=canales.canonical(url):
                    other = True
                    continue
            found[json.dumps(row,sort_keys=True)] = row,ediciones.Markup(raw,'Event '+str(row.get('name')))
    if other and (not found or not soup.select_one('.tribe-events-single-event-description')):
        raise ediciones.Conflict('listing')
    if len(found)>1:raise ediciones.Conflict('ambiguous_event')
    return next(iter(found.values()),(None,None))


def dates(text,body,row,mark):
    if row and row.get('startDate'):
        start = descubrir.iso_day(row['startDate'])
        end = descubrir.iso_day(row.get('endDate',row['startDate']))
        if not start or not end or end<start:raise ediciones.Conflict('invalid_dates')
        if end<str(descubrir.today()):raise ediciones.Conflict('past')
        ld = row,mark,start,end
    else:ld = None
    # Un <time> sin semántica puede ser la publicación de la noticia.
    for node in body.select('time:not([itemprop]), [itemprop=datePublished], [itemprop=dateModified]'):
        node.decompose()
    options = ediciones.schedule({},student.plain(body),body,ld)
    if not options or not options[0].start:
        for m in evidencia.RANGE.finditer(text):
            left,_ = ediciones.context(text,m)
            if ediciones.EXCLUDE.search(left):continue
            try:_,end = evidencia.interval(m[0])
            except ValueError:continue
            if str(end)<str(descubrir.today()):raise ediciones.Conflict('past')
        return
    d = options[0]
    if re.search(r'\b\d{1,2},\s*\d{1,2}\s*(?:,|y|i|and)\s*\d{1,2}\s+(?:de )?'+evidencia.MONTH,text,re.I):
        raise ediciones.Conflict('ambiguous_dates')
    if isinstance(d.citation,str):
        # En prosa exigir un rótulo, una frase de celebración o la cabecera de la ficha.
        left = text.partition(d.citation)[0][-100:]
        if not (re.search(r'celebr|tendr[áa] lugar|terá lugar|tindrà lloc|takes? place|'
                          r'(?:cuándo|quan|when|dates?|fechas?(?: del evento)?)\s*:?\s*'
                          r'(?:(?:lunes|martes|miércoles|jueves|viernes|sábado|domingo),?\s*)?$',left,re.I)
                or 'titularnoticia' in body.get('class',[])):
            return
    return d


ONLINE = re.compile(r'\b(?:modalidad|formato|evento|taller|hackath?ón|hackathon|encuentro)\s*:?\s*(?:100% )?(?:online|virtual|en línea)\b',re.I)
SPAIN = re.compile(r'\b(?:estudiantes|alumnado|alumnos|universidades|centros educativos|participantes|'
                   r'students|universities|residents|residentes|online|en línea|virtual) '
                   r'(?:en|de|desde|in|from|across) (?:toda )?(?:España|Spain)\b',re.I)


def place(text,body,ld):
    row = ld[0] if ld else {}
    online = 'OnlineEventAttendanceMode' in str(row.get('eventAttendanceMode'))
    virtual = 'VirtualLocation' in str(row.get('location'))
    label = ONLINE.search(text)
    if online or label or virtual:
        if ((row.get('location') and not virtual) or 'OfflineEventAttendanceMode' in str(row.get('eventAttendanceMode'))
                or isinstance(row.get('location'),list)
                or re.search(r'\b(?:presencial|híbrido|hybrid)\b',text,re.I)):
            raise ediciones.Conflict('ambiguous_location')
        if not (online or label):return
        link = SPAIN.search(text)
        if link:quote = link[0]
        elif SPAIN.search(conectores.clean(row.get('description'))):quote = ld[1]
        else:return
        return None,dict(modality=('online',label[0] if label else ld[1]),country=('ES',quote))
    if ld and row.get('location'):
        loc = row['location']
        if isinstance(loc,dict):
            address = loc.get('address',loc)
            country = address.get('addressCountry') if isinstance(address,dict) else None
            if country and geografia._country(country) not in geografia._COUNTRIES:
                raise ediciones.Conflict('foreign')
        city,_,quote = ediciones.location({},text,body,ld)
    else:
        # No aceptar «en Madrid» de una biografía, un patrocinador o el pie de la universidad.
        choices = []
        for m in re.finditer(r'\b(?:(?:se celebra(?:rá)?|tendrá lugar|terá lugar|tindrà lloc|takes place) '
                             r'(?:en|a|in)|(?:ciudad|municipio|city|cidade|ciutat|localidad|lugar|sede|presencial)\s*[:,])'
                             r'\s+([^.,;·|\n]{2,55}?)(?= (?:del?|el|on) |[.,;·|]|$)',text,re.I):
            if city:=geografia.CITY_KEYS.get(estilos.norm(m[1])):choices.append((city,m[1]))
        for anchor in body.select('a[href^="https://maps.app.goo.gl/"],a[href^="https://www.google.com/maps/"]'):
            label = student.plain(anchor)
            for i in range(min(6,len(label.split())),0,-1):
                suffix = ' '.join(label.split()[-i:])
                if city:=geografia.CITY_KEYS.get(estilos.norm(suffix)):
                    choices.append((city,label))
                    break
        city = ediciones.unique((c for c,_ in choices),'ambiguous_location')
        if not city:return
        quote = choices[0][1]
    return city,dict(city=(city,quote))


def extract(doc,edition=None):
    """Construir la ficha y sus citas sin recibir ningún dato del índice."""
    url,_,soup = doc
    if estilos.host(url) in (plataformas.ADA,plataformas.MADRID,plataformas.CANTABRIA):
        return plataformas.extract(doc,CANCELLED,edition)
    link = ediciones.Markup(url,'URL final')
    if tag:=soup.select_one('link[rel~=canonical][href]'):
        target = descubrir.public_url(tag['href'],url)
        if target and estilos.host(target)==estilos.host(url):
            url,link = target,ediciones.Markup(str(tag),'link[rel=canonical][href]')
    row,mark = structured(soup,url)
    if row and str(row.get('eventStatus','EventScheduled')).split('/')[-1] not in ('EventScheduled','EventRescheduled'):
        return
    for node in soup.select('nav,footer,aside,.related,.sidebar,.breadcrumb,form,[role=navigation]'):
        node.decompose()
    body = (soup.select_one('.tribe-events-single-event-description, .titularnoticia, .post__content')
            or soup.find('main') or soup.find('article') or soup.body or soup)
    text = student.plain(body)
    heading = soup.select_one('.tribe-events-single-event-title') or body.find('h1') or soup.find('h1')
    title = student.plain(heading) if heading else ''
    name = (row.get('name') if row else '') or title
    if not isinstance(name,str) or len(name)>170:return
    if row and title and estilos.norm(name)!=estilos.norm(title):return
    if not row and (len(body.select('h1'))>1 or body.select_one('article + article')):return
    if not relevant(name or text[:130]) or ediciones.withdrawn({'name':name},text) or conectores.EXCLUDE.search(name):return
    if CANCELLED.search(student.plain(soup)):return
    ld = (row,mark) if row else None
    scope = ediciones.eligibility({},text,ld,name)
    if not scope:
        if ediciones.OPEN.search(text) or (row and ediciones.OPEN.search(str(row.get('description')))):return
        if re.search(r'descuento|discount|tarifa|beca para|no (?:es |está )?dirigid',text,re.I):return
        # Equivalente a audienceType en una ficha con pregunta y respuesta literales.
        target = re.search(r'¿A quién va dirigido\?[\s\u200b]*'+ediciones.STUDENTS+r'\b',text,re.I)
        if target:scope = 'audience',target[0]
        elif not re.search(r'\b'+ediciones.STUDENTS+r'\b',text,re.I):return
    d = dates(text,body,row,mark)
    try:location = place(text,body,ld)
    except ediciones.Conflict as exc:
        if str(exc)!='unverified_location':raise
        location = None
    category = 'Hackathons' if HACK.search(name) and not panorama.CTF.search(name) else panorama.category(name)
    item = dict(name=name,url=url,type=category)
    name_quote = mark if row and row.get('name') else name
    fields = dict(name=(name,name_quote),url=(url,link),type=(category,name_quote))
    missing = [] if name else ['name']
    if scope:fields['eligibility'] = scope
    else:missing.append('audience')
    if d:
        item.update(start=d.start,end=d.end)
        fields.update(start=(d.start,d.citation),end=(d.end,d.citation))
    else:missing.append('date')
    if location:
        item['city'],proofs = location
        if not item['city']:item['modality'] = 'online'
        fields.update(proofs)
    else:missing.append('location')
    if len(missing)>1:return
    return item,fields,missing


def ingest(c,doc,blocked=(),edition=None):
    try:result = extract(doc,edition)
    except ediciones.Conflict:return 'discarded'
    if not result:return 'discarded'
    item,fields,missing = result
    key = canales.canonical(item['url'])
    if key in blocked:return 'duplicate'
    matches = []
    for old in c.execute("""SELECT id,name,start,source_url,status,status_reason,organization_id,
                         json_extract(payload,'$.seriesId') series_id,
                         json_extract(payload,'$.city') city FROM events
                         WHERE status!='archived' OR start=?""",(item.get('start'),)):
        same = canales.canonical(old['source_url'])==key
        similar = estilos.norm(old['name'])==estilos.norm(item['name'])
        exact = similar and old['start']==item.get('start') and old['city']==item.get('city')
        if exact and not same:return 'duplicate'
        if same and (old['status']!='archived' or exact):matches.append(old)
    if matches:
        if len(matches)>1:return 'duplicate'
        old = matches[0]
        withdrawn = old['status']=='quarantine' and str(old['status_reason']).startswith('aggregate_')
        if old['organization_id'] or old['series_id'] or not (old['status']=='active' or withdrawn):return 'duplicate'
        if estilos.norm(old['name'])!=estilos.norm(item['name']):return 'discarded'
        ident = old['id']
    else:ident = uuid4().hex
    if missing:
        student.hold(c,'event',item['url'],'aggregate_missing_'+missing[0],item)
        return 'review'
    student.save_event(c,ident,item,None,doc,fields)
    for ticket, in c.execute(f"SELECT ticket FROM ({revision.OPEN}) WHERE reason GLOB 'aggregate_missing_*' AND source=?",
                             (item['url'],)).fetchall():
        revision.close(c,ticket,'verified','sistema','convocatoria completa',ident)
    return 'verified'


def doubt(c,src,doc,result):
    """Una página que ya no respalda su ficha la retira. Sin cancelación expresa, a la segunda lectura."""
    keys = {canales.canonical(src['url']),canales.canonical(doc[0])}
    rows = [r['id'] for r in c.execute("""SELECT id,source_url FROM events WHERE status='active'
            AND organization_id IS NULL AND json_extract(payload,'$.seriesId') IS NULL AND end>=?""",(str(descubrir.today()),))
            if canales.canonical(r['source_url']) in keys]
    if not rows:return result
    states = {str(row.get('eventStatus')).split('/')[-1] for row in panorama.structured(str(doc[2]))}
    cancelled = CANCELLED.search(doc[1]) or states & {'EventCancelled','EventPostponed'}
    if not cancelled and src.get('result')!='doubt':return 'doubt'
    reason = 'aggregate_cancelled' if cancelled else 'aggregate_unsupported'
    for ident in rows:
        c.execute("UPDATE events SET status='quarantine',status_reason=?,checked=? WHERE id=?",(reason,student.now(),ident))
    return 'withdrawn'


def run(c,sources,stats,blocked,seen):
    with ThreadPoolExecutor(4) as pool:
        for src,doc in zip(sources,pool.map(canales.read,sources)):
            url,kind = src['url'],src['adapter']
            result = 'index'
            if not isinstance(doc,Exception):
                c.execute('SAVEPOINT aggregate')
                try:
                    if kind=='official':
                        if canales.canonical(doc[0]) in blocked:
                            result = 'duplicate'
                        else:
                            # La extracción limpia el árbol. Conservar la página para la comprobación.
                            page = doc[0],doc[1],BeautifulSoup(str(doc[2]),'html.parser')
                            edition = None
                            if url.rstrip('/')==doc[0].rstrip('/') and (link:=plataformas.edition_link(doc)):
                                edition = student.document(link)
                                if edition[0]!=link:raise ValueError('Edición redirigida')
                                if CANCELLED.search(edition[1]):page = page[0],edition[1],page[2]
                            result = ingest(c,doc,blocked,edition)
                            if result in ('discarded','review'):result = doubt(c,src,page,result)
                    else:
                        if url==plataformas.OIE:plataformas.hosts(c,doc)
                        for href,child in candidates(src,doc):
                            key = canales.canonical(href)
                            if key in blocked or key==canales.canonical(doc[0]):continue
                            if child=='official':seen.add(key)
                            priority = 0 if kind in ('mlh','tribe','ical','jsonld','news','mirror') else 1 if HACK.search(href) else 2
                            c.execute("""INSERT INTO aggregate_pages(key,url,kind,seen,priority) VALUES(?,?,?,?,?)
                                ON CONFLICT(key) DO UPDATE SET seen=excluded.seen,
                                priority=min(priority,excluded.priority)""",(key,href,child,student.now(),priority))
                except Exception as exc:
                    c.execute('ROLLBACK TO aggregate')
                    doc = exc
                finally:c.execute('RELEASE aggregate')
            if isinstance(doc,Exception):result = 'failed'
            stats[result] += 1
            student.monitored(c,dict(url=url,adapter='aggregate_'+kind),doc)
            failures = src.get('failures',0)+1 if result=='failed' else 0
            hours = 12
            if kind=='luma_calendar':hours = 24
            elif kind in ('official','news','mirror'):
                hours = 24 if result in ('verified','doubt','withdrawn') else 168
            if failures:hours = min(24*14,6*2**min(failures,6))
            now = datetime.fromisoformat(student.now())
            c.execute("""UPDATE aggregate_pages SET last_read=?,next_read=?,failures=?,result=?
                         WHERE key=?""",(now.isoformat(),(now+timedelta(hours=hours)).isoformat(),
                         failures,result,canales.canonical(url)))
            c.commit()


def refresh(c,config):
    """La ausencia en un listado solo envejece la pista. Nunca cambia una ficha."""
    import operacion
    if not config.get('agregadores'):return
    c.execute("""CREATE TABLE IF NOT EXISTS aggregate_pages(key TEXT PRIMARY KEY,url TEXT NOT NULL,
        kind TEXT NOT NULL,seen TEXT NOT NULL,last_read TEXT,next_read TEXT,
        failures INTEGER NOT NULL DEFAULT 0,result TEXT,priority INTEGER NOT NULL DEFAULT 0)""")
    now = student.now()
    c.execute("""DELETE FROM aggregate_pages WHERE julianday(seen)<julianday(?)-60 AND NOT EXISTS
        (SELECT 1 FROM events WHERE status='active' AND source_url=aggregate_pages.url)""",(now,))
    day = descubrir.today()
    roots = {}
    for src in config['agregadores']:
        url = src['url'].format(season=day.year+int(day.month>=7))
        key = canales.canonical(url)
        roots[key] = dict(src,url=url)
        c.execute("""INSERT INTO aggregate_pages(key,url,kind,seen) VALUES(?,?,?,?)
            ON CONFLICT(key) DO UPDATE SET seen=excluded.seen,kind=excluded.kind""",(key,url,src['adapter'],now))
    if any(url.startswith('https://luma.com/') for url in roots):
        for url in set(plataformas.remembered(c)) - roots.keys():
            c.execute("""INSERT INTO aggregate_pages(key,url,kind,seen) VALUES(?,?,'luma_calendar',?)
                ON CONFLICT(key) DO UPDATE SET seen=excluded.seen""",(url,url,now))
    # No competir con las series ni releer convocatorias ya verificadas por un canal.
    blocked = set(roots)
    blocked.update(canales.canonical(e['url']) for e in config.get('events',[]) if e.get('url'))
    blocked.update(canales.canonical(r[0]) for r in c.execute("""SELECT source_url FROM events
        WHERE status='active' AND (organization_id IS NOT NULL OR json_extract(payload,'$.seriesId') IS NOT NULL)"""))
    stats = Counter()
    seen = set()
    due = c.execute("""SELECT * FROM aggregate_pages WHERE next_read IS NULL OR next_read<=?
                       ORDER BY last_read,key""",(now,))
    selected = [dict(roots[r['key']],failures=r['failures']) for r in due if r['key'] in roots][:ROOTS]
    run(c,selected,stats,blocked,seen)
    # La cola persistente permite avanzar aunque ya no esté el enlace o falle el índice.
    counts = Counter()
    remaining = LIMIT
    while remaining:
        due = c.execute("""SELECT * FROM aggregate_pages WHERE kind IN ('news','mirror','official','luma_calendar')
            AND (next_read IS NULL OR next_read<=?)
            ORDER BY coalesce(result IN ('verified','doubt'),0) DESC,last_read,priority,seen DESC,key""",(now,))
        selected = []
        for r in due:
            if r['key'] in blocked:continue
            host = estilos.host(r['url'])
            if plataformas.RESTRICTED.search(host):continue  # También las pistas antiguas.
            # La portada madrileña enlaza una segunda fuente para fecha y sede.
            cost = 2 if r['key']=='https://'+plataformas.MADRID+'/' else 1
            if counts[host]+cost>DOMAIN or cost>remaining:continue
            counts[host] += cost
            remaining -= cost
            selected.append(dict(url=r['url'],adapter=r['kind'],failures=r['failures'],result=r['result']))
            if not remaining or len(selected)==10:break
        if not selected:break
        run(c,selected,stats,blocked,seen)
    stats['candidates'] = len(seen)
    operacion.store(c,'agregadores',stats)
    return dict(stats)
