"""Directorio público de capítulos de Google Developer Groups en España."""
from html import unescape
import json
import re
import subprocess
from urllib.parse import urljoin

import estilos
from geografia import CITY_KEYS
from publicacion import atomic

SOURCE = 'https://gdg.community.dev/chapters/'
OUTPUT = estilos.ROOT.parent / 'datos' / 'capitulos.json'


def _url(value):
    """Solo fichas de primer nivel enlazadas desde el directorio de GDG."""
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        url = urljoin(SOURCE, value.strip()).rstrip('/') + '/'
    except ValueError:
        return None
    if re.fullmatch(r'https://gdg\.community\.dev/[a-zA-Z0-9][a-zA-Z0-9_-]*/', url) and url != SOURCE:
        return url


def _nombre(fila, ciudad, url, previos):
    nombre = fila.get('name')
    if isinstance(nombre, str) and nombre.strip():
        return nombre.strip()
    slug = url.rstrip('/').split('/')[-1]
    if estilos.norm(slug) == 'gdg' + estilos.norm(ciudad):
        return 'GDG ' + ciudad
    if url in previos and previos[url]['city'] == ciudad:
        return previos[url]['name']
    html, final = estilos.fetch(url)
    title = re.search(r'<title[^>]*>([^<]+)</title>', html, re.I)
    if _url(final) != url or not title:
        raise ValueError(f'Nombre GDG sin confirmar en {url}')
    text = ' '.join(unescape(title[1]).split())
    text = re.sub(r'^Google Developer Groups\s*(?:[|–—:-]\s*)?', '', text, flags=re.I)
    text = re.sub(r'\s*[|–—:-]\s*Google Developer Groups$', '', text, flags=re.I)
    if not re.match(r'^(?:GDG|WTM|Women Techmakers)\b.+', text, re.I):
        raise ValueError(f'Título de capítulo sin confirmar en {url}')
    return text


def _cache():
    try:
        data = json.loads(OUTPUT.read_text(encoding='utf-8'))
    except (OSError,ValueError):
        return {}
    result = {}
    for row in data if isinstance(data,list) else []:
        if not isinstance(row,dict):
            continue
        url = _url(row.get('url'))
        city = CITY_KEYS.get(estilos.norm(str(row.get('city') or '')))
        name = row.get('name')
        if url and city and isinstance(name,str) and name.strip():
            result[url] = dict(name=name.strip(),city=city,url=url,source=SOURCE)
    return result


def actualizar():
    """Un fallo de la lista protege la copia entera. Un fallo de ficha es local."""
    html, final = estilos.fetch(SOURCE)
    marker = re.search(r'(?:var|let|const)\s+localChapters\s*=\s*',html)
    if not marker or final.rstrip('/') != SOURCE.rstrip('/'):
        raise ValueError('Directorio de capítulos GDG no reconocido')
    filas = json.JSONDecoder().raw_decode(html, marker.end())[0]
    if not isinstance(filas,list):
        raise ValueError('Formato de capítulos GDG desconocido')
    previos = _cache()
    capitulos = {}
    for fila in filas:
        if not isinstance(fila,dict) or fila.get('country') != 'Spain':
            continue
        url = _url(fila.get('url'))
        if not url or url in capitulos:
            continue
        localidad = str(fila.get('city_name') or fila.get('city') or '').split(',')[0]
        clave = estilos.norm(localidad)
        ciudad = CITY_KEYS.get('mao' if clave == 'mahon' else clave)
        if not ciudad:
            if url in previos:
                capitulos[url] = previos[url]
            continue
        try:
            nombre = _nombre(fila,ciudad,url,previos)
        except (ValueError,OSError,subprocess.SubprocessError) as error:
            print('Capítulo GDG no actualizado',url,type(error).__name__)
            if url in previos:
                capitulos[url] = previos[url]
            continue
        capitulos[url] = dict(name=nombre,city=ciudad,url=url,source=SOURCE)
    if not capitulos:
        raise ValueError('Sin capítulos GDG españoles con municipio reconocido')
    resultado = sorted(capitulos.values(),key=lambda c: (estilos.norm(c['city']),c['url']))
    atomic(OUTPUT,(json.dumps(resultado,ensure_ascii=False,indent=2)+'\n').encode())
    return resultado
