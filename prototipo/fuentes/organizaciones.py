"""Directorio por municipio de actividad. Una convocatoria no acredita domicilio social."""
from datetime import datetime
import json
from pathlib import Path
import re
import unicodedata
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo
import geografia

REGIONES = {
    'Andalucía': ['Almería','Cádiz','Córdoba','Granada','Huelva','Jaén','Málaga','Sevilla'],
    'Aragón': ['Huesca','Teruel','Zaragoza'], 'Asturias': ['Asturias'],
    'Canarias': ['Las Palmas','Santa Cruz de Tenerife'], 'Cantabria': ['Cantabria'],
    'Castilla-La Mancha': ['Albacete','Ciudad Real','Cuenca','Guadalajara','Toledo'],
    'Castilla y León': ['Ávila','Burgos','León','Palencia','Salamanca','Segovia','Soria','Valladolid','Zamora'],
    'Cataluña': ['Barcelona','Girona','Lleida','Tarragona'],
    'Comunidad Valenciana': ['Alacant','Castelló','València'], 'Extremadura': ['Badajoz','Cáceres'],
    'Galicia': ['A Coruña','Lugo','Ourense','Pontevedra'], 'Illes Balears': ['Illes Balears'],
    'La Rioja': ['La Rioja'], 'Madrid': ['Madrid'], 'Murcia': ['Murcia'], 'Navarra': ['Navarra'],
    'País Vasco': ['Araba','Bizkaia','Gipuzkoa'], 'Ceuta': ['Ceuta'], 'Melilla': ['Melilla']
}
PROVINCIAS = {p: region for region, provincias in REGIONES.items() for p in provincias}

# Cadenas de organizador revisadas que no identifican por sí solas el tipo de entidad.
REVISADOS = {'GPUL','MultitecUA','ACADEVI','MálagaJam','Hackers@UPC','CaixaBank Dualiza','Associação Drupal Portugal','NetMAD','Ajebask Bizkaia','Granada Jam','Spring I/O','Nerdearla',
             'Mobile World Capital Barcelona','Barça Innovation Hub','Metrica Sports'}
ENTIDAD = re.compile(r'\b(?:asociación|asociacion|associació|ayuntamiento|ajuntament|universidad|universitat|'
                     r'fundación|foundation|cámara|instituto|escuela|facultad|colegio|comunidad|community|'
                     r'club|gdg|meetup|events|conference|summit|tech|lab|ulab|colectivo|group|grupo)\b',re.I)
ALIAS = {'dotnetterszaragoza': 'dotnetters'}


def _key(text):
    return ''.join(c for c in unicodedata.normalize('NFKD', text.lower()) if c.isalnum())


def _https(url):
    if not isinstance(url,str) or re.search(r'[\s\\\x00-\x1f]',url):
        return None
    try:
        parts = urlsplit(url)
        if parts.scheme == 'https' and parts.hostname and '@' not in parts.netloc and parts.port in (None,443):
            return url
    except ValueError:
        pass


def _read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def _chapters(root):
    cache = root.parent/'datos'/'capitulos.json'
    if cache.exists():
        try:
            chapters = _read(cache)
        except (OSError,ValueError):
            chapters = []
        if isinstance(chapters,list) and chapters and all(isinstance(row,dict) for row in chapters):
            return chapters
    previous = root/'organizaciones.json'
    if not previous.exists():
        return []
    return [row for row in _read(previous)['organizations']
            if row.get('kind') == 'comunidad' and _https(row.get('url'))
            and urlsplit(row['url']).hostname == 'gdg.community.dev']


def _cities(path):
    """Resolver también los municipios homónimos mediante su provincia."""
    result = {}
    for province,rows in _read(path).items():
        for name,*_ in rows:
            qualified = f'{name} ({province})'
            city = geografia.CITY_KEYS.get(_key(qualified)) or geografia.CITY_KEYS.get(_key(name))
            if city and province in PROVINCIAS:
                result[city] = PROVINCIAS[province]
    return result


def _organizers(event):
    org = event.get('organizer')
    # En esta ficha el separador enumera entidades. En IDiA introduce su nombre completo.
    if event['id'] in ('morethanahack2027barcelona','fpup2027valladolid','drupaliberia2027oviedo') and isinstance(org,str):
        org = org.split(' · ')
    for value in org if isinstance(org,list) else [org]:
        if isinstance(value,str):
            yield value.strip(), event.get('organizerUrl'), False
        elif isinstance(value,dict) and value.get('@type') == 'Organization' and isinstance(value.get('name'),str):
            yield value['name'].strip(),value.get('url'),True


def generar(feed,root):
    root = Path(root)
    sources = root/'fuentes'
    regions = _cities(sources/'municipios.json')
    today = feed.get('asOf') or datetime.now(ZoneInfo('Europe/Madrid')).date().isoformat()
    directory = {}

    def add(name, town, url, source, event_id=None, explicit=False):
        if not isinstance(name,str) or not name.strip() or not isinstance(town,str):
            return
        city = geografia.CITY_KEYS.get(_key(town))
        if city not in regions or not _https(url) or not _https(source):
            return
        # La ficha sigue sirviendo de evidencia aunque no exista un perfil estable.
        if event_id:
            target=urlsplit(url)
            if (target.hostname in ('dev.events','www.dev.events') or
                    target.path.startswith('/events/') and target.hostname=='gdg.community.dev' or
                    re.fullmatch(r'(?:www[.])?eventbrite[.](?:es|com)',target.hostname or '') and '/e/' in target.path or
                    target.hostname in ('meetup.com','www.meetup.com') and '/events/' in target.path):
                url=None
        normalized = _key(name)
        key = (city,ALIAS.get(normalized,normalized))
        if key not in directory:
            if event_id and not (explicit or name in REVISADOS or ENTIDAD.search(name)):
                return
            directory[key] = dict(name=name.strip(),city=city,region=regions[city],
                                  coords=geografia.coords(city,{}),url=url,source=source,
                                  eventIds=[],kind='organizador' if event_id else 'comunidad')
        if url and not directory[key]['url']:
            directory[key]['url']=url
        ids = directory[key]['eventIds']
        if event_id and event_id not in ids:
            ids.append(event_id)

    # El canal del capítulo tiene preferencia sobre las redes sociales y las entradas.
    for row in [*_chapters(root),*_read(sources/'canales.json')]:
        add(row.get('name'),row.get('city'),row.get('url'),row.get('source'))
    for event in sorted(feed['events'], key=lambda e: (e.get('start') or '9999',e['id'])):
        if event.get('status') not in ('confirmed','pending') or event.get('cancelled') or event.get('conflict'):
            continue
        if (event.get('end') or event.get('start') or '9999') < today:
            continue
        source = (_https(event.get('organizerSource')) or _https(event.get('url'))
                  or _https(event.get('detailSource')))
        channel = _https(event.get('detailSource'))
        if channel and not re.fullmatch(r'https://(?:www[.])?meetup[.]com/(?:[a-z]{2}-[a-z]{2}/)?[a-z0-9_-]+/?',channel,re.I):
            channel = None
        for name,link,explicit in _organizers(event):
            add(name,event.get('city'),_https(link) or channel or source,source,event['id'],explicit)
    rows = sorted(directory.values(),key=lambda row: (_key(row['name']),row['city']))
    return dict(updatedAt=feed.get('updatedAt') or today,organizations=rows)
