"""CartoCiudad (IGN). Solo se publican portales inequívocos, nunca aproximaciones."""
import hashlib
import json
import re
import threading
import time
from subprocess import SubprocessError
from urllib.parse import quote

import estilos
from geografia import CITY_KEYS
from publicacion import atomic

API = 'https://www.cartociudad.es/geocoder/api/geocoder/candidates?q='
FALLOS = estilos.ROOT.parent / 'datos' / 'portales-fallos.json'
_LOCK = threading.Lock()


def _fallo(clave, guardar=False):
    with _LOCK:
        ahora = time.time()
        try:
            datos = json.loads(FALLOS.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            datos = {}
        if not isinstance(datos, dict):
            datos = {}
        if guardar:
            datos = {k:v for k,v in datos.items() if isinstance(v,(int,float)) and v > ahora}
            datos[clave] = ahora + 7*86400
            try:
                atomic(FALLOS, json.dumps(datos).encode())
            except OSError:
                pass
        return isinstance(datos.get(clave), (int,float)) and datos[clave] > ahora


TIPOS = {'c': 'calle', 'carrer': 'calle', 'placa': 'plaza', 'avinguda': 'avenida',
         'av': 'avenida', 'passeig': 'paseo', 'pza': 'plaza'}


def _calle(texto):
    palabras = [estilos.norm(p) for p in texto.split()]
    if len(palabras) < 2:
        return None
    tipo, *nombre = palabras
    # El nomenclátor presenta «Carrer del Castell» como «CALLE CASTELL DEL».
    if nombre[-1] == 'del':
        nombre = ['del'] + nombre[:-1]
    if nombre[0] == 'de':
        nombre = nombre[1:]
    return (TIPOS.get(tipo, tipo), nombre) if nombre else None


def _direccion(place, ciudad):
    texto = str(place.get('address') or '').strip()
    if not texto or len(texto) > 180:
        return None
    cp = str(place.get('postalCode') or '').strip()
    if cp and not re.fullmatch(r'\d{5}', cp):
        return None
    final = re.search(r',\s*(\d{5})(?:\s+([^,]+))?((?:,\s*[^,]+)*)$', texto)
    if final:
        if cp and cp != final[1]:
            return None
        if final[2] and CITY_KEYS.get(estilos.norm(final[2])) != ciudad:
            return None
        for extra in final[3].split(','):
            if (extra and estilos.norm(extra) not in ('es', 'espana', 'spain')
                    and not re.fullmatch('[A-Z]{2}', extra.strip())
                    and CITY_KEYS.get(estilos.norm(extra)) != ciudad):
                return None
        cp, texto = final[1], texto[:final.start()]
    texto = re.sub(r'(?:,\s*|\s+)(?:#?bajo\b|piso\b|planta\b|entresuelo\b|\d{1,2}[ºª°])[^,]*(?:,\s*puerta\b.*)?$', '', texto, flags=re.I)
    texto = re.sub(r'(?<=\d)\s*[-–—]\s*(?=\d)', '-', texto)
    inicio = re.fullmatch(r'(\d{1,4}(?:-\d{1,4})?)\s+([^,\d]+)', texto)
    fin = re.fullmatch(r'([^,\d]+?),?\s+(\d{1,4}(?:-\d{1,4})?)', texto)
    if not inicio and not fin:
        return None
    calle, numero = (inicio[2], inicio[1]) if inicio else fin.groups()
    calle = re.sub(r'^C[./]\s*', 'Calle ', calle, flags=re.I)
    limites = list(map(int,numero.split('-')))
    if _calle(calle) and limites[0] and (len(limites)==1 or limites[0]<limites[1]):
        return calle, numero, cp


def _portal(row, ciudad, calle, numero, cp):
    if not isinstance(row, dict) or row.get('type') != 'portal' or row.get('noNumber'):
        return None
    # Un intervalo no autoriza a elegir arbitrariamente el primer o último portal.
    if row.get('extension') or str(row.get('portalNumber')) != numero:
        return None
    if cp and str(row.get('postalCode')) != cp:
        return None
    municipios = str(row.get('muni') or '').split('/')
    if ciudad not in {CITY_KEYS.get(estilos.norm(m)) for m in municipios}:
        return None
    via, _, num = str(row.get('address') or '').split(',')[0].strip().rpartition(' ')
    if num != numero or _calle(via) != _calle(calle):
        return None
    x, y = row.get('lng'), row.get('lat')
    if type(x) in (float, int) and type(y) in (float, int) and -19 < x < 5 and 27 < y < 44:
        return x, y


def enriquecer(e,*,capture=None):
    place = e.get('place')
    ciudad = CITY_KEYS.get(estilos.norm(str(e.get('city') or '')))
    if not ciudad or not isinstance(place, dict) or place.get('point'):
        return e
    direccion = _direccion(place, ciudad)
    if not direccion:
        return e
    calle, numero, cp = direccion
    clave = hashlib.sha256(json.dumps([ciudad, _calle(calle), numero, cp]).encode()).hexdigest()
    if _fallo(clave):
        return e
    url = API + quote(f'{calle} {numero} {ciudad}')
    try:
        raw,final=estilos.fetch(url)
        candidatos = json.loads(raw)
    except (OSError, SubprocessError, ValueError):
        _fallo(clave, guardar=True)
        return e
    if not isinstance(candidatos, list):
        _fallo(clave, guardar=True)
        return e
    puntos = {_portal(row, ciudad, calle, numero, cp) for row in candidatos}
    puntos.discard(None)
    if len(puntos) != 1:
        _fallo(clave, guardar=True)
        return e
    point=puntos.pop()
    if capture is not None:
        index=next(i for i,row in enumerate(candidatos) if _portal(row,ciudad,calle,numero,cp)==point)
        capture.append((final,raw,'$['+str(index)+']'))
    return dict(e,place=dict(place,point=list(point),geo=url))
