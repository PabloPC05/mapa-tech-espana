"""Exploración acotada de índices, agendas, prensa y enlaces de organizadores."""
import datetime as dt
import json, re, os
from html import unescape
from html.parser import HTMLParser
from urllib.request import Request, urlopen
from urllib.parse import urljoin, quote, urldefrag
from estilos import ROOT, Page, norm, host, fetch, ThreadPoolExecutor

from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from geografia import CITIES, CITY_KEYS, event_place, coords, _country, _COUNTRIES, _POSTAL
from publicacion import atomic

def today():
    return dt.datetime.now(ZoneInfo('Europe/Madrid')).date()

COMMUNITY_INDEXES = (
    'https://fablabbcn.org/calendar', 'https://espacioopen.com/actividades-fab-lab-bilbao/',
    'https://galicia.makerfaire.com/', 'https://ajuntament.barcelona.cat/ateneusdefabricacio/en',
    'https://ajuntament.barcelona.cat/institut-innovacio-tecnologia/ca/agenda-tic',
)
COMPUTING = (
    r'\b(?:rust|linux|rob[oó]tica|reactjs|angularjs|vuejs|typescript|java|golang|php|kotlin|swift|'
    r'android|docker|llms?|deep learning|big data|arduino|raspberry(?: pi)?|wordpress|drupal|c[oó]digo abierto|'
    r'computaci[oó]n cu[aá]ntica|quantum comput(?:ing|ers?)|supercomputaci[oó]n|supercomputing|rediris|'
    r'hpc|programaci[oó]n|software|python|javascript|inteligencia artificial|ciberseguridad|machine learning|'
    r'kubernetes|cloud computing|data science|devops|hackath[oó]n|hackat[oó]n|open.source|'
    r'agentes? (?:de |con )?(?:ia|ai|inteligencia artificial)|ai agents?)\b|\bc\+\+(?!\w)'
)
COMPUTING_TITLE = re.compile(COMPUTING, re.I)
COMPUTING_HOSTS = {'agenda.ciemat.es','indico.ifca.es','indico.cells.es','indico.ific.uv.es','indico.uniovi.es'} | {
    host(feed['url']) for feed in json.loads((ROOT/'fuentes/instituciones.json').read_text(encoding='utf-8'))
    if feed.get('computing_only')
}
TOPIC = re.compile(
    COMPUTING + r'|\b(?:go|react|angular|vue|agentes?|electr[oó]nica|ia|ai)\b|\bctfs?\b|capture the flag|captura (?:a bandeira|la bandera)|olimpiada inform[aá]tica|hack(?:at[hóo]|athon|udc|vigo)|game ?jam|tech\b|'
    r'developers?|cyber|\.net\b|dotnet|automatizaci[oó]n|blockchain|GDG|DevFest|Gemini|maker(?:space| faire)?|'
    r'fab[ -]?lab|fabrica(?:ción|ció) digital|impressi[oó] 3d|impresi[oó]n 3d', re.I)
MONTHS='enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre'.split()
def iso_day(value):
    if not isinstance(value, str):
        return None
    try:
        return dt.date.fromisoformat(value[:10]).isoformat()
    except ValueError:
        return None


def channel_day(zone):
    """Conservar el reloj del rastreo y aplicar el cambio de día de la sede."""
    day = today()
    if not zone or zone=='Europe/Madrid':return str(day)
    now = dt.datetime.now(ZoneInfo('Europe/Madrid'))
    return str(day + (now.astimezone(ZoneInfo(zone)).date()-now.date()))


def channel_dates(first, last, city, timezone=None):
    """Separar días civiles e instantes. Sin sede ni zona, mostrar UTC en hora peninsular."""
    try:declared = ZoneInfo(timezone) if timezone else None
    except (ValueError,TypeError,ZoneInfoNotFoundError):return
    zone = declared
    if city:
        zone = ZoneInfo('Atlantic/Canary' if 27 <= CITIES[city][1] < 30 else 'Europe/Madrid')
    display = zone or ZoneInfo('Europe/Madrid')
    dates = {}
    if zone:dates['timezone'] = zone.key
    moments = []
    for key,value in [('start',first),('end',last)]:
        if key=='end' and not value:
            dates['end'] = dates['start']
            break
        if not isinstance(value,str):return
        try:
            if re.fullmatch(r'20\d\d-\d\d-\d\d',value):
                dates[key] = dt.date.fromisoformat(value).isoformat()
                continue
            if not re.fullmatch(r'20\d\d-\d\d-\d\d[T ]\d\d:\d\d(?::\d\d(?:\.\d+)?)?(?:Z|[+-]\d\d:?\d\d)?',value):return
            value = re.sub(r'([+-]\d\d)(\d\d)$',r'\1:\2',value)
            stamp = dt.datetime.fromisoformat(value.replace('Z','+00:00'))
            if not stamp.tzinfo and declared:
                # Sin desfase no se puede elegir entre las dos horas del cambio de otoño.
                local = stamp.replace(tzinfo=declared)
                if local.utcoffset()!=local.replace(fold=1).utcoffset():return
                stamp = local
            if stamp.tzinfo:
                dates[key+'At'] = stamp.astimezone(dt.timezone.utc).isoformat()
                stamp = stamp.astimezone(display)
            else:
                # Una hora flotante no acredita un desplazamiento UTC.
                dates[key+'At'] = value.replace(' ','T')
            dates[key] = stamp.date().isoformat()
            moments.append(stamp)
        except (ValueError,OverflowError):return
    if dates['end'] < dates['start']:return
    if len(moments)==2:
        a,b = moments
        if bool(a.tzinfo)!=bool(b.tzinfo):return
        if (b.timestamp()<a.timestamp() if a.tzinfo else b<a):return
    return dates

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
        first=dt.date.fromisoformat(iso_day(data['startDate']) or '')
        end=iso_day(data.get('endDate'))
        return first, dt.date.fromisoformat(end) if end else first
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
        address=location.get('address') or {}
        if not isinstance(address,dict):address={'streetAddress':str(address)}
        place={}
        for key,value in [('venue',location.get('name')),('address',address.get('streetAddress')),
                          ('postalCode',address.get('postalCode'))]:
            if isinstance(value,str) and value.strip() and specific_venue(value,city):
                place[key]=value.strip()[:250]
        try:
            geo=location['geo']
            x,y=float(geo['longitude']),float(geo['latitude'])
            point=coords(city,location)
            if point and abs(x-point[0])<.3 and abs(y-point[1])<.3:place['point']=[x,y]
        except (ValueError,TypeError,KeyError):pass
        if place:data['place']=dict(place,source=source)
    for key in ('organizer','performer'):
        party=item.get(key)
        if isinstance(party,list):
            if key=='organizer' and len(party)>1:
                data['coOrganizers']=[str(v.get('name','') if isinstance(v,dict) else v)[:150] for v in party]
            party=next(iter(party),None)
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

def directory(url):
    domain=host(url).removeprefix('www.')
    return domain in {'mlh.io','hackathons.es','hackathon.com','hackathonhub.eu','globalgamejam.org',
                      'eventbrite.es','eventbrite.com','dev.events','uvigo.gal','upc.edu','usc.gal',
                      'ajuntament.barcelona.cat','gdg.community.dev','lu.ma','luma.com'} or domain.endswith('.edu')

# En directorios generalistas una sigla de IA no acredita contenido técnico.
TECH_CONTEXT=re.compile(r'\b(?:sdlc|mlops|llm[s]?|rag|apis?|agents?|agentes?|ingenier[ií]a|engineering|coding|c[oó]digo|modelos?|models?|datos|data|automatizaci[oó]n|rob[oó]tica|hackathon|desarrollo|infraestructura|tensorflow|pytorch|redes neuronales|sistemas?|computing|cloud|algoritmos?)\b',re.I)
AI_SHORT=re.compile(r'\b(?:ai|ia)\b',re.I)

def relevant(name,description):
    # Evitar que verbos comunes en el texto de una ficha activen la temática.
    excerpt = re.sub(r'\b(?:go|react|agentes?)\b', '', str(description or '')[:320], flags=re.I)
    text=name+' '+excerpt
    if re.search(r'\bnetworking\b',name,re.I) and not (TOPIC.search(name) or TECH_CONTEXT.search(name)):return False
    if not TOPIC.search(text):return False
    if not AI_SHORT.search(text):return True
    return bool(TOPIC.search(AI_SHORT.sub('',text)) or TECH_CONTEXT.search(text))

def parse(item,url,*,allow_external=False):
    name = item['name'].strip()
    if host(url) in COMPUTING_HOSTS and not COMPUTING_TITLE.search(name):return
    if host(url).removeprefix('www.') == 'barcelonahackathon.com' and norm(name) == 'barcelonahackathon':
        name = 'Barcelona Hackathon'
    if not name or len(name)>160 or not relevant(name,item.get('description')):return
    if 'OnlineEventAttendanceMode' in str(item.get('eventAttendanceMode', '')) or str(
            item.get('eventStatus') or 'EventScheduled').rsplit('/', 1)[-1] not in ('EventScheduled', 'EventRescheduled'):
        return
    city, place = event_place(item)
    if not city:
        return
    try:
        a,b=dated(item)
        if not a<=b or b<today() or (b-a).days>30:return
    except ValueError:
        if item.get('startDate') or not re.search(r'hackat[hóo]|hackathon',name,re.I):return
        if not re.search(r'por (confirmar|anunciar)|pr[oó]ximamente|coming soon|to be announced|\bTBA\b',str(item.get('description') or ''),re.I):return
        a=b=None
    target=public_url(item.get('url') or url,url)
    if not target:return
    if not allow_external and host(target).removeprefix('www.')!=host(url).removeprefix('www.') and not directory(url):return
    kind='Meetups' if host(target) == 'gdg.community.dev' and 'devfest' not in name.lower() else 'Conferencias'
    for token,label in [('game jam','Hackathons'),('gamejam','Hackathons'),('hack','Hackathons'),('meetup','Meetups'),('taller','Talleres'),('workshop','Talleres'),('charla','Charlas'),('talk','Charlas')]:
        if token in name.lower():kind=label;break
    if re.search(r'\bctfs?\b|capture the flag|captura (?:a bandeira|la bandera)',name,re.I):kind='CTF'
    elif re.search('olimpiada|competici[oó]n',name,re.I):kind='Competiciones'
    record=dict(name=name,type=kind,start=str(a) if a else None,end=str(b) if b else None,city=city,coords=coords(city,place),url=target,origin=host(target).removeprefix('www.'))
    if a is None:record['expected']='Fecha por confirmar'
    record.update(fields(item,url))
    record['listingUrl']=url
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

def gdg_url(url):
    """El sufijo de registro de un coorganizador no identifica otra sesión."""
    return re.sub(r'/cohost-[\w-]+/?$', '/', urldefrag(url)[0].split('?')[0])


def gdg_event(html, source, *, allow_online=False):
    try:return _bevy(html,source,allow_online)
    except (ValueError,TypeError,KeyError,AttributeError,IndexError):return None

def _bevy(html, source, allow_online=False):
    """Los capítulos publican el evento y sus entradas en dos bloques JSON independientes."""
    if host(source)!='gdg.community.dev' or '/events/details/' not in source:return
    match=re.search(r'<script[^>]+id=["\']__NEXT_DATA__["\'][^>]*>(.*?)</script>',html,re.S)
    if not match:return
    props=json.loads(match[1])['props']['pageProps']
    event=props.get('eventData') or {}
    url=public_url(event.get('url'),source)
    if not url or gdg_url(url).rstrip('/')!=gdg_url(source).rstrip('/'):return
    url=gdg_url(url)
    # Bevy también activa is_virtual_event para inscripciones externas
    # presenciales. audience_type describe la asistencia de esta edición.
    audience=event.get('audience_type')
    online=audience=='VIRTUAL' or (not audience and event.get('is_virtual_event') is True)
    if event.get('is_hidden') or event.get('status')!='Published' or (online and not allow_online):return
    address=dict(addressLocality=event.get('venue_city'),
                 addressCountry=event.get('venue_country_code') or event.get('venue_country') or 'ES')
    if _country(address['addressCountry']) not in _COUNTRIES:return
    if not event.get('hide_location'):
        address.update(streetAddress=event.get('venue_address'),postalCode=event.get('venue_zip_code'))
    city,location=event_place({'location':{'address':address}})
    # venue_city puede ser un barrio o la capital (Guadalupe, Barcelona).
    # Solo usar el código de la sede si designa un municipio único.
    postal=_POSTAL.get(str(address.get('postalCode') or ''))
    if postal and city not in postal:
        city=next(iter(postal)) if len(postal)==1 else None
    if online or event.get('hide_location'):city=None
    if not city and not allow_online:return
    dates=channel_dates(event.get('start_date_iso'),event.get('end_date_iso'),city,event.get('event_timezone'))
    if not dates:return
    venue={}
    if city:
        for field,key in [('venue','venue_name'),('address','venue_address'),('postalCode','venue_zip_code')]:
            if event.get(key):venue[field]=str(event[key]).strip()
    title=unescape(event['title']).strip()
    kind='Meetups'
    for word,label in [('hackathon','Hackathons'),('devfest','Conferencias'),('workshop','Talleres'),('taller','Talleres')]:
        if word in title.lower():kind=label;break
    chapter=event.get('chapter_title')
    if not title or not event.get('id'):return
    record=dict(name=title,organizer=chapter,city=city,coords=coords(city,location) if city else None,**dates,
                type=kind,origin=host(url),url=url,sourceId='gdg-'+str(event['id']))
    if online:record['modality']='online'
    elif audience=='HYBRID':record['modality']='hybrid'
    if venue:record['place']=dict(venue,source=url)
    tickets=re.search(r'Globals\.eventInfo\.tickets\s*=\s*',html)
    if tickets:
        try:rows=json.JSONDecoder().raw_decode(html[tickets.end():])[0]
        except ValueError:rows=[]
        if not isinstance(rows,list):rows=[]
        offers=[]
        for t in rows:
            if not isinstance(t,dict) or not t.get('visible') or t.get('event')!=event['id']:continue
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
        if event["end"]>=str(today()):found.append(event)
        return found,[]
    if host(source)=='gdg.community.dev' and '/events/details/' in source:
        # Un evento oculto o descartado por Bevy no se recupera mediante
        # el organizador genérico del JSON-LD.
        match=re.search(r'<script[^>]+id=["\']__NEXT_DATA__["\'][^>]*>(.*?)</script>',html,re.S)
        if match:
            try:
                if 'eventData' in json.loads(match[1])['props']['pageProps']:return [],[]
            except (ValueError,TypeError,KeyError):pass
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
    if not found and host(source).endswith('.osix.tech'):
        from previsiones import osix_page
        if tentative:=osix_page(html,source,str(today())):
            found.append(tentative)
    links = {item['url']:True for item in found if host(item['url'])!=host(source)}
    for path, text in Links(html).links:
        if not path or path.startswith('#') or re.search(
            r'signin|login|signup|logout|register|account|unsubscribe|/share|/privacy|/terms', path, re.I):
            continue
        if 'eventbrite.' in host(source) and '/e/' not in path:
            continue
        terms = path.split('?')[0] + ' ' + text
        gdg_link = host(source) == 'gdg.community.dev' and '/events/details/' in path
        maker_event = host(source) == 'ajuntament.barcelona.cat' and ('/agenda-tic/' in path or '/agenda/' in path)
        osix_link = host(source) in ('osix.tech','www.osix.tech') and bool(re.match(r'https://[a-z0-9-]+[.]osix[.]tech/?$',path,re.I))
        if not (osix_link or gdg_link or maker_event or TOPIC.search(terms)):
            continue
        link = public_url(path, source)
        if not link:
            continue
        link, _ = urldefrag(link)
        if host(link).removeprefix('www.') in ('linkedin.com','facebook.com','x.com','twitter.com','instagram.com'):
            continue
        if link.rstrip('/') != source.rstrip('/'):
            links[link] = osix_link or gdg_link or maker_event or bool(re.search(r'hack(?:at[hóo]|athon|udc|vigo)', terms, re.I))
    return found, sorted(links, key=lambda link: not links[link])[:8]

def brave():
    key=os.environ.get('BRAVE_SEARCH_API_KEY')
    if not key:return []
    results=[]
    for topic in ['hackathon asociación estudiantes','CTF comunidad ciberseguridad','encuentro comunidad makers','meetup programación','conferencia software','taller inteligencia artificial']:
        q=f'{topic} España {today().year} OR {today().year+1} -site:dev.events'
        req=Request('https://api.search.brave.com/res/v1/web/search?country=ES&search_lang=es&count=6&q='+quote(q),headers={'X-Subscription-Token':key})
        with urlopen(req,timeout=12) as res:
            results.extend(i['url'] for i in json.load(res).get('web',{}).get('results',[]))
    return results

def run(report=None):
    if report is None:report={}
    report.update(fecha=str(today()),pendientes=[],errores=[],publicables=[],exploradas=0,
                  brave=bool(os.environ.get('BRAVE_SEARCH_API_KEY')))
    seeds=list(COMMUNITY_INDEXES)+[
        'https://www.acadevi.es/global-game-jam/','https://hackathons.es/',
        'https://www.hackathon.com/country/spain','https://hackathonhub.eu/',
        'https://talentarena.tech/','https://alicantetechvibes.com/']
    seeds.extend(f'https://mlh.io/seasons/{year}/events' for year in (today().year,today().year+1))
    seeds.extend('https://www.eventbrite.es/d/spain--'+city+'/science-and-tech--events/' for city in
                 ['bilbao','malaga','sevilla','alicante','vigo','zaragoza','granada','las-palmas-de-gran-canaria',
                  'valladolid','murcia','santander','oviedo','a-coruna','madrid','barcelona','valencia'])
    path=ROOT/'fuentes/informe.json'
    visited=set()
    def attempt(url):
        try:return scan(url)
        except Exception as exc:
            report['errores'].append([url,type(exc).__name__])
            return None,[]
    try:
        try:seeds.extend(brave())
        except Exception as exc:report['errores'].append(['Brave Search',type(exc).__name__])
        if (ROOT/'fuentes/organizadores.json').exists():
            seeds[:0]=json.loads((ROOT/'fuentes/organizadores.json').read_text())
        ok=0
        with ThreadPoolExecutor(5) as pool:
            for limit in [68,50,24]:
                urls=list(dict.fromkeys(u for u in seeds if u not in visited and u.startswith('https://')))[:limit]
                visited.update(urls)
                groups=[]
                for u,(matches,links) in zip(urls,pool.map(attempt,urls)):
                    if matches is None:continue
                    ok+=1
                    if not matches:report['pendientes'].append(u)
                    report['publicables'].extend(matches)
                    groups.append(links)
                seeds=[g[i] for i in range(8) for g in groups if i<len(g)]
        if not ok:raise RuntimeError('No se pudo completar el rastreo')
        return report['publicables']
    finally:
        report['exploradas']=len(visited)
        atomic(path,json.dumps(report,indent=2,ensure_ascii=False).encode())

if __name__=='__main__':run()
