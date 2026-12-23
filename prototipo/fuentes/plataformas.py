"""Seguimiento de regionales de programación y calendarios públicos de Luma."""
import json
import re
from urllib.parse import urlsplit

import descubrir
import ediciones
import estilos
import evidencia
import geografia
import student

ADA = 'ada-byron.es'
MADRID = 'olimpiada-informatica.madrid'
CANTABRIA = 'olimpiadainformatica.unican.es'
OIE = 'https://olimpiada-informatica.org/participa/'
REGIONAL = re.compile(r'/(20\d\d)/reg/([a-z-]+)/?')
# Las condiciones de estos sitios excluyen la extracción automatizada sin permiso.
RESTRICTED = re.compile(r'(?:^|\.)(?:x\.com|twitter\.com|devpost\.com|eventbrite\.[a-z.]+)$')


def regionals(doc):
    """El sitio redirige al curso vigente. No construir URLs a partir del reloj."""
    url,_,soup = doc
    if estilos.host(url)!=ADA:return
    season = re.match(r'^/(20\d\d)/',urlsplit(url).path)
    for a in soup.select('a[href]'):
        target = descubrir.public_url(a['href'],url)
        if not target or estilos.host(target)!=ADA:continue
        parsed = urlsplit(target)
        match = REGIONAL.fullmatch(parsed.path)
        if not match or parsed.query or parsed.fragment:continue
        if season and season[1]!=match[1]:continue
        if int(match[1])<descubrir.today().year:continue
        yield target.rstrip('/')+'/'


def hosts(c,doc):
    """Pistas privadas de organizadores. No acreditar colectivos ni heredar elegibilidad."""
    url,_,soup = doc
    if url!=OIE:return
    found = set()
    for p in soup.select('p'):
        text = student.plain(p)
        if not text.startswith('Web: ') or not (m:=re.search(r' Organiza(?:n)?: (.+)$',text)):continue
        a = p.select_one('a[href]')
        if not a or not (root:=descubrir.public_url(a['href'],url)):continue
        if student.plain(a).rstrip('/')!=root.rstrip('/'):continue
        found.add((root.rstrip('/')+'/',m[0].strip()))
    if not found:return
    c.execute("""CREATE TABLE IF NOT EXISTS platform_hosts(
        root TEXT, source TEXT, quote TEXT, seen TEXT, PRIMARY KEY(root,source,quote))""")
    c.execute('DELETE FROM platform_hosts WHERE source=?',(url,))
    c.executemany('INSERT INTO platform_hosts VALUES(?,?,?,?)',
                  [(root,url,quote,student.now()) for root,quote in found])


def single(soup,selector):
    nodes = soup.select(selector)
    return student.plain(nodes[0]) if len(nodes)==1 else ''


def contest(doc,name,dates,city,venue,audience,organizer=None):
    url,_,_ = doc
    try:start,end = evidencia.interval(dates)
    except ValueError:return
    if end<descubrir.today() or not audience or not city:return
    item = dict(name=name,start=str(start),end=str(end),city=city,url=url,type='Competiciones')
    fields = dict(name=(name,name),start=(str(start),dates),end=(str(end),dates),
                  city=(city,venue),eligibility=('audience',audience),
                  type=(item['type'],name),url=(url,ediciones.Markup(url,'URL final')))
    if organizer:
        item['organizer'] = organizer
        fields['organizer'] = organizer,organizer
    return item,fields,[]


def adabyron(doc,regional):
    _,_,soup = doc
    body = single(soup,'.mainContent')
    if not body or re.search(r'multisede|simultáneamente|varias sedes',body,re.I):return
    # El nombre de la región por sí solo no prueba en qué municipio se celebra.
    m = re.match(r'Presentación (AdaByron ([\w -]+)) se celebrará en la '
                 r'((?:Escuela|Facultad) [^.]{3,110}? de (?:la )?Universi(?:dad|tat) [^.,]{1,60}? de '
                 r'([\w -]+?)(?: \([A-Z]+\))?) el (?:(?:lunes|martes|miércoles|jueves|viernes|sábado|domingo) )?(\d[^.]+)\.',body)
    if not m or body.count('se celebrará')!=1:return
    name,region,venue,town,dates = m.groups()
    if estilos.norm(region)!=regional[2] or estilos.norm(town)!=regional[2]:return
    if not dates.endswith(regional[1]):return
    heading = single(soup,'.subheaderRight h3')
    if not heading or heading not in (dates,dates.removesuffix(' de '+regional[1])):return
    organizer = single(soup,'.subheaderCenter h3')
    if not organizer.startswith('Organiza '):return
    audience = re.search(r'En el concurso pueden participar estudiantes\b',body)
    if not audience:return
    return contest(doc,name,dates,geografia.CITY_KEYS.get(estilos.norm(town)),
                   venue,audience[0],organizer.removeprefix('Organiza ').removeprefix('la '))


def cantabria(doc):
    _,text,soup = doc
    name = single(soup,'h1')
    if name!='Olimpiada Informática de Cantabria':return
    # La siguiente frase da la fecha y ciudad de la final española.
    label = 'La Olimpiada de Informática de Cantabria'
    if text.count(label+' se celebrará')!=1:return
    match = re.search(label+r' se celebrará el (\d[^.]{5,32}) en la (Facultad de [\w ]+)\.',text)
    if not match:return
    addresses = [single(n,'li:has(.bi-house-door-fill)') for n in soup.select('.footer-links')
                 if single(n,'h4').startswith(match[2]+' - ')]
    if len(addresses)!=1:return
    addr = re.search(r'\b(39\d{3}) ([\w -]+)$',addresses[0])
    if not addr:return
    town = geografia.CITY_KEYS.get(estilos.norm(addr[2]))
    if not town or geografia._POSTAL.get(addr[1])!={town}:return
    audience = re.search(label+r' es un concurso individual de programación algorítmica para estudiantes de [^.]+',text)
    if not audience:return
    return contest(doc,name,match[1],town,addresses[0],audience[0])


def edition_link(doc):
    url,_,soup = doc
    if url.rstrip('/')!='https://'+MADRID:return
    links = {a['href'].rstrip('/') for a in soup.select('a[href]') if student.plain(a)=='Concurso'}
    if len(links)!=1:return
    href = links.pop()
    if re.fullmatch('/20[0-9]{2}',href):return descubrir.public_url(href+'/',url)


def madrid(doc,page):
    _,text,soup = doc
    # El enlace «Concurso» cambia cada curso. La portada acredita a quién se dirige;
    # en la edición el texto «abiertos a estudiantes» describe solo los cursos.
    audience = re.search(r'Si estudias ESO, [^.]+las Olimpiadas de Informática de Madrid '
                         r'son tu oportunidad de ser olímpico el año (20\d\d)\.',text)
    if not audience or not page or page[0]!=edition_link(doc):return
    if urlsplit(page[0]).path!='/'+audience[1]+'/':return
    name = single(soup,'title')
    if name!='Olimpiada Informática de Madrid':return
    match = re.search(r'La Olimpiada Informática de Madrid se celebrará los días (\d[^.]{5,35}) '
                      r'en la (Facultad de Informática de la Universidad Complutense de Madrid) ?\.',page[1])
    if not match or not match[1].endswith(audience[1]) or single(page[2],'h3')!=match[1]:return
    if page[1].count('se celebrará')!=1 or 'Organizada desde la '+match[2] not in text:return
    dates = ediciones.unique((student.plain(n) for n in soup.select('h3') if evidencia.DATE_CLUE.search(student.plain(n))),
                            'ambiguous_dates') or ''
    if re.sub(r'\b(?:lunes|martes|miércoles|jueves|viernes|sábado|domingo) ','',dates,flags=re.I)!=match[1]:return
    result = contest(doc,name,match[1],'Madrid',match[2],audience[0],match[2])
    if result:
        _,fields,_ = result
        for key in ('start','end','city'):
            value,quote = fields[key]
            fields[key] = value,student.Citation(page,quote)
    return result


def extract(doc,cancelled,edition):
    url,text,soup = doc
    host = estilos.host(url)
    if cancelled.search(text) or ediciones.OPEN.search(text) or soup.select_one('del,s'):return
    if edition and (cancelled.search(edition[1]) or ediciones.OPEN.search(edition[1])
                    or edition[2].select_one('del,s')):return
    path = urlsplit(url).path
    if host==ADA and (regional:=REGIONAL.fullmatch(path)):return adabyron(doc,regional)
    if path not in ('','/'):return
    if host==MADRID:return madrid(doc,edition)
    if host==CANTABRIA:return cantabria(doc)


# Solo calendarios públicos identificados como organizaciones por la propia ficha.
# Los perfiles de personas y su actividad quedan fuera del seguimiento.
LUMA_EVENT = re.compile(r'https://luma\.com/[\w-]{3,100}/?',re.ASCII)
LUMA_CALENDAR = re.compile(r'https://luma\.com/(?:calendar/cal-[\w-]+|[\w-]{3,100})/?',re.ASCII)
CAMPUS = re.compile(r'\b(?:universit\w*|estudiant\w*|students?|on campus|[A-Z]{2,6} student branch)\b',re.I)


def calendars(row):
    orgs = row.get('organizer')
    for org in orgs if isinstance(orgs,list) else [orgs]:
        if not isinstance(org,dict) or org.get('@type')!='Organization':continue
        url = org.get('url')
        if isinstance(url,str) and LUMA_CALENDAR.fullmatch(url):
            yield url.rstrip('/'),str(org.get('name') or '')


def suggestions(doc,relevant):
    """Una ciudad puede mostrar un capítulo nuevo antes de que tengamos su primera cita."""
    import panorama
    for row in panorama.structured(str(doc[2])):
        url = row.get('url')
        if not isinstance(url,str) or not LUMA_EVENT.fullmatch(url):continue
        name = str(row.get('name') or '')
        hosts = list(calendars(row))
        campus = CAMPUS.search(name) or any(CAMPUS.search(label) for _,label in hosts)
        if relevant(name) or campus:yield url,'official'
        if campus:
            for host,_ in hosts:
                if host!=url.rstrip('/'):yield host,'luma_calendar'


def remembered(c):
    """Reutilizar JSON-LD ya acreditado, incluso después de salir del listado de ciudad."""
    rows = c.execute("""SELECT ev.source_url,d.body FROM events ev
        JOIN evidence e ON e.id=(SELECT max(id) FROM evidence
            WHERE event_id=ev.id AND source_url=ev.source_url AND field_path='start' AND method='structured')
        JOIN documents d ON d.digest=e.document_sha256
        WHERE ev.source_url LIKE 'https://luma.com/%' AND ev.verified_at IS NOT NULL
          AND (ev.status='active' OR (ev.status='archived' AND ev.state='past'))
          AND julianday(ev.end)>=julianday(?)-400""",(str(descubrir.today()),))
    for url,raw in rows:
        try:row = json.loads(raw)
        except (ValueError,TypeError):continue
        if not isinstance(row,dict) or row.get('@type')!='Event' or row.get('url')!=url:continue
        for calendar,_ in calendars(row):
            if calendar!=url.rstrip('/'):yield calendar


def upcoming(src,doc,relevant):
    import panorama
    expected = src['url'].rstrip('/')
    if doc[0].rstrip('/')!=expected or not LUMA_CALENDAR.fullmatch(expected):return
    for row in panorama.structured(str(doc[2])):
        if not any(url==expected for url,_ in calendars(row)):continue
        url = row.get('url')
        if not isinstance(url,str) or not LUMA_EVENT.fullmatch(url):continue
        if relevant(str(row.get('name') or '')):yield url
