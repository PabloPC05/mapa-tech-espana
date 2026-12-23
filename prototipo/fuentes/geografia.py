"""Resolución local de municipios españoles. Fuentes y licencias en geografia.md."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import unicodedata


def _read(filename):
    return json.loads(Path(__file__).with_name(filename).read_text(encoding='utf-8'))


def _key(value):
    return ''.join(c for c in unicodedata.normalize('NFKD', str(value or '').lower()) if c.isalnum())


_NAMES = {
    'Alacant': 'Alicante', 'València': 'Valencia', 'Vitoria-Gasteiz': 'Vitoria',
    'Sant Vicent del Raspeig': 'San Vicente del Raspeig', 'Donostia': 'San Sebastián',
}
_ALIASES = {
    'Madrid, Spain': 'Madrid', 'La Coruña': 'A Coruña', 'Coruña': 'A Coruña', 'Seville': 'Sevilla',
    'Palma de Mallorca': 'Palma', 'Gasteiz': 'Vitoria', 'Bilbo': 'Bilbao', 'Mondragón': 'Arrasate',
    'Donostia-San Sebastián': 'San Sebastián', 'San Sebastián-Donostia': 'San Sebastián',
    'La Laguna': 'San Cristóbal de La Laguna', 'Iruña': 'Pamplona', 'Iruñea': 'Pamplona',
    'Mahón': 'Maó', 'Villarreal': 'Vila-real', 'Castellón': 'Castelló de la Plana',
    'Elche': 'Elx', 'Ibiza': 'Eivissa', 'Gerona': 'Girona', 'Lérida': 'Lleida',
    'Castellón de la Plana': 'Castelló de la Plana', 'Orense': 'Ourense',
    'Saragossa': 'Zaragoza', 'Xixón': 'Gijón', 'Uviéu': 'Oviedo',
}
_COUNTRIES = {'espana', 'spain', 'es', 'esp'}
_CP = re.compile(r'\b(?:0[1-9]|[1-4]\d|5[0-2])\d{3}\b')


def _index():
    rows = _read('municipios.json')
    postal = _read('postales.json')
    counts = Counter(_key(name) for group in rows.values() for name, *_ in group)
    cities, names, ids = {}, {}, {}
    codes, matches = defaultdict(set), defaultdict(set)
    for province, group in rows.items():
        for name, ine, lat, lon in group:
            city = _NAMES.get(name, name)
            if counts[_key(name)] > 1:
                city = f'{city} ({province})'
            ids[city] = ine
            cities[city] = [lon, lat]
            matches[_key(name)].add(city)
            names[_key(city)] = city
            for code in postal.get(ine, []):
                codes[code].add(city)
    cities.update(_read('ciudades.json'))
    names.update({k: next(iter(v)) for k, v in matches.items() if len(v) == 1})
    names.update({_key(k): v for k, v in _ALIASES.items() if v in cities})
    return cities, names, codes, matches, ids


CITIES, CITY_KEYS, _POSTAL, _MATCHES, _INE = _index()


def canonical_city(city):
    return CITY_KEYS.get(_key(city))


def municipality_id(city):
    return _INE.get(canonical_city(city))


def postal_matches(city,postcode):
    return city in _POSTAL.get(postcode,())


def _country(value):
    if isinstance(value, dict):
        value = value.get('identifier') or value.get('name') or value.get('@id')
    return _key(str(value or '').rstrip('/').rsplit('/', 1)[-1])


def _resolve(locality, postal, *, free_text=False):
    candidates = _POSTAL.get(postal, set())
    # En texto libre el nombre de la provincia suele seguir al código postal.
    if free_text and len(candidates) == 1:
        return next(iter(candidates))
    for part in re.split(r'[,;\n]', locality):
        key = _key(_CP.sub('', part))
        city = CITY_KEYS.get(key)
        if city:
            return city
        matches = _MATCHES.get(key, set())
        if matches:
            choices = candidates & matches
            return next(iter(choices)) if len(choices) == 1 else None
    if len(candidates) == 1:
        return next(iter(candidates))


def event_place(item):
    """Devuelve municipio y lugar con dirección estructurada, sin modificar el JSON-LD."""
    places = item.get('location')
    for place in places if isinstance(places, list) else [places]:
        if isinstance(place, str):
            place = {'address': place}
        if not isinstance(place, dict):
            continue
        address = place.get('address', place)
        if isinstance(address, str):
            address = {'streetAddress': address}
        if not isinstance(address, dict):
            continue
        street = str(address.get('streetAddress') or '')
        locality = str(address.get('addressLocality') or '')
        country = _country(address.get('addressCountry') or place.get('addressCountry'))
        if not country:
            region = _country(address.get('addressRegion'))
            country = region if region in _COUNTRIES else _key(re.split(r'[,;\n]', locality or street)[-1])
        if country not in _COUNTRIES:
            continue
        match = _CP.search(str(address.get('postalCode') or '') + ' ' + locality + ' ' + street)
        postal = match.group() if match else ''
        city = _resolve(locality or street, postal, free_text=not locality)
        if city:
            normalized = dict(address, addressLocality=city, addressCountry='ES')
            if postal:
                normalized['postalCode'] = postal
            return city, dict(place, address=normalized)
    return None, {}


def coords(city, location):
    """Punto municipal de referencia en orden longitud, latitud."""
    address = location.get('address', location) if isinstance(location, dict) else {}
    if not isinstance(address, dict):
        address = {}
    if address.get('addressCountry') and _country(address['addressCountry']) not in _COUNTRIES:
        return None
    if city in CITIES:
        return CITIES[city]
    postal = str(address.get('postalCode', ''))
    return CITIES.get(_resolve(str(city or ''), postal))
