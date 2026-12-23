"""Laboratorio de descubrimiento. Nunca abre la BD ni los ficheros de publicación."""
import argparse
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path
import csv
import json
import re
import sqlite3
from urllib.parse import unquote, urljoin, urlsplit

from bs4 import BeautifulSoup
from defusedxml import ElementTree as ET
from defusedxml.common import DefusedXmlException

import divulgacion as div
import estilos
import descubrir
import symposium
import red_nacional, indices_web, territorio


def registry():
    config = json.loads(Path(__file__).with_name('student.json').read_text())
    return [(s['adapter'],s['url']) for s in config['directories']+config['watch']
            if s['adapter'] in ('gdg','uc3m','symposium','crue','symposium_network')]


def connect(folder, offline):
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    file = folder / 'captura.sqlite3'
    if offline:
        return sqlite3.connect(file.resolve().as_uri() + '?mode=ro', uri=True)
    if file.exists():
        raise FileExistsError('Usa --offline para repetir o elige una nueva carpeta de captura.')
    db = sqlite3.connect(file)
    db.execute('''CREATE TABLE http(url TEXT PRIMARY KEY, final TEXT, instant TEXT,
                digest TEXT, content BLOB, error TEXT)''')
    db.execute('CREATE TABLE roots(adapter TEXT, url TEXT, PRIMARY KEY(adapter,url))')
    db.executemany('INSERT INTO roots VALUES(?,?)', registry())
    db.commit()
    return db


class Capture:
    def __init__(self, db, offline):
        self.db = db
        self.offline = offline
        self.roots = list(db.execute('SELECT adapter,url FROM roots ORDER BY rowid'))
        self.urls = {}
        self.errors = []

    def get(self, route):
        url = route[-1]
        entry = self.db.execute('SELECT * FROM http WHERE url=?', (url,)).fetchone()
        if entry is None:
            if self.offline:
                raise ValueError('Falta una respuesta en la captura de ' + url)
            try:
                raw, final = estilos.fetch(url, binary=True)
                entry = url, final, datetime.now(timezone.utc).isoformat(), sha256(raw).hexdigest(), raw, None
            except Exception as exc:
                entry = url, None, datetime.now(timezone.utc).isoformat(), None, None, type(exc).__name__
            self.db.execute('INSERT INTO http VALUES(?,?,?,?,?,?)', entry)
            self.db.commit()
        _, final, stamp, digest, body, error = entry
        self.urls[url] = dict(url=url, final=final, checked=stamp, sha256=digest)
        if error or not div.same_site(url, final):
            self.errors.append(dict(route=route, error=error or 'redirect'))
            return
        if sha256(body).hexdigest() != digest:
            raise ValueError('Captura alterada ' + url)
        return indices_web.unpack(body).decode('utf-8', 'replace')


def campus(get, root, start, end):
    home = get([root]) or ''
    marker = re.search(r'localChapters\s*=\s*', home)
    if not marker:
        return
    chapters = json.JSONDecoder().raw_decode(home, marker.end())[0]
    slugs = {urlsplit(x['url']).path.strip('/') for x in chapters if x.get('country') == 'Spain'
             and '/gdg-on-campus-' in (x.get('url') or '')}
    cursor = start.replace(day=1)
    while cursor <= end:
        index = urljoin(root, cursor.strftime('/sitemap-events-%Y-%m.xml'))
        data = get([root, index]) or ''
        for loc, slug in re.findall(r'<loc>(https://gdg\.community\.dev/events/details/google-([\w-]+?)-presents-[\w-]+/?)</loc>', data):
            if slug in slugs:
                yield [root, index, loc], div.chapter, slug
        cursor = (cursor+timedelta(days=32)).replace(day=1)


def clubs(get, root):
    directory = BeautifulSoup(get([root]) or '', 'html.parser')
    for card in directory.select('div.marcoLiso'):
        org = div.text(card.h2)
        if not div.TOPIC.search(org):
            continue
        for anchor in card.select('a[href^="https://"]'):
            site = anchor['href']
            if not re.match(r'^Web\s*:', div.text(anchor.parent), re.I):
                continue
            home = BeautifulSoup(get([root, site]) or '', 'html.parser')
            for link in home.select('a[href]'):
                if not re.fullmatch('Eventos|Events|Agenda|Actividades', div.text(link), re.I):
                    continue
                page = div.same_site(site, link['href'])
                if not page or page == site:
                    continue
                listing = BeautifulSoup(get([root, site, page]) or '', 'html.parser')
                for a in listing.select('a[href]'):
                    event = div.same_site(page, a['href'])
                    if event and re.search(r'/events?/(?:evento|event)\.php\?id=\d+$', event):
                        yield [root, site, page, event], div.club, org, div.text(card)
                break


def sitemaps(get, root, parents=(), errors=None):
    path=[*parents,root]
    raw = get(path)
    if not raw:
        return
    try:
        tree=ET.fromstring(raw)
    except (ET.ParseError,DefusedXmlException,ValueError) as exc:
        if errors is not None:
            errors.append(dict(route=path,error=type(exc).__name__))
        return
    if parents:
        domain=red_nacional.listing_host(estilos.host(root),tree)
        root='https://'+domain+'/'
    for node in tree.findall('./{*}url/{*}loc'):
        url = div.same_site(root, (node.text or '').strip())
        if url and symposium.PATH.fullmatch(urlsplit(url).path) and div.nearby(unquote(url.split('/')[-1]).replace('-', ' ')):
            yield [*path, url], div.academic


def discover(get, start, end, registry_rows, errors=None):
    # Solo índices. Nunca se leen IDs, URLs ni títulos del bloque editorial de eventos.
    seen = set()
    roots={kind:url for kind,url in registry_rows if kind in ('crue','symposium_network')}
    network={}
    if len(roots)==2:
        sites={}
        for kind,root in roots.items():
            body=get([root])
            if not body:continue
            for host,label,anchor in red_nacional.sites(kind,BeautifulSoup(body,'html.parser')):
                sites[host]=(root,anchor,label)
        known={estilos.host(u) for k,u in registry_rows if k=='symposium'}
        for url,proofs in red_nacional.matched(sites,roots,known):
            network[url]=[u for u,_ in proofs]
    for adapter, root in [*registry_rows,*(('symposium_network_index',u) for u in network)]:
        if adapter == 'gdg':
            jobs = campus(get, root, start, end)
        elif adapter == 'uc3m':
            jobs = clubs(get, root)
        elif adapter in ('symposium','symposium_network_index'):
            jobs = sitemaps(get, root, network.get(root,[]), errors)
        else:
            continue
        for path, parser, *args in jobs:
            if path[-1] in seen:
                continue
            seen.add(path[-1])
            html = get(path)
            if html:
                yield adapter, path, parser(BeautifulSoup(html, 'html.parser'), *args)
    for adapter in div.ROOTS:
        for path, _, page in div.program(adapter, start, end, get):
            yield adapter, path, div.PARSERS[adapter](page)
    yield from div.conversations(start, end, get)


def evaluate(capture, start, end):
    seen = {}
    rejected, found = [], []
    for adapter, path, generator in discover(capture.get, start, end, capture.roots, capture.errors):
        try:
            rows = list(generator)
        except (ValueError, KeyError, TypeError) as exc:
            capture.errors.append(dict(route=path, error=type(exc).__name__))
            continue
        if not rows:
            rejected.append(dict(source=path[-1], reason='sin_sesion_estructurada', channel=adapter))
        for row in rows:
            reason = div.reason(row, start, end)
            title = row['name']
            identity = estilos.norm(re.sub(r'\b20\d\d\b', '', title))
            if reason == 'admitida' and identity in seen:
                reason = 'repetida'
            if reason != 'admitida':
                rejected.append(dict(source=path[-1], reason=reason, channel=adapter, title=title,
                                     date=str(row['when']), audience=row.get('audience', '')))
                continue
            seen[identity] = path[-1]
            proof = {field: row[field] for field in ('name','stamp','form','place','town','organizer','audience','subject','supporting_stamp')
                     if row.get(field)}
            secondary = row.get('supporting') or (path[:1] if adapter == 'uc3m' else [])
            town=div.municipality(row)
            territory=territorio.lugar({'city':town}) if town else dict(province=None,region=None)
            found.append(dict(city=town,**territory,title=title, date=str(row['when']), venue=row['place'], organizer=row['organizer'],
                              channel=adapter, source=path[-1], route=path, supporting=secondary,
                              evidence=proof, scope='colectivo' if row.get('club') else 'destinatarios',
                              gallery=row.get('gallery', []), listed_attendees=row.get('attendees'),
                              format='mesa de divulgación' if adapter == 'cafe' else row['form'],
                              status='programada_sin_cancelacion_detectada'))
    return sorted(found, key=lambda x:(x['date'], x['title'])), rejected


def corroborate(capture, found, start, end):
    """Una crónica de un programa no demuestra cada intervención del programa."""
    for r in found:
        r['signals'] = []
        if r['gallery']:
            r['signals'].append('galería asociada a la ficha')
        if r['listed_attendees']:
            r['signals'].append('contador de asistentes en la plataforma')
    if not any(r['channel']=='cafe' for r in found):
        return
    for root in (div.CAFE,div.SCIENCE):
        for path, page in div.catalogue(root, 'post', start, end, capture.get):
            date_label = div.text(page.select_one('.datos-noticia .date'))
            headline = div.text(page.h1)
            m = re.fullmatch(r'(\d+) (\w{3}) (\d{4})',date_label)
            if not m or not re.search('café con ciencia',headline,re.I):
                continue
            months = 'ene feb mar abr may jun jul ago sep oct nov dic'.split()
            if m[2].lower() not in months:
                continue
            published = date(int(m[3]), months.index(m[2].lower())+1, int(m[1]))
            for r in found:
                if r['channel'] != 'cafe' or r['organizer'] not in headline or r['date'] != str(published):
                    continue
                r['context'] = dict(route=path, headline=headline, published=date_label)


def report(folder, summary, found):
    """Expediente local autocontenido, sin scripts ni llamadas externas."""
    from html import escape
    def link(url, label):
        return f'<a href="{escape(url)}" rel="noreferrer">{escape(label)}</a>'
    def chain(route):
        return ' → '.join(link(url, urlsplit(url).netloc + ' ↗') for url in route)
    def block(r):
        proof = r['evidence']
        extra = ''
        if r['supporting']:
            extra += '<p>Fuente de público · '+chain(r['supporting'])+'</p>'
        if proof.get('subject'):
            extra += '<p>Contenido · '+escape(proof['subject'])+'</p>'
        if r['signals']:
            extra += '<p>Indicios · '+escape(', '.join(r['signals']))+'</p>'
        if r.get('context'):
            ctx = r['context']
            extra += '<p>Crónica del programa · '+link(ctx['route'][-1],ctx['headline'])+'</p>'
        return f"""<article><aside>{escape(r['date'])}<br>{escape(r['channel'])}</aside>
        <section><h2>{link(r['source'], r['title']+' ↗')}</h2>
        <p>{escape(r['venue'])}</p><p>Organiza · {escape(r['organizer'])}</p>
        <details><summary>Pruebas y recorrido</summary>
        <p>Formato · {escape(r['format'])}</p><p>Fecha en origen · {escape(proof['stamp'])}</p>
        <p>Vínculo estudiantil · {escape(proof['audience'])}</p>
        <p>{chain(r['route'])}</p>{extra}</details></section></article>"""
    document = f"""<!doctype html><html lang="es"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>OSIX Action · Charlas de IA</title>
    <style>
    body{{font:16px/1.5 system-ui,sans-serif;color:#131313;max-width:970px;margin:4vw auto;padding:0 6vw 8vw}}
    header{{border-top:5px solid;padding:18px 0 34px}}p{{margin:5px 0}}h1{{font-size:clamp(34px,6vw,67px);line-height:1.04;letter-spacing:-.06em;margin:28px 0 15px}}
    h2{{font-size:clamp(20px,3vw,26px);letter-spacing:-.035em;line-height:1.14;margin:0 0 12px}}
    h2 a{{text-decoration:none}}a{{color:inherit}}a:hover{{text-decoration:underline}}
    article{{display:grid;grid-template-columns:160px 1fr;gap:14px;border-top:1px solid #bbb;padding:27px 0;break-inside:avoid}}
    aside,b{{font:600 14px/1.7 ui-monospace,monospace;text-transform:uppercase}}
    details{{margin-top:13px;font-size:14px;overflow-wrap:anywhere}}summary{{cursor:pointer;font-weight:650}}
    section p{{color:#484848}}@media(max-width:600px){{article{{grid-template-columns:1fr}}aside br{{display:none}}aside{{display:flex;gap:16px}}}}
    </style><header><b>OSIX Action · {summary['from_date']} — {summary['until']}</b>
    <h1>{summary['titles']} charlas y mesas de IA</h1>
    <p>Actividades presenciales con fecha pasada, vínculo estudiantil explícito y sin cancelación detectada.
    La inclusión en un programa no confirma que la sesión llegara a celebrarse.</p>
    <p>{summary['by_channel'].get('cafe',0)} son mesas de divulgación de Café con Ciencia.
    Se cuenta una vez cada título. {summary['documents']} documentos consultados y {summary['errors']} incidencias.</p>
    <p><a href="charlas.csv">Tabla CSV</a> · <a href="charlas.json">Evidencias</a> ·
    <a href="descartes.json">Casos excluidos</a> · <a href="documentos.json">Huellas de origen</a></p></header>
    <main>{''.join(map(block,found))}</main></html>"""
    (folder/'informe.html').write_text(document, encoding='utf-8')


def export(folder, capture, start, end):
    found, rejected = evaluate(capture, start, end)
    corroborate(capture, found, start, end)
    summary = dict(from_date=str(start), until=str(end), documents=len(capture.urls),
                   titles=len(found), by_territory=Counter(r['region'] or 'pendiente' for r in found),
                   by_channel=Counter(r['channel'] for r in found),
                   by_month=Counter(r['date'][:7] for r in found),
                   signals=Counter(signal for r in found for signal in r['signals']),
                   program_reports=sum('context' in r for r in found),
                   by_scope=Counter(r['scope'] for r in found),
                   reasons=Counter(r['reason'] for r in rejected), errors=len(capture.errors))
    for label, rows in [('resumen',summary), ('charlas',found), ('descartes',rejected),
                        ('errores',capture.errors), ('documentos',capture.urls)]:
        (folder/(label+'.json')).write_text(json.dumps(rows,ensure_ascii=False,indent=2,sort_keys=True)+'\n')
    with (folder/'charlas.csv').open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['Fecha','Título','Sede','Organiza','Canal','Ficha','Ruta','Prueba de público','Fuente de público','Fecha literal','Formato','Indicios','Crónica del programa','Municipio','Provincia','Comunidad'])
        for r in found:
            values = [r['date'], r['title'],r['venue'],r['organizer'],r['channel'],r['source'],' → '.join(r['route']),
                             r['evidence']['audience'], (r['supporting'] or r['route'])[-1],r['evidence']['stamp'],r['format'],
                      ', '.join(r['signals']), r.get('context',{}).get('route',[''])[-1],r['city'] or '',r['province'] or '',r['region'] or '']
            writer.writerow(["'"+v if v.lstrip().startswith(('=', '+', '-', '@')) else v for v in values])
    report(folder,summary,found)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--desde', required=True, type=date.fromisoformat)
    parser.add_argument('--hasta', required=True, type=date.fromisoformat)
    parser.add_argument('--salida', required=True, type=Path)
    parser.add_argument('--offline', action='store_true')
    args = parser.parse_args()
    if args.hasta >= descubrir.today() or not 0 <= (args.hasta-args.desde).days <= 365:
        parser.error('Intervalo no válido')
    folder = args.salida.resolve()
    estilos.HTTP_CACHE = folder/'http-cache'
    db = connect(folder, args.offline)
    try:
        summary = export(folder, Capture(db, args.offline), args.desde, args.hasta)
        print(json.dumps(summary, ensure_ascii=False))
    finally:
        db.close()


if __name__ == '__main__':
    main()
