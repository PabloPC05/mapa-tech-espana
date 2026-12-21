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
from estilos import fetch, host
from geografia import event_place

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


def clean(text):
    return ' '.join(unescape(re.sub('<[^>]+>', ' ', str(text or ''))).split())


def normalize(source, title, description, url, start, end, location, organizer=None, *, external=False):
    if not url or not start or not title:
        count(source, 'incompletos')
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
    for page in range(1, 6):
        url = source['url'] + (f'?page={page}' if page > 1 else '')
        data = json.loads(fetch(url)[0])
        count(source, 'paginas')
        for row in data['events']:
            count(source, 'leidos')
            if row.get('status', 'publish') != 'publish' or row.get('hide_from_listings') or row.get('is_virtual'):
                count(source, 'no_publicos_o_virtuales')
                continue
            venue = row.get('venue')
            if isinstance(venue, list):
                venue = next((v for v in venue if isinstance(v, dict)), {})
            if not isinstance(venue, dict):
                venue = {}
            if not venue and not source.get('city'):
                count(source, 'sin_municipio')
                continue
            if REMOTE.search(str(venue.get('venue', ''))) or REMOTE.search(clean(row.get('title'))):
                count(source, 'no_publicos_o_virtuales')
                continue
            address = dict(addressLocality=venue.get('city') or source.get('city'),
                           addressCountry=venue.get('country') or 'ES',
                           streetAddress=venue.get('address'), postalCode=venue.get('zip'))
            location = dict(name=venue.get('venue'), address=address,
                            geo=dict(latitude=venue.get('geo_lat'), longitude=venue.get('geo_lng')))
            def stamp(key):
                value = row.get(key) or ''
                return value[:10] if row.get('all_day') else value.replace(' ', 'T')
            yield normalize(source, clean(row.get('title')), clean(row.get('description')), row.get('url'),
                            stamp('start_date'), stamp('end_date'), location)
        if page >= data['total_pages']:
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
        yield from rows


def calendar(source, fallback=None):
    from icalendar import Calendar
    data = Calendar.from_ical(fetch(source['url'])[0])
    if str(data.get('METHOD')).upper() == 'CANCEL':
        count(source, 'cancelados')
        return
    for event in occurrences(data, source):
        if (str(event.get('CLASS', 'PUBLIC')).upper() != 'PUBLIC'
                or str(event.get('STATUS', 'CONFIRMED')).upper() != 'CONFIRMED'
                or 'DTSTART' not in event):
            count(source, 'no_publicos_o_cancelados')
            continue
        street = clean(event.get('LOCATION'))
        description = clean(event.get('DESCRIPTION'))
        title = clean(event.get('SUMMARY'))
        if REMOTE.search(street) or REMOTE.search(title):
            count(source, 'virtuales')
            continue
        if not street and not (source.get('city') and re.search(
                r'\b(?:presencial|in.person|on.site)\b', title+' '+description[:240], re.I)):
            count(source, 'sin_sede')
            continue
        start = event.decoded('DTSTART')
        end = event.decoded('DTEND') if 'DTEND' in event else start
        if not isinstance(start, dt.datetime) and end > start:
            end -= dt.timedelta(days=1)  # RFC 5545, último día excluido
        address = dict(streetAddress=street, addressCountry='ES')
        city, _ = event_place({'location': {'address': address}})
        fixed = source.get('city')
        if city and fixed and city != fixed:
            count(source, 'fuera_de_zona')
            continue
        address['addressLocality'] = city or fixed
        if isinstance(start, dt.datetime) and start.tzinfo:
            zone = ZoneInfo(source.get('timezone', 'Europe/Madrid'))
            start, end = start.astimezone(zone), end.astimezone(zone)
        organizer = clean(data.get('X-WR-CALNAME'))
        yield normalize(source, title, description, event.get('URL') or fallback,
                        start.isoformat(), end.isoformat(), dict(address=address), organizer, external=True)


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
        city, _ = event_place({'location': street})
        if not city:
            # La lista abreviada suele terminar en la ciudad, sin el país.
            city, _ = event_place({'location': {'address': dict(streetAddress=street, addressCountry='ES')}})
        if city:
            url = urljoin(source['url'], path)
            count(source, 'candidatos')
            try:
                yield from calendar(dict(source, city=city, url=url+'/calendar.ics'), url)
            except NETWORK_ERRORS as exc:
                partial(source, f'Calendario CNCF: {exc}')
            remaining -= 1
            if remaining == 0:
                break
        else:
            count(source, 'sin_municipio_es')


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
        candidates.append([url for url, slug in links if slug in slugs])
    # El índice del mes actual incluye eventos pasados en orden cronológico.
    if not months:
        raise ValueError('Ningún índice mensual GDG accesible')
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


def run():
    readers = dict(bevy=bevy, ocgroups=ocgroups, tribe=tribe, ical=calendar)
    stats.clear()
    for source in json.loads(CONFIG.read_text(encoding='utf-8')):
        records, error = [], None
        stats[source['id']] = source['_stats'] = Counter(leidos=0)
        source['_issues'] = []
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
