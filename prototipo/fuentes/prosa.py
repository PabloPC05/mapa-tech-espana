"""Convocatorias en HTML de los canales verificados. No hace peticiones propias."""
from collections import Counter
from datetime import date, datetime
import json
import re
from urllib.parse import urlsplit

from defusedxml import ElementTree

import canales
import descubrir
import ediciones
import estilos
import evidencia
import geografia
import panorama
import student

INDEX = re.compile(r'/(?:agenda|activi(?:ties|dades|tats)|event-list|event-details|'
                   r'noticias|archives?|blog|news|jornadas|eventos?)(?:[./?#]|$)', re.I)
ACT = re.compile(r'\b(?:taller|charla|curso|hackath[oó]n|ctf|workshop|seminario|'
                 r'install party|encuentro|asamblea|jornada|conferencia|webinar|meetup)\b', re.I)
CARD = 'article, .activity-card, .event-card, .evento, .event-item, .card, li.event, [itemtype$="/Event"]'
HEADING = '.article-title, .entry-title, .event-title, [itemprop="name"]'
OTHER = re.compile(r'\b(?:difundimos|compartimos|recomendamos|patrocinamos|asistimos|'
                   r'colaboramos con|nos invitan|participamos en|oferta de|bolsa de|'
                   r'convocatoria externa|no (?:lo )?organizamos|no organiza|actividad externa|'
                   r'evento ajeno|oferta laboral|prácticas remuneradas|patrocinador)\b', re.I)
REPORT = re.compile(r'\b(?:crónica|resumen de|se celebró|tuvo lugar|celebramos el pasado|'
                    r'ayer|el pasado|el passat|vam celebrar|finalitzat|así fue|gracias por asistir)\b', re.I)
OWN = re.compile(r'\b(?:organizamos|impartimos|os invitamos a nuestro|organitzem|'
                 r'et convidem a la nostra pròxima|we (?:organize|are hosting)|'
                 r'(?:en este taller |en esta charla )(?:haremos|instalaremos|crearemos)|'
                 r'haremos una introducción a|vamos a hacer un taller|'
                 r'(?:vamos a tener|tenemos) una (?:pequeña |tremenda )?(?:charla|jornada))\b', re.I)
ROLE = re.compile(r'\b(?:organizad[ao] por|organiza(?:dor(?:a)?)?\s*:|organized by)\s*', re.I)
WEEK = ('lunes martes miercoles jueves viernes sabado domingo '
        'dilluns dimarts dimecres dijous divendres dissabte diumenge '
        'luns martes mercores xoves venres sabado domingo').split()
LABEL = re.compile(r'\b(?:fechas?(?: del (?:evento|taller|acto))?\s*:|data\s*:|'
                   r'horarios?(?:/aula| y aula)?\s*:?|event date\s*:|'
                   r'(?:organizamos|impartimos|organiza|convoca) (?:un |una |el |la )?'
                   r'(?:taller|charla|hackath[oó]n|curso|jornada)\b[^.!?;]{0,50} el |'
                   r'(?:se celebrar[áa]|tendr[áa] lugar|tindrà lloc|terá lugar) (?:el |o )?|'
                   r'(?:te invita|os invita) [^.!?]{1,60}los próximos )\s*'
                   r'(?:(\w+),? )?$', re.I)
HOUR = r'([01]?\d|2[0-3]):([0-5]\d)'
CLOCK = re.compile(r'\b(?:(?:taller|sesión|turno) (\d+) )?(?:hora\s*:|a las)\s*' +
                   HOUR + r'(?:\s*(?:->|[-–]|a)\s*' + HOUR + r')?', re.I)
WITHDRAW = re.compile(r'\b(?:evento|taller|charla|actividad|hackath[oó]n|estado\s*:)\s+'
                      r'(?:(?:ha sido|queda) )?(cancelad[ao]|aplazad[ao]|pospuest[ao])\b', re.I)


def domain(url):
    return estilos.host(url).removeprefix('www.')


def links(src, doc):
    """RSS y sitemaps de eventos ya pasan por canales.xml_links. Añadir índices locales."""
    url, raw, soup = doc
    if src['depth'] >= 3:
        return
    if soup is None:
        if src['adapter'] == 'sitemap':
            for loc in ElementTree.fromstring(raw).findall('./*/{*}loc')[:500]:
                if loc.text and INDEX.search(loc.text):
                    yield canales.linked(src, url, loc.text.strip())
        return
    name = re.compile(re.escape(src['name']) + r' 20\d\d$', re.I)
    direct = set()
    for node in soup.select('a[href]', limit=400):
        href = node['href'].strip()
        if not href or href.startswith('#'):
            continue
        label = student.plain(node)
        article = node.find_parent(['article','li'])
        dated = article and article.find('time')
        detail = dated and (ACT.search(label) or node.find(['h2','h3']) or node.find_parent(['h2','h3']))
        if not (INDEX.search(href) or name.fullmatch(label) or detail):
            continue
        link = canales.linked(src, url, href)
        if not link or domain(link['url']) != domain(url):
            continue
        # La fecha del índice solo ordena lecturas. No completa la fecha del acto.
        if detail and (ACT.search(label) or canales.EVENT.search(href)):
            year = re.search(r'\b20\d\d\b', dated.get('datetime') or student.plain(dated))
            if year and int(year[0]) >= descubrir.today().year-1 and len(direct)<16:
                direct.add(href)
                link['priority'] = 1
        elif name.fullmatch(label) or re.fullmatch(r'/(?:archives?|activi(?:ties|dades|tats)|agenda)(?:\.html)?/?',
                                                  urlsplit(link['url']).path,re.I):
            link['priority'] = 1
        yield link


def author(src, title, text, exclusive):
    """Un enlace, la sede o el ponente por sí solos no prueban organización."""
    if OTHER.search(text) or not (ACT.search(title+' '+text) or
                                  re.fullmatch(re.escape(src['name']) + r' 20\d\d', title, re.I)):
        return
    org = re.escape(src['name'])
    role = ROLE.search(text)
    if role:
        match = re.match(org + r'(?=$|[.,;·]|\s+(?:Fecha|Horario|Lugar|Data)\b)', text[role.end():], re.I)
        if match and not ROLE.search(text, role.end()):
            return text[role.start():role.end()+match.end()]
        return
    if match := re.search(r'\b' + org + r' (?:organiza|imparte|convoca)\b', text, re.I):
        return match[0]
    if not exclusive:
        return
    # Una edición homónima necesita además invitación de la propia entidad.
    if re.fullmatch(org + r' 20\d\d', title, re.I):
        match = re.search(re.escape(title) + r' [^.!?]{0,80}\b(?:te|os) invita\b', text, re.I)
        if match:
            return match[0]
    if re.search(r'\b(?:organiza|organizan|promueve|organizado|organizada|ofrece|a cargo de)\b', text, re.I):
        return
    if match := OWN.search(text):
        if re.search(r'\b(?:no|nunca|ni)\b[^.!?]{0,40}$', text[:match.start()], re.I):
            return
        return match[0]


# Una pareja de rótulos explícitos permite incluso programas de varias semanas.
# No juntar el comienzo de una sesión y el final de otra.
STAMP = r'(?:'+evidencia.SLASH+'|'+evidencia.ISO+'|'+evidencia.DM+evidencia.YEAR_LINK+evidencia.YEAR+r')\b'
PERIOD = re.compile(r'\bfecha de inicio\s*:\s*('+STAMP+r')(?: \d{1,2}:\d{2})? '
                    r'fecha (?:de fin|final|de finalización)\s*:\s*('+STAMP+r')',re.I)


def labelled_period(text):
    periods = {}
    for match in PERIOD.finditer(text):
        left,right = ediciones.context(text,match)
        if (ediciones.EXCLUDE.search(left[-32:]) or re.search(r'plazo|inscri|registro|solicitudes',left,re.I)
                or re.match(r'\s*(?:de )?(?:inscri|registro|solicitudes)',right,re.I)):
            continue
        if ediciones.TENTATIVE.search(left+right):raise ediciones.Conflict('tentative')
        try:
            start,end = (evidencia.interval(value)[0] for value in match.groups())
        except ValueError:
            raise ediciones.Conflict('invalid_dates')
        if not 0<=(end-start).days<=120:raise ediciones.Conflict('invalid_dates')
        periods[str(start),str(end)] = match[0]
    if len(periods)>1:raise ediciones.Conflict('ambiguous_dates')
    if periods:
        (a,b),quote = next(iter(periods.items()))
        return ediciones.Dates(a,b,quote)


def dates(body, text):
    """Solo una fecha de celebración etiquetada. El año pertenece a esa expresión."""
    period = labelled_period(text)
    found = [period] if period else []
    other = set()
    blocked = {student.plain(t) for t in body.select(
        'time.published, .published time, time.updated, .entry-date, time[class*=published], '
        '[itemprop=datePublished], [itemprop=dateModified], .post-meta, .article-time')}
    for m in evidencia.RANGE.finditer(text):
        if period and m[0] in period.citation:continue
        if any(m[0] in stamp for stamp in blocked):
            continue
        left, right = ediciones.context(text, m)
        if ediciones.EXCLUDE.search(left) or re.match(
                r'\s*[-–·:]?\s*(?:cierre|l[ií]mite|inscrip|registro|publicaci)',right,re.I):
            continue
        label = LABEL.search(left)
        if not label:
            other.add(tuple(map(str,evidencia.interval(m[0]))))
            continue
        if ediciones.TENTATIVE.search(left) or ediciones.TENTATIVE.match(right.strip(' ()·:-')):
            return
        start, end = evidencia.interval(m[0])
        if label[1]:
            weekday = estilos.norm(label[1])
            if weekday not in WEEK or WEEK.index(weekday) % 7 != start.weekday():
                return
        found.append(ediciones.Dates(str(start), str(end), text[m.start()-len(label[0]):m.end()]))
    # Un <time> suelto en un blog suele ser la fecha de publicación.
    for node in body.select('time[datetime]'):
        context = student.plain(node.parent)
        prefix = context.partition(student.plain(node))[0]
        labels = node.get('class',[]) + node.parent.get('class',[])
        if (node.get('itemprop') != 'startDate' and
                (node.get('itemprop') or not (LABEL.search(prefix) or 'event-date' in labels))):
            continue
        if ediciones.EXCLUDE.search(prefix) or ediciones.TENTATIVE.search(prefix):
            continue
        classes = str(node.get('class')) + str(node.parent.get('class'))
        if re.search(r'publish|updated|entry-date|post-date|registration|article-time', classes, re.I):
            continue
        day = descubrir.iso_day(node['datetime'])
        if day:
            ends = body.select('time[itemprop=endDate][datetime]')
            end = descubrir.iso_day(ends[0]['datetime']) if ends else day
            if len(ends)>1 or not end or not 0 <= (date.fromisoformat(end)-date.fromisoformat(day)).days <= 30:
                return
            raw = ' '.join(map(str, [node,*ends]))
            found.append(ediciones.Dates(day, end, ediciones.Markup(raw,'time[datetime]')))
    ediciones.unique(((d.start,d.end) for d in found), 'ambiguous_dates')
    if found and not other - {(found[0].start,found[0].end)}:
        return found[-1]


def sessions(text, d):
    """Dos turnos numerados son sesiones distintas. No asignar una hora dudosa."""
    if isinstance(d.citation, ediciones.Markup):
        times = {}
        for field, stamp in zip(('startAt','endAt'), re.findall('datetime="([^"]+)"',d.citation.raw)):
            if 'T' in stamp:
                datetime.fromisoformat(stamp.replace('Z','+00:00'))
                times[field] = stamp,d.citation
        if times:
            yield '',times
            return
    matches = [m for m in CLOCK.finditer(text)
               if not ediciones.EXCLUDE.search(ediciones.context(text,m)[0])]
    slots = {m[1] for m in matches}
    if not matches or (len(matches)>1 and (None in slots or len(slots)!=len(matches))):
        yield '', {}
        return
    for m in matches:
        start = f'{d.start}T{int(m[2]):02}:{m[3]}'
        times = {'startAt':(start,m[0])}
        if m[4]:
            end = f'{d.end}T{int(m[4]):02}:{m[5]}'
            if end <= start:
                raise ValueError('Horario contradictorio')
            times['endAt'] = end,m[0]
        yield m[1] or '', times


def location(body, text):
    # Nunca pasar la ciudad de la organización como pista. Un nombre de
    # universidad o una dirección de contacto no sitúan el acto.
    if online := re.search(r'\b(?:modalidad|formato|lugar|lloc)\s*:\s*(?:online|en línea|virtual)\b', text, re.I):
        return {'modality':('online',online[0])}
    cities = {}
    for m in re.finditer(r'\b(?:lugar|sede|lloc|ciudad|municipio|ubicación|ciutat|localidad|city)\s*:\s*'
                         r'([^.,;·|\n]{2,55}?)(?=\s+(?:Hora|Fecha|Inscri)\b|[.,;·|]|$)',text,re.I):
        if city := geografia.CITY_KEYS.get(estilos.norm(m[1])):
            cities[city] = m[0]
    for m in re.finditer(r'\b(?:tendrá lugar|se celebrará|se celebra|terá lugar|tindrà lloc|takes place) '
                         r'(?:en|a|in) [^.,;·|\n]{2,60}',text,re.I):
        try:
            city, _, quote = ediciones.location({},m[0],body,None)
        except ediciones.Conflict as exc:
            if str(exc) != 'unverified_location':
                raise
        else:
            cities[city] = quote
    town = ediciones.unique(cities.items(), 'ambiguous_location')
    return {'city':town} if town else {}


def activity(c, org, doc, name, own, d, *, name_quote=None):
    if not c.execute("""SELECT 1 FROM organizations WHERE id=? AND coalesce(last_activity_at,'')<?
                        AND date(?)>=date(?,'-18 months')""", (org,d.start,d.start,str(descubrir.today()))).fetchone():
        return
    for field, value, quote in [('lastActivityAt',d.start,d.citation), ('activityTitle',name,name_quote or name),
                                ('activityOrganizer',org,own)]:
        student.proof(c,'organization',org,doc,field,value,quote)
    c.execute("UPDATE organizations SET last_activity_at=?,activity_state='active' WHERE id=?", (d.start,org))


def retrospective(c, src, doc, text):
    """Una crónica puede probar actividad, nunca una convocatoria futura."""
    org = re.sub(r'^Asociación (?:Estudiantil )?', '', src['name'], flags=re.I)
    if len(org)<5 or OTHER.search(text):
        return
    for m in evidencia.RANGE.finditer(text):
        act = re.match(r'\s+se celebró (?:el|la) ((?:asamblea|encuentro|jornada|taller)'
                       r'(?: general)? de '+re.escape(org)+r')(?=[.,;]|$)',text[m.end():],re.I)
        if act:
            a,b = evidencia.interval(m[0])
            if b < descubrir.today():
                activity(c,src['organization_id'],doc,act[1],act[0].strip(),
                         ediciones.Dates(str(a),str(b),m[0]))


def title_key(name):
    return estilos.norm(re.sub(r'\b20\d\d\b','',name))


def prefer_structured(c, org):
    """El calendario puede llegar después del anuncio y tener otra URL."""
    pairs = c.execute("""SELECT p.id,p.name,e.name FROM events p JOIN events e
        ON e.organization_id=p.organization_id AND e.start=p.start
        WHERE p.organization_id=? AND p.status='active' AND e.status='active'
        AND json_extract(p.payload,'$.proseSlot') IS NOT NULL
        AND json_extract(e.payload,'$.proseSlot') IS NULL
        AND (e.start_at IS NULL OR p.start_at IS NULL OR substr(e.start_at,12,5)=substr(p.start_at,12,5))""",
        (org,)).fetchall()
    for ident, title, other in pairs:
        if title_key(title) == title_key(other):
            c.execute("UPDATE events SET status='archived',status_reason='duplicate' WHERE id=?",(ident,))
            c.execute('DELETE FROM activity WHERE event_id=?',(ident,))


def save(c, src, doc, fields, slot, detail=False):
    org = src['organization_id']
    item = {key:value for key,(value,_) in fields.items() if key != 'eligibility'}
    # ID independiente de hora y fecha. No imponer un UID a futuras lecturas
    # estructuradas de la ficha. Las series y los calendarios tienen prioridad.
    target = canales.canonical(item['url'])
    title = title_key(item['name'])
    item['proseSlot'] = slot
    ident = student.key('prosa',org,target,estilos.norm(item['name']),slot)
    for old in c.execute("""SELECT * FROM events WHERE status='active'
                            AND (organization_id=? OR organization_id IS NULL)""", (org,)):
        same_url = canales.canonical(old['source_url']) == target
        same_day = old['start'] == item['start']
        same_name = title_key(old['name']) == title
        data = json.loads(old['payload'])
        if old['id'] == ident:
            if old['state']=='cancelled' or 'proseSlot' not in data:
                return
            continue
        if same_url and (old['series_id'] or old['id'] in src.get('manual',())):
            return
        if detail and same_url and same_day and data.get('proseSlot') == slot:
            # Corrección de título de una ficha individual sin cambio de sesión.
            ident = old['id']
            continue
        if slot and data.get('proseSlot') and slot != data['proseSlot']:
            continue
        if same_name and (same_day or same_url and old['name']==item['name']):
            return
    student.save_event(c,ident,item,org,doc,fields,from_channel=True)


def edition(c, src, doc):
    """Un título tripartito une nombre con año, intervalo y sede de la misma edición."""
    url,text,soup = doc
    title = student.plain(soup.title)
    m = re.fullmatch(r'(([^|]{3,80}) (20\d\d)) \| ([^|]{5,42}) \| ([^|]{3,90})',title)
    if not m or not ACT.search(m[5]) or not ediciones.audience(m[5]):
        return
    if REPORT.search(text) or re.search(r'cancelled|postponed|cancelad|aplazad|rescheduled',text,re.I):
        return
    own = re.search(r'\b(?:the organization behind '+re.escape(m[2])+r'|organized by) '
                    +re.escape(src['name'])+r'(?!\w)',text,re.I)
    if not own or re.search(r'\b20\d\d\b',m[4]):
        return
    try:
        start,end = evidencia.interval(m[4]+' '+m[3])
        city,_,quote = ediciones.location({},m[5],soup,None)
    except ValueError:
        return
    d = ediciones.Dates(str(start),str(end),title)
    if d.end < str(descubrir.today()):
        activity(c,src['organization_id'],doc,m[1],own[0],d)
        return
    save(c,src,doc,dict(name=(m[1],title),start=(d.start,title),end=(d.end,title),
                         eligibility=('organizer',own[0]),organizer=(src['name'],own[0]),
                         city=(city,quote),type=(panorama.category(m[5]),m[5]),
                         url=(url,ediciones.Markup(url,'URL final'))),'')


def identify(card, url):
    heading = card.select_one(HEADING) or card.find(['h1','h2','h3','h4'])
    if not heading:
        return '',None,None
    title = student.plain(heading).lstrip('📌 ')
    link = heading.find('a',href=True) or heading.find_parent('a',href=True)
    target = descubrir.public_url(link['href'],url) if link else url
    return title,link,target


def ingest(c, src, doc, card, exclusive, identity, single):
    url, _, _ = doc
    body = card.select_one('.article-content, .entry-content') or card
    text = student.plain(body)
    if not text or len(text)>12000:
        return
    if REPORT.search(text):
        retrospective(c,src,doc,text)
        return
    title,link,target = identity
    if not 4 <= len(title) <= 165 or REPORT.search(title) or OTHER.search(title):
        return
    if not target or domain(target)!=domain(url):
        return
    if state := WITHDRAW.search(text):
        rows = c.execute("""SELECT start FROM events WHERE organization_id=? AND source_url=?
            AND name=? AND status='active' AND json_extract(payload,'$.proseSlot') IS NOT NULL""",
            (src['organization_id'],target,title)).fetchall()
        if len(rows)!=1 or not rows[0][0]:
            return
        days = {str(evidencia.interval(m[0])[0]) for m in evidencia.RANGE.finditer(text)}
        if days and days != {rows[0][0]}:
            return
        row = dict(name=title,startDate=rows[0][0])
        status = 'EventCancelled' if state[1].lower().startswith('cancel') else 'EventPostponed'
        canales.change(c,src['organization_id'],target,row,status,(url,state[0],None))
        return
    if re.search(r'cancelad|aplazad|pospuest|suspendid|postponed|cancelled',text,re.I):
        return
    own = author(src,title,text,exclusive)
    if not own:
        return
    d = dates(body,text)
    if not d or any(year not in (d.start[:4],d.end[:4]) for year in re.findall(r'\b20\d\d\b',title)):
        return
    if d.end < str(descubrir.today()):
        activity(c,src['organization_id'],doc,title,own,d)
        return
    category = ACT.search(title) or ACT.search(text)
    fields = dict(name=(title,title), eligibility=('organizer',own), organizer=(src['name'],own),
                  start=(d.start,d.citation), end=(d.end,d.citation),
                  url=(target,ediciones.Markup(str(link),'a[href]') if link else ediciones.Markup(url,'URL final')),
                  type=(panorama.category(category[0] if category else title),category[0] if category else title))
    fields.update(location(body,text))
    for slot, times in list(sessions(text,d)):
        save(c,src,doc,fields | times,slot,detail=single and src['depth']>0)


def parse(c, src, doc):
    url, text, soup = doc
    host = domain(url)
    if soup is None and src['adapter'] in ('ical','tribe'):
        prefer_structured(c,src['organization_id'])
        return
    if host != src['domain'].removeprefix('www.') or host in canales.PLATFORMS:
        return
    yield from links(src,doc)
    if soup is None:
        return
    for node in soup.select('script[type="application/ld+json"]'):
        try:
            if any(descubrir.events(json.loads(node.string or ''))):
                prefer_structured(c,src['organization_id'])
                return
        except ValueError:
            continue
    if not (evidencia.DATE_CLUE.search(text) or soup.find('time',datetime=True) or WITHDRAW.search(text)):
        return
    if soup.title and not src['depth']:
        edition(c,src,doc)
    owners = set()
    root = False
    for org, site in c.execute("""SELECT organization_id,url FROM organization_channels
                                 WHERE kind='website' AND enabled AND verified_at IS NOT NULL"""):
        if domain(site)==host:
            owners.add(org)
            root |= urlsplit(site).path in ('','/')
    exclusive = root and owners == {src['organization_id']} and host != 'sites.google.com'
    cards = soup.select(CARD, limit=80) or [soup.find('main') or soup]
    entries = [(card,identify(card,url)) for card in cards if not card.select_one(CARD)]
    counts = Counter((estilos.norm(title),target) for _,(title,_,target) in entries)
    for card,identity in entries:
        title,_,target = identity
        if title and counts[estilos.norm(title),target]>1:
            # Sin URL o turno propio, dos tarjetas homónimas no se pueden reprogramar.
            continue
        c.execute('SAVEPOINT prose_card')
        try:
            ingest(c,src,doc,card,exclusive,identity,len(entries)==1)
        except ValueError:
            # Una entrada con fechas contradictorias no invalida todo el índice.
            c.execute('ROLLBACK TO prose_card')
        finally:
            c.execute('RELEASE prose_card')
