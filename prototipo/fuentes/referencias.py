"""Referencias públicas de cada edición, ordenadas por especificidad y procedencia."""
from urllib.parse import urlsplit
import re


# Páginas revisadas del evento. No extrapolar a otras rutas del dominio.
_OFICIALES = {
    'hackasturias.com', 'hackudc.com', 'hackupc.com', 'vixia.osix.tech', 'impacthon.osix.tech',
    'globalgamejam.granadajam.com', 'cdstechchallenge.com',
    'caixabankdualiza.es/hackathon-fp-up-iv-edicion',
    'landing.mobileworldcapital.com/more-than-a-hack-{año}',
    'acadevi.es/global-game-jam',
    'alicantetechvibes.com/february-20-grok-build-hackathon-alicante',
    'genaisummit.eu', '{año}.springio.net', 'europe.wordcamp.org/{año}',
    'barcelonahackathon.com/es', 'humanai.solstic.io',
    'nerdearla.com/sp', 'nerdearla.com/en/sp',
}
_PLATAFORMAS = {
    'eventbrite.es': 'Eventbrite', 'eventbrite.com': 'Eventbrite',
    'meetup.com': 'Meetup', 'luma.com': 'Luma', 'lu.ma': 'Luma',
    'gdg.community.dev': 'GDG', 'pretix.eu': 'pretix',
}
_LISTADOS = {'dev.events', 'mlh.io', 'hackathons.es', 'hackathon.com'}


def _enlace(url):
    if not isinstance(url, str) or any(c.isspace() or c in '\\<>"' or ord(c) < 32 for c in url):
        return None
    try:
        parts = urlsplit(url)
        if (parts.scheme != 'https' or not parts.hostname or parts.username is not None
                or parts.port not in (443, None)):
            return None
    except ValueError:
        return None
    dominio = parts.hostname.removeprefix('www.')
    ruta = parts.path.rstrip('/')
    if ruta.startswith('/wp-json/') or ruta.endswith(('.ics', '.xml', '.json')):
        return None
    return dominio, ruta, parts.query


def referencias(item):
    """Devuelve pares (etiqueta, URL). officialUrl requiere validación editorial previa."""
    enlaces = {}
    listado = _enlace(item.get('listingUrl'))
    principal = _enlace(item.get('url'))

    def agregar(url, campo):
        clave = _enlace(url)
        if not clave:
            return
        dominio, ruta, _ = clave
        plataforma = _PLATAFORMAS.get(dominio)
        if plataforma and ruta.startswith(('/b/', '/d/', '/o/')):
            orden, texto = 90, f'Listado de terceros · {plataforma}'
        elif dominio in _LISTADOS:
            orden, texto = 60, f'Listado de terceros · {dominio}'
        elif dominio == 'globalgamejam.org' and ruta.startswith('/jam-sites/'):
            orden, texto = 0, 'Sede oficial · Global Game Jam'
        elif plataforma:
            orden, texto = 20, f'Plataforma · {plataforma}'
        elif campo == 'officialUrl' or re.sub(r'(?<!\d)20\d\d(?!\d)', '{año}', dominio + ruta) in _OFICIALES:
            orden, texto = 5, 'Fuente oficial'
        elif clave == listado and clave != principal:
            orden, texto = 90, f'Listado de origen · {dominio}'
        elif campo in ('venueSource', 'place'):
            orden, texto = 40, f'Sede · {dominio}'
        elif campo == 'registration':
            orden, texto = 70, f'Inscripción · {dominio}'
        elif campo == 'references':
            orden, texto = 45, f'Referencia · {dominio}'
        else:
            orden = 15 if ruta else 35
            texto = f'Ficha del evento · {dominio}' if ruta else f'Web de referencia · {dominio}'
        if clave not in enlaces or orden < enlaces[clave][0]:
            enlaces[clave] = (orden, texto, url)

    for campo in ('officialUrl', 'url', 'detailSource', 'venueSource', 'listingUrl'):
        agregar(item.get(campo), campo)
    for campo in ('place', 'registration'):
        data = item.get(campo)
        if isinstance(data, dict):
            agregar(data.get('source'), campo)
            if campo == 'registration':
                agregar(data.get('url'), campo)
    otros = item.get('references')
    if isinstance(otros, list):
        for url in otros:
            agregar(url, 'references')
    return [(texto, url) for _, texto, url in sorted(enlaces.values(), key=lambda row: row[0])]
