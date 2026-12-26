"""Comunidades de ciudad por registro revisado y por agendas propias.

Community Builders ES, https://directory.communitybuilders.dev/ (CC BY 4.0).
«Todos los datos del directorio son abiertos (CC BY 4.0) y se pueden descargar
directamente». Selección de webs locales, sin importar contactos ni coordenadas.
"""
from collections import Counter
from datetime import datetime
import csv
import io
import json
import re
from time import monotonic
from urllib.parse import urlsplit

from bs4 import BeautifulSoup

import canales
import cobertura
import descubrir
import directorio
import estilos
import evidencia
import geografia
import panorama
import student
import convocatoria
import turnos


from event_schema import COMMUNITY as KIND, activity_cutoff, CB_INDEX

RETIRED = ('no_activity','cb_inactive','cb_merged','cb_missing','cb_stale')
NETWORK = re.compile(r'\b(?:GDG|IEEE|AWS|Azure|WordPress|PyTorch|Notion|geomob\w*|PyLadies|PyData|OWASP|CNCF|'
                     r'Women Techmakers|Salesforce|AI Tinkerers|Joomla|Google Developer|'
                     r'Cloud Native|student branch|on campus|universi\w*|estudiantil)\b',re.I)
EXCLUDED = re.compile(r'\b(?:s\.\s?[al]|sl[ut]?|sau|ltd|inc|academy|academia|bootcamp|'
                      r'coworking|business school|ayuntamiento|concello|ajuntament|consejería|'
                      r'oficina de software|asociación empresarial|cámara de comercio|consultor[ií]a|'
                      r'escuela de negocios|centro de formación|club de negocios|networking empresarial)\b',re.I)
COLLECTIVE = re.compile(r'\b(?:asociaci[oó]n|associaci[oó]|asociativa|comunidad[e]?|comunitat|community|'
                        r'grupo de (?:amigos|usuarios|desarrolladores)|hack(?:er)?space|makerspace)\b',re.I)
NONPROFIT = re.compile(r'\b(?:(?:sin|sen) (?:[áa]nimo|fines) de lucro|sense [àa]nim de lucre|non[- ]?profit)\b',re.I)
TECH = re.compile(r'tecnol[oó][gx]\w*|technology|software|linux|programa[cd]\w*|desarrollador\w*|'
                  r'rob[oó]tica|ciencia|datos|videojuego|ciberseguridad|maker|hack(?:er)?space|'
                  r'emprendimiento|inteligencia artificial|\b(?:IA|AI|CTF)\b',re.I)
PUBLIC = re.compile(r'\b(?:abiert[ao]s? (?:a|al|para) (?:todos?|todas?|cualquiera|público)|para (?:todo el mundo|cualquier persona)|'
                    r'entrada (?:es |é )?(?:gratuita|libre|pública)|de todas edades o condiciones|'
                    r'formar e educar á cidadanía|todos os entusiastas|open to (?:all|everyone)|'
                    r'cualquier persona (?:puede|interesada)|acceso libre)\b',re.I)
CLOSED = re.compile(r'cancelad|cancelled|aplazad|adiad[ao]|postponed|suspendid|privad[ao]|private|online only|solo online|'
                    r's[oó]lo (?:para )?socios|por invitación|members only|invite.only|'
                    r'evento externo|organiza(?:do por)?:|participamos en',re.I)
ABOUT = re.compile(r'^(?:qui[eé]nes somos|quen somos|qui som|nosotr[ao]s|sobre nosotr[ao]s|about(?: us)?|'
                   r'qué/qui[eé]n/c[oó]mo|info / contacto|la asociaci[oó]n|asociaci[oó]n)$',re.I)
AGENDA = re.compile(r'^(?:agenda(?: de eventos)?|events|eventos|actividades|próximos eventos|sesiones)$',re.I)
WORKSHOP = re.compile(r'^(?:obradoiro|taller|charla|meetup|workshop)\b',re.I)


def setup(c):
    c.execute("""CREATE TABLE IF NOT EXISTS local_sites(
        host TEXT PRIMARY KEY,url TEXT NOT NULL,name TEXT NOT NULL,city TEXT NOT NULL,
        source TEXT NOT NULL,seen TEXT NOT NULL,feed TEXT)""")


def municipality(c,city):
    official = next((name for name,alias in geografia._NAMES.items() if alias==city),city)
    return student.town(c,official)


def allowed(url):
    import descubridores
    if not isinstance(url,str):return False
    try:
        host = canales.normalized_host(url)
        return (not re.search(r'(^|\.)meetup\.com$',host.rstrip('.')) and descubridores.allowed(url) and directorio.kind(url)=='website'
                and host not in ('wiki.hackerspaces.org','web.archive.org','eventos.wiki',
                                 'sites.google.com','github.com','saraos.tech','notion.site','web.fourvenues.com')
                and not urlsplit(url).query)
    except ValueError:
        return False


def hint(c,name,city,url,source,feed=None,registered=False):
    if not isinstance(source,str) or not isinstance(name,str) or not 3<=len(name)<=100 or (not registered and NETWORK.search(name)) or EXCLUDED.search(name):return
    if not municipality(c,city) or not isinstance(url,str) or len(url)>400 or not allowed(url):return
    host = canales.normalized_host(url)
    if cobertura.institution(None,url):return
    if not c.execute('SELECT 1 FROM local_sites WHERE host=?',(host,)).fetchone():
        for site, in c.execute("SELECT url FROM organization_channels WHERE enabled=1 AND kind='website' AND coalesce(adapter,'')!='local_calendar'"):
            if canales.normalized_host(site)==host:return
    if not isinstance(feed,str) or not allowed(feed) or canales.normalized_host(feed)!=host:feed = None
    c.execute("""INSERT INTO local_sites VALUES(?,?,?,?,?,?,?)
        ON CONFLICT(host) DO UPDATE SET seen=excluded.seen,
        feed=coalesce(excluded.feed,local_sites.feed)
        WHERE name=excluded.name COLLATE NOCASE AND city=excluded.city""",
        (host,url,name,city,source,student.now(),feed))


def registry_setup(c):
    c.execute("""CREATE TABLE IF NOT EXISTS cb_registry(
        record_id INTEGER PRIMARY KEY,organization_id TEXT UNIQUE REFERENCES organizations,
        name TEXT NOT NULL,city TEXT NOT NULL,link TEXT,reviewed TEXT NOT NULL,
        document TEXT NOT NULL,aliases TEXT NOT NULL,misses INTEGER NOT NULL DEFAULT 0,
        reason TEXT,checked TEXT)""")
    c.execute('CREATE TABLE IF NOT EXISTS cb_snapshot(total INTEGER NOT NULL)')


def location(c,places):
    if not isinstance(places,list) or len(places)!=1 or not isinstance(places[0],dict):return
    label = places[0].get('name')
    if not isinstance(label,str) or '/' in label:return
    inner = re.fullmatch(r'[^()]+\(([^()]+)\)',label.strip())
    if inner:label = inner[1]
    elif ',' in label:
        parts = [x.strip() for x in label.split(',')]
        if len(parts)!=2:return
        label,region = parts
        first = municipality(c,geografia.CITY_KEYS.get(estilos.norm(label)))
        row = c.execute('SELECT province,region FROM municipalities WHERE id=?',(first,)).fetchone()
        if not row or estilos.norm(region) not in geografia._COUNTRIES | {estilos.norm(x) for x in row}:return
    key = estilos.norm(label)
    city = geografia.CITY_KEYS.get(key) or {'logronolarioja':'Logroño'}.get(key)
    if city and municipality(c,city):return city


def canonical(url):
    host,path,query = directorio.canonical(canales.canonical(url))
    if host=='meetup.com':
        path = re.sub(r'^/[a-z]{2}(?:-[a-z]{2})?/', '/',path.lower())
        query = ''
    return json.dumps([host,path,query],ensure_ascii=False)


def group_name(name):
    name = re.sub(r'^(?:asociación juvenil|associació juvenil)\s+|\(CNCF\)','',name,flags=re.I)
    return estilos.norm(re.sub(r'\bA Coruña\b','Coruña',name,flags=re.I))


def indexed(c,name,mid,website):
    """También cuando un capítulo de la red se descubre después del registro."""
    link = canonical(website) if website else None
    for r in c.execute('SELECT * FROM cb_registry WHERE organization_id IS NOT NULL'):
        if (link and link in json.loads(r['aliases'])) or (
                group_name(name)==group_name(r['name']) and municipality(c,r['city'])==mid):
            return r['organization_id']


def reviewed(row):
    return datetime.strptime(row['lastReviewed'],'%d/%m/%Y').date().isoformat()


def complete(c,rows):
    """Contrastar por id con la segunda exportación, cuyo orden es diferente."""
    total = c.execute('SELECT total FROM cb_snapshot').fetchone()
    if not rows or (total and total[0]>=10 and len(rows)<.9*total[0]):return False
    url = CB_INDEX.replace('.json','.csv')
    raw,final = estilos.fetch(url,allow=lambda u:u in (url,'https://directory.communitybuilders.dev/robots.txt'))
    if final!=url:return False
    other = list(csv.DictReader(io.StringIO(raw)))
    cols = ('name','status','lastReviewed','communityType','eventFormat','communityUrl')
    def key(r):
        return str(r['id']),tuple(r.get(k) or '' for k in cols)
    return len(other)==len(rows) and {key(r) for r in other}=={key(r) for r in rows}


def losses(c,rows,today):
    known = list(c.execute('SELECT * FROM cb_registry'))
    by_id = {r['id']:r for r in rows}
    if len(by_id)!=len(rows):raise ValueError('Identificador duplicado')
    changes = []
    for old in known:
        row = by_id.get(old['record_id'])
        state = row['status'] if row else 'missing'
        if state not in ('missing','inactive','merged'):continue
        reason = 'cb_'+state
        misses = old['misses']+1 if reason==old['reason'] else 1
        if old['checked']==today or old['misses']>=2:continue
        changes.append((misses,reason,today,old['record_id']))
    if changes and not complete(c,rows):raise ValueError('Índice parcial o exportaciones distintas')
    c.executemany('UPDATE cb_registry SET misses=?,reason=?,checked=? WHERE record_id=?',changes)
    for _,reason,day,rid in changes:
        org = c.execute('SELECT organization_id FROM cb_registry WHERE record_id=?',(rid,)).fetchone()[0]
        if org:
            doc = CB_INDEX,json.dumps(dict(id=rid,status=reason[3:],asOf=day,total=len(rows))),'communities[].id'
            student.proof(c,'organization',org,doc,'registryState',reason,doc[1])
    c.execute('DELETE FROM cb_snapshot')
    c.execute('INSERT INTO cb_snapshot VALUES(?)',(len(rows),))


def register(c,r,org):
    doc = CB_INDEX,r['document'],'communities[]'
    raw = json.loads(doc[1])
    data = dict(name=r['name'],city=r['city'],eligibility=KIND,registryStatus=raw['status'],
                communityType=raw['communityType'],eventFormat=raw['eventFormat'],lastReviewed=r['reviewed'])
    if r['link']:data['communityUrl'] = r['link']
    c.execute("UPDATE organizations SET activity_state='unknown' WHERE id=? AND activity_state='dormant'",(org,))
    student.verify(c,'organization',org,doc,{k:(v,doc[1]) for k,v in data.items()})
    c.execute('UPDATE cb_registry SET organization_id=? WHERE record_id=?',(org,r['record_id']))


def registry_link(link):
    if isinstance(link,str) and link.startswith('https://') and len(link)<=400:
        return descubrir.public_url(link,CB_INDEX)


def directory(c,url,rows):
    """Solo la exportación oficial fechada puede dar altas sin una actividad propia."""
    today = str(descubrir.today())
    trusted = bool(rows) and url==CB_INDEX and all(isinstance(r,dict) and type(r.get('id'))==int and
            r.get('status') in ('active','inactive','merged','unknown') and r.get('name')
            and r.get('lastReviewed') and reviewed(r)<=today for r in rows)
    if trusted:losses(c,rows,today)
    names = {(group_name(r['name']),r['municipality_id']):r for r in c.execute('SELECT * FROM organizations')}
    sites = {canonical(r['website']):r for r in names.values() if r['website']}
    for r in c.execute("""SELECT o.*,ch.url FROM organizations o JOIN organization_channels ch
                          ON ch.organization_id=o.id WHERE ch.enabled=1 AND ch.kind='website'"""):
        sites[canonical(r['url'])] = r
    for row in rows:
        if not isinstance(row,dict) or row.get('status')!='active':continue
        if row.get('communityType') not in ('tech-meetup','hacklab','collaborative-group','mutual-aid'):continue
        if row.get('eventFormat') not in ('in-person','hybrid'):continue
        city = location(c,row.get('locations'))
        name = row.get('name')
        if not city or not isinstance(name,str) or not 3<=len(name)<=100 or EXCLUDED.search(name):continue
        if re.search(r'\b(?:wikiproyecto|summit|bitcoin|cripto|crypto\w*|criptomonedas?|inversi[oó]n|investors?|'
                     r'inversores|business networking|empresa|on campus|student branch|by \w+ \w+)\b',name,re.I):continue
        links = [x for x in row.get('urls') or [] if isinstance(x,dict)]
        feed = next((x.get('url') for x in links if x.get('kind')=='ote'),None)
        site = row.get('communityUrl')
        if not trusted:
            if row.get('parentId') is not None:continue
            hint(c,name,city,site,url,feed)
            continue
        site = registry_link(site)
        aliases = {canonical(u) for x in links if x.get('kind') in ('web','eventsUrl') and (u:=registry_link(x.get('url')))}
        if site:aliases.add(canonical(site))
        mid = municipality(c,city)
        old = names.get((group_name(name),mid))
        matches = {sites[k]['id']:sites[k] for k in aliases if k in sites}
        if old:matches[old['id']] = old
        if len(matches)>1:continue
        old = next(iter(matches.values()),None)
        if old and (old['kind']!=KIND or old['municipality_id']!=mid or old['university_id'] or
                    old['status']!='active' and old['status_reason'] not in RETIRED):continue
        rid,day = row['id'],reviewed(row)
        before = c.execute('SELECT * FROM cb_registry WHERE record_id=?',(rid,)).fetchone()
        org = old['id'] if old else None
        if before and before['organization_id'] and before['organization_id']!=org:continue
        if org and c.execute('SELECT 1 FROM cb_registry WHERE organization_id=? AND record_id!=?',(org,rid)).fetchone():continue
        data = {k:row[k] for k in ('id','name','status','communityType','eventFormat','lastReviewed')}
        data['location'] = row['locations'][0]['name']
        if site:data['communityUrl'] = site
        c.execute("""INSERT INTO cb_registry(record_id,name,city,link,reviewed,document,aliases)
            VALUES(?,?,?,?,?,?,?) ON CONFLICT(record_id) DO UPDATE SET name=excluded.name,city=excluded.city,
            link=excluded.link,reviewed=excluded.reviewed,document=excluded.document,aliases=excluded.aliases,
            misses=0,reason=NULL,checked=NULL""",(rid,name,city,site,day,json.dumps(data,ensure_ascii=False),json.dumps(sorted(aliases))))
        if day>activity_cutoff(today) or (old and old['status']=='active'):
            if not old:
                org = student.key(KIND,estilos.norm(name),mid)
                c.execute("""INSERT INTO organizations(id,name,kind,municipality_id,source_url,website,activity_state)
                    VALUES(?,?,?,?,?,?,'unknown')""",(org,name,KIND,mid,url,site))
            if not old or old['source_url']==CB_INDEX:
                c.execute('UPDATE organizations SET website=? WHERE id=?',(site,org))
            register(c,c.execute('SELECT * FROM cb_registry WHERE record_id=?',(rid,)).fetchone(),org)
            record = c.execute('SELECT * FROM organizations WHERE id=?',(org,)).fetchone()
            names[group_name(name),mid] = record
            for key in aliases:sites[key] = record
        if not old or old['source_url']==CB_INDEX or canonical(old['website'] or url)==canonical(site or url):
            hint(c,name,city,site,url,feed,registered=True)


def groups(row):
    result = []
    for field in ('organizer','coOrganizer','coOrganizers'):
        group = row.get(field)
        result.extend(o for o in (group if isinstance(group,list) else [group])
                      if isinstance(o,dict) and o.get('@type')=='Organization')
    return result


def organizers(c,row,source,website=None):
    """Excluir Person incluso si comparte nombre o URL con una organización."""
    if not isinstance(source,str) or not c.execute("SELECT 1 FROM sqlite_master WHERE name='local_sites'").fetchone():return
    city,_ = geografia.event_place(row)
    if not city:return
    owners = groups(row)
    for group in owners:
        name = group.get('name')
        target = descubrir.public_url(group.get('url'),source)
        if website and len(owners)==1 and (not target or canales.normalized_host(target) in ('lu.ma','luma.com')):
            target = website
        if not target and isinstance(row.get('offers'),dict):
            # La inscripción de Sarao puede ser la web propia, nunca basta una ticketera.
            link = descubrir.public_url(row['offers'].get('url'),source)
            if link and isinstance(name,str) and estilos.norm(name)==estilos.norm(canales.normalized_host(link).split('.')[0]):
                target = link
        if target and allowed(canales.canonical(target)):
            site = urlsplit(target)
            hint(c,name,city,f'https://{site.netloc}/',source)


def observe(c,doc):
    if not isinstance(doc,tuple) or len(doc)<3 or not isinstance(doc[2],BeautifulSoup):return
    if not c.execute("SELECT 1 FROM sqlite_master WHERE name='local_sites'").fetchone():return
    url,_,soup = doc
    if not soup.find('script',type='application/ld+json') and not soup.find(itemprop='organizer'):return
    sites = set()
    if canales.normalized_host(url) in ('lu.ma','luma.com'):
        sites = {canales.canonical(u) for a in soup.select('a[aria-label^="Website:"][href]')
                 if (u:=descubrir.public_url(a['href'],url))}
    for node in soup.find_all('script',type='application/ld+json'):
        try:
            for row in descubrir.events(json.loads(node.string or '')):
                own = next(iter(sites)) if len(sites)==1 and row.get('url')==url else None
                organizers(c,row,url,own)
        except (ValueError,TypeError,RecursionError):continue
    if not soup.find(itemprop='organizer'):return
    for a in soup.select('a[itemprop="organizer"][href], [itemprop="organizer"] a[href]'):
        scope = a.find_parent(attrs={'itemtype':re.compile('/Event$')})
        if not scope or not (town:=scope.select_one('[itemprop="addressLocality"]')):continue
        country = scope.select_one('[itemprop="addressCountry"]')
        if not country or geografia._country(country.get('content') or student.plain(country)) not in geografia._COUNTRIES:continue
        city = geografia.CITY_KEYS.get(estilos.norm(town.get('content') or student.plain(town)))
        if 'Organization' in str(a.parent.get('itemtype','')) or 'Organization' in str(a.get('itemtype','')):
            hint(c,student.plain(a),city,descubrir.public_url(a['href'],url),url)


def read(src):
    """Máximo tres documentos, incluido el perfil. Validar también los saltos."""
    host = src['host']
    def same(url):
        return allowed(url) and canales.normalized_host(url)==host
    def load(url):
        raw,final = estilos.fetch(url,allow=same)
        if not same(final):raise ValueError('Dominio ajeno')
        soup = BeautifulSoup(raw,'html.parser')
        return final,student.plain(soup),soup

    home = load(src['url'])
    if not identity(src,home):return [home]
    links = {}
    for a in home[2].select('a[href]'):
        label = student.plain(a)
        key = 'about' if ABOUT.fullmatch(label) else 'agenda' if AGENDA.fullmatch(label) else None
        if not key and WORKSHOP.match(label) and a.find_parent(['h2','h3']) and a.find_parent('article'):key = 'detail'
        if not key:continue
        target = descubrir.public_url(a['href'],home[0])
        if target and same(target) and directorio.canonical(target)!=directorio.canonical(home[0]):
            links.setdefault(key,target)
    docs = [home]
    if src.get('registry') is None and 'about' in links and (not nonprofit(src,home) or not PUBLIC.search(home[1])):docs.append(load(links['about']))
    if src.get('registry') is None and not any(nonprofit(src,doc) for doc in docs):return docs
    if src['feed']:
        raw,final = estilos.fetch(src['feed'],allow=same)
        docs.append((final,raw,'OTE'))
    elif target:=links.get('agenda') or links.get('detail'):
        docs.append(load(target))
    else:
        try:docs.extend(calendars(src,home,3-len(docs)))
        except (ValueError,OSError):
            # Un enlace adicional roto no invalida la agenda de portada.
            return docs
    return docs


def calendars(src,home,remaining):
    """Una ruta declarada por la web y como máximo una ficha de detalle."""
    import descubridores
    import plataformas
    def same(url):
        return canales.normalized_host(url)==src['host'] and descubridores.allowed(url)
    candidates = []
    for link in canales.html_links(dict(src,kind='website'),home):
        if not link:continue
        url,adapter = link['url'],link['adapter']
        if link['kind']=='luma' and plataformas.LUMA_CALENDAR.fullmatch(url):
            candidates.append((1,'luma',url))
        elif same(url) and adapter in ('ical','tribe','feed'):
            if adapter=='feed' and (remaining<2 or '/comments/' in url):continue
            if adapter=='tribe' and link['priority'] and not home[2].select_one('[class*="tribe-"]'):continue
            candidates.append((link['priority'],adapter,url))
    if not candidates:return
    _,adapter,url = min(candidates)
    if adapter=='luma':
        def luma(u):
            return u=='https://luma.com/robots.txt' or bool(plataformas.LUMA_CALENDAR.fullmatch(u))
        raw,final = estilos.fetch(url,allow=luma)
        if not luma(final):return
        soup = BeautifulSoup(raw,'html.parser')
        doc = final,student.plain(soup),soup
        yield doc
        if remaining<2:return
        target = next(plataformas.upcoming(dict(url=url),doc,lambda s:TECH.search(s) or descubrir.TOPIC.search(s)),None)
        if not target:return
        raw,final = estilos.fetch(target,allow=luma)
        if final!=target:return
        soup = BeautifulSoup(raw,'html.parser')
        yield final,student.plain(soup),soup
        return
    raw,final = estilos.fetch(url,allow=same)
    if not same(final):return
    if adapter!='feed':
        yield final,raw,adapter
        return
    if remaining<2:return
    for article in canales.xml_links(dict(src,kind='website'),final,raw):
        if not article or not same(article['url']) or not allowed(article['url']):continue
        raw,final = estilos.fetch(article['url'],allow=same)
        if not same(final):return
        soup = BeautifulSoup(raw,'html.parser')
        yield final,student.plain(soup),soup
        break


def feed_events(src,doc):
    """Los lectores comunes filtran cancelaciones, sedes y fechas. Exigir organizador y apertura."""
    import conectores
    url,raw,adapter = doc
    source = dict(url=url,kind=adapter,country='ES',_raw=raw,_capture=True)
    if adapter=='ical':
        from icalendar import Calendar
        descriptions = {'ical-'+str(e['UID']):str(e.get('DESCRIPTION',''))
                        for e in Calendar.from_ical(raw).walk('VEVENT') if e.get('UID')}
        items = conectores.calendar(source)
    else:
        descriptions = {'tribe-'+estilos.host(url)+'-'+str(e['id']):conectores.clean(e.get('description'))
                        for e in json.loads(raw)['events'] if e.get('id')}
        items = conectores.tribe(source)
    for item in items:
        if not item or item.get('city')!=src['city'] or item.get('modality') not in ('presencial',None):continue
        if not canales.party(src,item) or not allowed(item['url']):continue
        title = item['name']
        if not (TECH.search(title) or descubrir.TOPIC.search(title)):continue
        description = descriptions.get(item.get('sourceId'),'')
        if CLOSED.search(title+' '+description) or re.search('online|webinar|en línea',title,re.I):continue
        if not (access:=PUBLIC.search(description)) or re.search(r'\bno (?:es |hay )?(?:entrada|abiert|acceso)',description,re.I):continue
        event = {k:item[k] for k in ('name','url','city','start','end','timezone','startAt','endAt','type','sourceId','occurrence') if k in item}
        event['modality'] = 'presencial'
        proof = url,json.dumps(dict(event,organizer=src['name'],access=access[0]),ensure_ascii=False),adapter
        yield event['start'],proof,event


def news(src,doc):
    import noticias
    from copy import deepcopy
    url,text,soup = doc
    if not soup.article or not allowed(url) or canales.normalized_host(url)!=src['host']:return
    article = student.plain(soup.article)
    if CLOSED.search(article):return
    # El sello editorial ancla el año de una invitación en primera persona.
    # Nunca se usa como fecha de la reunión.
    if src.get('registry') is not None and identity(src,doc):
        stamps = noticias.editorial(soup)
        if len(stamps)==1:
            stamp = next(iter(stamps))
            for node in soup.article.select('p')[:5]:
                quote = student.plain(node)
                if (len(quote)>300 or src['name'] not in quote or
                        not re.search(r'\b(?:nos vemos|nos reunimos|celebraremos|os esperamos)\b',quote,re.I) or
                        not re.search(r'\b(?:reuni[oó]n|encuentro|taller|meetup|charla)\b',quote,re.I)):continue
                dates = list(noticias.fechas.mentions(quote,datetime.fromisoformat(stamp).date()))
                if len(dates)!=1:continue
                d = dates[0]
                if (d.role=='event' and d.start and d.start==d.end and
                        stamp<str(d.start)<=str(descubrir.today())):
                    proof = json.dumps(dict(published=stamp,invitation=quote),ensure_ascii=False)
                    yield str(d.start),(url,proof,'article p, datePublished'),None
    if not PUBLIC.search(article) or re.search(r'\bno (?:es |hay )?(?:entrada|abiert|acceso)',article,re.I) or not re.search(
            r'\b'+re.escape(src['name'])+r' (?:organiza|celebra|convoca)\b',article,re.I):return
    result = noticias.assess((url,text,deepcopy(soup)),None)
    if isinstance(result,noticias.Candidate) and set(result.missing)=={'audience'}:
        start,end,_ = result.dates
        city,location = result.place
        item = dict(name=result.title,url=url,city=city,modality=location.get('modality',(None,))[0],
                    type=panorama.category(result.title),start=start,end=end)
    elif isinstance(result,tuple) and not result[2] and result[0]['url']==url:
        parsed,_,_ = result
        item = {key:parsed.get(key) for key in ('name','url','city','modality','type','start','end')}
    else:return
    if item['city']!=src['city'] or item['modality']!='presencial':return
    item['sourceId'] = 'local-'+student.key(url,item['name'])
    data = dict(item,organizer=src['name'],access=PUBLIC.search(article)[0])
    yield item['start'],(url,json.dumps(data,ensure_ascii=False),'article'),item


def identity(src,doc):
    _,text,soup = doc
    title = ' '.join(student.plain(n) for n in soup.select('title,h1')[:3])
    return (re.search(r'(?<!\w)'+re.escape(src['name'])+r'(?!\w)',title,re.I)
            and not EXCLUDED.search(title) and (src.get('registry') is not None or not NETWORK.search(title))
            and not re.search(r'\b(?:asociaci[oó]n (?:de estudiantes|estudiantil)|student (?:club|branch))\b',text[:1200],re.I)
            and not re.search(r'\b(?:somos|es) (?:una? )?(?:empresa|academia|coworking|consultora)\b',text[:1200],re.I))


def nonprofit(src,doc):
    # La condición tiene que referirse al propio colectivo, no a un colaborador.
    text = doc[1]
    for m in NONPROFIT.finditer(text):
        left = text[max(0,m.start()-160):m.start()]
        names = list(re.finditer(r'(?<!\w)'+re.escape(src['name'])+r'(?!\w)',left,re.I))
        if not names:continue
        name = names[-1]
        quote = left[name.start():]+m[0]
        if (COLLECTIVE.search(quote) and not EXCLUDED.search(quote)
                and not re.search(r'\b(?:no|colabora|apoya|patrocina|beneficio|para una|con una)\b',quote,re.I)):
            return name[0],quote


def cards(src,doc):
    """Solo calendarios propios. Nunca time de un artículo ni datePublished."""
    url,text,soup = doc
    if not identity(src,doc):return
    mixed = re.search(r'otras comunidades|eventos externos|eventos de terceros',text,re.I)
    for card in soup.select('.event-card,[data-event-organizer]'):
        if CLOSED.search(student.plain(card)) or card.select_one('s,del'):continue
        owner = card.get('data-event-organizer')
        if owner and estilos.norm(owner)!=estilos.norm(src['name']):continue
        if not owner and (mixed or not re.search('eventos|agenda|events',text[:220],re.I)):continue
        title = card.select_one('h2,h3,h4')
        stamp = card.select_one('.event-date,.event-card-date,time')
        if not title or not stamp:continue
        quote = student.plain(stamp)
        match = evidencia.RANGE.match(quote)
        if not match:continue
        try:day,_ = evidencia.interval(match[0])
        except ValueError:continue
        if card.get('data-fecha',str(day))!=str(day):continue
        if stamp.get('datetime','') and stamp['datetime'][:10]!=str(day):continue
        record = dict(name=student.plain(title),date=quote)
        if owner:record['data-event-organizer'] = owner
        elif soup.title:record['title'] = student.plain(soup.title)
        yield str(day),(url,json.dumps(record,ensure_ascii=False),'event-card'),None
    # Sesiones fechadas con enlace interno y el mismo día en el permalink.
    for a in soup.select('li > span + a[href]'):
        heading = a.find_previous(['h2','h3'])
        if not heading or not re.fullmatch(r'(?:Anteriores|Próximos) eventos',student.plain(heading),re.I):continue
        quote = student.plain(a.parent)
        if CLOSED.search(quote) or not (date:=evidencia.RANGE.match(quote)):continue
        try:day,_ = evidencia.interval(date[0])
        except ValueError:continue
        if a['href'].startswith('/actividades/'+day.strftime('%Y/%m/%d/')):
            yield str(day),(url,quote,None),None
    # Anuncio en primera persona con fecha de celebración junto al horario.
    if soup.h1 and WORKSHOP.match(student.plain(soup.h1)):
        for p in soup.select('article p'):
            quote = student.plain(p)
            if not (quote.startswith('📅') and src['name'] in quote and not CLOSED.search(text)):continue
            match = evidencia.RANGE.search(quote.replace('(','').replace(')',''))
            if not match or not re.search('comezaremos|empezaremos|celebraremos',quote,re.I):continue
            try:day,_ = evidencia.interval(match[0])
            except ValueError:continue
            yield str(day),(url,quote,None),None


def structured(c,src,doc):
    import plataformas
    url,raw,soup = doc
    luma = bool(plataformas.LUMA_CALENDAR.fullmatch(url))
    ote = soup=='OTE'
    if ote:
        feed = json.loads(raw)
        if not isinstance(feed,dict) or feed.get('license') not in ('CC-BY-4.0','CC0-1.0'):return
        events = feed.get('events',[])
    else:
        if not soup.find('script',type='application/ld+json'):return
        events = panorama.structured(str(soup))
    for row in events:
        if not isinstance(row,dict):continue
        if ote:
            orgs = row.get('organizers',[])
            if not isinstance(row.get('location'),dict):continue
            address = row['location'].get('address')
            if not isinstance(address,dict) or row.get('attendanceMode')!='in-person':continue
            place = dict(addressLocality=address.get('locality'),addressCountry=address.get('country'))
            city,_ = geografia.event_place(dict(location=dict(address=place)))
            if city and isinstance(orgs,list):
                for org in orgs:
                    if isinstance(org,dict):hint(c,org.get('name'),city,org.get('url'),url)
            state = {'scheduled':'EventScheduled','cancelled':'EventCancelled','postponed':'EventPostponed'}.get(row.get('status','scheduled'))
        else:
            organizers(c,row,url)
            city,_ = geografia.event_place(row)
            valid,mode = panorama.attendance(row)
            if not valid or mode:continue
            state = str(row.get('eventStatus','EventScheduled')).split('/')[-1]
            orgs = groups(row)
        if city!=src['city'] or not isinstance(orgs,list):continue
        owner = next((o for o in orgs if isinstance(o,dict) and estilos.norm(str(o.get('name')))==estilos.norm(src['name'])
                      and (not o.get('url') or (luma and plataformas.LUMA_CALENDAR.fullmatch(str(o['url']))) or (allowed(o['url']) and canales.normalized_host(o['url'])==src['host']))),None)
        name = row.get('name')
        if not owner or not isinstance(name,str) or not 3<=len(name)<=170:continue
        if re.search(r'\b(?:online|webinar|en línea)\b',name,re.I):continue
        dates = descubrir.channel_dates(row.get('startDate'),row.get('endDate'),city,row.get('timezone'))
        if not dates or dates['end']<dates['start']:continue
        if (datetime.fromisoformat(dates['end'])-datetime.fromisoformat(dates['start'])).days>30:continue
        fields = {k:row[k] for k in ('name','url','startDate','endDate','timezone','location','isAccessibleForFree',
                                        'eventAttendanceMode','attendanceMode','status','eventStatus') if k in row}
        fields['organizer'] = owner['name']
        proof = url,json.dumps(fields,ensure_ascii=False),'OTE.events[]' if ote else 'JSON-LD Event'
        event = None
        target = descubrir.public_url(row.get('url'),url)
        if state in ('EventCancelled','EventPostponed') and target and src.get('id'):
            if c.execute("SELECT 1 FROM events WHERE organization_id=? AND source_url=? AND status='active'",
                         (src['id'],target)).fetchone():
                canales.change(c,src['id'],target,fields,state,proof)
            continue
        description = str(row.get('description') or '')
        if state!='EventScheduled' or CLOSED.search(name+' '+description):continue
        if re.search(r'\bno (?:es |hay )?(?:entrada|abiert|acceso)',description,re.I):continue
        if (dates['end']>=str(descubrir.today()) and target and (allowed(target) or luma and plataformas.LUMA_EVENT.fullmatch(target)) and
                (access:=PUBLIC.search(description)) and (TECH.search(name) or descubrir.TOPIC.search(name))):
            fields['access'] = access[0]
            fields.update(convocatoria.excerpt(description))
            proof = url,json.dumps(fields,ensure_ascii=False),proof[2]
            event = dict(name=name,url=target,city=city,modality='presencial',type=panorama.category(name),
                         sourceId='local-'+student.key(target,name),**dates)
        yield dates['start'],proof,event


def admit(c,src,name,fields,activity):
    """Punto de unión con la admisión común. Cada campo conserva su propia fuente."""
    day,doc,event = activity
    mid = municipality(c,src['city'])
    ident = student.key(KIND,estilos.norm(name),mid)
    if event and c.execute('''SELECT 1 FROM events WHERE status='active' AND source_url=?
            AND coalesce(organization_id,'')!=?''',(event['url'],ident)).fetchone():
        student.hold(c,'event',event['url'],'community_conflict',dict(name=event['name'],city=event['city']))
        return
    for old in c.execute('SELECT * FROM organizations'):
        same = old['website'] and canonical(old['website'])==canonical(src['url'])
        if not same and (old['municipality_id']!=mid or estilos.norm(old['name'])!=estilos.norm(name)):continue
        if old['id']!=ident or old['kind']!=KIND or old['university_id'] or old['municipality_id']!=mid:
            student.hold(c,'organization',src['url'],'community_conflict',dict(name=name,city=src['city']))
            return
        if old['status']!='active' and old['status_reason'] not in RETIRED:return
    c.execute("""INSERT INTO organizations(id,name,kind,municipality_id,source_url,website,activity_state)
        VALUES(?,?,?,?,?,?,'active') ON CONFLICT(id) DO UPDATE SET activity_state='active'""",
        (ident,name,KIND,mid,src['url'],src['url']))
    if src.get('registry') is not None:
        registry = c.execute('SELECT * FROM cb_registry WHERE record_id=?',(src['registry'],)).fetchone()
        if not registry['organization_id']:register(c,registry,ident)
    fields['activityDate'] = day,doc[1]
    student.verify(c,'organization',ident,doc,fields)
    if event:
        eid = canales.save(c,dict(organization_id=ident),dict(event,organizer=name,kind=KIND),doc)
        if not eid:raise ValueError('Evento en conflicto')
        student.proof(c,'event',eid,doc,'kind',KIND,doc[1])
        c.execute('UPDATE events SET municipality_id=? WHERE id=?',(mid,eid))
    else:
        c.execute("UPDATE organizations SET last_activity_at=? WHERE id=? AND coalesce(last_activity_at,'')<?",
                  (day,ident,day))
    student.channel(c,ident,src['url'],src['url'],'local_calendar')
    student.proof(c,'organization',ident,(src['url'],src['url'],'URL de la web verificada'),
                  'channel',src['url'],src['url'])
    return ident


def process(c,src,docs):
    if not identity(src,docs[0]) or not municipality(c,src['city']):return
    profiles = [doc for doc in docs if isinstance(doc[2],BeautifulSoup) and identity(src,doc)]
    def citation(doc,quote):
        # Conservar únicamente el recorte pertinente, sin socios ni ponentes.
        return student.Citation((doc[0],quote,None),quote)
    fields = {}
    for doc in profiles:
        if 'name' not in fields and (info:=nonprofit(src,doc)):
            name,quote = info
            fields['name'] = name,citation(doc,quote)
            fields['eligibility'] = KIND,citation(doc,quote)
        for key,pattern in [('topic',TECH),('open',PUBLIC)]:
            if key not in fields and (m:=pattern.search(doc[1][:2500])):
                if re.search(r'\bno (?:es |está )?$',doc[1][:m.start()],re.I):continue
                fields[key] = m[0],citation(doc,m[0])
        city = src['city']
        if 'city' not in fields and (m:=re.search(
                r'(?:\b(?:en|de|desde|in|concello de|\d{5}) |[·–—-] )'+re.escape(city)+r'\b',doc[1][:2000],re.I)):
            fields['city'] = city,citation(doc,m[0])
    if src.get('registry') is not None:
        name = src['name']
        fields = {}
    elif not {'name','topic','open','city'}<=fields.keys():return
    today = str(descubrir.today())
    cutoff = activity_cutoff(today)
    activities = []
    for doc in docs:
        if doc[2] in ('tribe','ical'):
            activities.extend(feed_events(src,doc))
            continue
        if doc[2]!='OTE':
            activities.extend(cards(src,doc))
            if doc is not docs[0]:activities.extend(news(src,doc))
        activities.extend(structured(c,src,doc))
    past = [a for a in activities if cutoff<a[0]<=today and not a[2]]
    future = [a for a in activities if a[2]]
    if past:future.insert(0,max(past,key=lambda a:a[0]))
    ident = None
    for activity in future:
        ident = admit(c,src,name,fields,activity) or ident
    return ident


def record(c,src,docs):
    student.monitored(c,src,docs)
    channel = c.execute("""SELECT id,failures FROM organization_channels WHERE url=?
        AND adapter='local_calendar' AND enabled=1""",(src['url'],)).fetchone()
    if channel:canales.schedule(c,channel,not isinstance(docs,Exception))
    c.commit()


def refresh(c,sources):
    """Revisar el índice cada seis días y repartir el censo entre los turnos."""
    now = datetime.fromisoformat(student.now())
    stats = Counter()
    setup(c)
    c.execute("""DELETE FROM local_sites WHERE julianday(?)-julianday(seen)>60 AND NOT EXISTS
        (SELECT 1 FROM organizations WHERE website=local_sites.url AND status='active')""",(student.now(),))
    c.commit()
    with turnos.until(monotonic()+12):
        pending = []
        try:
            for src in turnos.directories(c,sources,now):
                try:
                    raw,final = estilos.fetch(src['url'],allow=lambda u:u in (src['url'],'https://'+estilos.host(src['url'])+'/robots.txt'))
                    rows = json.loads(raw)
                    if not isinstance(rows,list) or not rows:raise ValueError('Directorio vacío')
                    c.execute('SAVEPOINT cb_index')
                    try:directory(c,final,rows)
                    except Exception:
                        c.execute('ROLLBACK TO cb_index')
                        raise
                    finally:c.execute('RELEASE cb_index')
                    stats['local_index'] += 1
                    student.monitored(c,src,rows)
                except Exception as exc:student.monitored(c,src,exc)
                c.commit()
            sites = c.execute("""SELECT s.*,r.record_id registry,m.last_attempt,m.failures,o.id,ch.next_check_at FROM local_sites s
                LEFT JOIN cb_registry r ON r.link=s.url AND r.name=s.name AND r.city=s.city
                LEFT JOIN monitored m ON m.url=s.url AND m.kind='local_calendar'
                LEFT JOIN organizations o ON o.website=s.url AND o.status='active' AND o.kind=?
                LEFT JOIN organization_channels ch ON ch.organization_id=o.id AND ch.url=s.url
                WHERE coalesce(ch.enabled,1)=1 AND coalesce(r.misses,0)=0 ORDER BY o.id IS NULL,m.last_attempt,s.host""",(KIND,))
            due = []
            for row in sites:
                if row['next_check_at']:
                    if datetime.fromisoformat(row['next_check_at'])>now:continue
                elif row['last_attempt']:
                    hours = turnos.window('asociaciones')
                    if row['failures']:hours = min(168,12*2**min(row['failures'],4))
                    if (now-datetime.fromisoformat(row['last_attempt'])).total_seconds()<3600*hours:continue
                due.append(dict(row,adapter='local_calendar'))
            # Reservar al menos un hueco para descubrimiento. Un intento lento
            # no puede quedarse el primer turno indefinidamente.
            known = [r for r in due if r['id']]
            new = [r for r in due if not r['id']]
            pending = (known[:3]+new+known[3:])[:4]
            for src,docs in turnos.read(pending,read):
                pending.pop(0)
                stats['local_sites'] += 1
                c.execute('SAVEPOINT local_site')
                try:
                    if isinstance(docs,Exception):raise docs
                    if process(c,src,docs):stats['local_verified'] += 1
                except Exception as exc:
                    c.execute('ROLLBACK TO local_site')
                    docs = exc
                    stats['local_failed'] += 1
                finally:c.execute('RELEASE local_site')
                record(c,src,docs)
        except turnos.Deferred:
            stats['local_deferred'] += 1
            if pending:record(c,pending[0],TimeoutError())
    turnos.check()
    return stats
