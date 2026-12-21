"""WordPress España a partir del mapa oficial de próximos eventos y sus fichas."""
from collections import Counter
import datetime as dt
import json
import re
from urllib.parse import urlsplit

import descubrir
import estilos
from conectores import clean, NETWORK_ERRORS, EXCLUDE, REMOTE
from geografia import CITY_KEYS, CITIES, event_place

URL = 'https://events.wordpress.org/'
SID = 'wordpress-es'
stats = {}


def _marcadores(html):
    marker = re.search(r'wporgGoogleMap\["all-upcoming-map"\]\s*=\s*', html)
    if not marker:
        raise ValueError('No se encontró el mapa de próximos eventos WordPress')
    data = json.JSONDecoder().raw_decode(html, marker.end())[0]
    if not isinstance(data, dict) or not isinstance(data.get('markers'), list) or not data['markers']:
        raise ValueError('Mapa de WordPress vacío o no reconocido')
    return data['markers']


def _permitido(url):
    try:
        dominio = estilos.host(url)
    except ValueError:
        return False
    if dominio in ('meetup.com', 'www.meetup.com'):
        return bool(re.fullmatch(r'/(?:[a-zA-Z-]+/)?[\w-]+/events/[\w-]+/?', urlsplit(url).path))
    return dominio == 'events.wordpress.org' or dominio.endswith('.wordcamp.org')


def _ficha(html, url, city, day):
    for raw in re.findall(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>',html,re.S|re.I):
        try:
            objs = json.loads(raw)
        except ValueError:
            continue
        for item in descubrir.events(objs):
            if item.get('url') and item['url'].rstrip('/') != url.rstrip('/'):
                continue
            if 'OnlineEventAttendanceMode' in str(item.get('eventAttendanceMode')) or str(
                    item.get('eventStatus','EventScheduled')).rsplit('/',1)[-1] != 'EventScheduled':
                return None
            if event_place(item)[0] == city and descubrir.iso_day(item.get('startDate')) == day:
                return item
    # GatherPress expone la sede y las dos horas locales en HTML.
    if estilos.host(url) == 'events.wordpress.org':
        if '/campusconnect/' in url and 'Campus Connect' in html:
            return dict(startDate=day)
        times = list(dict.fromkeys(re.findall(r'<time datetime="([^"]+)"',html)))
        venue = re.search(r'<p[^>]*wp-block-post-title[^>]*>([^<]+)</p>\s*<div[^>]*gatherpress--has-venue-address',html)
        street = re.search(r'<address class="gatherpress-venue-detail__address">([^<]+)</address>',html)
        if venue and street and len(times)==2 and descubrir.iso_day(times[0])==day:
            address = dict(addressCountry='ES',addressLocality=city,streetAddress=clean(street[1]))
            return dict(startDate=times[0],endDate=times[1],location=dict(name=clean(venue[1]),address=address))


def _evento(row, counts):
    city,_=event_place({'location': {'address': {'addressLocality':clean(row.get('location')), 'addressCountry':'ES'}}})
    title, url = clean(row.get('title')), str(row.get('url') or '')
    if not city or not title or not _permitido(url):
        counts['incompletos'] += 1
        return
    if EXCLUDE.search(title) or REMOTE.search(title):
        counts['virtuales_o_cancelados'] += 1
        return
    # WordPress publica segundos UTC y el desplazamiento del evento, incluido el horario de verano.
    stamp = int(row['timestamp']) + int(row['tz_offset'])
    day = dt.datetime.fromtimestamp(stamp,dt.timezone.utc).date().isoformat()
    html, final = estilos.fetch(url)
    if not _permitido(final):
        counts['url_descartada'] += 1
        return
    item = _ficha(html, final, city, day)
    if not item:
        counts['sin_confirmar'] += 1
        return
    start, end = descubrir.dated(item)
    if end < descubrir.today() or end < start or (end-start).days>30:
        counts['fecha_descartada'] += 1
        return
    record = dict(name=title, city=city, coords=CITIES[city], url=final, origin=estilos.host(final).removeprefix('www.'),
                  type='Meetups' if row['type']=='meetup' else 'Conferencias', start=str(start), end=str(end),
                  listingUrl=URL, detailSource=final)
    if row.get('meetup'):
        record['organizer'] = clean(row['meetup'])
    record.update(descubrir.fields(item,final))
    if not record.get('place',{}).get('point'):
        try:
            x,y=float(row['longitude']),float(row['latitude'])
            lon,lat=CITIES[city]
            if (x-lon)**2+(y-lat)**2 < .35**2:
                record['coords']=[x,y]
                record['coordinateSource']=URL
        except (ValueError,TypeError,KeyError):
            pass
    if row['type']=='meetup' and urlsplit(final).hostname in ('meetup.com','www.meetup.com'):
        record.setdefault('registration',dict(url=final,source=final))
    return record


def run():
    counts = stats[SID] = Counter(leidos=0, aceptados=0)
    records, seen, errors = [], set(), []
    try:
        rows = _marcadores(estilos.fetch(URL)[0])
        for row in rows:
            if not isinstance(row,dict) or str(row.get('country')).lower()!='es':
                continue
            counts['leidos'] += 1
            if row.get('type') not in ('meetup','wordcamp'):
                counts['tipo_descartado'] += 1
                continue
            try:
                item = _evento(row,counts)
                if item and (item['url'],item['start']) not in seen:
                    seen.add((item['url'],item['start']))
                    records.append(item)
            except NETWORK_ERRORS + (KeyError, TypeError, OverflowError, AttributeError) as exc:
                errors.append(str(exc))
    except NETWORK_ERRORS as exc:
        errors.append(str(exc))
    counts.update(aceptados=len(records), incidencias=len(errors))
    error = None
    if errors:
        error = (('Parcial: ' if records else '') + errors[0])[:180]
    yield SID, 'wordpress', URL, records, error
