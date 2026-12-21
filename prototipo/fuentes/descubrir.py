"""Exploración acotada de índices, agendas, prensa y enlaces de organizadores."""
import datetime as dt
import json, re, os
from html import unescape
from html.parser import HTMLParser
from urllib.request import Request, urlopen
from urllib.parse import urljoin, quote, urldefrag
from estilos import ROOT, Page, norm, host, fetch, ThreadPoolExecutor

TODAY=dt.date.today()
CITIES=json.loads((ROOT/'fuentes/ciudades.json').read_text())
COMMUNITY_INDEXES = (
    'https://gdg.community.dev/gdg-madrid/', 'https://gdg.community.dev/gdg-barcelona/',
    'https://gdg.community.dev/gdg-valencia/', 'https://gdg.community.dev/gdg-zaragoza/',
    'https://gdg.community.dev/gdg-malaga/',
    'https://fablabbcn.org/calendar', 'https://espacioopen.com/actividades-fab-lab-bilbao/',
    'https://galicia.makerfaire.com/', 'https://ajuntament.barcelona.cat/ateneusdefabricacio/en',
    'https://ajuntament.barcelona.cat/institut-innovacio-tecnologia/ca/agenda-tic',
)
TOPIC=re.compile(r'hack(?:at[hóo]|athon|udc|vigo)|game ?jam|devops|tech\b|\bia\b|\bai\b|open.source|programaci[oó]n|software|developers?|python|cyber|javascript|inteligencia artificial|ciberseguridad|machine learning|kubernetes|automatizaci[oó]n|blockchain|cloud computing|data science|GDG|DevFest|Gemini|maker(?:space| faire)?|fab[ -]?lab|fabrica(?:ción|ció) digital|impressi[oó] 3d|impresi[oó]n 3d',re.I)
MONTHS='enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre'.split()
def iso_day(value):
    if not isinstance(value, str):
        return None
    try:
        return dt.date.fromisoformat(value[:10]).isoformat()
    except ValueError:
        return None

def public_url(value, source):
    if not isinstance(value, str) or not value.strip():
        return None
    url = urljoin(source, unescape(value.strip()))
    try:
        host(url)
    except ValueError:
        return None
    return url

def dated(data):
    if data.get('startDate'):
        return tuple(dt.date.fromisoformat(iso_day(value) or '') for value in
                     (data['startDate'], data.get('endDate') or data['startDate']))
    description = re.sub(r'<[^>]+>', ' ', unescape(data.get('description') or '')).lower()
    description = re.sub(r'(?:inscripci[oó]n|inscripciones|registro|preinscripciones)[^.\n]{0,80}?del \d{1,2} al \d{1,2} de [a-z]+ de 20\d\d', '',description)
    match = re.search(r'\bdel (\d{1,2}) al (\d{1,2}) de ([a-z]+) de (20\d\d)', description)
    if not match:
        raise ValueError('Sin fechas')
    a, b, month, year = match.groups()
    return tuple(dt.date(int(year), MONTHS.index(month) + 1, int(day)) for day in (a, b))

def registration(item, source):
    offers = item.get('offers')
    offers = offers if isinstance(offers, list) else [offers]
    dates = [(iso_day(x.get('validFrom') or x.get('availabilityStarts')), iso_day(x.get('validThrough') or x.get('availabilityEnds')))
             for x in offers if isinstance(x, dict)]
    opens = {a for a, _ in dates if a}
    closes = {b for _, b in dates if b}
    result = registration_text(item.get('description'),source)
    availability=[str(x.get('availability','')).split('/')[-1] for x in offers if isinstance(x,dict)]
    if availability and all(x in ('SoldOut','OutOfStock','Discontinued') for x in availability):
        result['status']='soldout'
    elif 'InStock' in availability:result['status']='open'
    if opens:
        result['opens'] = min(opens)
    if closes and dates and all(end for _, end in dates):
        result['closes'] = max(closes)
    for offer in offers:
        url = public_url(offer.get('url'), source) if isinstance(offer, dict) else None
        if url:
            result['url'] = url
            break
    actions = item.get('potentialAction')
    for action in actions if isinstance(actions, list) else [actions]:
        if not isinstance(action, dict) or not str(action.get('@type', '')).endswith('RegisterAction'):
            continue
        target = action.get('target')
        url = public_url(target.get('urlTemplate') if isinstance(target, dict) else target, source)
        for key, field in (('opens', 'startTime'), ('closes', 'endTime')):
            if (value := iso_day(action.get(field))):
                result[key] = value
        if url:
            result['url'] = url
    if result.get('opens') and result.get('closes') and result['opens'] > result['closes']:
        result.pop('closes')
    return {**result, 'source': source} if result else {}

def sponsor_data(item, source):
    orgs = item.get('sponsor')
    names, logos = [], {}
    for org in orgs if isinstance(orgs, list) else [orgs]:
        name = org.get('name') if isinstance(org, dict) else org
        if not isinstance(name, str) or not 1 < len(name.strip()) < 100:
            continue
        name = name.strip()
        names.append(name)
        logo = org.get('logo') if isinstance(org, dict) else None
        if isinstance(logo, dict):
            logo = logo.get('contentUrl') or logo.get('url')
        if (url := public_url(logo, source)):
            logos[name] = url
    return list(dict.fromkeys(names))[:80], logos

CITY_KEYS = {norm(city): city for city in CITIES}

def event_place(item):
    places = item.get('location')
    for place in places if isinstance(places, list) else [places]:
        if not isinstance(place, dict):
            continue
        address = place.get('address')
        if not isinstance(address, dict):
            continue
        country = address.get('addressCountry') or address.get('addressRegion')
        if isinstance(country, dict):
            country = country.get('identifier') or country.get('name')
        if norm(str(country or '')) not in ('es', 'esp', 'spain', 'espana'):
            continue
        city = CITY_KEYS.get(norm(str(address.get('addressLocality') or '')))
        if city:
            return city, place
    return None, {}

def events(data):
    if isinstance(data,list):
        for x in data:yield from events(x)
    elif isinstance(data,dict):
        if 'Event' in str(data.get('@type','')):yield data
        for key in ('@graph','itemListElement','item','mainEntity','subEvent'):
            if key in data:yield from events(data[key])

def registration_text(value, source):
    """Solo fechas completas con una etiqueta explícita de inscripción."""
    text=' '.join(re.sub('<[^>]+>', ' ',unescape(value or '')).lower().split())
    day=r'(\d{1,2}(?:/\d{1,2}/20\d\d| de [a-z]+ de 20\d\d)|20\d\d-\d\d-\d\d)\b'
    def read(raw):
        try:
            if '/' in raw:return dt.datetime.strptime(raw,'%d/%m/%Y').date().isoformat()
            if ' de ' in raw:
                d,m,y=raw.split(' de ')
                return dt.date(int(y),MONTHS.index(m)+1,int(d)).isoformat()
            return iso_day(raw)
        except ValueError:return None
    label=r'\b(?:inscripci[oó]n|inscripciones|registro)\b'
    compact=re.findall(label+r'\s*:?\s*del (\d{1,2}) al (\d{1,2})( de [a-z]+ de 20\d\d)\b',text)
    if len(compact)==1:
        start,end,suffix=compact[0]
        a,b=read(start+suffix),read(end+suffix)
        if a and b and a<=b:return dict(opens=a,closes=b,source=source)
    ranges=re.findall(label+r'\s*:?\s*(?:del?|desde el) '+day+r' (?:al|hasta el) '+day,text)
    if len(ranges)==1:
        a,b=map(read,ranges[0])
        if a and b and a<=b:return dict(opens=a,closes=b,source=source)
    result={}
    for key,prefix,after in [('opens','apertura|inicio','desde'),('closes','cierre|fin|fecha l[ií]mite','hasta')]:
        pattern='(?:(?:'+prefix+r') de (?:las? )?'+label+r'|'+label+' '+after+r')\s*:?\s*(?:el )?'+day
        matches=set(re.findall(pattern,text))
        if len(matches)==1 and (value:=read(matches.pop())):result[key]=value
    if result.get('opens','')>result.get('closes','9999'):return {}
    return dict(result,source=source) if result else {}

def specific_venue(value,city):
    return norm(value) not in {norm(city)+suffix for suffix in ('','spain','espana','es')}

def fields(item,source):
    """Contrato compartido por los índices, las webs de eventos y el seguimiento."""
    data={}
    if info:=registration(item,source):data['registration']=info
    names,logos=sponsor_data(item,source)
    if names:data.update(sponsors=names,sponsorLogos=logos,sponsorSource=source)
    city,location=event_place(item)
    if city:
        address=location['address']
        place={}
        for key,value in [('venue',location.get('name')),('address',address.get('streetAddress')),
                          ('postalCode',address.get('postalCode'))]:
            if isinstance(value,str) and value.strip() and specific_venue(value,city):
                place[key]=value.strip()[:250]
        try:
            geo=location['geo']
            x,y=float(geo['longitude']),float(geo['latitude'])
            if abs(x-CITIES[city][0])<.3 and abs(y-CITIES[city][1])<.3:place['point']=[x,y]
        except (ValueError,TypeError,KeyError):pass
        if place:data['place']=dict(place,source=source)
    for key in ('organizer','performer'):
        party=item.get(key)
        if isinstance(party,list):party=next(iter(party),None)
        if isinstance(party,dict):party=party.get('name')
        if isinstance(party,str) and party.strip():data[key]=party.strip()[:150]
    for key,tag in [('startAt','startDate'),('endAt','endDate')]:
        value=item.get(tag)
        if isinstance(value,str) and re.fullmatch(r'20\d\d-\d\d-\d\dT\d\d:\d\d(?::\d\d(?:\.\d+)?)?(?:Z|[+-]\d\d:\d\d)?',value):
            data[key]=value
    if data:data['detailSource']=source
    return data

def combine(old,new):
    result={**old,**new}
    for key in ('registration','place','sponsorLogos'):
        if not new.get(key):continue
        prior=old.get(key,{})
        if key=='place' and old.get('city') and not specific_venue(new[key].get('venue',''),old['city']):
            part=dict(new[key])
            part.pop('venue',None)
            if set(part)<= {'source'}:
                if prior:result[key]=prior
                else:result.pop(key,None)
                continue
        if key=='place' and any(new[key].get(k) and prior.get(k) and norm(new[key][k])!=norm(prior[k])
                                for k in ('venue','address')):
            prior={}
        part={**prior,**new[key]}
        if key=='registration':
            for field in ('opens','closes'):
                if new[key].get(field):part.pop(field+'Label',None)
            if part.get('opens','')>part.get('closes','9999'):
                part.pop('closes' if 'opens' in new[key] else 'opens',None)
        result[key]=part
    return result

def parse(item,url):
    name = item['name'].strip()
    if host(url).removeprefix('www.') == 'barcelonahackathon.com' and norm(name) == 'barcelonahackathon':
        name = 'Barcelona Hackathon'
    if not name or len(name)>160 or not TOPIC.search(name+' '+item.get('description','')[:160]):return
    if 'OnlineEventAttendanceMode' in str(item.get('eventAttendanceMode', '')) or str(
            item.get('eventStatus') or 'EventScheduled').rsplit('/', 1)[-1] not in ('EventScheduled', 'EventRescheduled'):
        return
    city, place = event_place(item)
    if not city:
        return
    try:
        a,b=dated(item)
        if not a<=b or b<TODAY or (b-a).days>30:return
    except ValueError:
        if item.get('startDate') or not re.search(r'hackat[hóo]|hackathon',name,re.I):return
        if not re.search(r'por (confirmar|anunciar)|pr[oó]ximamente|coming soon|to be announced|\bTBA\b',item.get('description',''),re.I):return
        a=b=None
    target=urljoin(url,item.get('url') or url)
    if host(target).removeprefix('www.')!=host(url).removeprefix('www.'):return
    kind='Meetups' if host(target) == 'gdg.community.dev' and 'devfest' not in name.lower() else 'Conferencias'
    for token,label in [('game jam','Hackathons'),('gamejam','Hackathons'),('hack','Hackathons'),('meetup','Meetups'),('taller','Talleres'),('workshop','Talleres'),('charla','Charlas'),('talk','Charlas')]:
        if token in name.lower():kind=label;break
    record=dict(name=name,type=kind,start=str(a) if a else None,end=str(b) if b else None,city=city,coords=CITIES[city],url=target,origin=host(target).removeprefix('www.'))
    if a is None:record['expected']='Fecha por confirmar'
    record.update(fields(item,url))
    return record

class Links(HTMLParser):
    def __init__(self, text):
        super().__init__(convert_charrefs=True)
        self.links = []
        self.anchor = None
        self.feed(text)
    def handle_starttag(self, tag, attrs):
        if tag == 'a':
            self.anchor = [dict(attrs).get('href'), '']
    def handle_data(self, data):
        if self.anchor is not None:
            self.anchor[1] += data
    def handle_endtag(self, tag):
        if tag == 'a' and self.anchor is not None:
            self.links.append(self.anchor)
            self.anchor = None

def gdg_event(html, source):
    """Los capítulos publican el evento y sus entradas en dos bloques JSON independientes."""
    if host(source)!='gdg.community.dev' or '/events/details/' not in source:return
    match=re.search(r'<script[^>]+id=["\']__NEXT_DATA__["\'][^>]*>(.*?)</script>',html,re.S)
    if not match:return
    props=json.loads(match[1])['props']['pageProps']
    event=props.get('eventData') or {}
    url=public_url(event.get('url'),source)
    if not url or url.rstrip('/')!=source.rstrip('/'):return
    if event.get('is_hidden') or event.get('is_virtual_event') or event.get('status')!='Published':return
    city=CITY_KEYS.get(norm(event.get('venue_city') or ''))
    if not city or 'https://gdg.community.dev/'+event.get('chapter_slug','')+'/' not in COMMUNITY_INDEXES:return
    start,end=iso_day(event.get('start_date_iso')),iso_day(event.get('end_date_iso'))
    if not start or not end or end<start:return
    venue={}
    if not event.get('hide_location'):
        for field,key in [('venue','venue_name'),('address','venue_address'),('postalCode','venue_zip_code')]:
            if event.get(key):venue[field]=str(event[key]).strip()
    title=event['title']
    kind='Meetups'
    for word,label in [('hackathon','Hackathons'),('devfest','Conferencias'),('workshop','Talleres'),('taller','Talleres')]:
        if word in title.lower():kind=label;break
    record=dict(name=event['chapter_title']+' · '+title,organizer=event['chapter_title'],city=city,coords=CITIES[city],
                start=start,end=end,startAt=event['start_date_iso'],endAt=event['end_date_iso'],
                type=kind,origin=host(url),url=url,sourceId='gdg-'+str(event['id']))
    if venue:record['place']=dict(venue,source=url)
    tickets=re.search(r'Globals\.eventInfo\.tickets\s*=\s*',html)
    if tickets:
        rows=json.JSONDecoder().raw_decode(html[tickets.end():])[0] or []
        offers=[]
        for t in rows:
            if not t.get('visible') or t.get('event')!=event['id']:continue
            offer={'url':url,'validFrom':t.get('sale_start_date'),'validThrough':t.get('sale_end_date')}
            if t.get('is_for_sale') and t.get('available',0)>0:offer['availability']='InStock'
            offers.append(offer)
        if offers:record['registration']=registration({'offers':offers},url)
    if event.get('registration_required') and 'registration' not in record:
        record['registration']=dict(url=public_url(event.get('custom_tickets_url'),url) or url,source=url)
    for key,block in props.get('customBlockData',{}).get('prefetchedData',{}).items():
        if '/event_sponsor/' not in key:continue
        for row in block.get('data',{}).get('results',[]):
            if not row.get('visible') or row.get('event')!=event['id'] or not row.get('company'):continue
            role=str(row.get('sponsor_type') or '')
            field='collaborators' if 'partner' in role else 'sponsors' if 'sponsor' in role else None
            if not field:continue
            name=row['company']
            record.setdefault(field,[]).append(name)
            record['sponsorSource']=url
            if logo:=public_url((row.get('logo') or {}).get('url'),url):
                record.setdefault('sponsorLogos',{})[name]=logo
    return record

def scan(url):
    html, source = fetch(url)
    found = []
    if event:=gdg_event(html,source):
        if event["end"]>=str(TODAY):found.append(event)
        return found,[]
    for raw in re.findall(r'<script[^>]*ld\+json[^>]*>(.*?)</script>', html, re.S | re.I):
        try:
            items = list(events(json.loads(raw)))
        except (ValueError, TypeError):
            continue
        for item in items:
            try:
                result = parse(item, source)
            except (ValueError, TypeError, KeyError, AttributeError):
                continue
            if result:
                found.append(result)
    links = {}
    for path, text in Links(html).links:
        if not path or path.startswith('#') or re.search(
            r'signin|login|signup|logout|register|account|unsubscribe|/share|/privacy|/terms', path, re.I):
            continue
        if 'eventbrite.' in host(source) and '/e/' not in path:
            continue
        terms = path.split('?')[0] + ' ' + text
        gdg_link = host(source) == 'gdg.community.dev' and '/events/details/' in path
        maker_event = host(source) == 'ajuntament.barcelona.cat' and ('/agenda-tic/' in path or '/agenda/' in path)
        if not (gdg_link or maker_event or TOPIC.search(terms)):
            continue
        link = public_url(path, source)
        if not link:
            continue
        link, _ = urldefrag(link)
        if host(link).removeprefix('www.') in ('linkedin.com','facebook.com','x.com','twitter.com','instagram.com'):
            continue
        if link.rstrip('/') != source.rstrip('/'):
            links[link] = gdg_link or maker_event or bool(re.search(r'hack(?:at[hóo]|athon|udc|vigo)', terms, re.I))
    return found, sorted(links, key=lambda link: not links[link])[:8]

def search(url):
    payload=json.loads(fetch(url)[0])
    if isinstance(payload,list):return [p['url'] for p in payload[:4]]
    return [p['url'] for p in payload.get('hits',[]) if p.get('url')][:3]

def brave():
    key=os.environ.get('BRAVE_SEARCH_API_KEY')
    if not key:return []
    results=[]
    for topic in ['hackathon universidad','meetup programación','conferencia software','taller inteligencia artificial']:
        q=f'{topic} España {TODAY.year} OR {TODAY.year+1} -site:dev.events'
        req=Request('https://api.search.brave.com/res/v1/web/search?country=ES&search_lang=es&count=6&q='+quote(q),headers={'X-Subscription-Token':key})
        with urlopen(req,timeout=12) as res:
            results.extend(i['url'] for i in json.load(res).get('web',{}).get('results',[]))
    return results

def run():
    report={'fecha':str(TODAY),'pendientes':[],'errores':[],'publicables':[]}
    seeds=['https://hackudc.com/','https://www.barcelonahackathon.com/es/','https://www.devbcn.com/','https://www.uvigo.gal/','https://www.microsiervos.com/','https://www.agenciasinc.es/',
           'https://hackasturias.com/', 'https://hackupc.com/', 'https://hackvigo.com/',
           'https://etsiidia.asociacioniacus.es/programa/', 'https://alicantetechvibes.com/',
           'https://talentarena.tech/', 'https://hackathonhub.eu/']
    seeds[:0]=COMMUNITY_INDEXES
    seeds.extend(['https://www.acadevi.es/global-game-jam/','https://mlh.io/seasons/2027/events',
                  'https://www.caixabankdualiza.es/','https://hackathons.es/','https://www.hackathon.com/country/spain'])
    seeds.extend('https://www.eventbrite.es/d/spain--'+city+'/science-and-tech--events/' for city in ['madrid','barcelona','valencia','bilbao','malaga','sevilla','alicante','vigo','zaragoza','granada','las-palmas-de-gran-canaria'])
    queries=['https://www.noticiasvigo.es/wp-json/wp/v2/search?search='+t for t in ['hackathon','programacion','ciberseguridad']]
    queries+=['https://hn.algolia.com/api/v1/search_by_date?tags=story&query='+quote(t) for t in ['hackathon Spain','conference Barcelona','meetup Madrid']]
    def attempt(fn,url,default):
        try:return fn(url)
        except Exception as exc:
            report['errores'].append([url,type(exc).__name__])
            return default
    seeds+=attempt(lambda _:brave(),'Brave Search',[])
    report['brave']=bool(os.environ.get('BRAVE_SEARCH_API_KEY'))
    visited=set()
    with ThreadPoolExecutor(5) as pool:
        for urls in pool.map(lambda u:attempt(search,u,[]),queries):seeds.extend(urls)
        for limit in [68,50,24]:
            urls=list(dict.fromkeys(u for u in seeds if u not in visited and u.startswith('https://')))[:limit]
            visited.update(urls)
            seeds=[]
            groups=[]
            for u,(matches,links) in zip(urls,pool.map(lambda u:attempt(scan,u,([],[])),urls)):
                if not matches:report['pendientes'].append(u)
                report['publicables'].extend(matches)
                groups.append(links)
            # Turnos por dominio para que un directorio con muchos enlaces no agote la ronda.
            seeds=[group[i] for i in range(8) for group in groups if i<len(group)]
    report['exploradas']=len(visited)
    if visited and len(report['errores'])>=len(visited) and not report['publicables']:raise RuntimeError('No se pudo completar el rastreo')
    report['consultas']=queries
    path=ROOT/'fuentes/informe.json'
    path.write_text(json.dumps(report,indent=2,ensure_ascii=False))
    print(len(visited),'páginas candidatas,',len(report['publicables']),'registros antes de deduplicar')
    return report['publicables']

if __name__=='__main__':run()
