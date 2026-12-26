"""Auditoría de lectura estática de OSIX Action. Solo lee archivos o la URL indicada."""
import argparse
import datetime as dt
import json
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit, unquote
from urllib.request import urlopen

if __package__:
    from .event_schema import COMMUNITY, activity_cutoff, review_cutoff, CB_INDEX, CB_CREDIT, schema, when, registration
else:
    from event_schema import COMMUNITY, activity_cutoff, review_cutoff, CB_INDEX, CB_CREDIT, schema, when, registration

ROOT = Path(__file__).resolve().parents[1]
LOCAL = 'http://127.0.0.1:8753/'


def text(value):
    return ' '.join(value.split()).casefold()


class Page(HTMLParser):
    def __init__(self, html, url):
        super().__init__()
        self.url = url
        self.links, self.dates, self.canonicals, self.ld = [], [], [], []
        self.targets = set()
        self.body, self.title = '', ''
        self.ignore, self.in_title, self.script = False, False, None
        self.feed(html)
        self.close()
        self.body = text(self.body)
        self.title = text(self.title)

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag in ('script', 'style', 'template'):
            self.ignore = True
            if values.get('type') == 'application/ld+json':
                self.script = ''
        if self.ignore:
            return
        if tag == 'title':
            self.in_title = True
        if tag == 'link' and 'canonical' in (values.get('rel') or '').split():
            self.canonicals.append(values.get('href') or '')
        if tag == 'a' and values.get('href'):
            target = urljoin(self.url, values['href'])
            self.targets.add(target)
            self.links.append(target.split('#')[0])
        if tag == 'time' and values.get('datetime'):
            self.dates.append(values['datetime'])

    def handle_endtag(self, tag):
        if tag in ('script', 'style', 'template'):
            if self.script is not None:
                self.ld.append(self.script)
                self.script = None
            self.ignore = False
        if tag == 'title':
            self.in_title = False

    def handle_data(self, data):
        if self.script is not None:
            self.script += data
        elif self.in_title:
            self.title += data
        elif not self.ignore:
            self.body += data + ' '


def events(node):
    if isinstance(node, list):
        for item in node:
            yield from events(item)
    elif isinstance(node, dict):
        if node.get('@type') == 'Event':
            yield node
        yield from events(node.get('@graph'))


def audit(base=None, root=ROOT):
    origin = (base or LOCAL).rstrip('/') + '/'
    agenda = origin + 'agenda/'
    catalog = origin + 'agenda.json'
    errors, domains = [], set()

    def read(url):
        if not url.startswith(origin):
            raise ValueError('URL ajena al sitio')
        if base:
            with urlopen(url, timeout=8) as response:
                return response.read().decode('utf-8')
        path = (root / unquote(url[len(origin):])).resolve()
        if root.resolve() not in (path, *path.parents):
            raise ValueError('Ruta ajena al sitio')
        return (path / 'index.html' if path.is_dir() else path).read_text(encoding='utf-8')

    def check(ok, url, issue):
        if not ok:
            errors.append(f'{url[len(origin):] or "/"} · {issue}')
        return bool(ok)

    def page(url):
        try:
            doc = Page(read(url), url)
        except (OSError, ValueError) as exc:
            check(False, url, str(exc))
            return Page('', url)
        if url != origin:
            canonical = urlsplit(doc.canonicals[0] if doc.canonicals else '')
            check(len(doc.canonicals) == 1 and canonical.scheme in ('https', 'http')
                  and canonical.netloc and canonical.path == urlsplit(url).path
                  and not canonical.query and not canonical.fragment, url, 'canonical ausente o incorrecta')
            domains.add((canonical.scheme, canonical.netloc))
        return doc

    data = json.loads(read(catalog))
    rows, cancelled = data['events'], data.get('cancelled', [])
    home, listing = page(origin), page(agenda)
    linked = check(agenda in home.links, origin, 'sin enlace a agenda')
    check(catalog in home.links + listing.links, agenda, 'sin enlace al JSON')
    urls = {agenda+'eventos/'+e['id']+'/': e for e in rows}
    check(len(urls) == len(rows), agenda, 'identificadores duplicados')
    check({u for u in listing.links if u.startswith(agenda+'eventos/')} == set(urls),
          agenda, 'las fichas enlazadas difieren del catálogo activo')
    cities = {e['city'] for e in rows if e.get('city')}
    city_links=set()
    readable = marked = 0
    for event in rows + cancelled:
        url = agenda+'eventos/'+event['id']+'/'
        doc = page(url)
        city_links.update(u for u in doc.links if u.startswith(agenda+'ciudades/'))
        visible = check(text(event['name']) in doc.body, url, 'nombre ausente')
        if event.get('kind')==COMMUNITY:
            check(text(COMMUNITY) in doc.body,url,'falta la marca de comunidad')
        if event.get('city'):
            visible &= check(text(event['city']) in doc.body, url, 'ciudad ausente')
        expected = schema(event, doc.canonicals[0] if doc.canonicals else None)
        if event.get('start'):
            day = expected['startDate'][:10] if expected else event['start']
            visible &= check(any(d[:10] == day for d in doc.dates), url, 'fecha ausente')
        check(text(when(event)) in doc.body, url, 'fecha visible distinta de la agenda')
        check(text(registration(event)) in doc.body, url, 'inscripción distinta de la agenda')
        visible &= check(event['url'] in doc.targets, url, 'enlace de fuente ausente')
        if url in urls and linked and url in listing.links and visible:
            readable += 1
        try:
            markup = [entry for block in doc.ld for entry in events(json.loads(block))]
        except ValueError:
            check(False, url, 'JSON-LD inválido')
            continue
        marked += len(markup)
        check(markup == ([expected] if expected else []), url, 'Event ausente, sobrante o distinto del catálogo')
    visited = set()
    for url in sorted(city_links):
        city = page(url)
        links = list(dict.fromkeys(u for u in city.links if u.startswith(agenda+'eventos/')))
        names = {urls[u].get('city') for u in links if u in urls}
        if not check(len(names) == 1 and None not in names, url, 'listado vacío o mezcla de ciudades'):
            continue
        name = names.pop()
        visited.add(name)
        check(text(name) in city.title, url, 'ciudad ausente en título')
        check(set(links) == {u for u, e in urls.items() if e.get('city') == name}, url, 'enlaces de ciudad')
        dates = [urls[u]['start'] for u in links if u in urls and urls[u].get('start')]
        check(dates == sorted(dates), url, 'fechas desordenadas')
    check(visited == cities, agenda, f'ciudades sin página: {sorted(cities - visited)}')

    check(len(domains) == 1, agenda, 'dominios canónicos inconsistentes')
    if data.get('schemaVersion')==2:
        org_ids=set()
        communities=set()
        future={e.get('organizationId') for e in rows if e.get('kind')==COMMUNITY and
                e.get('start') and e['start']>=data['asOf']}
        for folder,field in [('organizaciones','organizations'),('startups','startups')]:
            index=page(origin+folder+'/')
            body=json.loads(read(origin+folder+'.json'))
            check(body['revision']==data['revision'] and body['scope']=='student',origin+folder,'revisión inconsistente')
            seen=set()
            for item in body[field]:
                target=origin+folder+'/'+item['id']+'/'
                doc=page(target)
                check(target in index.links and text(item['name']) in doc.body and item['sourceUrl'] in doc.links,
                      target,'ficha sin enlace, nombre o fuente')
                check(item['id'] not in seen and item['status']=='active' and item['verifiedAt'] and item['sources'],
                      target,'identidad o estado inválido')
                if field=='organizations' and 'activityStatus' in item:
                    status=item['activityStatus']
                    last=item.get('lastActivityAt') or ''
                    recent=activity_cutoff(data['asOf'])<last<=data['asOf']
                    season=item.get('activityEdition')==data['asOf'][:4] and any(
                        'network' in source['fields'] for source in item['sources'])
                    check(status in (None,'listed','confirmed') and (status=='confirmed')==(recent or season)
                          and last<=data['asOf'],target,'actividad incoherente')
                    label='Actividad confirmada' if status=='confirmed' else 'Actividad sin confirmar'
                    check(text(label) in doc.body,target,'estado de actividad ausente')
                if field=='organizations' and item.get('kind')==COMMUNITY:
                    communities.add(item['id'])
                    fields={field for source in item['sources'] for field in source['fields']}
                    last=item.get('lastActivityAt') or ''
                    scheduled=item.get('scheduledActivityAt')
                    try:scheduled=dt.date.fromisoformat(scheduled).isoformat() if scheduled else ''
                    except (ValueError,TypeError):scheduled=''
                    active='activityDate' in fields and (activity_cutoff(data['asOf'])<last<=data['asOf']
                            or item['id'] in future or scheduled>data['asOf'])
                    registry=item.get('communityBuilders')
                    current=False
                    if registry:
                        evidence={f for src in item['sources'] if src['url']==CB_INDEX for f in src['fields']}
                        day=registry.get('lastReviewed','')
                        valid=(registry.get('name')==CB_CREDIT and registry.get('url')==CB_INDEX and
                               text(CB_CREDIT) in doc.body and CB_INDEX in doc.links and day in doc.body and
                               (not registry.get('communityUrl') or registry['communityUrl'] in doc.links) and
                               {'name','city','eligibility','lastReviewed','registryStatus','communityType','eventFormat'}<=evidence)
                        check(valid,target,'atribución o evidencia de Community Builders incompleta')
                        current=valid and review_cutoff(data['asOf'])<=day<=data['asOf']
                    check(item.get('city') and item.get('university') is None and text(COMMUNITY) in doc.body
                          and {'city','eligibility'}<=fields and (active or current),
                          target,'comunidad sin municipio o vigencia, o atribuida a una universidad')
                seen.add(item['id'])
            if field=='organizations':org_ids=seen
        for row in rows:
            if row.get('kind')==COMMUNITY or row.get('organizationId') in communities:
                fields={field for source in row['sources'] for field in source['fields']}
                check(row.get('kind')==COMMUNITY and row.get('organizationId') in communities
                      and row.get('city') and row.get('modality')=='presencial' and row.get('start')
                      and row['eventState']=='confirmed' and row['eligibility']=='organizer'
                      and {'start','city','modality','kind'}<=fields,agenda,'evento de comunidad sin acreditar')
            check(row.get('organizationId') in org_ids|{None} and row['status']=='active' and row['verifiedAt']
                  and row['sources'] and row['eligibility'] in ('organizer','audience','both'),agenda,'vínculo sin verificar')
    return dict(modo=base or 'disco', fecha=dt.datetime.now().astimezone().isoformat(timespec='seconds'),
                catalogo=data.get('updatedAt'), fichas=len(rows), legibles=readable,
                porcentaje=round(100*readable/len(rows), 2) if rows else None,
                ciudades=len(visited), canceladas=len(cancelled), Event=marked, errores=errors)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--http', nargs='?', const=LOCAL, help='URL raíz, por defecto '+LOCAL)
    try:
        result = audit(parser.parse_args().http)
    except (OSError, ValueError, KeyError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(bool(result['errores']))
