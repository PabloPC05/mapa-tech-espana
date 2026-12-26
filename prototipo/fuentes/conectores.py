"""Fuentes de agenda públicas. Los errores se aíslan por fuente y se reportan."""
import datetime as dt
import json
import subprocess
from collections import Counter
from ipaddress import ip_address
import re
from html import unescape
from pathlib import Path
from urllib.parse import urljoin
from zoneinfo import ZoneInfo

import descubrir
from estilos import fetch, host, norm
from geografia import CITY_KEYS, event_place

stats = {}
NETWORK_ERRORS = (ValueError, OSError, subprocess.TimeoutExpired, subprocess.CalledProcessError)


def count(source, key, amount=1):
    if '_stats' in source:
        source['_stats'][key] += amount


def partial(source, detail):
    count(source, 'incidencias')
    source.setdefault('_issues', []).append(detail)


CONFIG = Path(__file__).with_suffix('.json')
EXCLUDE = re.compile(r'\b(tesis doctoral|consejo de escuela|cinef[oó]rum|cinefoum|teatro|cancelad[oa]|aplazad[oa]|cancelled|postponed)\b', re.I)
REMOTE = re.compile(r'\b(online|virtual|zoom|webinar|en l[ií]nea)\b|https?://', re.I)
REMOTE_PLACE = re.compile(r'(?:online|virtual|zoom|webinar|en l[ií]nea|google meet|microsoft teams)'
                          r'(?:\s*[:·-]?\s*https?://\S+)?|https://(?:meet\.google\.com|[\w.-]*zoom\.us|teams\.microsoft\.com)/\S+',re.I)
# Avisos docentes o internos de los calendarios de delegaciones. No convocan un acto.
NOTICE = re.compile(
    r"\b(?:canvis?|cambios?|troco)\s+(?:de\s+|d['’])?(?:horari[oa]?|aula|grupo?|classe|clase)\b|"
    r"\b(?:no hi ha|no hay|sin|sense)\s+(?:classes?|clases?)\b|\bno\s+lecti[uv]o?s?\b|"
    r"\b(?:inici|inicio|comienzo|fi|fin|final)\s+(?:de\s+|del\s+|de\s+las?\s+|de\s+les\s+|d['’])"
    r"(?:(?:classes|clases|quadrimestre|cuatrimestre|semestre|ex[àáa]mene?s)\b|curs[o]?(?=\s+(?:acad|escolar|20\d\d)|\s*$))|"
    r"^(?:dia\s+|día\s+)?(?:festi[uv]o?s?|vacances|vacaciones|ex[àáa]men(?:e?s)?|parcials?|parciales)\b|"
    r"\b(?:per[ií]ode?o?|plazo|termini)\s+(?:de\s+)?(?:matr[ií]cula|ex[àáa]mene?s)|^(?:auto)?matr[ií]cula\b|"
    r"^(?:junta|claustro|claustre|reuni[oó]n?\s+(?:de\s+)?(?:junta|interna|delegaci[oó]n?|coordinaci[oó]n?))\b",re.I)
ACT = re.compile(r'\b(?:taller(?:es|s)?|charlas?|xerrad[ae]s?|jornad[ae]s?|xornadas?|hackath?[oó]n|workshops?|concursos?|'
                 r'torneos?|conferenci[ae]s?|conferències|ponencias?|seminari[os]*|semin[aá]rios?|festival|feria|fira)\b',re.I)
CANCELLED = re.compile(r'\b(cancelad[oa]s?|aplazad[oa]s?|cancelled|canceled|postponed)\b',re.I)


def clean(text):
    plain=unescape(re.sub('<[^>]+>', ' ', str(text or '')))
    return ' '.join(plain.replace('\u200b','').replace('\ufeff','').split())


def normalize(source, title, description, url, start, end, location, organizer=None, *, external=False,
              timezone=None, mode=None):
    if not url or not start or not title:
        count(source, 'incompletos')
        return
    if source.get('_capture'):
        # La elegibilidad estudiantil se contrasta por organizador en canales.py.
        import panorama
        if NOTICE.search(title) and not ACT.search(title):
            count(source, 'aviso_docente')
            return
        target = descubrir.public_url(str(url), source['url'])
        if not target:return
        item = dict(name=title, startDate=start, endDate=end, location=location, organizer=organizer,
                    timezone=timezone,eventAttendanceMode=mode)
        return panorama.session(item, target, source)
    if source.get('computing_only') and not descubrir.COMPUTING_TITLE.search(title):
        count(source, 'sin_tema_informatico_en_titulo')
        return
    if EXCLUDE.search(title) or not descubrir.relevant(title, description):
        count(source, 'fuera_de_tema')
        return
    target = descubrir.public_url(str(url), source['url'])
    if not target or (not external and host(target).removeprefix('www.') != host(source['url']).removeprefix('www.')):
        count(source, 'url_descartada')
        return
    domain = host(target)
    try:
        private = not ip_address(domain).is_global
    except ValueError:
        private = '.' not in domain or domain.endswith(('.local', '.localhost', '.internal'))
    if private:
        count(source, 'url_descartada')
        return
    item = dict(name=title, description=description, url=target, location=location,
                startDate=start, endDate=end, organizer=organizer)
    record = descubrir.parse(item, source['url'], allow_external=external)
    if not record:
        count(source, 'fecha_descartada' if event_place(item)[0] else 'sin_municipio')
    return record


def tribe(source):
    capture = source.get('_capture')
    for page in range(1, 6):
        url = source['url'] + (f'?page={page}' if page > 1 else '')
        raw = source['_raw'] if '_raw' in source else fetch(url)[0]
        data = json.loads(raw)
        count(source, 'paginas')
        for row in data['events']:
            count(source, 'leidos')
            if (row.get('status', 'publish') != 'publish' or row.get('hide_from_listings')
                    or (row.get('is_virtual') and not capture)
                    or row.get('event_status') in ('canceled','cancelled','postponed')):
                count(source, 'no_publicos_o_virtuales')
                continue
            venue = row.get('venue')
            if isinstance(venue, list):
                venue = next((v for v in venue if isinstance(v, dict)), {})
            if not isinstance(venue, dict):
                venue = {}
            if not capture and not venue and not source.get('city'):
                count(source, 'sin_municipio')
                continue
            if not capture and (REMOTE.search(str(venue.get('venue', ''))) or REMOTE.search(clean(row.get('title')))):
                count(source, 'no_publicos_o_virtuales')
                continue
            address = dict(addressLocality=venue.get('city') or (None if capture else source.get('city')),
                           addressCountry=venue.get('country') or venue.get('country_code') or 'ES',
                           streetAddress=venue.get('address'), postalCode=venue.get('zip'))
            location = dict(name=venue.get('venue'), address=address,
                            geo=dict(latitude=venue.get('geo_lat'), longitude=venue.get('geo_lng')))
            def stamp(key):
                value = row.get(key) or ''
                if not isinstance(value,str):return None
                return value[:10] if row.get('all_day') else value.replace(' ', 'T')
            orgs = row.get('organizer') or []
            names = [o['organizer'] for o in (orgs if isinstance(orgs,list) else [orgs])
                     if isinstance(o,dict) and o.get('organizer')]
            mode = None
            if row.get('is_virtual') is True:
                mode = 'MixedEventAttendanceMode' if row.get('virtual_event_type')=='hybrid' else 'OnlineEventAttendanceMode'
            record = normalize(source, clean(row.get('title')), clean(row.get('description')), row.get('url'),
                               stamp('start_date'), stamp('end_date'), location,
                               names if capture else next(iter(names),None),timezone=row.get('timezone'),mode=mode)
            if record and capture and orgs and not names:record['_unresolved']=True
            if record and source.get('_capture') and row.get('id'):
                record['sourceId'] = f"tribe-{host(source['url'])}-{row['id']}"
            yield record
        if '_raw' in source or page >= data['total_pages']:
            return
    partial(source, 'Quedan páginas Tribe sin leer')


def occurrences(data, source):
    from icalendar import Calendar
    events = data.walk('VEVENT')
    count(source, 'leidos', len(events))
    # No acortar el horizonte de los eventos únicos. Conservar en la serie
    # los cambios y cancelaciones por RECURRENCE-ID, así como sus VTIMEZONE.
    groups = {str(e.get('UID')) for e in events if 'RRULE' in e or 'RDATE' in e}
    for event in events:
        if str(event.get('UID')) not in groups and 'RECURRENCE-ID' not in event:
            yield event
    if not groups:
        return
    import recurring_ical_events
    start = descubrir.today()
    for uid in groups:
        series = Calendar()
        for item in data.subcomponents:
            if item.name == 'VTIMEZONE' or (item.name == 'VEVENT' and str(item.get('UID')) == uid):
                series.add_component(item)
        try:
            rows = recurring_ical_events.of(series).between(start, start + dt.timedelta(days=90))
        except (ValueError, TypeError, KeyError, OverflowError) as exc:
            partial(source, 'Serie iCal inválida: '+str(exc))
            continue
        count(source, 'ocurrencias', len(rows))
        valid=[row for row in rows if str(row.get('STATUS','')).upper()!='CANCELLED']
        yield from sorted(valid,key=lambda row:row.decoded('DTSTART').isoformat())[:3]


def province_codes():
    provinces, towns = {}, {}
    municipalities = json.loads(CONFIG.with_name('municipios.json').read_text(encoding='utf-8'))
    for province, rows in municipalities.items():
        provinces[norm(province)] = rows[0][1][:2]
        for name, ine, *_ in rows:
            city = CITY_KEYS.get(norm(name)) or CITY_KEYS.get(norm(f'{name} ({province})'))
            if city:
                towns[city] = ine[:2]
    provinces.update(alicante='03', castellon='12', alava='01', vizcaya='48', guipuzcoa='20',
                     gerona='17', lerida='25', orense='32', baleares='07', islasbaleares='07', lacoruna='15', coruna='15')
    return provinces, towns


PROVINCES, CITY_PROVINCE = province_codes()
# Códigos provinciales del INE. Un sufijo autonómico valida la dirección,
# pero por sí solo no permite elegir una ciudad.
REGIONS = {
    norm(name): set(codes.split())
    for names, codes in [
        ('Andalucía', '04 11 14 18 21 23 29 41'), ('Aragón', '22 44 50'),
        ('Principado de Asturias', '33'), ('Canarias', '35 38'),
        ('Castilla-La Mancha', '02 13 16 19 45'), ('Castilla y León', '05 09 24 34 37 40 42 47 49'),
        ('Cataluña|Catalunya|Catalonia', '08 17 25 43'),
        ('Comunidad Valenciana|Comunitat Valenciana', '03 12 46'),
        ('Extremadura', '06 10'), ('Galicia', '15 27 32 36'),
        ('Comunidad de Madrid|Community of Madrid', '28'), ('Región de Murcia', '30'),
        ('Comunidad Foral de Navarra', '31'), ('País Vasco|Euskadi|Basque Country', '01 20 48'),
    ] for name in names.split('|')
}
SPAIN = re.compile(r'(?:^|[,;·(]\s*|\s+(?=Spain|España|Espanya))(?:España|Espanya|Spain|ES|ESP)\s*\)?$', re.I)
POSTCODE = re.compile(r'\b(?:0[1-9]|[1-4]\d|5[0-2])\d{3}\b')
STREET = re.compile(r'^(?:c/|c\.|calle\b|carrer\b|av\.|avenida\b|avinguda\b|plaza\b|plaça\b|rúa\b|paseo\b)', re.I)


def local_city(street, fixed=None):
    """Resuelve sedes de una fuente española. Una calle sola no cambia la ciudad."""
    parts = [x.strip() for x in re.split('[,;·]', SPAIN.sub('', street)) if x.strip()]
    fixed = CITY_KEYS.get(norm(fixed), fixed) if fixed else None
    province = CITY_PROVINCE.get(fixed)
    codes = {cp[:2] for cp in POSTCODE.findall(street)}
    if province:
        codes.add(province)
    # La última parte de una dirección internacional puede ser un país o
    # estado extranjero. No asignar una ciudad por coincidencia del topónimo.
    region = None
    for i, part in enumerate(parts):
        if STREET.match(part):
            continue
        label = POSTCODE.sub('', part).strip()
        key = norm(re.sub(r'^provincia (?:de |del )?', '', label, flags=re.I))
        if key in REGIONS:
            region = REGIONS[key]
            continue
        city = CITY_KEYS.get(key)
        if key in PROVINCES:
            codes.add(PROVINCES[key])
        if city:
            if city in CITY_PROVINCE:
                codes.add(CITY_PROVINCE[city])
        elif key not in PROVINCES and label:
            if len(parts) > 1 and i == len(parts)-1 and not SPAIN.search(street):
                if not re.search(r'\d|\b(?:sala|aula|auditorio|salón|saló|auditori|piso|planta|local|bajo|campus)\b', label, re.I):
                    return None
            # Homónimos sin coma, como «Toledo OH» o «Córdoba Argentina».
            if re.search(r'\s(?:OH|Ohio|USA|United States|Argentina|Colombia|México|Perú|Venezuela)$', label, re.I):
                return None
    if len(codes) > 1 or (region and not codes.issubset(region)):
        return None
    address = dict(streetAddress=street, addressCountry='ES')
    city, _ = event_place({'location': {'address': address}})
    if city and codes and CITY_PROVINCE.get(city) not in codes:
        return None
    city = city or fixed
    if region and CITY_PROVINCE.get(city) not in region:
        return None
    return city


def calendar_city(source, street):
    """La sede interna se acredita mediante una coincidencia completa de LOCATION."""
    city = local_city(street, source.get('city'))
    if city or source.get('country') != 'ES' or not street:
        return city
    # Los calendarios nacionales pueden incluir actos itinerantes o extranjeros.
    # No extender la sede del centro a direcciones sin acreditar.
    sites = source.get('internal_venues', [])
    if norm(street) in {norm(site) for site in sites}:
        return CITY_KEYS.get(norm(source.get('default_city', '')))
    return None


def meetup_detail(source, event, organizer, description):
    """Meetup omite LOCATION del iCal. Confirmar la edición en la ficha pública."""
    url = str(event.get('URL') or '')
    route = re.fullmatch(r'https://www\.meetup\.com/([\w-]+)/events/([\w-]+)/?', url)
    if not route or source['url'] != f'https://www.meetup.com/{route[1]}/events/ical/':
        count(source, 'url_descartada')
        return
    day = event.decoded('DTSTART').isoformat()[:10]
    if day < descubrir.today().isoformat():
        count(source, 'fecha_descartada')
        return
    html, final = fetch(url)
    count(source,'fichas_meetup')
    if final.rstrip('/') != url.rstrip('/'):
        count(source,'url_descartada')
        return
    for raw in re.findall(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>',html,re.I|re.S):
        try:
            data = json.loads(raw)
        except ValueError:
            continue
        for item in descubrir.events(data):
            if (str(item.get('url') or '').rstrip('/') != url.rstrip('/')
                    or descubrir.iso_day(item.get('startDate')) != day):
                continue
            if ('OnlineEventAttendanceMode' in str(item.get('eventAttendanceMode'))
                    or EXCLUDE.search(str(item.get('name') or ''))):
                count(source, 'no_publicos_o_cancelados')
                return
            city, _ = event_place(item)
            fixed=source.get('city')
            if not city or (fixed and city != fixed and (not CITY_PROVINCE.get(city) or CITY_PROVINCE[city]!=CITY_PROVINCE.get(fixed))):
                count(source,'fuera_de_zona')
                return
            item['description'] = description or item.get('description')
            record = descubrir.parse(item, url)
            if not record:
                count(source, 'descartados')
                return
            record['listingUrl'] = source['url']
            record.setdefault('registration',dict(url=url,source=url))
            if record['type'] == 'Conferencias':
                record['type'] = 'Meetups'
            if organizer:
                record['organizer'] = organizer
            return record
    count(source, 'sin_confirmar')


def calendar(source, fallback=None):
    from icalendar import Calendar
    raw = source['_raw'] if '_raw' in source else fetch(source['url'])[0]
    data = Calendar.from_ical(raw)
    if str(data.get('METHOD')).upper() == 'CANCEL':
        count(source, 'cancelados')
        return
    name = data.get('X-WR-CALNAME')
    organizer = clean(name[0] if isinstance(name,list) and name else name)
    capture = source.get('_capture')
    for event in occurrences(data, source):
        if (str(event.get('CLASS', 'PUBLIC')).upper() != 'PUBLIC'
                or str(event.get('STATUS', 'CONFIRMED')).upper() != 'CONFIRMED'
                or 'DTSTART' not in event):
            count(source, 'no_publicos_o_cancelados')
            continue
        street = clean(event.get('LOCATION'))
        description = clean(event.get('DESCRIPTION'))
        title = clean(event.get('SUMMARY'))
        if not capture and (REMOTE.search(street) or REMOTE.search(title)):
            count(source, 'virtuales')
            continue
        if not street and capture:
            day = event.decoded('DTEND' if 'DTEND' in event else 'DTSTART').isoformat()[:10]
            if event.get('URL') and day>=str(descubrir.today()):
                source.setdefault('_details',[]).append(str(event['URL']))
        if not capture and not street and host(source['url']) == 'www.meetup.com':
            try:
                record = meetup_detail(source,event,organizer,description)
                if record:
                    yield record
            except NETWORK_ERRORS + (KeyError, TypeError, AttributeError) as exc:
                partial(source, f'Ficha Meetup: {exc}')
            continue
        if not capture and not street and not (source.get('city') and re.search(
                r'\b(?:presencial|in.person|on.site)\b', title+' '+description[:240], re.I)):
            count(source, 'sin_sede')
            continue
        start = event.decoded('DTSTART')
        end = event.decoded('DTEND') if 'DTEND' in event else (
            start+event.decoded('DURATION') if 'DURATION' in event else start)
        if isinstance(start,dt.datetime)!=isinstance(end,dt.datetime):continue
        if not isinstance(start, dt.datetime) and end > start:
            end -= dt.timedelta(days=1)  # RFC 5545, último día excluido
        # El nombre abreviado en la tarjeta de CNCF solo sirve para elegir
        # qué calendario consultar. La publicación exige país explícito.
        if not (source.get('_card_es') or SPAIN.search(street)):
            if source.get('kind') == 'ocgroups' or not (source.get('city') or source.get('country') == 'ES'):
                count(source, 'sin_pais_es')
                continue
        remote = capture and REMOTE_PLACE.fullmatch(street)
        if capture:
            city = local_city(street) if street and not remote else None
        else:
            city = calendar_city(source,street)
        if not city and (not capture or (street and not remote and ',' in street and not SPAIN.search(street))):
            count(source, 'fuera_de_zona')
            continue
        location = dict(address=dict(streetAddress=street, addressCountry='ES', addressLocality=city)) if city else None
        if not capture and isinstance(start, dt.datetime) and start.tzinfo:
            zone = ZoneInfo(source.get('timezone', 'Europe/Madrid'))
            start, end = start.astimezone(zone), end.astimezone(zone)
        party = organizer
        timezone = None
        if capture:
            timezone = event['DTSTART'].params.get('TZID')
            if 'ORGANIZER' in event:
                party = clean(event['ORGANIZER'].params.get('CN'))
            elif source.get('own_domain') or host(source['url'])!=source.get('domain'):
                # X-WR-CALNAME es el título del calendario, no el organizador.
                party = None
        record = normalize(source, title, description, event.get('URL') or fallback,
                           start.isoformat(), end.isoformat() if not capture or 'DTEND' in event or 'DURATION' in event else None,
                           location, party, external=True, timezone=timezone,
                           mode='OnlineEventAttendanceMode' if remote else None)
        if record and capture and 'ORGANIZER' in event and not party:record['_unresolved']=True
        if record and capture and event.get('UID'):
            record['sourceId'] = 'ical-'+str(event['UID'])
            if 'RECURRENCE-ID' in event:
                record['occurrence'] = event.decoded('RECURRENCE-ID').isoformat()
        yield record


def ocgroups(source):
    # CNCF publica en Open Community Groups desde la migración de Bevy.
    html = fetch(source['url'])[0]
    cards = re.split(r'<a href="(/cncf/group/[\w-]+/event/[\w-]+)"', html)
    remaining = 6
    for path, body in zip(cards[1::2], cards[2::2]):
        count(source, 'tarjetas')
        match = re.search(r'icon-location.*?<span[^>]*>([^<]+)', body.split('</a>')[0], re.S)
        if not match:
            count(source, 'sin_sede')
            continue
        street = clean(match[1])
        card_es = bool(SPAIN.search(street))
        city = local_city(street)
        if city or card_es:
            url = urljoin(source['url'], path)
            count(source, 'candidatos')
            try:
                feed = dict(source, kind='ocgroups', city=city, _card_es=card_es, url=url+'/calendar.ics')
                yield from calendar(feed, url)
            except NETWORK_ERRORS as exc:
                partial(source, f'Calendario CNCF: {exc}')
            remaining -= 1
            if remaining == 0:
                break
        else:
            count(source, 'sin_municipio_es')


def bevy_months(source, slugs):
    today = descubrir.today()
    months = 0
    candidates = []
    for offset in range(source['months']):
        year, month = divmod(today.month - 1 + offset, 12)
        sitemap = urljoin(source['url'], f'/sitemap-events-{today.year+year}-{month+1:02}.xml')
        try:
            xml = fetch(sitemap)[0]
            months += 1
        except NETWORK_ERRORS as exc:
            partial(source, f'Índice GDG {year+today.year}-{month+1:02}: {exc}')
            candidates.append([])
            continue
        links = re.findall(r'<loc>(https://gdg\.community\.dev/events/details/google-([\w-]+?)-presents-[\w-]+/?)</loc>', xml)
        candidates.append([(url, slug) for url, slug in links if slug in slugs])
    # El índice del mes actual incluye eventos pasados en orden cronológico.
    if not months:
        raise ValueError('Ningún índice mensual GDG accesible')
    return candidates


def bevy(source):
    # /api/ está excluido por robots.txt. El directorio incluye los capítulos
    # universitarios y los encuentros de Women Techmakers publicados por GDG.
    html = fetch(source['url'])[0]
    marker = re.search(r'var\s+localChapters\s*=\s*', html)
    if not marker:
        raise ValueError('Directorio de capítulos GDG no reconocido')
    chapters = json.JSONDecoder().raw_decode(html[marker.end():])[0]
    slugs = {c['url'].rstrip('/').split('/')[-1] for c in chapters if c.get('country') == 'Spain'}
    if not slugs:
        raise ValueError('Sin capítulos de España en el directorio GDG')
    today = descubrir.today()
    count(source, 'capitulos', len(slugs))
    candidates = [[url for url, slug in group] for group in bevy_months(source, slugs)]
    past = source.get('_past', set())
    for i, group in enumerate(candidates):
        candidates[i] = [url for url in group if url.rstrip('/') not in past]
        count(source, 'pasadas_conocidas', len(group) - len(candidates[i]))
    urls = candidates[0][::-1]
    upcoming = [url for group in candidates[1:] for url in group]
    limit = source['limit']
    split = min(len(upcoming), limit//2)
    failed = 0
    queue = list(dict.fromkeys(upcoming[:split] + urls + upcoming[split:]))
    count(source, 'candidatos', len(queue))
    if len(queue) > limit:
        # Revisar las fichas prioritarias siempre y rotar el resto dos veces al día.
        priority = limit // 2
        tail = queue[priority:]
        size = limit - priority
        batch = int(dt.datetime.now(dt.timezone.utc).timestamp() // 43200)
        offset = (batch % ((len(tail) + size - 1) // size)) * size
        queue = queue[:priority] + (tail[offset:] + tail[:offset])[:size]
    for url in queue:
        count(source, 'leidos')
        try:
            event = descubrir.gdg_event(*fetch(url))
            if event and event['end'] >= today.isoformat() and not EXCLUDE.search(event['name']):
                yield event
            else:
                count(source, 'caducados_o_descartados')
        except NETWORK_ERRORS as exc:
            failed += 1
            partial(source, f'Ficha GDG: {exc}')
    if queue and failed == len(queue):
        raise ValueError('Ninguna ficha GDG accesible')


def run(past_urls=()):
    past = {url.split('#')[0].split('?')[0].rstrip('/') for url in past_urls if url}
    readers = dict(bevy=bevy, ocgroups=ocgroups, tribe=tribe, ical=calendar)
    stats.clear()
    configured=json.loads(CONFIG.read_text(encoding='utf-8'))

    for source in configured:
        records, error = [], None
        stats[source['id']] = source['_stats'] = Counter(leidos=0)
        source['_issues'] = []
        if source['kind'] == 'bevy':
            source['_past'] = past
        try:
            records.extend(row for row in readers[source['kind']](source) if row)
        except Exception as exc:
            if records:
                partial(source, str(exc))
            else:
                error = str(exc)[:180] or type(exc).__name__
        issues = source['_issues']
        if not error and issues:
            error = f'Parcial: {len(issues)} incidencias. {issues[0]}'[:180]
        count(source, 'aceptados', len(records))
        yield source['id'], source['kind'], source['url'], records, error
