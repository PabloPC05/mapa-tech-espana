"""Publicación por comunidad responsable. La sede nunca acredita al organizador."""
import json,re
from pathlib import Path
from urllib.parse import urlsplit
from estilos import norm

GROUPS={norm(x) for x in (
    'NetMAD','Granada Jam','MultitecUA','ACADEVI','MálagaJam','HackAsturIAs','GPUL',
    'DotNetters Zaragoza','Hackers@UPC','OSIX Tech','Nerdearla','RootedCON',
    'Asociación Española de Drupal · Associação Drupal Portugal','Expresso','Exponential',
    'Captura a Bandeira','Barcelona Free Software','Madrid AI Builders','AI Engineers Barcelona',
    'AI Tinkerers - Valencia','womanTech Barcelona','Madrid Machine Learning Meetup')}
SITES={'bilbostack.com':'BilboStack','lechazoconf.com':'LechazoConf',
       'salmorejo.tech':'Salmorejo Tech','etsiidia.asociacioniacus.es':'Asociación IACUS',
       'alicantetechvibes.com':'Alicante Tech Vibes','hackvigo.com':'HackVigo',
       'rootedcon.com':'RootedCON','capturaabandeira.es':'Captura a Bandeira'}
CHANNELS={s['id']:s['url'] for s in json.loads(Path(__file__).with_name('conectores.json').read_text())
          if s['kind']=='ical' and urlsplit(s['url']).hostname in ('meetup.com','www.meetup.com')}
INSTITUTION=re.compile(r'\b(?:universi\w*|facultad|rectorado|ayuntamiento|concello|diputación|ministerio|usc|upm|urjc|uned|upc|ucm)\b',re.I)

EDITIONS=json.loads(Path(__file__).with_name('ediciones-comunitarias.json').read_text())
CNCF=json.loads(Path(__file__).with_name('sedes-cncf.json').read_text())

def evidence(event):
    org=str(event.get('organizer') or '').strip()
    sid=event.get('source_id')
    url=event.get('url','')
    try:domain=(urlsplit(url).hostname or '').removeprefix('www.')
    except ValueError:return
    if any(INSTITUTION.search(co) for co in event.get('coOrganizers',[]) if norm(co) not in GROUPS):return
    if norm(org) in GROUPS:return url
    if INSTITUTION.search(org):return
    if domain in SITES and (not org or norm(org)==norm(SITES[domain])):return url
    if sid and sid.startswith('cb-'):
        base='https://www.meetup.com/'+sid[3:]+'/'
        if event.get('communityCalendar')==base+'events/ical/' and url.lower().startswith(base+'events/'):return base
    if sid in CHANNELS:
        base=CHANNELS[sid].split('/events/')[0]+'/'
        if url.lower().startswith(base.lower()) or event.get('listingUrl')==CHANNELS[sid]:return base
    if sid=='wordpress-es' and re.match(r'^WordPress\s',org,re.I):return url
    if re.match(r'^(GDG|OWASP)\s',org) and domain in ('gdg.community.dev','meetup.com','owasp.org'):return url
    if org and org!='The Linux Foundation':return
    session=CNCF.get(event.get('id'))
    if session and session['start']==event.get('start') and domain=='dev.events':
        return session['source']
    return EDITIONS.get(url)

DIRECTORY='https://directory.communitybuilders.dev/data/communities.json'

def channels(entries):
    """Solo calendarios de grupos locales activos, con municipio y posición coherentes."""
    from geografia import CITY_KEYS,CITIES
    seen={url.lower() for url in CHANNELS.values()}
    for entry in entries:
        if entry.get('status')!='active' or entry.get('communityType') not in ('tech-meetup','hacklab','collaborative-group'):continue
        if len(entry.get('locations') or [])!=1:continue
        location=entry['locations'][0]
        city=CITY_KEYS.get(norm(location['name'].split(',')[0]))
        if not city or INSTITUTION.search(entry['name']):continue
        lon,lat=CITIES[city]
        try:
            geo=location['latLon']
            if not (abs(geo['lat']-lat)<.35 and abs(geo['lon']-lon)<.35):continue
        except (KeyError,TypeError):continue
        for link in [entry.get('communityUrl')]+[r.get('url') for r in entry.get('urls',[])]:
            match=re.fullmatch(r'https://(?:www\.)?meetup\.com/(?:es-ES/)?([a-zA-Z0-9_-]+)/?(?:\?.*)?',link or '')
            if not match:continue
            slug=match[1].lower()
            url=f'https://www.meetup.com/{slug}/events/ical/'
            if url not in seen:
                seen.add(url)
                yield dict(id='cb-'+slug,kind='ical',city=city,url=url,name=entry['name'])
            break

def scan(c,report,ingest,record_source,limit=28):
    from estilos import fetch
    from conectores import calendar
    from collections import Counter
    try:
        sources=list(channels(json.loads(fetch(DIRECTORY)[0])))
        if not sources:raise ValueError('Directorio vacío')
    except Exception as exc:
        report['alertas'].extend(record_source(c,'cb','directory',DIRECTORY,0,type(exc).__name__))
        return
    report['alertas'].extend(record_source(c,'cb','directory',DIRECTORY,len(sources)))
    c.execute('CREATE TABLE IF NOT EXISTS rotation(channel TEXT PRIMARY KEY,turn INTEGER)')
    turns=dict(c.execute('SELECT channel,turn FROM rotation'))
    turn=max(turns.values(),default=0)+1
    counts=Counter()
    def rank(src):
        counts[src['city']]+=1
        return turns.get(src['id'],0),counts[src['city']],src['city']
    batch=sorted(sources,key=rank)[:limit]
    report['directorio']=dict(grupos=len(sources),municipios=len({s['city'] for s in sources}),consultados=len(batch))
    for src in batch:
        rows=[];error=None
        try:
            for event in calendar(src):
                if not event or not event['url'].lower().startswith(src['url'].split('events/')[0]):continue
                event.setdefault('organizer',src['name'])
                event['communityCalendar']=src['url']
                rows.append(event)
            if src.get('_issues'):error='Parcial: fichas sin verificar'
        except Exception as exc:error=type(exc).__name__
        c.execute('INSERT OR REPLACE INTO rotation VALUES(?,?)',(src['id'],turn))
        ingest(c,report,src['id'],'ical',src['url'],rows,error)
