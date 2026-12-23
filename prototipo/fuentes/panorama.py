"""Calendarios abiertos, encuentros comunitarios y titulares con procedencia."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from zoneinfo import ZoneInfo
import json, re
from defusedxml import ElementTree

import descubrir as d
from estilos import fetch, host, norm
from conectores import clean, REMOTE_PLACE, CANCELLED
from geografia import _country, _COUNTRIES

CONFIG=Path(__file__).with_suffix('.json')
TECH=re.compile(r'\b(?:ctfs?|ia|ai|cloud|python|software|devops|aws|robotica|machine learning|big data|datos|llm|blockchain|linux|iot|cuantica|hacking|quantum)\b|artificial|ciberseguridad|cybersecurity|programaci[oó]n|inform[aá]tica|hackath|computaci[oó]n|robótica|inteligencia digital|emprendimiento tecnol',re.I)
ACTION=re.compile(r'convoca|concurso|plazo|inscri|becas?\b|premios?|acelerador|olimpiada|competici[oó]n|candidatur|call for',re.I)
CTF=re.compile(r'\bctfs?\b|capture the flag|captura (?:a bandeira|la bandera)',re.I)

def category(name):
    for expr,kind in [(CTF,'CTF'),(r'hackath|game ?jam','Hackathons'),(r'meetup|networking','Meetups'),
                      (r'charla|talk|seminar|ponencia','Charlas'),(r'curso|taller|workshop|bootcamp|school|formaci[oó]n','Talleres'),
                      (r'olimpiada|competici[oó]n|concurso|reto\b','Competiciones')]:
        if (expr.search(name) if expr is CTF else re.search(expr,name,re.I)):return kind
    return 'Conferencias'

def structured(html):
    for raw in re.findall(r'<script[^>]+ld\+json[^>]*>(.*?)</script>',html,re.I|re.S):
        try:yield from d.events(json.loads(raw))
        except (ValueError,TypeError):continue

def attendance(item):
    """Un canal español puede omitir la sede, pero no convierte un acto extranjero en local."""
    mode=str(item.get('eventAttendanceMode') or '').rsplit('/',1)[-1]
    places=item.get('location') or []
    virtual=physical=False
    for location in places if isinstance(places,list) else [places]:
        if isinstance(location,str):location={'address':location}
        if not isinstance(location,dict):continue
        address=location.get('address') or location
        if isinstance(address,str):address={'streetAddress':address}
        if not isinstance(address,dict):return False,None
        country=address.get('addressCountry') or location.get('addressCountry')
        if country and _country(country) not in _COUNTRIES:return False,None
        name=clean(location.get('name') or address.get('streetAddress'))
        if 'VirtualLocation' in str(location.get('@type')) or REMOTE_PLACE.fullmatch(name):
            virtual=True
        elif name or address.get('addressLocality'):
            physical=True
            if not country and not d.event_place({'location':location})[0] and (
                    address.get('addressLocality') or ',' in name):return False,None
    if mode=='MixedEventAttendanceMode' or (virtual and physical):return True,'hybrid'
    if mode=='OnlineEventAttendanceMode' or (virtual and not mode):return True,'online'
    return True,None


def session(item,url,source):
    title=clean(item.get('name'))
    if not title or len(title)>190 or CANCELLED.search(title):return
    if str(item.get('eventStatus') or 'EventScheduled').split('/')[-1]!='EventScheduled':return
    city,place=d.event_place(item)
    modality=None
    if source.get('_capture'):
        valid,modality=attendance(item)
        if not valid:return
        if modality=='online':city=None
        dates=d.channel_dates(item.get('startDate'),item.get('endDate'),city,item.get('timezone'))
        if not dates or dates['end']<d.channel_day(dates.get('timezone')):return
    else:
        if not city or re.search(r'\b(online|webinar|en línea)\b',title,re.I):return
        if 'OnlineEvent' in str(item.get('eventAttendanceMode')):return
        if not d.iso_day(item.get('startDate')):return
        start,end=d.dated(item)
        if end<d.today() or not 0<=(end-start).days<=30:return
        if source['kind']=='radar' and start.day==1 and end.day>=28 and end.month==start.month:return
        dates=dict(start=str(start),end=str(end))
    kind=category(title)
    record=dict(name=title,url=url,city=city,coords=d.coords(city,place) if city else None,
                origin=host(url).removeprefix('www.'),type=kind,listingUrl=source['url'])
    record.update(d.fields(item,url))
    record.update(dates)
    if modality:record['modality']=modality
    if not city:record.pop('place',None)
    if source['kind']=='luma':
        # El punto de una ubicación oculta es deliberadamente aproximado.
        venue=record.get('place',{})
        if city and not venue.get('address') and norm(str(venue.get('venue') or '')).startswith(norm(city)):
            record.pop('place',None)
        if venue.get('address')==venue.get('venue'):venue.pop('address',None)
        if not venue.get('address') and not venue.get('venue'):record.pop('place',None)
        record.setdefault('registration',dict(source=url,url=url))
        if source.get('curated') and kind=='Conferencias':record['type']='Meetups'
    return record

def rss_items(xml):
    root=ElementTree.fromstring(xml)
    if root.tag!='rss' or root.find('channel') is None:raise ValueError('RSS no reconocido')
    return root.findall('./channel/item')[:60]

def headlines(source,xml):
    for entry in rss_items(xml):
        title=clean(entry.findtext('title'))
        link=entry.findtext('guid') if source['id']=='rss-exponential' else entry.findtext('link')
        if not title or not link or not link.startswith('https://'):continue
        try:
            if host(link).removeprefix('www.')!=host(source['url']).removeprefix('www.'):continue
            stamp=parsedate_to_datetime(entry.findtext('pubDate') or '')
            if stamp.tzinfo is None:continue
        except (ValueError,TypeError,OverflowError):continue
        age=(d.today()-stamp.astimezone(ZoneInfo('Europe/Madrid')).date()).days
        if not 0<=age<=45:continue
        yield dict(title=title[:250],url=link,source=source['name'],published=stamp.astimezone(timezone.utc).isoformat(),
                   kind='Convocatoria' if ACTION.search(title) else 'Noticia')

def read(source):
    stats=dict(leidos=0,errores=0)
    records=[]
    try:
        html,_=fetch(source['url'])
        kind=source['kind']
        if kind=='press':
            stats['leidos']=len(rss_items(html))
            records=list(headlines(source,html))
        elif kind=='luma':
            if 'ItemList' not in html:raise ValueError('Calendario no reconocido')
            for item in structured(html):
                stats['leidos']+=1
                url=d.public_url(item.get('url'),source['url'])
                if not url or host(url)!='luma.com':continue
                if not source.get('curated') and not TECH.search(clean(item.get('name'))):continue
                record=session(item,url,source)
                if record:records.append(record)
        else:
            if kind=='radar':
                links=list(dict.fromkeys(urljoin(source['url'],p) for p in re.findall('href="(/evento/[a-zA-Z0-9_-]+)"',html)))[:100]
                if not links:raise ValueError('Índice no reconocido')
                stats['leidos']=len(links)
            else:raise ValueError('Tipo desconocido')
            for link in links:
                try:
                    page,url=fetch(link)
                    item=next(structured(page),None)
                    if not item:continue
                    record=session(item,url,source)
                    if not record:continue
                    if kind=='radar':
                        if re.search('contact center|gamesforum|casino|igaming',record['name'],re.I):continue
                        if re.search(r'\b20\d\d\b',record['name']) and record['start'][:4] not in record['name']:continue
                        record['listingUrl']=url
                        # Seleccionar únicamente enlaces de la convocatoria, nunca los del pie.
                        for href in re.findall(r'href="(https://[^"]+)"',page.split('<footer')[0]):
                            target=d.public_url(href,url)
                            if target and host(target) not in ('www.radartech.es','radartech.es','creativecommons.org','github.com'):
                                if host(target) in ('eventos.wiki','agenda-tech.h1756.es') and urlsplit(target).path=='/':continue
                                record['url']=target
                                record['origin']=host(target).removeprefix('www.')
                                break
                    records.append(record)
                except Exception as exc:
                    stats['errores']+=1
                    stats.setdefault('ultimoError',type(exc).__name__)
                    if stats['errores']>=3:break
        return records,stats,('Parcial: fichas inaccesibles' if stats['errores'] else None)
    except Exception as exc:
        stats['errores']+=1
        return records,stats,type(exc).__name__+': '+str(exc)[:80] if isinstance(exc,ValueError) else type(exc).__name__

def save_news(c,items):
    for item in items:
        c.execute('INSERT OR REPLACE INTO headlines VALUES(?,?,?)',(item['url'],item['published'],json.dumps(item,ensure_ascii=False)))

def latest(c,day):
    fresh=(date.fromisoformat(day)-timedelta(days=45)).isoformat()
    allowed={src['name'] for src in json.loads(CONFIG.read_text()) if src['kind']=='press'}
    result=[];seen=set();counts={}
    for row in c.execute('SELECT payload FROM headlines WHERE published>=? ORDER BY published DESC,url',(fresh,)):
        item=json.loads(row[0]);key=norm(item['title'])
        if item['source'] not in allowed or key in seen or counts.get(item['source'],0)>=6:continue
        counts[item['source']]=counts.get(item['source'],0)+1
        seen.add(key);result.append(item)
    return result

def refresh(c,report,ingest,record_source):
    sources=json.loads(CONFIG.read_text())
    report['panorama']={}
    with ThreadPoolExecutor(max_workers=5) as pool:
        for src,(items,stats,error) in zip(sources,pool.map(read,sources)):
            sid,kind,url=src['id'],src['kind'],src['url']
            stats['aceptados']=len(items)
            report['panorama'][sid]=stats
            if kind=='press':
                save_news(c,items)
                report['alertas'].extend(record_source(c,sid,kind,url,len(items),error))
            else:
                from comunidad import evidence
                items=[e for e in items if evidence(e)]
                stats["comunitarios"]=len(items)
                ingest(c,report,sid,kind,url,items,error)
