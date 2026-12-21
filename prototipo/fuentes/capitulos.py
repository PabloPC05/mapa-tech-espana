"""Directorio público de capítulos de Google Developer Groups en España."""
from html import unescape
import json
import re
from urllib.parse import urljoin

import estilos
from geografia import CITY_KEYS
from publicacion import atomic

SOURCE = 'https://gdg.community.dev/chapters/'
OUTPUT = estilos.ROOT.parent / 'datos' / 'capitulos.json'


def _nombre(fila, ciudad, url, previos):
    nombre = fila.get('name')
    if isinstance(nombre, str) and nombre.strip():
        return nombre.strip()
    # localChapters no suele publicar el nombre. Si no coincide con el
    # municipio, se obtiene del título del capítulo (campus, islas, etc.).
    slug = url.rstrip('/').split('/')[-1]
    if estilos.norm(slug) == 'gdg' + estilos.norm(ciudad):
        return 'GDG ' + ciudad
    if url in previos:
        return previos[url]
    html, final = estilos.fetch(url)
    title = re.search(r'<title[^>]*>\s*Google Developer Groups\s+(GDG [^<]+)</title>', html, re.I)
    if final.rstrip('/') != url.rstrip('/') or not title:
        raise ValueError(f'Nombre GDG sin confirmar en {url}')
    return unescape(title[1]).strip()


def actualizar():
    """Devuelve la lista publicada. Los fallos se propagan sin reemplazar la copia anterior."""
    html, final = estilos.fetch(SOURCE)
    marker = re.search(r'var\s+localChapters\s*=\s*', html)
    if not marker or final.rstrip('/') != SOURCE.rstrip('/'):
        raise ValueError('Directorio de capítulos GDG no reconocido')
    filas = json.JSONDecoder().raw_decode(html, marker.end())[0]
    if not isinstance(filas, list):
        raise ValueError('Formato de capítulos GDG desconocido')
    try:
        previos = {c['url']: c['name'] for c in json.loads(OUTPUT.read_text(encoding='utf-8'))
                   if isinstance(c, dict) and c.get('name') and c.get('url')}
    except (OSError, ValueError, TypeError):
        previos = {}
    capitulos = {}
    for fila in filas:
        if not isinstance(fila, dict) or fila.get('country') != 'Spain':
            continue
        localidad = str(fila.get('city_name') or fila.get('city') or '').split(',')[0]
        clave = estilos.norm(localidad)
        ciudad = CITY_KEYS.get('mao' if clave == 'mahon' else clave)
        if not ciudad:
            continue
        url = urljoin(SOURCE, str(fila.get('url') or '')).rstrip('/') + '/'
        if not re.fullmatch(r'https://gdg\.community\.dev/gdg-[a-z0-9-]+/', url):
            continue
        if url not in capitulos:
            nombre = _nombre(fila, ciudad, url, previos)
            capitulos[url] = dict(name=nombre, city=ciudad, url=url, source=SOURCE)
    if not capitulos:
        raise ValueError('Sin capítulos GDG españoles con municipio reconocido')
    resultado = sorted(capitulos.values(), key=lambda c: (estilos.norm(c['city']), c['url']))
    atomic(OUTPUT, (json.dumps(resultado, ensure_ascii=False, indent=2)+'\n').encode())
    return resultado
