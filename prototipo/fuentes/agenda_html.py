"""Publica la agenda a partir de la misma instantánea que consume el mapa."""
from datetime import datetime
from html import escape
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo
import json
import os
import re
import unicodedata
from event_schema import when, registration, schema, event_status
from publicacion import atomic
from referencias import referencias
MARK = '<!doctype html>\n<!-- agenda_html.py -->'

def slug(city):
    text = unicodedata.normalize('NFKD', city).encode('ascii', 'ignore').decode()
    return re.sub('[^a-z0-9]+', '-', text.lower()).strip('-')

def link(path, label):
    return f'<a href="{escape(path)}">{escape(label)}</a>'

def location_label(e):
    if e.get('modality')=='online':return 'Online'
    town = e.get('city') or e.get('region') or 'Sede por confirmar'
    return town+' · Híbrido' if e.get('modality')=='hybrid' else town

def details(e, data):
    place = e.get('place') or {}
    city = e.get('city')
    town = link('../../ciudades/'+slug(city)+'/', city) if city and e['status'] in ('confirmed','pending','active') else escape(city or '')
    address = place.get('address') or ''
    postal = str(place.get('postalCode') or '')
    venue = ' · '.join(v for v in (place.get('venue'), address, postal if postal not in address else '') if v)
    checked = e.get('checkedAt')
    if checked:
        checked = datetime.fromisoformat(checked).astimezone(ZoneInfo('Europe/Madrid')).strftime('%d/%m/%Y · %H:%M %Z')
    date = escape(when(e))
    start = data['startDate'] if data else e.get('start')
    if start:
        date = f'<time datetime="{escape(start)}">{date}</time>'
    if start and e.get('startAt') and not city:
        zone = e.get('timezone') or ('Europe/Madrid' if re.search(r'(?:Z|[+-]\d\d:\d\d)$',e['startAt']) else None)
        date += ' · '+escape({'Europe/Madrid':'Hora peninsular','Atlantic/Canary':'Hora canaria'}.get(zone,zone or 'Zona horaria sin confirmar'))
    sources = '<br>'.join(link(url, label+' ↗') for label, url in referencias(e))
    if e.get('communitySource') and e['communitySource']!=e.get('url'):
        sources+='<br>'+link(e['communitySource'],'Convocatoria de la comunidad ↗')
    if e.get('source_id')=='radartech':
        sources+='<br>Datos adaptados de '+ ' · '.join(link(u,t) for u,t in (
            ('https://www.radartech.es/eventos','RadarTech'),('https://eventos.wiki/','eventos.wiki'),
            ('https://agenda-tech.h1756.es/','Agenda Tech'),('https://creativecommons.org/licenses/by/4.0/','CC BY 4.0'),
            ('https://github.com/tech-conferences/conference-data/blob/main/LICENSE','confs.tech (MIT)')))
    fields = [('Celebración',date)]
    if city:
        fields.extend([('Ciudad',town),('Sede',escape(venue or 'Por confirmar'))])
        if e.get('modality')=='hybrid':fields.append(('Modalidad','Híbrido'))
    else:
        fields.append(('Ubicación',escape(location_label(e))))
    fields.extend([('Organiza',escape(e.get('organizer') or 'Por confirmar')),
              ('Inscripción',escape(registration(e))), ('Fuentes',sources),
              ('Última comprobación',escape(checked or 'Pendiente'))])
    if e.get('kind'):fields.insert(3,('Tipo de organización',escape(e['kind'])))
    if e.get('organizationId'):
        fields.insert(4,('Comunidad',link('../../../organizaciones/'+e['organizationId']+'/','Ver organización ↗')))
    if e.get('specialPartners'):
        fields.insert(4,('Partner especial',escape(', '.join(e['specialPartners']))))
    rows = ''.join(f'<dt>{k}</dt><dd>{v}</dd>' for k,v in fields)
    actions = ''
    if e['status'] in ('confirmed','pending','active'):
        actions = link('../../../campus.html?evento='+e['id']+'#'+e['id'], 'Ver en el mapa' if city else 'Ver en la agenda')
        signup = e.get('registration') or {}
        if (signup.get('url') or '').startswith('https://') and signup.get('status') != 'closed':
            actions += link(signup['url'], 'Consultar inscripción ↗')
    return f'<p>{escape(event_status(e))}</p><dl>{rows}</dl><nav>{actions}</nav>'

def generate(feed, root):
    base = os.getenv('OSIX_PUBLIC_URL','http://127.0.0.1:8753').rstrip('/')+'/'
    parts = urlsplit(base)
    if parts.scheme not in ('http','https') or not parts.hostname or parts.username or parts.query or parts.fragment:
        raise ValueError('OSIX_PUBLIC_URL inválida')
    active = sorted(feed['events'], key=lambda e:(e.get('start') or '9999', e['name']))
    all_rows = active + feed.get('cancelled',[])
    cities = sorted({e['city'] for e in active if e.get('city')})
    if len(set(map(slug,cities))) != len(cities) or any(not slug(c) for c in cities):
        raise ValueError('Ruta de ciudad ambigua')
    if any(not re.fullmatch('[a-zA-Z0-9_-]+', e['id']) for e in all_rows):
        raise ValueError('Identificador no válido')
    pages = set()
    def page(path, title, caption, body, data=None):
        prefix = '../'*path.count('/')
        back = '../#eventos' if path=='agenda/' else '../../'
        ld = ''
        if data:
            payload = json.dumps(data,ensure_ascii=False).replace('<',r'\u003c')
            ld = f'<script type="application/ld+json">{payload}</script>'
        description=escape((data or {}).get('description') or f'{title} · {caption}. Consulta fechas, sedes e inscripciones en OSIX Action.')
        html = f"""{MARK}
<html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)} · OSIX Action</title>
<meta name="description" content="{description}">
<meta property="og:title" content="{escape(title)} · OSIX Action">
<meta property="og:description" content="{description}">
<meta property="og:url" content="{escape(base+path)}">
<link rel="canonical" href="{escape(base+path)}">
<link rel="icon" href="{prefix}favicon.svg">
<link rel="stylesheet" href="{prefix}agenda.css"><script defer src="{prefix}fichas.js"></script>{ld}</head>
<body class="static-agenda"><header><a id="back" href="{back}">← Volver</a></header>
<main><small>{escape(caption)}</small><h1>{escape(title)}</h1>
{body}</main>
<footer><a href="{prefix}agenda.json">Descargar agenda en JSON ↓</a> · <a href="{prefix}organizaciones/">Organizaciones</a> · <a href="{prefix}startups/">Startups</a></footer></body></html>
"""
        pages.add(path)
        atomic(root/path/'index.html', html.encode())
    def listing(rows, prefix):
        links = []
        for e in rows:
            text = escape(' · '.join(filter(None,[location_label(e),e['type'],e.get('kind')])))
            terms = [e.get(k) for k in ('organizer','province','region','start','end','description')]
            terms.extend((e.get('place') or {}).values())
            keywords = escape(' '.join(t for t in terms if isinstance(t,str)))
            links.append(f'<a data-search="{keywords}" href="{prefix}eventos/{e["id"]}/"><small>{escape(when(e))}</small>'
                         f'<strong>{escape(e["name"])}</strong><span>{text} ↗</span></a>')
        return ('<label class="find" hidden>Buscar en las fichas<input type="search" placeholder="Evento, lugar, fecha u organización" autocomplete="off"></label>'
                '<p role="status" hidden>Sin resultados. Prueba con otro nombre o lugar.</p>'
                '<section>'+'\n'.join(links)+'</section>')
    for e in all_rows:
        path = 'agenda/eventos/'+e['id']+'/'
        data = schema(e,base+path)
        page(path,e['name'],e['type']+' / '+location_label(e),details(e,data),data)
    for city in cities:
        rows = [e for e in active if e.get('city')==city]
        page('agenda/ciudades/'+slug(city)+'/', 'Eventos tecnológicos en '+city, 'Agenda / España', listing(rows,'../../'))
    page('agenda/','Eventos tecnológicos en España',f'Agenda / {len(active)} eventos',listing(active,''))
    pages.update(path for path in ('','historia.html') if (root/(path or 'index.html')).is_file())
    def sitemap_entry(path):
        file=root/(path if path.endswith('.html') else path+'index.html')
        modified=datetime.fromtimestamp(file.stat().st_mtime,ZoneInfo('Europe/Madrid')).date()
        return f'<url><loc>{escape(base+path)}</loc><lastmod>{modified}</lastmod></url>'
    urls='\n'.join(map(sitemap_entry,sorted(pages)))
    atomic(root/'sitemap.xml',f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}\n</urlset>\n'.encode())
    training = 'Allow' if os.getenv('OSIX_GPTBOT')=='allow' else 'Disallow'
    atomic(root/'robots.txt',f'User-agent: OAI-SearchBot\nAllow: /\n\nUser-agent: GPTBot\n{training}: /\n\nUser-agent: *\nAllow: /\n\nSitemap: {base}sitemap.xml\n'.encode())
    for file in (root/'agenda').glob('*/*/index.html'):
        if file.parent.relative_to(root).as_posix()+'/' not in pages and file.read_bytes().startswith(MARK.encode()):
            file.unlink()
            if not any(file.parent.iterdir()):file.parent.rmdir()
