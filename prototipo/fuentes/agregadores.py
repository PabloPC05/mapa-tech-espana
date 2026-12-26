"""Índices públicos → enlaces → convocatoria. Solo el último paso puede acreditar."""
from collections import Counter
import turnos
from datetime import datetime, timedelta
from urllib.parse import unquote, urlsplit
from uuid import uuid4
import json
import re

from bs4 import BeautifulSoup
from defusedxml import ElementTree
from icalendar import Calendar

import canales
import competiciones
import conectores
import descubrir
import ediciones
import estilos
import evidencia
import geografia
import menciones
import panorama
from organizaciones import REGIONES
import plataformas
import revision
import student

# Presupuesto propio, después de los canales. Incluye las páginas intermedias.
ROOTS = 16
LIMIT = 28
DOMAIN = 5
AGENDA_ROOTS = 10
AGENDA_DETAILS = 18
AGENDA_TIMEOUT = 23
HACK = re.compile(r'\b(?:hack(?!er\b)\w*|datath[oó]n|game ?jam|femhack|ctfs?)\b',re.I)
MEETING = re.compile(r'\b(?:taller\w*|workshop|encuentro|jornadas?|meetup|concurso|competici[oó]n|'
                     r'olimp[ií]ad\w*|charla|conferencia|seminario|curso|feria|reto)\b',re.I)
TOPIC = re.compile(r'inform[aáà]tica|videojuego|inteligencia artificial|programaci[oó]|emprendimiento|'
                   r'ciberseguridad|rob[oó]tica|rediris|\b(?:ia|ai|python|software|datos)\b',re.I)
REPORT = re.compile(r'graduaci[oó]n|premiados?|ganador|ganan\b|resultados|crónica|éxito de participación|'
                    r'se celebró|ha tenido lugar|clausura de|entrega de premios|recap',re.I)
CANCELLED = re.compile(r'\b(?:cancelad[ao]s?|aplazad[ao]s?|pospuest[ao]s?|se (?:cancela|aplaza|pospone)|postponed|cancelled)\b',re.I)
OFFICIAL = re.compile(r'^(?:sitio web|web (?:oficial|de la hackat[oó])|bases completas|'
                      r'inscripciones|inscríbete|página (?:oficial|del evento))$',re.I)


def relevant(label):
    return not REPORT.search(label) and (HACK.search(label) or panorama.CTF.search(label)
           or MEETING.search(label) and (TOPIC.search(label) or descubrir.COMPUTING_TITLE.search(label)))


# Symposium publica los eventos de cada universidad en /sitemap.xml. El índice
# mezcla años y enlaza también a webs ajenas. Solo la ficha Event puede acreditar.
CAMPUS_EXCLUDE = re.compile(
    r'\b(?:tesis|doctoral(?:es)?|doctorado|graduaci[oó]n|procedimiento|tr[aá]mites?|matr[ií]cula|examen|convocatoria de becas|'
    r'puertas abiertas|portes obertes|open day|congreso|congress|seminari\w*|investigadores|'
    r'inscripci[oó]n (?:de |para )?(?:empresas|patrocinadores|expositores)|'
    r'exposici[oó]n|teatro|concierto|deportiv\w*|ajedrez|innovaci[oó]n educativa|formaci[oó]n docente)\b',re.I)
CAMPUS_TECH = re.compile(
    r'\b(?:hackath?[oó]n\w*|datath[oó]n|ctfs?|game ?jam|cyberchallenge|install party|'
    r'cibersegur\w+|rob[oó]tica|videojuegos?|inteligencia artificial|mlops|python|'
    r'ia|emprend\w+|start ?ups?|inform[aáà]tica|telecomunicaciones|impresi[oó]n 3d|dise[nñ]o 3d|'
    r'programaci[oó]n (?:con|en|de robots)|(?:concurso|competici[oó]n|olimpiada) de programaci[oó]n|'
    r'olimpiada.*industriales?)\b',re.I)
CAMPUS_MEETING = re.compile(
    r'\b(?:jornadas?|conferencias?|charlas?|taller\w*|workshop|encuentro|concurso|feria|'
    r'caf[eé] con|olimp[ií]ad\w*|competici[oó]n|reto|curso|ponencia|hackath?[oó]n\w*|'
    r'datath[oó]n|ctfs?|game ?jam|cyberchallenge|install party)\b',re.I)


def campus_topic(label):
    return (not REPORT.search(label) and not CAMPUS_EXCLUDE.search(label)
            and CAMPUS_TECH.search(label) and (CAMPUS_MEETING.search(label)
            or re.search(r'\b(?:estudiant\w+|alumn\w+|mlops|agentes ia|robots?|datos|algoritmos?)\b',label,re.I)))


# La mención en una tarifa, en créditos o en la biografía del ponente no vale.
CAMPUS_PUBLIC = re.compile(
    r'\b(?:(?:destinad[ao]s? a|orientad[ao]s? hacia|dirigid[oa]s? principalmente al?|'
    r'destinatarios?:|dirigid[ao]:) (?:los |el )?(?:estudiantes|alumnado|alumnos)|'
    r'una invitación a estudiantes para|pensada para inspirar a los estudiantes|actividad adecuada para público:? (?:bachillerato, |general y )?universitario|'
    r'dirigid[ao]s? al personal investigador, estudiantado|'
    r'reuniremos a (?:\w+, ){1,3}estudiantes|'
    r'reúne a participantes con perfiles diversos, desde estudiantes|'
    r'(?:equipos de estudiantes deberán|\d+ alumnos competirán))\b',re.I)
STUDENT_ORGANIZER = re.compile(
    r'\borganiza(?:d[ao]s? por|n?:) (?:los |las |la |una )?(?:estudiantes|alumnos|'
    r'(?:asociación|delegación) de (?:estudiantes|alumnos)|asociación estudiantil)\b',re.I)


def campus_scope(name,text,row,mark,organizations):
    description = conectores.clean(row.get('description'))
    organizer = row.get('organizer')
    if isinstance(organizer,dict) and isinstance(organizer.get('url'),str):
        key = (estilos.norm(str(organizer.get('name'))),canales.canonical(organizer['url']))
        if organizations.get(key):
            return ('organizer',ediciones.Markup(mark.raw,mark.selector+'.organizer')),organizations[key]
    for entry in organizer if isinstance(organizer,list) else [organizer]:
        if not isinstance(entry,dict) or entry.get('@type')!='Organization':continue
        if found:=menciones.organizer(conectores.clean(entry.get('name')),organizations,structured=True):
            return ('organizer',ediciones.Markup(mark.raw,mark.selector+'.organizer')),found[0]
    for part in (description,text):
        if found:=menciones.organizer(part,organizations,title=name):
            quote = ediciones.Markup(mark.raw,mark.selector+'.description') if part==description else found[1]
            return ('organizer',quote),found[0]
    if row.get('audience'):
        scope = ediciones.eligibility({},'',({'audience':row['audience']},mark),name)
        if scope and not ediciones.OPEN.search(description):return scope,None
    for part,citation in [(description,'description'),(text,None)]:
        for sentence in re.split(r'(?<=[.!?])\s+',part):
            if re.search(r'créditos?|\bECTS\b|tarifa|descuent|becas?|\bno\b|pasad[ao]',sentence,re.I):continue
            if re.search('anterior',sentence,re.I) and not re.match('en esta edición,',sentence,re.I):continue
            if re.search(r'\b(?:primaria|infantil)\b',sentence,re.I):continue
            quote = ediciones.audience(sentence)
            if not quote and (match:=CAMPUS_PUBLIC.search(sentence)):quote = match[0]
            if quote:
                proof = ediciones.Markup(mark.raw,mark.selector+'.description') if citation else quote
                return ('audience',proof),None
    # Un organizador sin identidad verificable no puede acreditar un alta por sí solo.
    if STUDENT_ORGANIZER.search(' '.join((name,description,text))):return None,None


# Lo que una universidad convoca en su propia agenda es ambiente universitario,
# salvo que la ficha lo reserve a otro público. Decisión de alcance de la ronda 4.
RESERVED = re.compile(
    r'\b(?:(?:dirigid[ao]s?|destinad[ao]s?|orientad[ao]s?|pensad[ao]s?|formaci[oó]n|exclusiv[ao](?:mente)?|solo|sólo|adreçad[ae]s?|'
    r'invita(?:n|mos)?|convoca(?:n|mos)?|ofrece(?:mos|n)?|destinatari[oa]s?:?|público objetivo:?)(?: (?:exclusivamente|especialmente|principalmente|al?|para|els?|los|las|el|la|les|de|del)){0,4} '
    r'(?:profesor\w*|professor\w*|docentes?|PDI|PAS|PTGAS|personal|investigador\w*|doctorand\w*|empresas?|empresari\w*|profesionales|professionals|'
    r'directiv\w*|emplead\w*|egresad\w*|alumni|antigu\w*|mayores|familias|escolares|colegios|orientadores|periodistas|personas en puestos|responsables de|abogad\w*|médic\w*|sanitari\w*)|'
    r'(?:exclusiv[ao]|solo|sólo) (?:para )?(?:invitad\w+|soci\w+|miembros)|(?:por|con) invitación|'
    r'actividad adecuada para público:?(?! [^.:]*(?:universitari|general))|(?:tareas|práctica|innovación|formación) docentes?|futur[oa]s docentes|'
    r'no (?:está |es |se )?(?:dirigid|destinad|abiert)[ao]s?|tarifas?|(?:educación|alumnado de|estudiantes de) (?:primaria|infantil|la ESO|ESO)|'
    r'plan de formación del (?:PDI|profesorado|personal)|formación (?:docente|permanente|del profesorado|continua))\b',re.I)
ADMISSION = re.compile(r'\b(?:m[aá]ster\w*|grados?|postgrados?|posgrados?|admisi[oó]n|sesi[oó]n informativa|webinar|'
                       r'secundaria|bachillerato|ESO|primaria|escolar\w*|campamento|campus de verano|niñ[oa]s|infantil|informe|educativ[ao]|online|en línia|en línea|silver economy|intergeneracional|aulas que emprenden)\b',re.I)


SITE = re.compile(r'\b(?:aulas?|auditori\w*|sal[aóo]n?\w*|facultad|facultat|escuela|escola|laboratorio\w*|edificio|edifici|'
                  r'campus|biblioteca|paraninfo|pabellón|rectorado|ETS\w*|EPS\w*)\b',re.I)
# Una charla que solo menciona la IA puede ser de derecho o de historia. Sin público
# declarado, la IA necesita práctica o ir acompañada de otra materia técnica.
AI_ONLY = re.compile(r'\b(?:ia|inteligencia artificial)\b',re.I)
PRACTICE = re.compile(r'\b(?:taller\w*|workshop|concurso|competici[oó]n|reto|hackath?[oó]n\w*|datath[oó]n|agentes ia|agentes de ia|'
                      r'robots?|ingenier\w*|algoritmos?|machine learning|llms?|open ?source|software)\b',re.I)


def paid_course_risk(name,text):
    # «Fin de curso» identifica el momento del acto, no un curso de formación.
    label = re.sub(r'\bfin de curso\b','',name,flags=re.I)
    return re.search(r'\bcursos?\b',label,re.I) and not re.search(r'gratuit[ao]|sin coste',name+' '+text,re.I)


def campus_open(url,name,text):
    from cobertura import institution
    if not institution(None,url) or RESERVED.search(name+'. '+text) or ADMISSION.search(name):return
    if CAMPUS_TECH.search(AI_ONLY.sub('',name)) or PRACTICE.search(name):
        return dict(eligibility=('audience',ediciones.Markup(url,'agenda de la universidad')))


def symposium_html(c,doc,organizations=None):
    """Ficha breve de Symposium. El calendario sin año solo sirve para contrastar la fecha."""
    url,_,soup = doc
    blocks = soup.select('ul.ag_event')
    if len(blocks)!=1 or not re.fullmatch(r'/agenda/show_event/\d+/[^/]+\.html',urlsplit(url).path):return
    block = blocks[0]
    title = block.select_one('.ag_title h1')
    description = block.select_one('.ag_description')
    venue = block.select_one('.ag_place')
    dates_node = block.select_one('.ag_date')
    if not all((title,description,venue,dates_node)):return
    name = student.plain(title)
    text = student.plain(description)
    if not campus_topic(name) or CANCELLED.search(student.plain(block)) or ONLINE.search(text):return
    if re.search(r'\bcurso\b|\d+\s*(?:€|euros\b)',name+' '+text,re.I):return
    day = dates(text,description,None,None)
    if not day or day.start!=day.end or not isinstance(day.citation,str):return
    checks = re.findall(r'\b(\d{1,2}) (?:de )?('+evidencia.MONTH+r')',student.plain(dates_node),re.I)
    if len(checks)!=2 or any(not re.match(r'0?'+str(int(d))+r' de '+re.escape(month)+r'\b',day.citation,re.I)
                             for d,month in checks):return
    place_label = student.plain(venue)
    campus = re.search(r'\bCampus de ([\w -]+)$',place_label,re.I)
    city = geografia.CITY_KEYS.get(estilos.norm(campus[1])) if campus else None
    if not city or campus[0] not in text:return
    # Preferir el enlace propio. Sin él, exigir nombre inequívoco dentro de la universidad.
    labels = [student.plain(p) for p in description.select('p') if student.plain(p).startswith('Organiza:')]
    if len(labels)!=1:return
    label = labels[0].partition(':')[2].strip()
    owners = canales.own_domains(c)
    found = {}
    for anchor in description.select('a[href]'):
        href = descubrir.public_url(anchor['href'],url)
        ident = owners.get(canales.normalized_host(href)) if href else None
        if not ident:continue
        org = c.execute("SELECT name FROM organizations WHERE id=? AND status='active' AND verified_at IS NOT NULL",
                        (ident,)).fetchone()
        if not org:continue
        names = [org[0],*re.findall(r'\(([^()]+)\)',org[0])]
        aliases = names+[re.sub('Artificial Intelligence','AI',n,flags=re.I) for n in names]
        if estilos.norm(label) in {estilos.norm(n) for n in aliases}:
            found[ident] = org[0],ediciones.Markup(str(anchor),'.ag_description a[href]')
    if not found and (match:=menciones.organizer(labels[0],organizations)):
        (ident,organizer),quote = match
        found[ident] = organizer,quote
    if len(found)!=1:return
    ident,(organizer,proof) = found.popitem()
    item = dict(name=name,url=url,start=day.start,end=day.end,city=city,type=panorama.category(name))
    fields = dict(name=(name,name),url=(url,ediciones.Markup(url,'URL final')),type=(item['type'],name),
                  eligibility=('organizer',labels[0]),organizer=(organizer,labels[0]),organizationId=(ident,proof),
                  city=(city,place_label),start=(day.start,day.citation),end=(day.end,day.citation))
    return item,fields,[]


def campus_location(row,mark):
    loc = row.get('location')
    if not isinstance(loc,dict) or not isinstance(loc.get('address'),dict):return
    address = loc['address']
    if geografia._country(address.get('addressCountry')) not in geografia._COUNTRIES:return
    venue = str(loc.get('name') or '')
    locality = str(address.get('addressLocality') or '')
    if re.search(r'\bonline\b|virtual|simultáneamente|multicampus|vía zoom',venue+' '+locality,re.I):return
    # Hay salas en addressLocality y direcciones completas en name. No escoger
    # una sede si el campus y el municipio estructurado se contradicen.
    city,_ = geografia.event_place(row)
    named,campuses = {city} if city else set(),{}
    for part in re.split(r'[,()]',venue):
        label = re.sub(r'^\d{5} | (?-i:[A-Z]{3,6})$','',part.strip(),flags=re.I)
        campus = re.sub(r'^campus (?:de )?','',label,flags=re.I)
        if town:=geografia.CITY_KEYS.get(estilos.norm(campus)):
            if campus==label:named.add(town)
            else:campuses[town] = bool(re.match('campus de ',label,re.I))
    if len(named)>1 or len(campuses)>1 or not (named or campuses):return
    city = next(iter(named or campuses))
    if named and campuses and city not in campuses:
        town,explicit = campuses.popitem()
        # «Campus Rabanales, Córdoba» no es Rabanales de Zamora. «Campus de
        # Fuenlabrada» precisa el «Madrid» que rellena la plantilla.
        if explicit:
            from territorio import PROVINCE
            if PROVINCE.get(town)!=PROVINCE.get(city):return
            city = town
    return city,dict(city=(city,ediciones.Markup(mark.raw,mark.selector+'.location')))


def campus_country(row,mark):
    """Sede presencial en España sin municipio reconocible. Se publica sin ciudad, nunca con una supuesta."""
    loc = row.get('location')
    address = loc.get('address') if isinstance(loc,dict) else None
    if not isinstance(address,dict) or geografia._country(address.get('addressCountry')) not in geografia._COUNTRIES:return
    label = f"{loc.get('name') or ''} {address.get('addressLocality') or ''}"
    if not SITE.search(label) or re.search(r'\bonline\b|virtual|simultáneamente|multicampus|vía zoom|teams',label,re.I):return
    proof = ediciones.Markup(mark.raw,mark.selector+'.location')
    return None,dict(country=('ES',proof),modality=('presencial',proof))


def links(src,doc):
    """Los títulos, fechas y lugares del listado solo sirven para seleccionar enlaces."""
    _,raw,soup = doc
    kind = src['adapter']
    matches = campus_topic if src.get('agenda') else relevant
    if kind=='universidad':yield from soup
    elif kind=='adabyron':yield from plataformas.regionals(doc)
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
            if row.get('status','publish')=='publish' and not row.get('hide_from_listings') and matches(conectores.clean(row.get('title'))):
                yield row.get('url')
    elif kind=='rss':
        for row in panorama.rss_items(raw):
            if relevant(conectores.clean(row.findtext('title'))):yield row.findtext('link')
    elif kind=='sitemap':
        root = ElementTree.fromstring(raw)
        if not root.tag.endswith('urlset'):raise ValueError('Sitemap no reconocido')
        cutoff = str(descubrir.today()-timedelta(days=120))
        rows = root.findall('{*}url')
        for row in (rows[:500] if src.get('agenda') else reversed(rows)):
            href = row.findtext('{*}loc') or ''
            stamp = descubrir.iso_day(row.findtext('{*}lastmod'))
            if stamp and stamp<cutoff:continue
            label = unquote(href.rstrip('/').split('/')[-1]).replace('-',' ')
            if src.get('agenda') and not re.fullmatch(r'/\d+/detail/[^/]+\.html',urlsplit(href).path):continue
            if matches(label):yield href
    else:raise ValueError('Índice desconocido')


def candidates(src,doc):
    if src['adapter']=='jsonld' and doc[0] in ('https://luma.com/madrid','https://luma.com/barcelona'):
        yield from plataformas.suggestions(doc,relevant)
        return
    kind = src['adapter']
    child = 'news' if src.get('news') else 'mirror' if kind=='hackathonspain' else 'official'
    if src.get('agenda'):child = 'campus'
    for href in links(src,doc):
        url = descubrir.public_url(href,doc[0])
        if not url or len(url)>1024:continue
        host = estilos.host(url).removeprefix('www.')
        if canales.RESTRICTED.search(host):continue
        if host in ('docs.google.com','forms.gle','forms.office.com') or host.endswith('.typeform.com'):continue
        if '/forms/' in urlsplit(url).path:continue
        if host in ('mlh.com','mlh.io','hackathonspain.com') and child!='mirror':continue
        if kind!='universidad' and (src.get('agenda') or kind in ('sitemap','rss','hackathonspain')) and estilos.host(url)!=estilos.host(doc[0]):continue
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


def dates(text,body,row,mark,*,past=False):
    if row and row.get('startDate'):
        start = descubrir.iso_day(row['startDate'])
        end = descubrir.iso_day(row.get('endDate',row['startDate']))
        if not start or not end or end<start:raise ediciones.Conflict('invalid_dates')
        if not past and end<str(descubrir.today()):raise ediciones.Conflict('past')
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


# Reglas para prosa de convocatorias. Las agendas estructuradas mantienen su contrato.
INVITED = re.compile(
    r'\b(?:(?:destinad[ao]s?|dirigid[oa]s?|orientad[ao]s?|abiert[ao]|obert[ae]|adreçad[ae]) '
    r'(?:especialmente |principalmente )?al? (?:los |las |els |les )?'
    r'(?:(?:centros educativos de )?(?:educación )?(?:secundaria|bachillerato|ciclos formativos)|'
    r'estudiantado|alumnat|'+ediciones.STUDENTS+r')|'
    r'(?:reunir[áà](?: a)?|buscamos a|pensad[ao] (?:tanto )?para el) (?:\d+ )?(?:estudiantado|estudiants?|estudiantes)|'
    r'estudiantes(?: de [^.!?;]{1,140})? (?:se enfrentarán|competirán|participarán|deberán (?:resolver|desarrollar))|'
    r'(?:encuentro|reunión) de estudiantes|representantes de estudiantes|'
    r'(?:busca reunir a [^.;]{1,65}|plazas para |event[o]? que )universitarios|'
    r'(?:buscamos a los \w+ |plazas para |hackath?on que )estudiantes)\b',re.I)
INCIDENTAL = re.compile(
    r'\b(?:primaria|infantil|primària|antigu[oa]s?|ex[- ]?alumnos|egresados|alumni|'
    r'biograf[ií]a|ponente|descuent\w*|descompte|tarifa|discount|entrada|beca|premio|créditos?|ects|'
    r'asistieron|participaron|asistentes a la anterior|pasad[ao]|anterior|no|not|sin ser)\b',re.I)


def news_scope(body,text,organizations,title=""):
    """Exigir el rol junto al nombre local inequívoco o al enlace verificado del grupo."""
    if found:=menciones.organizer(text,organizations,title=title):
        (ident,name),quote = found
        return dict(eligibility=('organizer',quote),organizationId=(ident,quote),organizer=(name,quote))
    for a in body.select('a[href^="https://"]'):
        name = student.plain(a)
        org = organizations.get((estilos.norm(name),canales.canonical(a['href'])))
        if not org or not name:continue
        parent = a.find_parent(['p','li']) or a.parent
        sentence = student.plain(parent)
        if sentence.count(name)!=1:continue
        left = re.split(r'[.;!?]',sentence.partition(name)[0])[-1]
        m = re.search(r'\b(?:co)?organiza(?:n|d[ao]s? por|n?:)\s+[^.;]{0,135}$',left,re.I)
        right = re.split(r'[.;!?]',sentence.partition(name)[2])[0]
        if menciones.PREVIOUS.search(left+' '+right) or menciones.OTHER_ROLE.search(left) or re.search('gracias',left,re.I):continue
        if m:quote = m[0]+name
        elif m:=re.match(r' (?:co)?organiza(?:n|rá)?\b',sentence.partition(name)[2],re.I):
            quote = name+m[0]
        else:continue
        if quote in text:
            return dict(eligibility=('organizer',quote),organizationId=(org[0],quote),organizer=(org[1],quote))
    for sentence in re.split(r'(?<=[.!?;])\s+',text):
        if INCIDENTAL.search(sentence):continue
        quote = ediciones.audience(sentence)
        if not quote and (m:=INVITED.search(sentence)):quote = m[0]
        if quote:return dict(eligibility=('audience',quote))


CAMPUS_CITY = re.compile(r"\bCampus (?:Universitario )?(?:de |d[’'])([A-ZÁÉÍÓÚÀ][\wÀ-ÿ-]*(?: (?:de |del |la )?[A-ZÁÉÍÓÚÀ][\wÀ-ÿ-]*){0,4})")
EVENT_CITY = re.compile(r'\b(?:[Oo]limp[ií]ada|[Cc]oncurso|[Hh]ackath?[oó]n|[Cc]ompetición|[Ee]ncuentro)'
                        r'(?: [\w-]+){0,4}? de ([A-ZÁÉÍÓÚÀ][\wÀ-ÿ-]*(?: (?:de |del |la )?[A-ZÁÉÍÓÚÀ][\wÀ-ÿ-]*){0,4})')
VENUE = re.compile(r'(?:[Ll]ugar\s*:|[Ll]loc\s*:|[Ss]ede\s*:|¿Dónde\?|'
                   r'\b(?:en|a) (?:el |la |l[’\'])?(?:[Aa]ula|[Ss]ala|[Vv]estíbulo|[Ss]alón|[Pp]abellón|'
                   r'[Ee]scuela|[Ee]scola|[Ff]acultad|[Ee]dificio|[Cc]ampus|[Ss]ede|[Ii]nstituto)\b)'
                   r'[^.;!?]{1,185}')


def news_place(url,title,text,body,footers,scope):
    found = place(text,body,None)
    if ONLINE.search(text):return found
    if re.search(r'\b(?:online|en línea|virtual)\b',title,re.I):return
    venues = [m[0] for m in VENUE.finditer(text)]
    cities = {found[0]:found[1]['city'][1]} if found else {}
    for venue in venues:
        if label:=re.match(r'(?:[Ll]ugar|[Ll]loc|[Ss]ede)\s*:\s*(.+)',venue):
            if city:=geografia.CITY_KEYS.get(estilos.norm(label[1])):cities[city]=venue
        for m in re.finditer(r', ([A-ZÁÉÍÓÚÀ][\wÀ-ÿ -]{2,36}?)(?=\)|[.;]| Inscripci| Horario|$)',venue):
            if city:=geografia.CITY_KEYS.get(estilos.norm(m[1])):cities[city]=venue
    if cities:
        city = ediciones.unique(cities,'ambiguous_location')
        return city,dict(city=(city,cities[city]))
    campuses = [m[0] for m in CAMPUS_CITY.finditer(text)
                if re.match(r' (?:acogerá|será (?:la )?sede|acollirà)\b',text[m.end():],re.I)]
    for m in CAMPUS_CITY.finditer(' | '.join([title,*venues,*campuses])):
        name = re.split(' Inscripci| Horario| Fecha',m[1])[0]
        if city:=geografia.CITY_KEYS.get(estilos.norm(name)):cities[city]=m[0]
    for v in venues:
        if m:=re.search(r' de ([A-ZÁÉÍÓÚÀ][\wÀ-ÿ-]+)/([A-ZÁÉÍÓÚÀ][\wÀ-ÿ-]+)',v):
            city = geografia.CITY_KEYS.get(estilos.norm(m[1]))
            if city and city==geografia.CITY_KEYS.get(estilos.norm(m[2])):cities[city]=v
    if not cities:
        for m in EVENT_CITY.finditer(title):
            if re.search('universi',m[0],re.I):continue
            if city:=geografia.CITY_KEYS.get(estilos.norm(m[1])):cities[city]=m[0]
    if cities:
        city = ediciones.unique(cities,'ambiguous_location')
        return city,dict(city=(city,cities[city]))

    # El pie solo prueba la dirección del propio centro cuando conste como sede.
    seat = re.search(r'\b(?:[Nn]uestr[ao] (?:[Ee]scuela|[Ff]acultad|[Cc]entro) acogerá|'
                     r'en nuestr[ao] (?:[Ee]scuela|[Ff]acultad|[Cc]entro)|'
                     r'(?:[Ee]scuela|[Ff]acultad|[Cc]entro|[Ee]scola) [^.,;]{3,88}? acogerá)',text)
    for footer in footers:
        marker = seat or next((v for v in venues if any(
            len(name)>14 and name in footer for name in re.findall(
            r'(?:Escuela|Facultad|Centro|Escola) [\w ]+?(?= de la Universi|,|\.|$)',v))),None)
        if not marker:continue
        if seat and 'nuestr' not in seat[0].lower() and seat[0].removesuffix(' acogerá') not in footer:continue
        if not re.search(r'\b(?:Escuela|Escola|Facultad|Centro)\b',footer):continue
        for m in re.finditer(r'\b(\d{5})\s*[-–]?\s*([\wÀ-ÿ -]{3,40})',footer):
            for city in geografia._POSTAL.get(m[1],()):
                if re.match(re.escape(city)+r'\b',m[2],re.I):
                    cities[city]=m[0][:m.start(2)-m.start()+len(city)]
                    seat_quote = seat[0] if seat else marker
    if cities:
        city = ediciones.unique(cities,'ambiguous_location')
        return city,dict(city=(city,cities[city]),venue=(seat_quote,seat_quote))

    # Convocatoria local sin municipio. La modalidad nunca se deduce de la ausencia de ciudad.
    if re.search(r'\b(?:online|en línea|virtual|extranjero|internacional en)\b',text,re.I):return
    physical = re.search(r'\b(?:presencial(?:es)?|aforament de les aules)\b',text,re.I)
    venue = next((v for v in venues if re.search(r'\b(?:Escuela|Escola|Facultad|ETSI\w*|Campus|Universi\w+)\b',v)),None)
    if here:=re.search(r'(?:Escuela|Facultad) [^.;]{1,120} se convertirá,',text):venue=here[0]
    if not (venue or physical):return
    # Hace falta además un vínculo territorial literal. El dominio por sí solo no basta.
    country = re.search(r'\b(?:se celebrará|tendrá lugar|estudiantil) en España\b',text,re.I)
    if not country:
        if not (estilos.host(url).endswith(('.es','.cat')) or 'organizationId' in scope):return
        local = text if physical else venue
        for anchor in re.finditer(r'\b(?:Universidad|Universitat|Universidade|Facultad|Facultat) '
                                  r'(?:[\w-]+ ){0,4}(?:de |da |d[’\'])([A-ZÁÉÍÓÚÀ][\wÀ-ÿ-]+)',local):
            if geografia.CITY_KEYS.get(estilos.norm(anchor[1])):
                country = anchor
                break
        if not country and physical:
            regions = '|'.join(map(re.escape,REGIONES))
            country = re.search(r'\b(?:Universitat|Universidad) [^.;]{1,60}?\b(?:'+regions+r')\b',text)
        if not country:return
    return None,dict(country=('ES',country[0]),modality=('presencial',physical[0] if physical else venue))


def extract(doc,edition=None,*,campus=False,organizations=None,past=False):
    """Construir la ficha y sus citas sin recibir ningún dato del índice."""
    url,_,soup = doc
    if estilos.host(url) in (plataformas.ADA,plataformas.MADRID,plataformas.CANTABRIA):
        return plataformas.extract(doc,CANCELLED,edition)
    link = ediciones.Markup(url,'URL final')
    if tag:=soup.select_one('link[rel~=canonical][href]'):
        target = descubrir.public_url(tag['href'],url)
        if target and estilos.host(target)==estilos.host(url) and not campus:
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
    if CANCELLED.search(name) or re.search(r'\bsuspendid[ao]s?\b',name,re.I):return
    if campus:
        if not row or not row.get('name') or not row.get('startDate') or not row.get('url'):return
        name = conectores.clean(name)
        if not campus_topic(name):
            # Algunas fichas identifican el formato solo en la descripción.
            if (not title or not CAMPUS_TECH.search(name) or REPORT.search(name) or CAMPUS_EXCLUDE.search(name)
                    or not re.search(r'\ben est[ae] (?:conferencia|jornada|taller|encuentro)\b',
                                     conectores.clean(row.get('description')),re.I)):return
        if not row.get('endDate') or row.get('eventAttendanceMode','').split('/')[-1] not in (
                'OfflineEventAttendanceMode','OnlineEventAttendanceMode'):return
        if block:=soup.select_one('.tribe-events-single .type-tribe_events'):
            text = student.plain(block)
        elif not soup.select_one('.tribe-events-single-event-description'):
            # Symposium solo renderiza el cuerpo con JS. Descartar menús y otras fichas.
            text = ''
        description = conectores.clean(row.get('description'))
        if (CANCELLED.search(description) or ediciones.withdrawn({'name':name},description)
                or re.search(r'fechas disponibles|dos sesiones|modalidad mixta|exposición|'
                             r'seminario de investigación|curso de pago|(?:precio|coste|matrícula|tarifa|inscripción)'
                             r'[^.]{0,20}\b[1-9]\d*(?:[.,]\d+)?\s*(?:€|euros\b)',description+' '+text,re.I)):return
        if 'OfflineEventAttendanceMode' in row['eventAttendanceMode'] and ONLINE.search(description+' '+text):return
        offers = row.get('offers',[])
        if isinstance(offers,dict):offers = [offers]
        if any(isinstance(o,dict) and o.get('price') not in (None,0,'0','0.00') for o in offers):return
        if paid_course_risk(name,description):return
    if row and title and estilos.norm(name)!=estilos.norm(title):return
    if not row and (len(body.select('h1'))>1 or body.select_one('article + article')):return
    if (not campus and not relevant(name or text[:130])) or ediciones.withdrawn({'name':name},text) or conectores.EXCLUDE.search(name):return
    if CANCELLED.search(student.plain(soup)):return
    ld = (row,mark) if row else None
    if campus:
        result = campus_scope(name,text,row,mark,organizations if organizations is not None else {})
        if not (result and result[0]) and 'OfflineEventAttendanceMode' in str(row.get('eventAttendanceMode')):
            fallback = campus_open(url,name,description+' '+text)
            if fallback:result = fallback['eligibility'],None
        if not result:return
        scope,org = result
        text = description+' '+text
    else:scope = ediciones.eligibility({},text,ld,name)
    if not scope and not campus:
        if ediciones.OPEN.search(text) or (row and ediciones.OPEN.search(str(row.get('description')))):return
        if re.search(r'descuento|discount|tarifa|beca para|no (?:es |está )?dirigid',text,re.I):return
        # Equivalente a audienceType en una ficha con pregunta y respuesta literales.
        target = re.search(r'¿A quién va dirigido\?[\s\u200b]*'+ediciones.STUDENTS+r'\b',text,re.I)
        if target:scope = 'audience',target[0]
        elif not re.search(r'\b'+ediciones.STUDENTS+r'\b',text,re.I):return
    d = dates(text,body,row,mark,past=bool(past and campus and org))
    if campus and d:
        # Una errata de año coloca el acto a varios cursos vista.
        if d.start>str(descubrir.today()+timedelta(days=450)):return
        for other in ediciones.prose(description):
            if other.expected or (other.start and (other.start,other.end)!=(d.start,d.end)):return
    if campus and 'OfflineEventAttendanceMode' in str(row.get('eventAttendanceMode')):
        location = campus_location(row,mark)
        if not row.get('location') and title:
            from campus import venue_label
            location = venue_label(url,soup)
        elif not location:location = campus_country(row,mark)
    else:
        try:location = place(text,body,ld)
        except ediciones.Conflict as exc:
            if str(exc)!='unverified_location':raise
            location = None
    category = 'Hackathons' if HACK.search(name) and not panorama.CTF.search(name) else panorama.category(name)
    if campus and re.search(r'\bjornadas?\b',name,re.I):category = 'Conferencias'
    item = dict(name=name,url=url,type=category)
    name_quote = mark if row and row.get('name') else name
    fields = dict(name=(name,name_quote),url=(url,link),type=(category,name_quote))
    missing = [] if name else ['name']
    if scope:fields['eligibility'] = scope
    elif campus:missing.append('organizer')
    else:missing.append('audience')
    if campus and org:
        fields['organizer'] = (org[1],scope[1])
        fields['organizationId'] = (org[0],scope[1])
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


def verified_organizations(c,url=None):
    organizations = menciones.Catalog(c,url)
    for ident,name,website in c.execute("""SELECT id,name,website FROM organizations
            WHERE status='active' AND verified_at IS NOT NULL AND website IS NOT NULL"""):
        key = estilos.norm(name),canales.canonical(website)
        organizations[key] = None if key in organizations else (ident,name)
    return organizations


def ingest(c,doc,blocked=(),edition=None,*,campus=False):
    organizations = verified_organizations(c,doc[0]) if campus else {}
    try:
        if campus and doc[2].select_one('ul.ag_event'):result = symposium_html(c,doc,organizations)
        elif campus:
            from campus import detail
            result = detail(doc,organizations,past=True)
        else:result = extract(doc,edition)
    except ediciones.Conflict:return 'discarded'
    if not result:return 'discarded'
    return save(c,doc,result,blocked,campus=campus)


def news_duplicate(c,item,old,doc):
    """Solo cruzar fichas de noticias. Dos sedes o dos sesiones no son el mismo acto."""
    if not item.get('start') or item['start']!=old['start'] or item.get('end')!=old['end']:return False
    if item.get('city') and old['city'] and item['city']!=old['city']:return False
    if not c.execute("SELECT 1 FROM sqlite_master WHERE name='news_pages'").fetchone():return False
    urls = canales.canonical(item['url']),canales.canonical(old['source_url'])
    pages = c.execute("SELECT key,parent,kind FROM news_pages WHERE key IN (?,?)",urls).fetchall()
    if not any(r['kind']=='article' for r in pages):return False
    if competiciones.also_announced(c,item,old,doc):return True
    # El salto a la web propia también funciona si se procesó primero el artículo.
    if any(r['parent'] and canales.canonical(r['parent']) in urls for r in pages if r['kind']=='series'):return True
    if not isinstance(doc[2],str) and any(canales.canonical(a['href'])==urls[1]
            for a in doc[2].select('a[href^="https://"]')):return True
    if canales.title_key(item['name'])==canales.title_key(old['name']):return True

    def words(title):
        aliases = {'hackaton':'hackathon','hackato':'hackathon',
                   'estudiants':'estudiantes','trobada':'encuentro','jornades':'jornadas',
                   'formacio':'formacion','programacio':'programacion','edicio':'edicion'}
        tokens = [estilos.norm(t) for t in re.findall(r'\w+',title)]
        return {aliases.get(t,t) for t in tokens if len(t)>=3 and not t.isdigit()}
    a,b = words(item['name']),words(old['name'])
    shared = a & b
    branded = any(len(t)>=6 and ('hack' in t or t.endswith(('thon','ctf')))
                  and t not in ('hackathon','hackers','datathon','hackathons') for t in shared)
    if branded:return True
    # Marcas compuestas como BitsxLaMarató. Una palabra genérica o el nombre
    # de la universidad no identifican por sí solos la misma actividad.
    for token in re.findall(r'\b\w{7,}\b',item['name']+' '+old['name']):
        if re.search(r'[a-z][A-Z]',token) and estilos.norm(token) in shared:return True
    common = shared-{'para','los','las','els','les','del','dels','con','una','por','per','edicion',
                     'universidad','universitat','estudiantes','escuela','facultad','campus'}
    if not (item.get('city') and old['city']) and len(common)<3:return False
    return len(common)>=2 and (a<=b or b<=a or len(common)>=3 and len(shared)>=min(len(a),len(b))*.7)


def bare(title):
    return estilos.norm(re.sub(r'^\W*(?:jornada|ponencia|conferencia|charla|taller|encuentro)\b','',title,flags=re.I))


def save(c,doc,result,blocked=(),*,campus=False):
    item,fields,missing = result
    org = fields.get('organizationId',(None,))[0]
    key = canales.canonical(item['url'])
    if key in blocked:return 'duplicate'
    if item.get('end') and item['end']<str(descubrir.today()):
        if org and (not missing or tuple(missing)==('location',)):
            import prosa
            dates = ediciones.Dates(item['start'],item['end'],fields['start'][1])
            prosa.activity(c,org,doc,item['name'],fields['organizationId'][1],dates,name_quote=fields['name'][1])
        return 'discarded'
    matches = []
    for old in c.execute("""SELECT id,name,start,end,source_url,status,status_reason,organization_id,
                         json_extract(payload,'$.seriesId') series_id,
                         json_extract(payload,'$.city') city FROM events
                         WHERE status!='archived' OR start=?""",(item.get('start'),)):
        same = canales.canonical(old['source_url'])==key
        similar = estilos.norm(old['name'])==estilos.norm(item['name'])
        if campus:similar = canales.title_key(old['name'])==canales.title_key(item['name'])
        exact = similar and old['start']==item.get('start') and old['city']==item.get('city')
        # La misma universidad a veces publica «Jornada X» y «Ponencia X» para un solo acto.
        exact |= (campus and old['start']==item.get('start') and old['city']==item.get('city')
                  and estilos.host(old['source_url'])==estilos.host(item['url']) and bare(old['name'])==bare(item['name']))
        if not same and (exact or news_duplicate(c,item,old,doc)):return 'duplicate'
        if same and (old['status']!='archived' or exact):matches.append(old)
    if matches:
        if len(matches)>1:return 'duplicate'
        old = matches[0]
        withdrawn = old['status']=='quarantine' and str(old['status_reason']).startswith('aggregate_')
        if old['organization_id']!=org or old['series_id'] or not (old['status']=='active' or withdrawn):return 'duplicate'
        if estilos.norm(old['name'])!=estilos.norm(item['name']):return 'discarded'
        ident = old['id']
    else:ident = uuid4().hex
    if missing:
        student.hold(c,'event',item['url'],'aggregate_missing_'+missing[0],item)
        return 'review'
    if campus:
        # La URL de la convocatoria identifica una sola sesión en estas agendas.
        # No convertirla en raíz de serie y volver a sondearla por dos vías.
        item['occurrence'] = item['url']
        fields['occurrence'] = fields['url']
    student.save_event(c,ident,item,org,doc,fields)
    for ticket, in c.execute(f"SELECT ticket FROM ({revision.OPEN}) WHERE reason GLOB 'aggregate_missing_*' AND source=?",
                             (item['url'],)).fetchall():
        revision.close(c,ticket,'verified','sistema','convocatoria completa',ident)
    return 'verified'


def doubt(c,src,doc,result):
    """Una página que ya no respalda su ficha la retira. Sin cancelación expresa, a la segunda lectura."""
    keys = {canales.canonical(src['url']),canales.canonical(doc[0])}
    rows = [r['id'] for r in c.execute("""SELECT id,source_url FROM events WHERE status='active'
            AND (organization_id IS NULL OR EXISTS (SELECT 1 FROM evidence WHERE event_id=events.id
                AND field_path='organizationId' AND source_url=events.source_url))
            AND json_extract(payload,'$.seriesId') IS NULL AND end>=?""",(str(descubrir.today()),))
            if canales.canonical(r['source_url']) in keys]
    if not rows:return result
    states = {str(row.get('eventStatus')).split('/')[-1] for row in panorama.structured(str(doc[2]))}
    cancelled = CANCELLED.search(doc[1]) or states & {'EventCancelled','EventPostponed'}
    if not cancelled and src.get('result')!='doubt':return 'doubt'
    reason = 'aggregate_cancelled' if cancelled else 'aggregate_unsupported'
    for ident in rows:
        c.execute("UPDATE events SET status='quarantine',status_reason=?,checked=? WHERE id=?",(reason,student.now(),ident))
    return 'withdrawn'


def read_agenda(src):
    if src['adapter']=='universidad':
        import campus
        return campus.read(src)
    if src['adapter']!='campus':return canales.read(src)
    # student.document descarta XML, pero la plantilla breve es XHTML con prólogo XML.
    raw,url = estilos.fetch(src['url'])
    soup = BeautifulSoup(raw,'html.parser')
    return url,student.plain(soup),soup


def read_batch(sources,agenda):
    def reader(src):
        return competiciones.read(src) if src['adapter']=='competicion' else canales.read(src)
    yield from turnos.read(sources,read_agenda if agenda else reader,
                           AGENDA_TIMEOUT if agenda else None)

def run(c,sources,stats,blocked,seen,*,agenda=False):
    for src,doc in read_batch(sources,agenda):
        url,kind = src['url'],src['adapter']
        result = 'index'
        quiet = candidates_found = 0
        via = 'convocatorias' if kind in ('official','campus') else 'agenda'
        if not isinstance(doc,Exception):
            c.execute('SAVEPOINT aggregate')
            try:
                fingerprint = turnos.digest(doc)
                import comunidades_locales
                comunidades_locales.observe(c,doc)
                if src.get('result')=='discarded' and turnos.discarded(c,via,url,fingerprint):
                    result = 'discarded'
                    stats['unchanged'] += 1
                elif kind=='competicion':
                    candidates_found = competiciones.ingest(c,doc[3],stats)
                elif kind in ('official','campus'):
                    if agenda and estilos.host(doc[0])!=estilos.host(url):
                        result = 'discarded'
                    elif canales.canonical(doc[0]) in blocked:
                        result = 'duplicate'
                    else:
                        # La extracción limpia el árbol. Conservar la página para la comprobación.
                        page = doc[0],doc[1],BeautifulSoup(str(doc[2]),'html.parser')
                        edition = None
                        if url.rstrip('/')==doc[0].rstrip('/') and (link:=plataformas.edition_link(doc)):
                            edition = student.document(link)
                            if edition[0]!=link:raise ValueError('Edición redirigida')
                            if CANCELLED.search(edition[1]):page = page[0],edition[1],page[2]
                        result = ingest(c,doc,blocked,edition,campus=agenda)
                        if result in ('discarded','review'):result = doubt(c,src,page,result)
                else:
                    if url==plataformas.OIE:plataformas.hosts(c,doc)
                    for position,(href,child) in enumerate(candidates(src,doc)):
                        candidates_found += 1
                        key = canales.canonical(href)
                        if key in blocked or key==canales.canonical(doc[0]):continue
                        if child in ('official','campus'):seen.add(key)
                        priority = 0 if kind in ('mlh','tribe','ical','jsonld','news','mirror') else 1 if HACK.search(href) else 2
                        if agenda:
                            # El orden editorial solo decide la prioridad. Nunca fecha ni acredita.
                            priority = position + (0 if HACK.search(href) or re.search(
                                'olimpiad|estudiant|alumn|emprend',href,re.I) else 100)
                        c.execute("""INSERT INTO aggregate_pages(key,url,kind,seen,priority) VALUES(?,?,?,?,?)
                            ON CONFLICT(key) DO UPDATE SET seen=excluded.seen,
                            priority=min(priority,excluded.priority)""",(key,href,child,student.now(),priority))
                quiet = turnos.observe(c,via,url,student.now(),candidates_found or result=='verified',fingerprint)
            except turnos.Deferred:
                c.execute('ROLLBACK TO aggregate')
                raise
            except Exception as exc:
                c.execute('ROLLBACK TO aggregate')
                doc = exc
            finally:c.execute('RELEASE aggregate')
        if isinstance(doc,Exception):result = 'failed'
        stats[result] += 1
        student.monitored(c,dict(url=url,adapter='aggregate_'+kind),doc)
        failures = src.get('failures',0)+1 if result=='failed' else 0
        hours = turnos.window('agenda') if quiet else 12
        if kind=='luma_calendar':hours = 16
        elif kind in ('official','news','mirror','campus'):
            hours = turnos.window('convocatorias') if result in ('verified','doubt','withdrawn') else 168
        if kind=='campus' and result in ('discarded','duplicate'):hours = 24*60
        if failures:
            hours = min(24*7,6*2**min(failures,6))
            if agenda or src.get('result') in ('verified','doubt'):hours = min(hours,turnos.HOURS*2**max(0,min(failures-2,6)))
        now = datetime.fromisoformat(student.now())
        c.execute("""UPDATE aggregate_pages SET last_read=?,next_read=?,failures=?,result=?
                     WHERE key=?""",(now.isoformat(),(now+timedelta(hours=hours)).isoformat(),
                     failures,result,canales.canonical(url)))
        c.commit()


def refresh(c,config):
    """La ausencia en un listado solo envejece la pista. Nunca cambia una ficha."""
    import operacion
    if config.get('comunidades_locales'):
        import comunidades_locales
        comunidades_locales.setup(c)
    if not (config.get('comunidades_locales') or config.get('agregadores') or config.get('agendas') or config.get('descubridores')):return
    c.execute("""CREATE TABLE IF NOT EXISTS aggregate_pages(key TEXT PRIMARY KEY,url TEXT NOT NULL,
        kind TEXT NOT NULL,seen TEXT NOT NULL,last_read TEXT,next_read TEXT,
        failures INTEGER NOT NULL DEFAULT 0,result TEXT,priority INTEGER NOT NULL DEFAULT 0)""")
    now = student.now()
    c.execute("""DELETE FROM aggregate_pages WHERE last_read IS NOT NULL AND julianday(seen)<julianday(?)-60 AND NOT EXISTS
        (SELECT 1 FROM events WHERE status='active' AND source_url=aggregate_pages.url)""",(now,))
    day = descubrir.today()
    roots = {}
    for src in [*config.get('agregadores',[]),*(dict(s,agenda=True) for s in config.get('agendas',[]))]:
        url = src['url'].format(season=day.year+int(day.month>=7))
        key = canales.canonical(url)
        if key in roots:continue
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
        WHERE status='active' AND (json_extract(payload,'$.seriesId') IS NOT NULL OR
            (organization_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM evidence WHERE event_id=events.id
                AND field_path='organizationId' AND source_url=events.source_url)))"""))
    stats = Counter()
    seen = set()
    due = c.execute("""SELECT * FROM aggregate_pages WHERE next_read IS NULL OR next_read<=?
                       ORDER BY last_read,key""",(now,))
    pending = [dict(roots[r['key']],failures=r['failures']) for r in due if r['key'] in roots]
    c.commit()
    networks = [s for s in pending if s['adapter']=='vtools']
    pending = [s for s in pending if s['adapter']!='vtools']
    def select_indices(agenda,minimum):
        rows = [src for src in pending if bool(src.get('agenda'))==agenda]
        total = sum(bool(src.get('agenda'))==agenda for src in roots.values())
        retries = [s for s in rows if s['failures']]
        regular = (s for s in rows if not s['failures'])
        return list(turnos.alternate(regular,turnos.campus))[:turnos.quota(total,turnos.window('agenda'),minimum)]+retries
    selected = select_indices(False,ROOTS)
    run(c,selected,stats,blocked,seen)
    # La cola persistente permite avanzar aunque ya no esté el enlace o falle el índice.
    counts = Counter()
    totals = Counter(dict(c.execute('SELECT kind,count(*) FROM aggregate_pages GROUP BY kind')))
    remaining = turnos.quota(sum(totals[k] for k in ('news','mirror','official','luma_calendar')),16,LIMIT)
    while remaining:
        due = c.execute("""SELECT * FROM aggregate_pages WHERE kind IN ('news','mirror','official','luma_calendar')
            AND (next_read IS NULL OR next_read<=?)
            ORDER BY coalesce(result IN ('verified','doubt'),0) DESC,last_read,priority,seen DESC,key""",(now,))
        selected = []
        for r in turnos.alternate(map(dict,due),turnos.campus):
            if r['key'] in blocked:continue
            host = estilos.host(r['url'])
            if canales.RESTRICTED.search(host):continue  # También las pistas antiguas.
            # La portada madrileña enlaza una segunda fuente para fecha y sede.
            cost = 2 if r['key']=='https://'+plataformas.MADRID+'/' else 1
            if (counts[host]+cost>DOMAIN and r['result'] not in ('verified','doubt')) or cost>remaining:continue
            counts[host] += cost
            remaining -= cost
            selected.append(dict(url=r['url'],adapter=r['kind'],failures=r['failures'],result=r['result']))
            if not remaining or len(selected)==10:break
        if not selected:break
        run(c,selected,stats,blocked,seen)
    if config.get('agendas'):
        indices = select_indices(True,AGENDA_ROOTS)
        run(c,indices,stats,blocked,seen,agenda=True)
        hosts = Counter()
        due = c.execute("""SELECT * FROM aggregate_pages WHERE kind='campus'
                AND (next_read IS NULL OR next_read<=?)
                ORDER BY coalesce(result IN ('verified','doubt'),0) DESC,last_read,priority,seen DESC,key""",(now,))
        due = [dict(r) for r in due if r['key'] not in blocked]
        # Una oleada de descartes que cumplen 60 días no desplaza a
        # las convocatorias publicadas, tampoco si falló la última descarga.
        active = {canales.canonical(url) for url, in c.execute(
            "SELECT source_url FROM events WHERE status='active' AND source_url IS NOT NULL")}
        priority = [r for r in due if r['key'] in active or r['result'] in ('verified','doubt')]
        reserved = {r['key'] for r in priority}
        other = [r for r in due if r['key'] not in reserved]
        per_host = Counter(estilos.host(r['url']) for r in other)
        limit = turnos.quota(len(other),turnos.window('convocatorias'),AGENDA_DETAILS)
        selected = list(turnos.alternate(priority,turnos.campus))
        for row in turnos.alternate(other,turnos.campus):
            host = estilos.host(row['url'])
            if hosts[host]>=turnos.quota(per_host[host],turnos.GOALS['convocatorias'],2):continue
            hosts[host] += 1
            selected.append(row)
            if len(selected)>=limit+len(priority):break
        details = [dict(url=row['url'],adapter='campus',failures=row['failures'],result=row['result'])
                   for row in selected]
        run(c,details,stats,blocked,seen,agenda=True)
        stats['agenda_reads'] = len(indices)+len(details)
    if config.get('descubridores'):
        import descubridores
        stats.update(descubridores.refresh(c,config['descubridores'],blocked))
    if config.get('comunidades_locales'):
        stats.update(comunidades_locales.refresh(c,config['comunidades_locales']))
    # Al final: vTools puede esperar hasta un minuto por su robots.txt.
    for src in networks:
        import redes_eventos
        redes_eventos.run(c,src,blocked,stats)
    stats['candidates'] = len(seen)
    operacion.store(c,'agregadores',stats)
    return dict(stats)
