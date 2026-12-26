"""Recorrido acotado de canales estudiantiles verificados y sus convocatorias."""
from collections import Counter, defaultdict
import turnos
from datetime import date, datetime, timedelta
from urllib.parse import parse_qs, urljoin, urlsplit, urlunsplit
from uuid import uuid4
import json
import re

from defusedxml import ElementTree

import conectores
import descubrir
import estilos
import panorama
import student

GDG = 'gdg.community.dev'
PLATFORMS = {'luma.com':'luma', 'lu.ma':'luma', 'meetup.com':'meetup',
             'eventbrite.es':'eventbrite', 'eventbrite.com':'eventbrite'}
EVENT = re.compile(r'/events?/|/eventos?/|/e/|hackathon|taller|inscri|workshop|charla|ctf|meetup|convocatoria', re.I)
# Restricciones de uso o bloqueo HTTP, también en pistas de otras colas ya guardadas.
RESTRICTED = re.compile(r'(?:^|\.)(?:x\.com|twitter\.com|devpost\.com|eventbrite\.[a-z.]+|'
                        r'hackathonhub\.eu|taikai\.network|globalgamejam\.org)\.?$')
TRIBE = '/wp-json/tribe/events/v1/events'
# Lecturas por ciclo además de las raíces. Las fichas de convocatorias pasan primero.
LIMIT = 120
SPECULATIVE = ('github_activity','feed','rss','atom','sitemap','tribe')


def canonical(url):
    u = urlsplit(url)
    query = '&'.join(s for s in u.query.split('&') if not re.match(r'(utm_\w+|fbclid|gclid)=', s, re.I))
    return urlunsplit((u.scheme, u.netloc.lower(), u.path.rstrip('/') or '/', query, ''))


def normalized_host(url):
    return estilos.host(url).removeprefix('www.')


def own_domains(c):
    """Solo una portada verificada y de uso exclusivo acredita el dominio."""
    owners = defaultdict(set)
    roots = set()
    for org,url,kind in c.execute("""SELECT organization_id,url,kind FROM organization_channels
                                WHERE enabled=1 AND verified_at IS NOT NULL"""):
        try:host=normalized_host(url)
        except ValueError:continue
        owners[host].add(org)
        if (kind=='website' and host not in (GDG,'sites.google.com')
                and not any(host==site or host.endswith('.'+site) for site in PLATFORMS)
                and urlsplit(url).path in ('','/') and not urlsplit(url).query):
            roots.add(host)
    return {host:next(iter(owners[host])) for host in roots if len(owners[host])==1}


def aliases(name,host):
    # Las siglas entre paréntesis y el dominio del capítulo son verificables.
    values = {estilos.norm(s) for s in re.findall(r'\(([^()]{3,30})\)',name)}
    words = re.findall(r'\w+',name)
    initials = ''.join(w[0] for w in words if w.lower() not in ('de','del','la','los','y'))
    if len(initials)>=3:values.add(estilos.norm(initials))
    values.add(estilos.norm(re.sub(r'^asociaci[oó]n (?:estudiantil |de estudiantes )?','',name,flags=re.I)))
    stem = estilos.norm(host.split('.')[0])
    if len(stem)>=4:values.add(stem)
    return values


def party(src, item, source=None):
    names = [item.get('organizer'), *item.get('coOrganizers', [])]
    if any(isinstance(n,str) and estilos.norm(n)==estilos.norm(src['name']) for n in names):return True
    own = src.get('own_domain')
    if not own or normalized_host(source or src['url'])!=own or normalized_host(item['url'])!=own:return False
    if not any(names):return not item.get('_unresolved')
    known=aliases(src['name'],own)
    return any(estilos.norm(re.sub(r'\bstudent branch\b','sb',n,flags=re.I)) in known
               for n in names if isinstance(n,str))


def title_key(name):
    # El año editorial no identifica una sesión. Los números de edición sí.
    return estilos.norm(re.sub(r'\b(?:(?:edici[oó]n|edition)\s+)?20\d\d\b','',name,flags=re.I)) or estilos.norm(name)


def json_uid(row,base,target):
    uid = row.get('identifier') or row.get('uid') or (row.get('@id') if row.get('@type')!='EventSeries' else None)
    if isinstance(uid,dict):uid = uid.get('value')
    if isinstance(uid,(str,int)) and uid and str(uid)!=target:
        return 'ld-'+urljoin(base,str(uid))


def same_time(a,b):
    if not a or not b or a==b:return True
    try:return datetime.fromisoformat(a.replace('Z','+00:00'))==datetime.fromisoformat(b.replace('Z','+00:00'))
    except ValueError:return False


def identity(c, org, item, count):
    """Primero el UID y la ocurrencia. Una agenda puede anunciar varias sesiones en una URL."""
    uid = item.get('sourceId')
    occurrence = item.get('occurrence', '')
    target = canonical(item['url'])
    if uid:
        ident = student.key(org, uid, occurrence) if occurrence else student.key(org, uid)
        old = c.execute("SELECT * FROM events WHERE id=?", (ident,)).fetchone()
        if old:return ident, old
    # Compatibilidad con IDs editoriales y las antiguas claves con fecha.
    candidates = []
    for old in c.execute("""SELECT * FROM events WHERE status IN ('active','archived')
                            AND (organization_id=? OR organization_id IS NULL)""", (org,)):
        if old['status']=='archived' and old['start']!=item['start']:continue
        payload = json.loads(old['payload'])
        if uid and payload.get('sourceId'):
            if (uid, occurrence) == (payload['sourceId'], payload.get('occurrence','')):
                return old['id'], old
            # Dos UID de la misma fuente son sesiones distintas, incluso a la misma hora.
            if uid.partition('-')[0] == str(payload['sourceId']).partition('-')[0]:continue
        if canonical(old['source_url']) == target:
            candidates.append(old)
    by_name = [o for o in candidates if title_key(o['name']) == title_key(item['name'])]
    exact = [o for o in by_name if o['start'] == item['start'] and
             same_time(o['start_at'],item.get('startAt'))]
    if len(exact) == 1:return exact[0]['id'], exact[0]
    if count==1 and len(by_name)==1 and (estilos.norm(by_name[0]['name'])==estilos.norm(item['name'])
                                         or by_name[0]['state']=='postponed'):
        return by_name[0]['id'], by_name[0]
    if len(exact)>1 or len(by_name)>=max(2,count):
        return None, None
    if uid:return ident, None
    ident = student.key(org, target)
    if count>1 or candidates or c.execute('SELECT 1 FROM events WHERE id=?',(ident,)).fetchone():
        ident = uuid4().hex
    return ident, None


def save(c, src, item, doc, count=1):
    org = src['organization_id']
    ident, old = identity(c, org, item, count)
    if not ident:
        student.hold(c,'event',item['url'],'ambiguous_session',item)
        return
    if old and (old['organization_id']!=org or
                (old['status']!='active' and old['status_reason']!='gdg_date_conflict')):return
    if old and canonical(old['source_url']) == canonical(item['url']):
        item['url'] = old['source_url']
    fields = {k:(v,doc[1]) for k,v in dict(eligibility='organizer', **item).items()
              if k in ('eligibility','kind','name','start','end','startAt','endAt','timezone','city','modality',
                       'place','registration','sourceId','occurrence','organizer') and v is not None}
    if old:
        before = json.loads(old['payload'])
        same = old['source_url']==item['url'] and (not item.get('city') or before.get('city')==item['city'])
        changed = (old['start'],old['end']) != (item['start'],item['end'])
        other_uid = before.get('sourceId') and before['sourceId']!=item.get('sourceId')
        if same and not changed and (ident in src.get('manual',()) or other_uid):
            # Otra fuente respalda la ficha sin borrar su sede, inscripción o UID.
            student.proof(c,'event',ident,doc,'session',item,doc[1])
            return ident
        if other_uid:
            student.hold(c,'event',item['url'],'ambiguous_session',item)
            return
    c.execute('SAVEPOINT channel_event')
    try:
        if old and changed and same:
            # La sesión ya está identificada y la evidencia estructurada se valida
            # en la misma transacción. No cambiar una sede o fuente contradictoria.
            c.execute("UPDATE events SET status='pending' WHERE id=?", (ident,))
        student.save_event(c, ident, item, org, doc, fields, from_channel=True)
    except Exception:
        c.execute('ROLLBACK TO channel_event')
        raise
    finally:c.execute('RELEASE channel_event')
    return ident


def change(c,org,target,row,state,doc,uid=None):
    rows = c.execute("""SELECT * FROM events WHERE organization_id=?
                         AND (status='active' OR (status='archived' AND state='cancelled'))""",(org,)).fetchall()
    rows = [r for r in rows if canonical(r['source_url'])==canonical(target)]
    if uid:
        rows = [r for r in rows if json.loads(r['payload']).get('sourceId')==uid]
    else:
        rows = [r for r in rows if title_key(r['name'])==title_key(row.get('name') or '')]
    if row.get('startDate'):
        matches=[]
        for r in rows:
            data=json.loads(r['payload'])
            dates=descubrir.channel_dates(row['startDate'],None,data.get('city'),r['timezone'])
            if dates and dates['start']==data.get('start') and same_time(r['start_at'],dates.get('startAt')):
                matches.append(r)
        rows=matches
    if len(rows)!=1:
        student.hold(c,'event',target,'change_without_match',row)
        return
    ident = rows[0]['id']
    if rows[0]['state']=='cancelled':return
    cancelled = state=='EventCancelled'
    student.proof(c,'event',ident,doc,'eventState',state,doc[1])
    t = student.now()
    c.execute("""UPDATE events SET state=?,
              start=CASE WHEN ? THEN json_extract(payload,'$.start') END,
              end=CASE WHEN ? THEN json_extract(payload,'$.end') END,
              checked=?,verified_at=?,updated_at=? WHERE id=?""",
              ('cancelled' if cancelled else 'postponed',cancelled,cancelled,t,t,t,ident))
    c.execute('DELETE FROM activity WHERE event_id=?',(ident,))


def chapter_matches(src, event):
    slug = src.get('slug')
    if not slug and src.get('url'):
        path = urlsplit(src['url']).path.strip('/')
        if '/' not in path:slug = path
    if slug and event.get('chapter_slug'):
        return slug == event['chapter_slug']
    return estilos.norm(event.get('chapter_title') or '') == estilos.norm(src['name'])


def conflicting_date(event,row):
    # Algunos capítulos aplazan en Bevy y conservan la fecha anterior en la
    # convocatoria. Solo contrastar fechas etiquetadas, nunca las de inscripción.
    description = conectores.clean(event.get('description')).lower()
    for match in re.finditer(r'\b(?:fecha(?: del evento)?|día)\s*:\s*(?:[a-záéíóú]+,?\s+)?'
                             r'(\d{1,2})(?: de |/| )(\w+)(?: de |/| )(20\d\d)\b', description):
        try:
            month = int(match[2]) if match[2].isdigit() else descubrir.MONTHS.index(match[2])+1
            day = date(int(match[3]),month,int(match[1]))
        except ValueError:continue
        if not row['start']<=str(day)<=row['end']:
            return match[0]


def gdg(c, src, url, node):
    raw = str(node.string or '')
    props = json.loads(raw)['props']['pageProps']
    event = props.get('eventData') or {}
    end = descubrir.iso_day(event.get('end_date_iso'))
    target = descubrir.public_url(event.get('url'),url)
    if not target or canonical(descubrir.gdg_url(target))!=canonical(descubrir.gdg_url(url)):return
    row = descubrir.gdg_event(str(node),url,allow_online=True)
    if not row:
        if event.get('status')=='Published' and not event.get('is_hidden'):
            student.hold(c,'event',url,'gdg_incomplete',{'title':event.get('title'),'end':end})
        return
    conflict = conflicting_date(event,row)
    if not conflict and row['end'] < descubrir.channel_day(row.get('timezone')):
        c.execute('CREATE TABLE IF NOT EXISTS gdg_past(url TEXT PRIMARY KEY, end TEXT NOT NULL)')
        c.execute('INSERT OR REPLACE INTO gdg_past VALUES(?,?)',(canonical(row['url']),row['end']))
        return
    own = chapter_matches(src,event)
    cohost = src.get('cohost') if canonical(src.get('url',url))==canonical(row['url']) else None
    if not own:
        partners = event.get('cohosts') or event.get('cohost_chapters') or []
        listed = any(chapter_matches(src,dict(chapter_slug=p.get('slug') or p.get('chapter_slug'),
                     chapter_title=p.get('title') or p.get('chapter_title'))) for p in partners if isinstance(p,dict))
        if not listed and not cohost:
            student.hold(c,'event',url,'chapter_mismatch',row)
            return
    if conflict:
        student.hold(c,'event',url,'gdg_date_conflict',dict(row,quote=conflict))
        c.execute("""UPDATE events SET status='quarantine',status_reason='gdg_date_conflict',checked=?
                     WHERE status='active' AND json_extract(payload,'$.sourceId')=?""",
                  (student.now(),row['sourceId']))
        return
    doc = (url,raw,'__NEXT_DATA__.props.pageProps.eventData')
    existing = c.execute("""SELECT id,organization_id FROM events WHERE status='active'
                         AND json_extract(payload,'$.sourceId')=?""",(row['sourceId'],)).fetchone()
    if existing and existing['organization_id']!=src['organization_id']:
        ident = existing['id']
        c.execute('INSERT OR IGNORE INTO event_organizations VALUES(?,?,?)',
                  (ident,src['organization_id'],'organizer' if own else 'coorganizer'))
        student.proof(c,'event',ident,doc,'organizationRoles',src['organization_id'],raw)
    else:
        ident = save(c,src,row,doc)
    if ident and not own and cohost:
        student.proof(c,'event',ident,cohost,'cohost',src['organization_id'],cohost[1])
    if ident:
        import revision
        for pending in c.execute(revision.OPEN+""" AND kind='event' AND source IN (?,?)
                    AND reason IN ('gdg_date_conflict','gdg_incomplete')""",(url,row['url'])).fetchall():
            revision.close(c,pending['ticket'],'recovered','sistema','Ficha GDG verificada',ident)


def batch(c,src,items):
    sessions = defaultdict(set)
    dates = defaultdict(set)
    accepted = []
    for item,doc in items:
        if not party(src,item,doc[0]):
            # Eventbrite y Meetup recomiendan actos ajenos en sus páginas. No son dudas.
            if PLATFORMS.get(estilos.host(doc[0]).removeprefix('www.')) in ('eventbrite','meetup'):continue
            student.hold(c,'event',item['url'],'organizer_mismatch',item)
            continue
        key = canonical(item['url']), title_key(item['name'])
        sessions[key].add((item.get('sourceId'),item.get('startAt') or item['start']))
        if item.get('sourceId'):
            dates[item['sourceId'],item.get('occurrence')].add((item.get('startAt') or item['start'],
                                                                item.get('endAt') or item['end']))
        accepted.append((item,doc,key))
    for item,doc,key in accepted:
        item.pop('_unresolved',None)
        interval = item.pop('_interval',None)
        if len(dates[item.get('sourceId'),item.get('occurrence')])>1:
            student.hold(c,'event',item['url'],'ambiguous_session',item)
            continue
        ident = save(c,src,item,doc,len(sessions[key]))
        if ident and interval:
            description,quote = interval
            for field in ('start','end'):
                student.proof(c,'event',ident,(doc[0],description,None),field,item[field],quote)


def linked_events(data):
    """Resolver referencias de organizador únicamente dentro del mismo grafo."""
    graph = data.get('@graph',[]) if isinstance(data,dict) else []
    names = {node['@id']:node['name'] for node in graph if isinstance(node,dict) and
             isinstance(node.get('@id'),str) and isinstance(node.get('name'),str) and
             'Organization' in str(node.get('@type'))}
    for row in descubrir.events(data):
        types=row.get('@type')
        if not any(str(t).endswith(('Event','EventSeries')) for t in (types if isinstance(types,list) else [types])):continue
        interval = None
        party = row.get('organizer')
        if isinstance(party,dict) and not party.get('name') and party.get('@id') in names:
            row = dict(row,organizer=dict(party,name=names[party['@id']]))
        state=str(row.get('eventStatus') or '').rsplit('/',1)[-1]
        if not row.get('startDate') and row.get('@type')=='EventSeries' and state not in ('EventCancelled','EventPostponed'):
            # Solo un intervalo completo en una frase propia de la convocatoria.
            text = conectores.clean(row.get('description'))
            ranges = re.findall(r'(?:^|[.!?]\s+)del \d{1,2} al \d{1,2} de [a-z]+ de 20\d\d(?=[.!?]|$)',text,re.I)
            if len(ranges)!=1:continue
            try:start,end = descubrir.dated(dict(description=ranges[0]))
            except ValueError:continue
            row = dict(row,startDate=str(start),endDate=str(end))
            interval = text,ranges[0].lstrip('.!? ')
        yield row,interval


def structured(c,src,doc):
    import comunidades_locales
    comunidades_locales.observe(c,doc)
    import redes
    redes.sessions(c,src,doc)
    url,text,soup = doc
    if estilos.host(url)==GDG and '/events/details/' in url:
        node = soup.find('script',id='__NEXT_DATA__')
        if node:return gdg(c,src,url,node)
    link = soup.select_one('link[rel~=canonical][href]')
    own = descubrir.public_url(link['href'],url) if link else None
    if not own or estilos.host(own)!=estilos.host(url):own=url
    items = []
    for node in soup.select('script[type="application/ld+json"]'):
        raw = str(node.string or '')
        try:rows = list(linked_events(json.loads(raw)))
        except ValueError:continue
        for index,(row,interval) in enumerate(rows):
            target = descubrir.public_url(row.get('url') or own,url)
            if not target:continue
            state = str(row.get('eventStatus','')).split('/')[-1]
            proof = (url,raw,f'JSON-LD Event[{index}]')
            uid = json_uid(row,own,target)
            if state in ('EventCancelled','EventPostponed'):
                if party(src,dict(descubrir.fields(row,target),url=target,_unresolved=bool(row.get('organizer'))),url):
                    change(c,src['organization_id'],target,row,state,proof,uid)
                continue
            if state=='EventRescheduled':row=dict(row,eventStatus='EventScheduled')
            item = panorama.session(row,target,dict(src,url=url,_capture=True))
            if not item:continue
            if row.get('organizer') and not item.get('organizer'):item['_unresolved']=True
            if interval:item['_interval']=interval
            if uid:item['sourceId']=uid
            items.append((item,proof))
    batch(c,src,items)


def linked(src, base, href, adapter='detail', priority=2):
    if not isinstance(href,str):return
    href = re.sub('^webcal:', 'https:', href, flags=re.I)
    url = descubrir.public_url(href,base)
    if not url:return
    host = estilos.host(url).removeprefix('www.')
    if RESTRICTED.search(host):return
    platform = PLATFORMS.get(host)
    if not platform and host!=estilos.host(base).removeprefix('www.') and adapter not in ('ical','feed'):return
    if urlsplit(url).path.lower().endswith('.ics'):adapter='ical'
    return dict(src,url=url.split('#')[0],kind=platform or src['kind'],adapter=adapter,
                priority=priority,depth=src.get('depth',0)+1)


def html_links(src,doc):
    from directorio import CALENDAR
    url,text,soup = doc
    host = estilos.host(url).removeprefix('www.')
    if host=='meetup.com' and not re.search('/events/[^/]+',urlsplit(url).path):
        group = urlsplit(url)._replace(query='',fragment='').geturl().rstrip('/').removesuffix('/events')
        yield linked(src,url,group+'/events/ical/','ical',0)
    if src.get('depth',0)>=3:return
    for node in soup.select('link[rel~=alternate][href], a[href]',limit=500):
        href = node['href'].strip()
        menu = node.name=='a' and node.find_parent(['nav','header','footer']) is not None
        agenda = node.name=='a' and CALENDAR.fullmatch(student.plain(node))
        if (not src.get('depth') and node.name=='a' and 'curso-' in href
                and (course:=re.fullmatch(r'Curso (20\d\d)/(20\d\d)',student.plain(node)))
                and int(course[1]) <= descubrir.today().year <= int(course[2]) == int(course[1])+1):
            yield linked(src,url,href,'detail',1)
        if menu and not agenda and not re.search(r'^webcal:|\.ics(?:[?#]|$)',href,re.I):continue
        if href.startswith('https://calendar.google.com/'):
            feed = parse_qs(urlsplit(href).query).get('cid',[''])[0]
            if feed.startswith('webcal://'):href=feed
        mime = node.get('type','').lower()
        if 'calendar' in mime or re.search(r'^webcal:|\.ics(?:[?#]|$)',href,re.I):
            yield linked(src,url,href,'ical',0)
        elif node.name=='link' and re.search('rss|atom',mime):
            yield linked(src,url,href,'feed',1)
        elif TRIBE in href:
            yield linked(src,url,href,'tribe',0)
        elif node.name=='a':
            link = linked(src,url,href)
            if not link:continue
            if estilos.host(link['url']).removeprefix('www.') in PLATFORMS:
                if host not in PLATFORMS or EVENT.search(href) or link['kind']=='luma':
                    yield link
            elif agenda or EVENT.search(href+' '+student.plain(node)):
                yield link
    if not src.get('depth') and host not in PLATFORMS:
        if soup.select_one('[href*="wp-"],[src*="wp-"],meta[content*="WordPress"],[class*="tribe-"]'):
            yield linked(src,url,TRIBE,'tribe',1)
        yield linked(src,url,'/sitemap.xml','sitemap',3)


def xml_links(src,url,raw):
    root = ElementTree.fromstring(raw)
    tag = root.tag.split('}')[-1]
    if tag in ('urlset','sitemapindex'):
        for loc in root.findall('./*/{*}loc')[:500]:
            href = (loc.text or '').strip()
            if tag=='sitemapindex':
                if src.get('depth',0)<3 and re.search('event|agenda|post|page',href,re.I):
                    yield linked(src,url,href,'sitemap')
            elif EVENT.search(href) or href.endswith('.ics'):
                yield linked(src,url,href)
    elif tag in ('feed','rss','RDF'):
        entries = root.findall('.//{*}item')+root.findall('.//{*}entry')
        for entry in entries[:12]:
            for node in entry.findall('{*}link'):
                if node.get('rel','alternate')=='alternate':
                    yield linked(src,url,node.get('href') or node.text)
                    break
    else:raise ValueError('Índice no reconocido')


def chapter(src,doc,past):
    """Los bloques Live y Completed se sirven con la página. No consultar /api/."""
    url,text,soup = doc
    if canonical(src['url'])!=canonical(url):raise ValueError('Capítulo redirigido')
    node = soup.find('script',id='__NEXT_DATA__')
    if not node:return
    raw = str(node.string or '')
    props = json.loads(raw)['props']['pageProps']
    if props.get('chapterSlug',src['slug'])!=src['slug']:raise ValueError('Capítulo distinto')
    for key,block in props.get('customBlockData',{}).get('prefetchedData',{}).items():
        if '/event_slim/for_chapter/' not in key:continue
        chapter_id = props.get('chapterData',{}).get('id')
        if chapter_id and f'/for_chapter/{chapter_id}/' not in key:continue
        for index,row in enumerate(block.get('data',{}).get('results',[])):
            target = descubrir.public_url(row.get('url'),url)
            if not target or estilos.host(target)!=GDG or '/events/details/' not in target:continue
            target = descubrir.gdg_url(target)
            if 'status=Completed' in key:
                past.add(canonical(target))
            elif 'status=Live' in key:
                detail = linked(src,url,target,priority=0)
                registration = row.get('cohost_registration_url') or ''
                if (registration.rstrip('/')==target.rstrip('/')+'/cohost-'+src['slug']
                        and props.get('chapterSlug')==src['slug'] and chapter_id):
                    selector = f'__NEXT_DATA__.props.pageProps.customBlockData.prefetchedData[{key}].data.results[{index}]'
                    detail['cohost'] = (url,raw,selector)
                yield detail


def gdg_links(chapters,past):
    if not chapters:return
    source = dict(url='https://'+GDG+'/',months=4)
    try:months = conectores.bevy_months(source,chapters)
    except ValueError:return
    for offset in [*range(1,len(months)),0]:
        for url,slug in reversed(months[offset]):
            if canonical(url) not in past:
                yield linked(chapters[slug],source['url'],url,priority=1 if offset else 3)


def parse(c,src,doc,past):
    import social
    url,raw,soup = doc
    adapter = src['adapter']
    if adapter=='social':
        yield from social.parse(c,src,raw)
        return
    if adapter in ('ical','tribe'):
        feed = dict(src, url=url, _raw=raw, _capture=True, _details=[], city=None, country='ES')
        rows = conectores.calendar(feed,url) if adapter=='ical' else conectores.tribe(feed)
        items = [(row,(url,raw,f'{adapter}[{n}] {row["name"]}')) for n,row in enumerate(rows) if row]
        batch(c,src,items)
        for href in feed['_details']:yield linked(src,url,href)
        if adapter=='tribe' and src.get('page',1)<min(json.loads(raw).get('total_pages',1),5):
            page = src.get('page',1)+1
            yield dict(src,page=page,url=url.split('?')[0]+f'?page={page}',depth=src['depth']+1)
    elif adapter in ('feed','rss','atom','sitemap'):
        yield from xml_links(src,url,raw)
    elif src.get('slug') and '/events/details/' not in url:
        yield from chapter(src,doc,past)
        # En páginas sin lista estructurada solo aceptar enlaces explícitos
        # al detalle. El sufijo cohost por sí solo no acredita al organizador.
        node = soup.find('script',id='__NEXT_DATA__')
        if not node or '/event_slim/for_chapter/' not in str(node.string):
            for a in soup.select('a[href*="/events/details/"]'):
                yield linked(src,url,descubrir.gdg_url(a['href']))
    else:
        structured(c,src,doc)
        if src['kind']=='website' and (src.get('own_domain') or 'curso-' in url or ' – ' in src['name']):
            import agenda_propia
            agenda_propia.read(c,src,doc)
        if estilos.host(url)==GDG:return
        if not src['depth'] and re.search(r'ganador|winner|premiad',raw,re.I):student.watch(c,src,doc)
        yield from social.profiles(c,src,doc)
        yield from html_links(src,doc)
        if src['kind']=='website' and src.get('university') and not src['depth']:
            import noticias
            noticias.student_index(c,src,doc)
    if src['kind'] in ('website','ical') and not src.get('slug'):
        import prosa
        yield from prosa.parse(c,src,doc)


def read(src):
    try:
        if src['adapter']=='social':
            import social
            return src['url'],list(social.feed(src['url'])),None
        options = {}
        if src.get('from_own'):
            import canales_propios
            options['allow'] = canales_propios.allowed
        if src['adapter'] not in ('ical','tribe','feed','rss','atom','sitemap'):
            return student.document(src['url'],**options)
        raw,url = estilos.fetch(src['url'],**options)
        return url,raw,None
    except Exception as exc:return exc


def fair(sources,limit,counts=None):
    """Alternar organizaciones y dominios antes de repetir una misma fuente."""
    pending = list(sources)
    orgs,domains = counts or (Counter(),Counter())
    if counts is None:
        # Con muchas webs, un dominio compartido como GDG se quedaría con una
        # sola plaza. Reservar hasta un cuarto del cupo de raíces estructuradas.
        agendas = [s for s in pending if s.get('depth')==0 and (s.get('slug') or s.get('adapter')=='ical')]
        for src in fair(agendas,limit//4,(orgs,domains)):
            pending.remove(src)
            limit -= 1
            yield src
    for _ in range(min(limit,len(pending))):
        def rank(s):
            a,b = orgs[s['organization_id']],domains[estilos.host(s['url'])]
            # Una convocatoria localizada no compite con índices por explorar.
            direct = s.get('priority',0)<=1 and s.get('adapter') not in SPECULATIVE
            # Las raíces vencidas rotan por turno, incluso si comparten dominio.
            due = (s.get('next_check_at') or '') if not s.get('depth') else ''
            return (due,not direct,a+b,s.get('last_read',''),s.get('priority',0))
        src = min(pending,key=rank)
        pending.remove(src)
        orgs[src['organization_id']] += 1
        domains[estilos.host(src['url'])] += 1
        yield src


def schedule(c,src,ok):
    t = datetime.fromisoformat(student.now())
    failures = 0 if ok else src['failures']+1
    hours = 12 if ok else min(7*24, 2**min(failures-1,8))
    c.execute("""UPDATE organization_channels SET failures=?,next_check_at=?,
                 last_ok=CASE WHEN ? THEN ? ELSE last_ok END WHERE id=?""",
              (failures,(t+timedelta(hours=hours)).isoformat(),ok,t.isoformat(),src['id']))


def visits(c):
    c.execute("""CREATE TABLE IF NOT EXISTS channel_visits(url TEXT,adapter TEXT,last_read TEXT NOT NULL,
        next_check_at TEXT NOT NULL,failures INTEGER NOT NULL DEFAULT 0,PRIMARY KEY(url,adapter))""")


def visited(c,src,ok,useful):
    """Recordar lo leído para que el cupo avance de un ciclo al siguiente."""
    key = canonical(src['url']),src['adapter']
    old = c.execute('SELECT failures FROM channel_visits WHERE url=? AND adapter=?',key).fetchone()
    failures = 0 if ok else (old[0] if old else 0)+1
    t = datetime.fromisoformat(student.now())
    if not ok:wait = timedelta(days=min(30,2**min(failures,5)))
    elif useful or src['adapter']=='social':wait = timedelta(hours=11)
    else:wait = timedelta(days=3)
    c.execute('INSERT OR REPLACE INTO channel_visits VALUES(?,?,?,?,?)',
              (*key,t.isoformat(),(t+wait).isoformat(),failures))


def remember(c,src):
    """Guardar solo la ruta y la prueba de coorganización, nunca datos de un perfil."""
    url = canonical(src['url'])
    data = {k:src[k] for k in ('url','adapter','kind','depth','priority','page','cohost','home') if k in src}
    c.execute("""INSERT OR IGNORE INTO channel_pending
        SELECT ?,?,?,?,? WHERE NOT EXISTS (SELECT 1 FROM channel_visits
        WHERE url=? AND adapter=? AND next_check_at>?)""",
        (src['organization_id'],url,src['id'],json.dumps(data),student.now(),url,src['adapter'],student.now()))


def crawl(c,sources,past,seen):
    groups = defaultdict(list)
    for src in sources:
        key = (canonical(src['url']),src['adapter'])
        seen.add((src['organization_id'],key[0]))
        groups[key].append(src)
    links = []
    for first,doc in turnos.read((v[0] for v in groups.values()),read):
        group = groups[canonical(first['url']),first['adapter']]
        useful = False
        for src in group:
            result = doc
            before = c.execute('SELECT count(*) FROM observations').fetchone()[0]
            children = []
            if not isinstance(doc,Exception):
                c.execute('SAVEPOINT one_channel')
                try:
                    children = list(parse(c,{k:v for k,v in src.items() if k!='added'},doc,past))
                    for child in children:
                        if not child or child['depth']>5:continue
                        key = canonical(child['url'])
                        if (child['organization_id'],key) in seen or key in past:continue
                        remember(c,child)
                        links.append(child)
                except turnos.Deferred:
                    c.execute('ROLLBACK TO one_channel')
                    raise
                except Exception as exc:
                    c.execute('ROLLBACK TO one_channel')
                    result = exc
                finally:c.execute('RELEASE one_channel')
            ok = not isinstance(result,Exception)
            useful |= bool(children) or c.execute('SELECT count(*) FROM observations').fetchone()[0]>before
            if not src['depth']:schedule(c,src,ok)
            elif src is group[-1]:visited(c,src,ok,useful)
            if src['depth'] and ok and not c.execute(
                    "SELECT 1 FROM events WHERE status='active' AND organization_id=? AND source_url=?",
                    (src['organization_id'],src['url'])).fetchone():
                c.execute('DELETE FROM channel_pending WHERE org=? AND url=?',
                          (src['organization_id'],canonical(src['url'])))
            if not src['depth'] and ok:
                turnos.observe(c,'canales',src['url'],student.now(),useful)
            student.monitored(c,src,result)
            c.commit()
    return links


def channels(c,config):
    import social
    owners=own_domains(c)
    rows = c.execute("""SELECT ch.*,o.name,m.name city,u.name university FROM organization_channels ch
       JOIN organizations o ON o.id=ch.organization_id LEFT JOIN municipalities m ON m.id=o.municipality_id
       LEFT JOIN universities u ON u.id=o.university_id
       WHERE o.status='active' AND coalesce(ch.adapter,'') NOT IN ('local_calendar','campus_portal') AND ch.enabled=1 AND ch.verified_at IS NOT NULL AND ch.kind NOT IN ('instagram','github','eventbrite')
       ORDER BY julianday(ch.next_check_at),ch.id""")
    sources = []
    # Fichas que mantiene su propia serie. El canal las respalda sin sustituir sus datos.
    manual = {e['id'] for e in config.get('events',[]) if 'id' in e}
    manual |= {i for e in config.get('events',[]) for ids in e.get('published',{}).values() for i in ids}
    known = {e['series'] for e in config.get('events',[]) if 'series' in e}
    manual |= {r[0] for r in c.execute('SELECT id,series_id FROM events') if r[1] in known}
    for r in rows:
        try:domain=estilos.host(r['url'])
        except ValueError:continue
        if RESTRICTED.search(domain):continue
        src = dict(r,manual=manual,depth=0,domain=domain,adapter=r['adapter'] or r['kind'])
        host=domain.removeprefix('www.')
        if owners.get(host)==r['organization_id']:src['own_domain']=host
        if r['adapter']=='own_website':src['from_own']=True
        if domain==GDG and '/events/details/' not in r['url']:
            src['slug'] = urlsplit(r['url']).path.strip('/')
        sources.append(src)
    enabled = {s['id']:s for s in sources}
    ready = {r[0] for r in c.execute('''SELECT id FROM organization_channels
             WHERE next_check_at IS NULL OR julianday(next_check_at)<=julianday(?)''',(student.now(),))}
    due = [s for s in sources if s['id'] in ready]
    budget = turnos.quota(len(sources),turnos.window('canales'),72)
    roots = list(turnos.alternate(due,turnos.campus))[:budget]
    chapters = {s['slug']:s for s in due if s.get('slug')}
    past = set()
    # Un enlace desde otra página de la organización no debe saltarse una
    # espera programada ni reactivar un canal deshabilitado.
    seen = {(r[0],canonical(r[1])) for r in c.execute('SELECT organization_id,url FROM organization_channels')}
    if chapters:
        c.execute('CREATE TABLE IF NOT EXISTS gdg_past(url TEXT PRIMARY KEY, end TEXT NOT NULL)')
        past.update(r[0] for r in c.execute('SELECT url FROM gdg_past'))
        past.update(canonical(r[0]) for r in c.execute("""SELECT source_url FROM events
                    WHERE source_url LIKE 'https://gdg.community.dev/%' AND state='past'
                    AND status='archived'"""))
    visits(c)
    history = {(r['url'],r['adapter']):r for r in c.execute('SELECT * FROM channel_visits')}
    # Conservar el vínculo con el canal que descubrió cada enlace. Una baja
    # invalida la pista. Nunca guardar la lista de mensajes de un perfil.
    c.execute("""CREATE TABLE IF NOT EXISTS channel_pending(
        org TEXT,url TEXT,root TEXT,data TEXT,added TEXT,PRIMARY KEY(org,url))""")
    links = []
    for org,url,root,data,added in c.execute('SELECT * FROM channel_pending ORDER BY added,org,url').fetchall():
        if root not in enabled or (org,url) in seen or url in past or RESTRICTED.search(estilos.host(url)):
            c.execute('DELETE FROM channel_pending WHERE org=? AND url=?',(org,url))
        else:
            links.append(dict(enabled[root],**json.loads(data),added=added))
    links.extend(crawl(c,roots,past,seen))
    for link in gdg_links(chapters,past):
        if link:
            remember(c,link)
            links.append(link)
    remaining = turnos.quota(len(sources),turnos.window('canales'),LIMIT)
    profiles = social.PROFILES_PER_CYCLE
    counts = Counter(),Counter()
    queue = {}
    while links or queue:
        for src in links:
            key = (src['organization_id'],canonical(src['url']))
            if key in seen or key[1] in past or src['depth']>5:continue
            last = history.get((key[1],src['adapter']))
            if last and last['next_check_at']>student.now():continue
            if last:src['last_read'] = last['last_read']
            if key in queue and src['priority']>=queue[key]['priority']:continue
            queue[key]=src
        c.commit()
        if not queue or not remaining:break
        # Los pendientes avanzan siempre, pero no pueden dejar sin turno una
        # convocatoria recién anunciada. Se reparten la tanda si hay de ambas.
        size = min(32,remaining)
        fresh = sum(not src.get('added') and src['priority']<=1 and src['adapter'] not in SPECULATIVE
                    for src in queue.values())
        reserve = size-min(fresh,size//2)
        selected = []
        pending = (src for src in queue.values() if src.get('added'))
        for src in turnos.alternate(pending,turnos.campus):
            selected.append(src)
            del queue[src['organization_id'],canonical(src['url'])]
            if len(selected)>=reserve:break
        selected.extend(fair([s for s in queue.values() if not s.get('added')] or queue.values(),size-len(selected),counts))
        batch = []
        for src in selected:
            queue.pop((src['organization_id'],canonical(src['url'])),None)
            if src['adapter']=='social':
                if not profiles:continue
                profiles -= 1
            batch.append(src)
        remaining -= len(batch)
        links = crawl(c,batch,past,seen)
    social.prefer_details(c)
    import actividad
    actividad.github(c)
