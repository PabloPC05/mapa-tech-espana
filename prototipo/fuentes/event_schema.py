"""Fechas y estado comunes a las fichas y al marcado de Google Event."""
from datetime import date, datetime
import calendar
import re
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

COMMUNITY = 'Comunidad tecnológica'
CB_INDEX = 'https://directory.communitybuilders.dev/data/communities.json'
CB_CREDIT = 'Community Builders (CC BY 4.0)'


def review_cutoff(today):
    day = date.fromisoformat(today)
    year,month = divmod(day.year*12+day.month-1-18,12)
    return date(year,month+1,min(day.day,calendar.monthrange(year,month+1)[1])).isoformat()


MONTHS = 'enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre'.split()
STATES = {
    'confirmed': ('Confirmado', 'EventScheduled'),
    'cancelled': ('Cancelado', 'EventCancelled'),
    'postponed': ('Aplazado', 'EventPostponed'),
    'rescheduled': ('Reprogramado', 'EventRescheduled'),
    'pending': ('Por confirmar', None),
}
SIGNUP = {
    'open': 'Inscripción abierta', 'closed': 'Inscripción cerrada',
    'preregistration': 'Preinscripción', 'interest': 'Lista de interés',
    'soldout': 'Plazas agotadas', 'waitlist': 'Lista de espera',
}


def activity_cutoff(today):
    """Fecha límite exclusiva para los últimos doce meses civiles."""
    day = date.fromisoformat(today)
    try:return day.replace(year=day.year-1).isoformat()
    except ValueError:return day.replace(year=day.year-1,day=28).isoformat()


def _zone(item):
    if item.get('timezone'):
        try:return ZoneInfo(item['timezone'])
        except (ValueError,TypeError,ZoneInfoNotFoundError):pass
    coords = item.get('coords') or []
    canaries = (item.get('region') == 'Canarias' or
                str((item.get('place') or {}).get('postalCode', '')).startswith(('35', '38')) or
                (len(coords) == 2 and isinstance(coords[1], (int, float)) and 27 <= coords[1] < 30))
    return ZoneInfo('Atlantic/Canary' if canaries else 'Europe/Madrid')


def _iso(item, value):
    """Una fecha civil nunca pasa por UTC ni adquiere una hora artificial."""
    if not isinstance(value, str):
        return None
    try:
        if re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
            return date.fromisoformat(value).isoformat()
        if not re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d(?::\d\d(?:\.\d+)?)?(?:Z|[+-]\d\d:\d\d)?', value):
            return None
        dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
        if dt.tzinfo:
            dt = dt.astimezone(_zone(item))
        return dt.isoformat(timespec='minutes' if len(value) == 16 or value[16] != ':' else 'auto')
    except ValueError:
        return None


def _moment(item, field):
    day = _iso(item, item.get(field))
    if not day and item.get('eventState')=='postponed':return None
    raw = item.get(field + 'At')
    instant = _iso(item, raw)
    if not instant:
        return day
    # El agregador serializa las fechas sin hora a medianoche UTC.
    if item.get('source_id') == 'dev.events' and re.search(r'T00:00:00(?:\.0+)?(?:Z|\+00:00)$', raw):
        return day or raw[:10]
    # Una corrección de fecha no debe heredar la hora antigua.
    if day and day[:10] not in (raw[:10], instant[:10]):
        return day
    return instant


def _previous(item):
    # previousStart designa otra edición, no una reprogramación.
    prior = _iso(item, item.get('previousStartDate'))
    current = _moment(item, 'start')
    if prior and current and (prior[:10] != current[:10] or
                              (len(prior) > 10 and len(current) > 10 and prior[:16] != current[:16])):
        return prior


def _state(item):
    state = item.get('eventState') or item.get('status', 'confirmed')
    if item.get('cancelled') or state == 'cancelled':
        return 'cancelled'
    if state == 'postponed':
        return state
    if state != 'confirmed' or not _moment(item, 'start') or item.get('conflict'):
        return 'pending'
    return 'rescheduled' if _previous(item) else 'confirmed'


def event_status(item):
    return STATES[_state(item)][0]


def _display(value):
    day = date.fromisoformat(value[:10])
    label = f'{day.day} de {MONTHS[day.month-1]} de {day.year}'
    if len(value) > 10:
        label += ', ' + value[11:16]
    return label


def when(item):
    start, end = _moment(item, 'start'), _moment(item, 'end')
    if not start:
        return item.get('expected') or 'Fecha por confirmar'
    label = _display(start)
    if end and end[:10] > start[:10]:
        label += ' – ' + _display(end)
    elif end and end[:10] == start[:10] and len(end) > 10:
        if len(start) == 10:
            label += ' · fin a las ' + end[11:16]
        elif end[11:16] > start[11:16]:
            label += '–' + end[11:16]
    state = _state(item)
    if state == 'rescheduled':
        label += ' · antes ' + _display(_previous(item))
    elif state in ('cancelled', 'postponed'):
        label = 'Fecha original · ' + label
    return label


def registration(item):
    state = _state(item)
    if state == 'cancelled':
        return 'Evento cancelado'
    if state == 'postponed':
        return 'Evento aplazado · consulta con la organización'
    data = item.get('registration') or {}
    parts = [SIGNUP.get(data.get('status'), 'Inscripción por confirmar')]
    for key, title in [('opens', 'Apertura'), ('closes', 'Cierre')]:
        iso = _iso(item, data.get(key + 'At')) or _iso(item, data.get(key))
        label = _display(iso) if iso else data.get(key + 'Label')
        if label:
            parts.append(title + (' el ' if iso else ' · ') + label)
    return ' · '.join(parts)


def _known(value):
    return isinstance(value, str) and value.strip().casefold() not in {
        '', 'por determinar', 'por anunciar', 'por confirmar', 'pendiente', 'tbd', 'online', 'virtual'
    }


def schema(item, canonical):
    """Solo una edición presencial identificable, con dirección concreta."""
    state = _state(item)
    start, end = _moment(item, 'start'), _moment(item, 'end')
    place = item.get('place') or {}
    name, city = item.get('name'), item.get('city')
    venue, street = place.get('venue'), place.get('address')
    if state == 'pending' or item.get('conflict') or not start or item.get('modality') in ('online','hybrid'):
        return None
    if not all(map(_known, (name, city, venue, street))):
        return None
    if venue.casefold() in (name.casefold(), city.casefold()) or street.casefold() == city.casefold():
        return None
    if end and (end[:10] < start[:10] or
                (len(end) > 10 and len(start) > 10 and end[:16] < start[:16])):
        return None
    address = {'@type': 'PostalAddress', 'streetAddress': street,
               'addressLocality': city, 'addressCountry': 'ES'}
    if re.fullmatch(r'\d{5}', str(place.get('postalCode'))):
        address['postalCode'] = str(place['postalCode'])
    event = {'@context': 'https://schema.org', '@type': 'Event', 'name': name,
             'eventStatus': 'https://schema.org/' + STATES[state][1], 'startDate': start,
             'location': {'@type': 'Place', 'name': venue, 'address': address}}
    event['eventAttendanceMode']='https://schema.org/OfflineEventAttendanceMode'
    event['description']=item.get('description') or f"{name} · {venue}, {city} · {when(item)}"
    reg=item.get('registration') or {}
    if isinstance(reg.get('url'),str) and re.fullmatch(r'https://[a-zA-Z0-9.-]+/[^\s]*',reg['url']):
        event['offers']={'@type':'Offer','url':reg['url']}
        if reg.get('status')=='soldout':
            event['offers']['availability']='https://schema.org/SoldOut'
    url = urlsplit(canonical or '')
    if url.scheme in ('https', 'http') and url.hostname:
        event['url'] = canonical
    if end and (end[:10] != start[:10] or len(end) > 10):
        event['endDate'] = end
    if state == 'rescheduled':
        event['previousStartDate'] = _previous(item)
    if _known(item.get('organizer')):
        event['organizer'] = {'@type': 'Organization', 'name': item['organizer']}
    return event
