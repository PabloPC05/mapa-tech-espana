"""Fuentes de agenda públicas. Los errores se aíslan por fuente y se reportan."""
import datetime as dt
import json
import re
from html import unescape
from pathlib import Path
from urllib.parse import urljoin
from zoneinfo import ZoneInfo

import descubrir
from estilos import fetch, host, norm
from geografia import CITY_KEYS

CONFIG = Path(__file__).with_suffix('.json')
EXCLUDE = re.compile(r'\b(tesis doctoral|consejo de escuela|cinef[oó]rum|cinefoum|teatro|cancelad[oa]|aplazad[oa]|cancelled|postponed)\b', re.I)
REMOTE = re.compile(r'\b(online|virtual|zoom|webinar|en l[ií]nea)\b|https?://', re.I)


def clean(text):
    return ' '.join(unescape(re.sub('<[^>]+>', ' ', str(text or ''))).split())


def normalize(source, title, description, url, start, end, location, organizer=None):
    if not url or not start or EXCLUDE.search(title):
        return
    target = descubrir.public_url(str(url), source['url'])
    if not target or host(target).removeprefix('www.') != host(source['url']).removeprefix('www.'):
        return
    item = dict(name=title, description=description, url=target, location=location,
                startDate=start, endDate=end, organizer=organizer)
    return descubrir.parse(item, source['url'])


def tribe(source):
    for page in range(1, 6):
        url = source['url'] + (f'?page={page}' if page > 1 else '')
        data = json.loads(fetch(url)[0])
        for row in data['events']:
            if row.get('status', 'publish') != 'publish' or row.get('hide_from_listings') or row.get('is_virtual'):
                continue
            venue = row.get('venue') or {}
            if not isinstance(venue, dict):
                continue
            if REMOTE.search(str(venue.get('venue', ''))) or REMOTE.search(clean(row.get('title'))):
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
            break


def calendar(source, fallback=None):
    from icalendar import Calendar
    data = Calendar.from_ical(fetch(source['url'])[0])
    if str(data.get('METHOD')).upper() == 'CANCEL':
        return
    for event in data.walk('VEVENT'):
        if (str(event.get('CLASS', 'PUBLIC')).upper() != 'PUBLIC'
                or str(event.get('STATUS', 'CONFIRMED')).upper() != 'CONFIRMED'
                or 'RRULE' in event or 'DTSTART' not in event):
            continue
        street = clean(event.get('LOCATION'))
        if not street or REMOTE.search(street):
            continue
        start = event.decoded('DTSTART')
        end = event.decoded('DTEND') if 'DTEND' in event else start
        if not isinstance(start, dt.datetime) and end > start:
            end -= dt.timedelta(days=1)  # RFC 5545, último día excluido
        if source.get('kind') == 'ocgroups' and norm(street.split(',')[-1]) not in ('es', 'spain', 'espana'):
            continue
        city = source.get('city')
        if city and norm(city) not in norm(street):
            continue
        if isinstance(start, dt.datetime) and start.tzinfo:
            zone = ZoneInfo(source.get('timezone', 'Europe/Madrid'))
            start, end = start.astimezone(zone), end.astimezone(zone)
        location = dict(address=dict(streetAddress=street, addressLocality=city, addressCountry='ES'))
        organizer = clean(data.get('X-WR-CALNAME'))
        description = clean(event.get('DESCRIPTION'))
        yield normalize(source, clean(event.get('SUMMARY')), description, event.get('URL') or fallback,
                        start.isoformat(), end.isoformat(), location, organizer)


def ocgroups(source):
    # CNCF publica en Open Community Groups desde la migración de Bevy.
    html = fetch(source['url'])[0]
    cards = re.split(r'<a href="(/cncf/group/[\w-]+/event/[\w-]+)"', html)
    remaining = 6
    for path, body in zip(cards[1::2], cards[2::2]):
        match = re.search(r'icon-location.*?<span[^>]*>([^<]+)', body.split('</a>')[0], re.S)
        if not match:
            continue
        city = CITY_KEYS.get(norm(clean(match[1]).split(',')[-1]))
        if city:
            url = urljoin(source['url'], path)
            yield from calendar(dict(source, city=city, url=url+'/calendar.ics'), url)
            remaining -= 1
            if remaining == 0:
                break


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
    today = descubrir.TODAY
    candidates = []
    for offset in range(source['months']):
        year, month = divmod(today.month - 1 + offset, 12)
        sitemap = urljoin(source['url'], f'/sitemap-events-{today.year+year}-{month+1:02}.xml')
        xml = fetch(sitemap)[0]
        links = re.findall(r'<loc>(https://gdg\.community\.dev/events/details/google-([\w-]+?)-presents-[\w-]+/?)</loc>', xml)
        candidates.append([url for url, slug in links if slug in slugs])
    # El índice del mes actual incluye eventos pasados en orden cronológico.
    urls = candidates[0][::-1]
    upcoming = [url for group in candidates[1:] for url in group]
    limit = source['limit']
    split = min(len(upcoming), limit//2)
    errors = []
    queue = list(dict.fromkeys(upcoming[:split] + urls + upcoming[split:]))
    if len(queue) > limit:
        # Revisar las fichas prioritarias siempre y rotar el resto dos veces al día.
        priority = limit // 2
        tail = queue[priority:]
        size = limit - priority
        batch = int(dt.datetime.now(dt.timezone.utc).timestamp() // 43200)
        offset = (batch % ((len(tail) + size - 1) // size)) * size
        queue = queue[:priority] + (tail[offset:] + tail[:offset])[:size]
    for url in queue:
        try:
            event = descubrir.gdg_event(*fetch(url))
            if event and event['end'] >= today.isoformat() and not EXCLUDE.search(event['name']):
                yield event
        except (ValueError, OSError) as exc:
            errors.append(str(exc))
    if errors:
        raise ValueError(f'{len(errors)} fichas GDG inaccesibles ({errors[0]})')


def run():
    readers = dict(bevy=bevy, ocgroups=ocgroups, tribe=tribe, ical=calendar)
    for source in json.loads(CONFIG.read_text(encoding='utf-8')):
        records, error = [], None
        try:
            records.extend(row for row in readers[source['kind']](source) if row)
        except Exception as exc:
            error = str(exc)[:180]
        yield source['id'], source['kind'], source['url'], records, error
