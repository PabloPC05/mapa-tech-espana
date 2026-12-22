"""Programas públicos. Mismos filtros y citas en la agenda y en las retrospectivas."""
import re
from datetime import date, datetime, timedelta
from urllib.parse import urljoin, urlsplit, urlencode
from bs4 import BeautifulSoup
import charlas
import geografia
import estilos

ROOTS = {
    'madrid_ciencia': 'https://www.madrimasd.org/semanacienciaeinnovacion/actividades',
    'setmana': 'https://setmanaciencia.fcri.cat/',
    'cyl_ciencia': 'https://semanadelacienciacyl.es/',
}
TOPIC = re.compile(charlas.AI.pattern + r'|\b(?:ml engineer|chat ?gpt|deepfake[s]?|redes neuronales|chatbots?|aprenentatge automàtic)\b', re.I)
CANCEL = re.compile(r'\b(?:cancelad[ao]s?|cancel·lad[ae]s?|cancelled|canceled|anulad[ao]|suspendid[ao]|pospuest[ao]|aplazad[ao]|ajornad[ao]|postponed)\b', re.I)
CLASS = re.compile(r'\b(?:estudiantes|estudiants|alumnado|alumnos|students|ESO|bachillerato|batxillerat|ciclos formativos|primaria)\b', re.I)
UNIVERSITY = re.compile(r'\bp[uú]blic[oa]? universitari[oa]?\b', re.I)
FORMAT = re.compile(r'confer[eè]nci(?:a|es)|mesa redonda|taula rodona|charla|seminar|ponencia|talk|session by|ponente:', re.I)


def text(node):
    return ' '.join(node.get_text(' ', strip=True).split()) if node else ''


def group(pattern, value):
    found = re.search(pattern, value, re.I)
    return found[1].strip() if found else ''


def same_site(url, href):
    target = urljoin(url, href.strip())
    if urlsplit(target).scheme == 'https' and urlsplit(url).netloc == urlsplit(target).netloc:
        return target.split('#')[0]


def nearby(title):
    return TOPIC.search(title) or re.search(r'generativ|algoritm|copilot|llenguatge|artificial', title, re.I)


def indices(kind, soup, start, end):
    """Descubrir el formulario y la taxonomía actuales en la portada del programa."""
    root = ROOTS[kind]
    if kind == 'setmana':
        a = soup.select_one('a[href="programa.php"]')
        if a:
            yield urljoin(root, a['href'])
        return
    key, label = ('tag[]', 'Conferencia/Charla') if kind == 'cyl_ciencia' else (
        'field_tipo_de_actividad_target_id', 'Mesas redondas y conferencias')
    for opt in soup.select(f'select[name="{key}"] option[value]'):
        if text(opt).lower() != label.lower():
            continue
        if kind == 'cyl_ciencia':
            root = urljoin(root, 'programacion/')
            params = {'action': 'search_events', 'scope': f'{start},{end}', key: opt['value']}
        else:
            params = {key: opt['value']}
        yield root + '?' + urlencode(params)
        break


def listing(kind, url, soup):
    selector = {'setmana': 'a[href*="activitat="]', 'cyl_ciencia': 'a[href*="/events/"]',
                'madrid_ciencia': 'a[href*="/actividad/"]'}[kind]
    links = {}
    for a in soup.select(selector):
        target = same_site(url, a['href'])
        if not target or re.search('/(tags|categories)/', target):
            continue
        node = (a.find_parent('article') or a.parent.parent.parent) if kind == 'madrid_ciencia' else a
        if nearby(text(node) + ' ' + urlsplit(target).path.split('/')[-1].replace('-', ' ')):
            links.setdefault(target, text(a)[:180])
    if kind == 'setmana':
        nxt = next((a for a in soup.select('a[href*="page="]') if text(a) in ('›','Següent')), None)
    elif kind == 'cyl_ciencia':
        n = int(group(r'[?&]pno=(\d+)', url) or 1)
        nxt = soup.select_one(f'a[href*="pno={n+1}"]')
        if nxt:
            return links, re.sub(r'&pno=\d+', '', url) + '&pno=' + str(n+1)
    else:
        nxt = soup.select_one('a[rel=next],.pager__item--next a')
    return links, same_site(url, nxt['href']) if nxt else None


def program(kind, start, end, get, limit=65):
    """get(ruta) devuelve HTML o None. La ruta incluye el índice paginado exacto."""
    root = ROOTS[kind]
    html = get([root])
    if not html:
        return
    seen = set()
    roots = list(indices(kind, BeautifulSoup(html, 'html.parser'), start, end))
    if not roots:
        raise ValueError('Sin formulario de conferencias')
    for url in roots:
        for _ in range(limit):
            if not url or url in seen:
                break
            seen.add(url)
            html = get([root, url])
            if not html:
                break
            page = BeautifulSoup(html, 'html.parser')
            links, nxt = listing(kind, url, page)
            for target, label in links.items():
                if target in seen:
                    continue
                seen.add(target)
                path = [root, url, target]
                detail = get(path)
                if detail:
                    yield path, label, BeautifulSoup(detail, 'html.parser')
            url = nxt


def madrid(page):
    main = page.select_one('main')
    if not main:
        return
    body = text(main)
    def field(name):
        return next((text(t)[len(name):].strip() for t in main.select('h3') if text(t).startswith(name)), '')
    title = text(main.select_one('.field--name-title'))
    fmt = group(r' (Mesas redondas y conferencias) ◄', body)
    audience = field('Público al que va dirigido')
    location = re.split(r' Ver en | Enlace | https?://', field('Lugar'))[0]
    where = re.sub(r'^Actividad (?:mixta|presencial) ', '', location)
    org = field('Organiza')
    months = 'ene feb mar abr may jun jul ago sep oct nov dic'.split()
    for m in re.finditer(r'(\d{1,2}) (\w{3}) (\d{4})', field('Fechas y horario')):
        if m[2].lower() in months:
            yield dict(name=title, when=date(int(m[3]), months.index(m[2].lower())+1, int(m[1])),
                       stamp=m[0], place=where, organizer=org, audience=audience, form=fmt,
                       in_person=location.startswith(('Actividad presencial ', 'Actividad mixta ')), body=body)


def setmana(page):
    main = page.select_one('main')
    body = text(main)
    title = text(main.select_one('.detail-title')) if main else ''
    audience = group(r'Tipus de públic: (.+?) (?:Àrea temàtica|Orientat|Reserva prèvia):', body)
    where = group(r'On es celebra Lloc: (.+?) (?:Necessita reserva|Organitza|Més informació)', body)
    org = group(r'ORGANITZACIÓ: (.+?) HI COL·LABOREN:', body) or group(r'Imprimir (.+?) ◷', body)
    fmt = group(r"Tipus d'activitat: (.+?) Tipus de públic:", body)
    parts = dict(place=where, organizer=org, audience=audience, form=fmt, in_person='Presencial' in fmt, body=body)
    sessions = list(re.finditer(r'(\d\d?/\d\d?/\d{2,4}) a les [^.]{1,14}\.?:? Conferència «(.+?)»', body))
    if sessions:
        for m in sessions:
            day = datetime.strptime(m[1], '%d/%m/%Y' if len(m[1].split('/')[-1]) == 4 else '%d/%m/%y')
            yield dict(parts, name=m[2], when=day.date(), stamp=m[0])
    elif m := re.search(r'◷ (\d\d/\d\d/\d{4}):', body):
        yield dict(parts, name=title, when=datetime.strptime(m[1], '%d/%m/%Y').date(), stamp=m[1])


def cyl(page):
    body = text(page)
    dates = set(re.findall(r'[?&]startdt=(\d{4}-\d\d-\d\d)T', ' '.join(a['href'] for a in page.select('a[href*="startdt="]'))))
    if len(dates) != 1:
        return
    day = dates.pop()
    stamp = group(r'Cuándo (\d+ de \w+)', body)
    months = 'enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre'.split()
    iso = date.fromisoformat(day)
    if not stamp or stamp.lower().lstrip('0') != f'{iso.day} de {months[iso.month-1]}':
        return
    organizer = next((text(b.parent).split(':', 1)[-1].strip() for b in page.select('b,strong')
                      if text(b).startswith('ENTIDAD ORGANIZADORA:')), '')
    yield dict(name=text(page.h1), when=date.fromisoformat(day), stamp=day,
               place=group(r'Dónde (.+?) Tipo de Evento', body), organizer=organizer,
               audience=group(r'Dirigido a (.+?) Dónde', body), form=group(r'Tipo de Evento (.+?) ENTIDAD', body),
               in_person='Online' not in body.split('Tipo de Evento')[-1].split('ENTIDAD')[0],
               body=body+' '+day)


PARSERS = {'madrid_ciencia': madrid, 'setmana': setmana, 'cyl_ciencia': cyl}


def reason(row, start, end):
    if not start <= row['when'] <= end:
        return 'fuera_de_periodo'
    if CANCEL.search(row['body']):
        return 'cancelacion_o_aplazamiento'
    if re.search(r'\b(?:en (?:la era|los tiempos) de|in the age of) (?:[^.!?]{1,55} y )?(?:la )?(?:ia|ai)\b', row['name'], re.I):
        return 'ia_como_contexto'
    if not TOPIC.search(row['name']) and not row.get('subject'):
        return 'tema_sin_acreditar'
    if row.get('subject') and row['subject'] not in row['body']:
        return 'tema_sin_acreditar'
    if (row['form'] != 'mesa' and not FORMAT.search(row['form'])) or re.search('taller|workshop|curso|práctica|hands.on', row['form'], re.I):
        return 'formato_sin_acreditar'
    if not row['in_person']:
        return 'sin_presencia_confirmada'
    if re.search(r'\babiert[oa] a', row['audience'], re.I):
        return 'solo_acceso'
    if not row.get('club') and not CLASS.search(row['audience']):
        return 'publico_universitario_ambiguo' if UNIVERSITY.search(row['audience']) else 'sin_publico_estudiantil'
    for k in ('name', 'stamp', 'organizer', 'audience', 'place', 'form'):
        external = k == 'audience' or (k == 'organizer' and row.get('club'))
        source = row.get('accreditation', row['body']) if external else row['body']
        if not row[k] or row[k] not in source:
            return 'falta_prueba_' + k
    return 'admitida'


def club(page, organizer, accreditation):
    """Una tarjeta de ponente aislada de un club acreditado."""
    title = text(page.h1)
    body = text(page)
    stamp = group(r'(\d{1,2}/\d{1,2}/\d{4}) \d\d?:\d\d [-–]', body)
    where = group(r'\d\d?:\d\d [-–] \d\d?:\d\d (.+?) Añadir al calendario', body)
    brand = organizer.split(' (')[0].strip()
    if (not stamp or not title or len(brand)<4 or not re.search(
            r'(?<!\w)'+re.escape(brand)+r'(?!\w)', title,re.I)):
        return
    talk = group(r'(?:Evento .{1,190}? )(Ponente:)', body)
    yield dict(name=title, stamp=stamp, when=datetime.strptime(stamp, '%d/%m/%Y').date(),
               form=talk, in_person=bool(where) and not re.search('online|en línea|zoom', where, re.I),
               audience=organizer, organizer=organizer, club=True, place=where, body=body,
               accreditation=accreditation,
               gallery=[img['src'] for img in page.select('img[src*="/gallery/"]') if img['src'].startswith('https://')],
               subject=group(r'(\b(?:en (?:la|esta) (?:charla|ponencia)|hablaremos|exploraremos|explicaremos)'
                             r'[^.!?]{0,135}\b(?:diseñ\w*|entren\w*|constru\w*|implement\w*)\b[^.!?]{0,50}'
                             r'(?:agentes (?:de IA|capaces de razonar)|modelos de lenguaje|redes neuronales|sistemas de IA)\b[^.!?]{0,80})', body))


def chapter(page, slug):
    import json
    script = page.select_one('script#__NEXT_DATA__')
    if not script:
        return
    data = json.loads(script.string)['props']['pageProps']['eventData']
    if data.get('chapter_slug') != slug or data.get('status') != 'Published':
        return
    stamp = data['start_date_iso']
    org = data['chapter_title']
    where = data.get('venue_name') or ''
    desc = text(BeautifulSoup(data.get('description') or '', 'html.parser'))
    form = group(r'\b((?:session by|talk by|charla|ponencia|conference|workshop|taller)\b.{0,41})', desc)
    yield dict(name=data['title'], when=date.fromisoformat(stamp[:10]), stamp=stamp,
               form=form, in_person=bool(where and data.get('venue_city')) and not data.get('is_virtual_event'),
               audience=org, organizer=org, club=True, place=where, attendees=data.get('total_attendees'), town=data.get('venue_city') or '',
               body=' '.join((data['title'], stamp, org, where, data.get('venue_city') or '', desc)))


# En Symposium el encabezamiento y la descripción pueden provenir de bloques distintos.
TARGET = re.compile(r'\b(?:dirigid[oa]s? (?:a(?:l| los)?|a las)|acercar al|para el|para|abierto a todo el profesorado y|'
                    r'designed (?:particularly )?for(?: master.s)?|diseñado para) '
                    r'(?:estudiantes|alumnado|students)\b[^.!?;]{0,71}', re.I)


def academic(page):
    import json
    for script in page.select('script[type="application/ld+json"]'):
        try:
            event = json.loads(script.string)
        except (TypeError, ValueError):
            continue
        if not isinstance(event, dict) or not str(event.get('@type', '')).endswith('Event'):
            continue
        place = event.get('location') or {}
        org = event.get('organizer') or {}
        if not isinstance(place, dict) or not isinstance(org, dict):
            continue
        addr = place.get('address') or {}
        if not isinstance(addr, dict) or addr.get('addressCountry') not in ('España', 'ES', 'Spain'):
            continue
        title = event.get('name') or ''
        stamp = event.get('startDate') or ''
        if not stamp or not title:
            continue
        where = place.get('name') or ''
        desc = ' '.join((event.get('description') or '').split())
        target = TARGET.search(desc)
        if target and re.search(r'descuento|entradas?|créditos?|precio|beca|tarifa|discount|ticket|fee',desc[max(0,target.start()-45):target.start()],re.I):
            target = None
        fmt = group(r'\b((?:seminar(?:io)?|charla|conferencia|mesa redonda|ponencia)\b)', title+' '+desc)
        if re.search(r'\b(?:curso|taller|mooc|workshop|congreso)\b', title+' '+desc[:120], re.I):
            fmt = ''
        if (event.get('endDate') or stamp)[:10] != stamp[:10]:
            fmt = ''
        status = str(event.get('eventStatus') or '')
        if status and not status.endswith('EventScheduled'):
            continue
        yield dict(name=title, stamp=stamp, when=date.fromisoformat(stamp[:10]), form=fmt,
                   in_person=bool(where) and not re.search(r'online|virtual|en línea|meet\.|zoom\.', where, re.I),
                   audience=target[0] if target else '', organizer=org.get('name') or '', place=where,
                   body=' '.join((title, stamp, org.get('name') or '', where, desc, status)))


CAFE = 'https://cafeconciencia.fundaciondescubre.es/sitemap_index.xml'
SCIENCE = 'https://semanadelaciencia.fundaciondescubre.es/sitemap_index.xml'


def catalogue(root, kind, start, end, get):
    """lastmod solo prioriza el rastreo. La fecha del acto se lee de cada mesa."""
    from defusedxml import ElementTree as ET
    raw = get([root])
    if not raw:
        return
    for index in ET.fromstring(raw).findall('./{*}sitemap/{*}loc'):
        url = same_site(root, index.text or '')
        if not url or not re.fullmatch('/'+kind+r'-sitemap\d*\.xml', urlsplit(url).path):
            continue
        raw = get([root, url])
        if not raw:
            continue
        for record in ET.fromstring(raw).findall('./{*}url'):
            target = same_site(url, record.findtext('{*}loc') or '')
            edited = record.findtext('{*}lastmod') or ''
            if not target or (edited and edited[:10] < (start-timedelta(days=100)).isoformat()):
                continue
            path = [root, url, target]
            if html := get(path):
                yield path, BeautifulSoup(html, 'html.parser')


def school_program(path, page):
    """No trasladar el público de un bloque escolar a otra mesa abierta de la misma página."""
    main = page.select_one('main')
    if not main:
        return
    body = text(main)
    year = group(r"\d\d? \w+ '(\d\d)\b", body[:110])
    if not year or CANCEL.search(body):
        return
    for label in main.select('li strong'):
        title = re.sub(r'^Mesa \d+: ', '', text(label))
        if not TOPIC.search(title):
            continue
        before = body.partition(title)[0]
        if len(before) == len(body):
            continue
        header = text(label.find_previous('h2'))
        block = before.rsplit(header, 1)[-1] if header else before
        target = group(r'((?:Público: alumnado|Actividad dirigida a alumnos/as)[^.:]{0,80}?)(?= Mesas redondas| Café con Ciencia|[.;])', block)
        if not target or not re.search('charlar con grupos|Mesas redondas:', block):
            continue
        months = 'enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre'.split()
        matches = list(re.finditer(r'\b(\d{1,2}) DE ('+'|'.join(months)+r')\b', block, re.I))
        if not matches:
            continue
        m = matches[-1]
        when = date(2000+int(year), months.index(m[2].lower())+1, int(m[1]))
        address = group(r' Lugar (.{1,190}?) Centro ',body)
        city = group(r'\b\d{5} ([^,–;]+)', address)
        yield dict(title=title, date=when, audience=target, path=path, body=body,
                   address=address, city=geografia.canonical_city(city), stamp=m[0])


def cafes(page, programs):
    block = page.select_one('.bloque-detalle-cafe')
    if not block:
        return
    org = text(block.select_one('.organizador'))
    town = text(block.select_one('.localizacion'))
    for card in page.select('.acordeon .card'):
        name = text(card.select_one('button'))
        if not TOPIC.search(name):
            continue
        header = text(card.select_one('.card-header'))
        location = text(card.select_one('.datos'))
        stamp = group(r'\| (\d\d/\d\d/\d{4})', location)
        if not stamp:
            continue
        try:
            when = datetime.strptime(stamp, '%d/%m/%Y').date()
        except ValueError:
            continue
        body = ' '.join((text(block.h1), org, town, text(card)))
        audience = group(r'((?:al alumnado de|compartir con los estudiantes|dirigid[ao] a (?:los )?(?:estudiantes|alumnos)) [^.;]{1,93})', text(card))
        extra = {}
        if not audience and org:
            match = programs.get((estilos.norm(name), when))
            if match and org in match['body']:
                audience = match['audience']
                extra = dict(accreditation=match['body'], supporting=match['path'], supporting_stamp=match['stamp'],
                             address_city=match['city'], address=match['address'])
        yield dict(name=name, when=when, stamp=stamp, audience=audience, place=location.split(' |')[0],
                   organizer=org, town=town, form='mesa' if 'mesas' in text(block).lower() else '',
                   body=body+' '+text(block.select_one('.num-mesas')), in_person='Presencial' in header, **extra)


def conversations(start, end, get):
    programs = {}
    for path, page in catalogue(SCIENCE, 'activity', start, end, get):
        for row in school_program(path, page):
            key = (estilos.norm(row['title']), row['date'])
            programs[key] = None if key in programs else row
    for path, page in catalogue(CAFE, 'cafes', start, end, get):
        if page.select_one('.acordeon .card'):
            yield 'cafe', path, cafes(page, programs)


def municipality(row):
    """Solo a partir del lugar citado. Una provincia o el nombre del organizador no bastan."""
    place = row['place']
    postal = re.findall(r'(?<!\d)[0-5]\d{4}(?!\d)', place)
    local = re.sub(r'[,;·]\s*(?:España|ES|Spain)\s*$', '', place, flags=re.I)
    component = re.split(r'[,;·]', local)[-1].strip()
    school = re.fullmatch(r'(?:EPS|ETS[Ii]?)\s+(.+?)\s+\([A-Z0-9]{2,12}\)', component)
    explicit = geografia.canonical_city(school[1] if school else component)
    if row.get('club') and row.get('town') and row['town'] in row.get('body',''):
        stated=geografia.canonical_city(row['town'])
        if explicit and stated and explicit!=stated:return
        explicit=explicit or stated
    if len(set(postal)) > 1:
        return
    by_code = geografia.event_place({'location': {'address': {'addressCountry':'ES', 'postalCode':postal[0]}}})[0] if postal else None
    if explicit and by_code and explicit != by_code:
        return
    if explicit or by_code:
        return explicit or by_code
    # El nombre de un campus no equivale al municipio. Una dirección de
    # programa solo sirve si está vinculada al mismo bloque y a la misma mesa.
    return row.get('address_city') if row.get('supporting') else None


def upcoming(c, path, row, today):
    from student import save_event, hold, key, TRACE
    url = path[-1]
    ident = key('programa',url,estilos.norm(row['name']),str(row['when']))
    decision = reason(row, today, today+timedelta(days=365))
    if decision != 'admitida':
        if decision == 'cancelacion_o_aplazamiento' and c.execute(
                "SELECT 1 FROM events WHERE id=? AND status='active'",(ident,)).fetchone():
            import rastreo
            rastreo.review_status(c, url, row['body'], ident=ident, reason='program_status')
        return
    if c.execute("SELECT 1 FROM events WHERE status='quarantine' AND source_url=? AND name=?",
                 (url,row['name'])).fetchone():
        return
    city = municipality(row)
    if not city:
        hold(c, 'event', url, 'venue_review', dict(
            id=ident, title=row['name'], quote=row['place'], date=str(row['when']), date_quote=row['stamp'],
            organizer=row['organizer'], eligibility=row['audience'], evidence_route=row.get('supporting',path),
            channel_route=path, category='Charlas'))
        return
    when = row['when'].isoformat()
    item = dict(name=row['name'], url=url, type='Charlas', start=when, end=when,
                city=city, place=dict(venue=row['place'], source=url), organizer=row['organizer'])
    fields = dict(name=(item['name'],row['name']), start=(when,row['stamp']), end=(when,row['stamp']),
                  city=(city,row['place']), organizer=(row['organizer'],row['organizer']),
                  **{'place.venue':(row['place'],row['place']), 'format':('Charlas',row['form'])})
    extra = row.get('supporting', [])
    source = (url, row['body'], None)
    if extra:
        eligibility = extra[-1], row['accreditation'], row['audience']
    else:
        eligibility = url, row['body'], row['audience']
    proofs = []
    if extra and row.get('address_city') and city == row['address_city']:
        fields.pop('city')
        proofs.append(((extra[-1],row['accreditation'],None),'city',city,row['address']))
    token = TRACE.set(TRACE.get() + tuple(path) + tuple(extra))
    try:
        save_event(c, ident, item, None, source, fields, eligibility_doc=eligibility, extra_proofs=proofs)
    finally:
        TRACE.reset(token)


def watch(c, src, doc):
    """Rastreo normal de programas. No se puede suministrar una fecha retrospectiva por configuración."""
    import descubrir
    from student import monitored, hold
    kind = src['adapter']
    today = descubrir.today()
    root = CAFE if kind == 'cafe' else ROOTS[kind]
    if root != src['url'] or doc[0] != root:
        raise ValueError('Cambio de portal')
    # Los programas de noviembre se consultan desde su apertura hasta el fin de edición.
    if kind != 'cafe' and not 8 <= today.month <= 11:
        return
    budget = 160
    requested = set()

    def get(path):
        url = path[-1]
        if url == root:
            return doc[1].decode('utf-8','replace') if isinstance(doc[1], bytes) else str(doc[2])
        if len(requested) >= budget:
            raise ValueError('Programa incompleto por límite de consultas')
        requested.add(url)
        remote = dict(adapter='programa_detalle',url=url)
        try:
            body, final = estilos.fetch(url, binary=True)
            if final != url:
                raise ValueError('Redirección de programa')
        except Exception as exc:
            monitored(c, remote, exc)
            return
        monitored(c, remote, (url,body,None))
        return body.decode('utf-8','replace')

    until = min(date(today.year, 11, 30), today+timedelta(days=120)) if kind != "cafe" else today+timedelta(days=120)
    if kind == 'cafe':
        jobs = conversations(today,until,get)
    else:
        jobs = ((kind,path,PARSERS[kind](page)) for path,_,page in program(kind,today,until,get))
    for _, path, rows in jobs:
        try:
            sessions = list(rows)
        except (ValueError,TypeError):
            hold(c,'source',path[-1],'program_format',dict(adapter=kind))
            continue
        # Un cambio de fecha no es una segunda convocatoria. Solo una ficha
        # que siga enumerando ambas sesiones permite conservar las dos.
        from rastreo import review_status
        by_title = {}
        for row in sessions:
            by_title.setdefault(estilos.norm(row['name']), set()).add(str(row['when']))
        changed = set()
        for old in c.execute("SELECT id,name,start FROM events WHERE source_url=? AND status='active'", (path[-1],)).fetchall():
            title = estilos.norm(old['name'])
            if title in by_title and old['start'] not in by_title[title] and (old['start'] or '') >= str(today):
                body = next(row['body'] for row in sessions if estilos.norm(row['name']) == title)
                review_status(c,path[-1],body,ident=old['id'],reason='changed_program_date')
                changed.add(title)
        for row in sessions:
            if estilos.norm(row['name']) not in changed:
                upcoming(c,path,row,today)
