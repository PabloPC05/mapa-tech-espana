"""Resuelve provincia y comunidad sin deducir territorio de coordenadas aproximadas."""
import json
from pathlib import Path

import geografia
from organizaciones import REGIONES

REGION = {province: region for region, provinces in REGIONES.items() for province in provinces}


def _index():
    by_city = {}
    towns = json.loads(Path(__file__).with_name('municipios.json').read_text(encoding='utf-8'))
    for province, rows in towns.items():
        for name, *_ in rows:
            qualified = geografia._key(f'{name} ({province})')
            city = (geografia.CITY_KEYS.get(qualified)
                    or geografia.CITY_KEYS.get(geografia._key(name)))
            if city:
                by_city[city] = province
    return by_city


PROVINCE = _index()


def lugar(e):
    """Cruza los municipios candidatos con el código postal y territorio declarados."""
    region = e.get('region') or None
    unknown = dict(region=region, province=None)
    place = e.get('place') or {}
    address = place.get('address')
    fields = address if isinstance(address, dict) else {}
    country = fields.get('addressCountry') or place.get('addressCountry')
    if country and geografia._country(country) not in geografia._COUNTRIES:
        return unknown

    town = geografia._key(e.get('city') or fields.get('addressLocality'))
    city = geografia.CITY_KEYS.get(town)
    choices = {city} if city else geografia._MATCHES.get(town, set())
    # El prefijo provincial no basta para validar un código ni el municipio.
    postal = place.get('postalCode') or fields.get('postalCode')
    if not postal:
        street = fields.get('streetAddress') or (address if isinstance(address, str) else '')
        codes = geografia._CP.findall(street)
        if len(set(codes)) > 1:
            return unknown
        postal = codes[0] if codes else None
    candidates = geografia._POSTAL.get(str(postal).strip())
    if candidates:
        choices = choices & candidates if choices else candidates

    provinces = {PROVINCE[c] for c in choices if c in PROVINCE}
    if region:
        provinces = {p for p in provinces if REGION[p] == region}
    if e.get('province'):
        provinces &= {e['province']}
    if len(provinces) != 1:
        return unknown
    province = provinces.pop()
    return dict(region=region or REGION[province], province=province)
