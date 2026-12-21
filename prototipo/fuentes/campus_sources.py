"""Directorios de escuelas y calendarios con identidad de canal verificable."""
from datetime import datetime
import json,re
from urllib.parse import urljoin,urlsplit
from zoneinfo import ZoneInfo
import descubrir,estilos,geografia

PLATFORMS={'luma.com','lu.ma','eventbrite.es','eventbrite.com','meetup.com'}
FACULTIES={
    'ub':('.collapse-container','button','a[href]',r'Associació de Robòtica i Electrònica.*|Associació d.Estudiants Ennova UB'),
    'etsiinf':('a.da-card','h3',None,r'ACM Capítulo de Estudiantes|Delegación de Alumnos'),
    'etsit':('ul.list-normal li','a[href]','a[href]',r'EURIELEC|Teleco Emprende|Satelec|Radio-Club EIT|Asociación de Estudiantes para el Impulso de las Tecnologías de Defensa'),
    'urjc':('.item-page h2',None,'a[href]',r'SeekNHack|Virtual Soul|GameScholars'),
    'uam':('p','a[href^="mailto:"]','a[href^="https://"]',r'Seguridad informática.*|Desarrollo de videojuegos|Club robótica-mecatrónica|UAM Competitive Programming Association.*|Laboratorio de Informática y Matemáticas.*'),
    'uab':('p,li','strong','a[href]',r"Associació Tecno UAB|Club d.Emprenedors"),
    'fib':('div.row[id]','h2','.field--name-field-enllas a[href]',r'FIB Visiona|GreyHat UPC|Tecnologia per a Tothom|Linux UPC|Jedi|Delegació d.Estudiants.*|Video Games Association.*'),
    'telecos':('.card-body','h4','h4 a[href]',r'AESS Estudiants|GreyHat UPC|Linux UPC'),
    'etsisi':('.et_pb_blurb_container','h4','a[href]',r'Core Dumped|DA-ETSISI'),
    'fdi':('.contenido_vcard','h2','a[href]',r'Libre Lab UCM|ASCII|FDIst|RadioHacking FDI|Delegación de estudiantes'),
}

def websites(anchors):
    for a in anchors:
        href=a['href'].strip()
        if href.startswith('http://'):href='https://'+href[7:]
        if not href.startswith('https://') or re.search(r'[\s@]',href):continue
        try:domain=estilos.host(href).removeprefix('www.')
        except ValueError:continue
        if domain not in {'x.com','twitter.com','youtube.com','linkedin.com','facebook.com','t.me','allmylinks.com','discord.gg'}:
            yield href

TECH_GROUP=re.compile(r'\b(?:ciberseguridad|ciberseguretat|programaci[oó]n?|software|rob[oòó]tica|hackers?|coding|linux|informática|machine learning|inteligencia artificial|intel·ligència artificial|electr[oòó]nica|dr[oó]nes|blockchain|CTF|open source)\b',re.I)
OUTSIDE=re.compile(r'\b(?:tuna|teatr[oe]|deportiv\w*|esportiu|lectura|ajedrez|alumni|antiguos|rugby|música)\b',re.I)

def faculty(c,src,doc):
    from student import plain,organization,proof
    selector,heading,links,pattern=FACULTIES[src['adapter']]
    count=0
    for card in doc[2].select(selector):
        title=card.select_one(heading) if heading else card
        if not title:continue
        name=plain(card).split(":")[0] if src["adapter"]=="uam" else plain(title)
        name=name.rstrip('→ ').strip()
        if not re.fullmatch(pattern,name,re.I):
            if not TECH_GROUP.search(name) or OUTSIDE.search(name):continue
        city=src['city']
        if src['adapter']=='urjc':
            from bs4 import BeautifulSoup
            nodes=[]
            for sibling in card.next_siblings:
                if sibling.name=='h2':break
                nodes.append(str(sibling))
            card=BeautifulSoup(str(card)+''.join(nodes),'html.parser')
            if 'de Quintana' in plain(card):city='Madrid'
            elif 'de Móstoles' not in plain(card):city=None
        if src['adapter']=='fib':card=card.parent
        sites=list(websites(card.select(links) if links else [card]))
        ident=organization(c,doc,name,'Asociación estudiantil',name,src['university'],city,sites)
        proof(c,'organization',ident,(doc[0],str(card),selector),'channels',sites,str(card))
        count+=1
    if not count:raise ValueError('Directorio de escuela sin asociaciones reconocidas')

def profile(c,src,doc):
    from student import plain,proof,channel
    url,_,page=doc
    if url!=src['url']:raise ValueError('Cambio de perfil')
    for a in page.select('a[href]'):
        if 'Web oficial' not in plain(a):continue
        for site in websites([a]):
            ident=src['team']
            proof(c,'organization',ident,(url,str(a),'a[href] Web oficial'),'website',site,str(a))
            channel(c,ident,site,url)
            c.execute('UPDATE organizations SET website=? WHERE id=?',(site,ident))
            return

def gdg_links(c,sources):
    from student import monitored
    chapters={urlsplit(s['url']).path.strip('/'):s for s in sources
              if urlsplit(s['url']).hostname=='gdg.community.dev' and '/gdg-on-campus-' in s['url']}
    if not chapters:return
    day=descubrir.today()
    for delta in (1,2,0):
        y,m=divmod(day.month-1+delta,12)
        url=f'https://gdg.community.dev/sitemap-events-{day.year+y}-{m+1:02}.xml'
        index=dict(url=url,adapter='gdg-index')
        try:
            xml=estilos.fetch(url)[0]
            if '<urlset' not in xml:raise ValueError('Sitemap no reconocido')
        except Exception as exc:
            monitored(c,index,exc)
            continue
        monitored(c,index,None)
        for link,slug in re.findall(r'<loc>(https://gdg\.community\.dev/events/details/google-([\w-]+?)-presents-[\w-]+/?)</loc>',xml):
            if slug in chapters:yield chapters[slug],link

def mlh(c,doc):
    from student import hold,key,save_event
    url,_,soup=doc
    node=soup.select_one('script[data-page="app"]')
    if not node:raise ValueError('MLH sin calendario estructurado')
    rows=json.loads(node.string)['props']['upcomingEvents']
    for row in rows:
        if not isinstance(row,dict) or not isinstance(row.get('venueAddress'),dict):continue
        address=row['venueAddress']
        if address.get('country')!='ES' or row.get('formatType')!='physical':continue
        try:
            city=geografia.CITY_KEYS.get(estilos.norm(address.get('city') or row['location'].split(',')[0]))
            target=descubrir.public_url(row.get('websiteUrl') or row.get('url'),url)
            if not city or not target or not row.get('name'):raise ValueError()
            point=geografia.coords(city,{})
            if not point:raise ValueError()
            zone=ZoneInfo('Atlantic/Canary' if point[1]<30 else 'Europe/Madrid')
            a,b=[datetime.fromisoformat(row[k].replace('Z','+00:00')).astimezone(zone).date() for k in ('startsAt','endsAt')]
            if b<descubrir.today() or not 0<=(b-a).days<=14:continue
            if row.get('status') not in ('active','pending','upcoming','live'):raise ValueError()
            if not row.get('id'):raise ValueError()
            ident=key('mlh',row['id'])
        except (KeyError,ValueError,TypeError,AttributeError):
            hold(c,'event',url,'mlh_incomplete',row)
            continue
        if c.execute("SELECT 1 FROM events WHERE status='active' AND id<>? AND (source_url=? OR (name=? AND start=?))",(ident,target,row['name'],str(a))).fetchone():continue
        item=dict(url=target,city=city,name=row['name'],type='Hackathons',start=str(a),end=str(b),listingUrl=url)
        raw=str(node.string)
        save_event(c,ident,item,None,(url,raw,'props.upcomingEvents '+str(row['id'])),
                   {'eligibility':('audience',raw),'session':(item,raw)})

def school_calendar(c,src,doc):
    """El calendario de la escuela no acredita por sí solo a un organizador."""
    from icalendar import Calendar
    from bs4 import BeautifulSoup
    from student import change
    import rastreo,conectores
    import panorama
    url,raw,_=doc
    groups={}
    for r in c.execute("""SELECT o.id,ch.url FROM organizations o JOIN organization_channels ch
        ON o.id=ch.organization_id JOIN universities u ON o.university_id=u.id WHERE u.name=?
        AND o.status='active' AND ch.enabled AND ch.verified_at IS NOT NULL AND ch.kind='website'""",(src['university'],)):
        domain=estilos.host(r[1]).removeprefix('www.')
        if domain in PLATFORMS or domain in {'gdg.community.dev','sites.google.com','github.com'}:continue
        groups.setdefault(domain,set()).add(r[0])
    for e in Calendar.from_ical(raw).walk('VEVENT'):
        if e.get('STATUS')=='CANCELLED' and e.get('UID'):
            uid=conectores.calendar_uid(e)
            known=c.execute('SELECT organization FROM session_keys WHERE feed=? AND uid=?',(url,uid)).fetchall()
            if len(known)==1:
                rastreo.cancel_uid(c,known[0][0],url,uid,e.to_ical().decode())
                continue
        if 'DTSTART' not in e or str(e.get('CLASS','PUBLIC'))!='PUBLIC':continue
        start=e.decoded('DTSTART')
        end=e.decoded('DTEND') if 'DTEND' in e else start
        if not isinstance(start,datetime) or not isinstance(end,datetime):continue
        if end<start or end.date()<descubrir.today():continue
        title=str(e.get('SUMMARY') or '').strip()
        if not title:continue
        venue=str(e.get('LOCATION') or '').strip()
        if venue not in src.get('venues',[]) and not venue.endswith(', '+src['city']):continue
        body=BeautifulSoup(str(e.get('DESCRIPTION','')),'html.parser')
        links=[str(e.get('URL') or '')]+[a['href'] for a in body.select('a[href]')]
        links.extend(re.findall(r'https://[^\s<>"\x27]+',body.get_text()))
        matches={}
        for link in links:
            target=descubrir.public_url(link,url)
            if not target:continue
            for org in groups.get(estilos.host(target).removeprefix('www.'),()):
                matches.setdefault(org,target)
        if len(matches)==1:
            org,target=next(iter(matches.items()))
            data=e.to_ical().decode()
            evidence=(url,data,'VEVENT '+str(e.get('UID')))
            if e.get('STATUS')=='CANCELLED':
                change(c,org,target,dict(name=title,startDate=str(start.date())),'EventCancelled',evidence)
                continue
            if e.get('STATUS','CONFIRMED')!='CONFIRMED':continue
            record=dict(name=title,city=src['city'],type=panorama.category(title),url=target,listingUrl=url,
                        place=dict(venue=venue,source=url),start=str(start.date()),end=str(end.date()),
                        startAt=start.isoformat(),endAt=end.isoformat())
            rastreo.session(c,org,record,evidence,{'eligibility':('organizer',data),'session':(record,data)},
                             uid=conectores.calendar_uid(e))

def regional_index(c,src,doc):
    """Descubrir las fases clasificatorias desde el listado oficial de la OIE."""
    from student import plain,document,each
    parent=document(urljoin(doc[0],'/'))
    audience=re.search(r'concurso individual de programación algorítmica para alumnos.{0,90}grado medio',parent[1],re.I)
    if not audience or 'olimpiadas informáticas regionales' not in doc[1]:raise ValueError('Ámbito de la OIE sin confirmar')
    pages=[]
    for a in doc[2].select('strong a[href]'):
        title=plain(a)
        url=descubrir.public_url(a['href'],doc[0])
        if url and re.match(r'Olimp[ií]ada.*Inform',title,re.I):
            pages.append(dict(adapter='regional',name=title,url=url,index=doc[0],venues=src.get('venues',[]),audience=(parent[0],parent[1],audience.group())))
    if not pages:raise ValueError('Sin fases regionales')
    each(c,pages,regional,nested=True)

MONTH_NAMES=[
    'enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre',
    'gener febrer març abril maig juny juliol agost setembre octubre novembre desembre',
    'xaneiro febreiro marzo abril maio xuño xullo agosto setembro outubro novembro decembro',
    'urtarrila otsaila martxoa apirila maiatza ekaina uztaila abuztua iraila urria azaroa abendua']
MONTH_NUMBER={m:n for names in MONTH_NAMES for n,m in enumerate(names.split(),1)}
REGIONAL_DATE=re.compile(
    r"(?:se celebrará|se celebrarà|es celebrarà|tindrà lloc|celebrarase|terá lugar|cuándo|quan|cando)\s*:?\s*"
    r"(?:(?:simultáneamente en (?P<city1>\w+) y en (?P<city2>\w+) )?"
    r"(?:(?:el día|del|el|o día|o|los días|el dia|els dies) )?"
    r"(?:(?:lunes|martes|miércoles|jueves|viernes|sábado|domingo|venres|dissabte|divendres),? )?)"
    r"(?P<day>\d{1,2})(?:(?: (?:y|i|e|al) |\s*[-–—]\s*)(?P<last>\d{1,2}))? (?:de |d[’'])(?P<month>\w+) (?:de |del )?(?P<year>20\d\d)\b",re.I)
BASQUE_DATE=re.compile(r'(?P<year>20\d\d)ko (?P<month>\w+?)(?:ren|ko) (?P<day>\d{1,2})(?:an|ean)\b',re.I)
CITY_PHRASE=re.compile(r"(?:\b(?i:en|a|lugar|lloc|cidade|ciudad|ciutat|sede|tokia)\s*:?\s+|\()([A-ZÁÉÍÓÚÀÈÒÜÑ][\wÀ-ÿ’-]*(?: (?:de |del |da |dels )?[A-ZÁÉÍÓÚÀÈÒÜÑ][\wÀ-ÿ’-]*){0,4})")

def clause_cities(c,clause,basque):
    from student import town
    names=[x[1] for x in CITY_PHRASE.finditer(clause)
           if not re.search(r'(?:universidad|universitat|universidade)\s*$',clause[:x.start()],re.I)]
    if basque:
        names.extend(re.findall(r'\b([A-ZÁÉÍÓÚÑ]\w+?)(?:en|n)\b',clause))
    return {geografia.canonical_city(name):name for name in names if town(c,name)}


def regional_sessions(c,text,sites):
    from student import town
    for pattern in (REGIONAL_DATE,BASQUE_DATE):
        for m in pattern.finditer(text):
            fields=m.groupdict()
            try:
                month=MONTH_NUMBER[fields['month'].lower()]
                start=datetime(int(fields['year']),month,int(fields['day'])).date()
                end=start.replace(day=int(fields.get('last') or fields['day']))
            except (KeyError,ValueError):continue
            if end<descubrir.today() or not 0<=(end-start).days<=3:continue
            if fields.get('city1'):
                for city in (fields['city1'],fields['city2']):
                    if town(c,city):yield geografia.canonical_city(city),None,start,end,m.group(),city
                continue
            before=text[max(0,m.start()-120):m.start()]
            after=text[m.end():m.end()+160]
            if pattern is BASQUE_DATE and not re.search(r'egingo da|izango da|ospatuko da|jokatuko da',before+after,re.I):continue
            nearby=before+m.group()+after
            recognized=[(venue,city) for venue,city in sites if venue in nearby and city in text and town(c,city)]
            if len(recognized)==1:
                venue,city=recognized[0]
                yield geografia.canonical_city(city),venue,start,end,m.group(),city
                continue
            # Solo localidades explícitas junto a la fecha. Evitar el nombre de la universidad.
            for clause in (re.split(r'[.;!?]',after,1)[0],re.split(r'[.;!?]',before)[-1]):
                cities=clause_cities(c,clause,pattern is BASQUE_DATE)
                if len(cities)==1:
                    city,quote=cities.popitem()
                    yield city,None,start,end,m.group(),quote
                    break
                if cities:break  # No sustituir una sede ambigua por otra anterior.

def regional(c,src,doc):
    from student import document,hold,save_event,key
    url,text,soup=doc
    domain=estilos.host(src['url']).removeprefix('www.')
    if estilos.host(url).removeprefix('www.')!=domain:return
    sites=src.get('venues',[])
    sessions=list(regional_sessions(c,text,sites))
    for a in soup.select('a[href]'):
        target=descubrir.public_url(a['href'],url)
        if not target or estilos.host(target).removeprefix('www.')!=domain:continue
        path=urlsplit(target).path
        if not re.fullmatch('/20[0-9]{2}/?',path) or int(path.strip('/')) not in (descubrir.today().year,descubrir.today().year+1):continue
        if urlsplit(url).path.rstrip('/')==path.rstrip('/'):continue
        try:sub=document(urljoin(url,path.rstrip('/')+'/'))
        except Exception as exc:
            hold(c,'event',target,'edition_unavailable',dict(error=type(exc).__name__))
            continue
        if estilos.host(sub[0]).removeprefix('www.')!=domain:continue
        found=list(regional_sessions(c,sub[1],sites))
        if found and src['name'] in sub[1]:
            url,text,soup=sub
            sessions=found
            break
    if not sessions:
        import programas
        if programas.regional_sites(c,src,(url,text,soup)):return
    if not sessions or src['name'] not in text:
        hold(c,'event',url,'regional_unconfirmed',dict(name=src['name'],index=src['index']))
        return
    import rastreo
    signup=rastreo.registration(soup,url)
    for city,venue,a,b,dates,locality in sessions:
        title=src['name']
        record=dict(name=title,url=url,type='Competiciones',start=str(a),end=str(b),city=city,listingUrl=src['index'])
        fields=dict(name=(title,title),start=(str(a),dates),end=(str(b),dates),city=(city,locality))
        if venue:
            record['place']=dict(venue=venue,source=url)
            fields['place.venue']=(venue,venue)
        ident=key('regional',title,city,a.year)
        # La acreditación de alumnado procede de la OIE, la fecha y sede de la fase local.
        if signup:record['registration']=dict(url=signup[0],source=url)
        save_event(c,ident,record,None,(url,text,None),fields,eligibility_doc=src['audience'],reschedule=True)
        rastreo.signup(c,ident,url,record,signup)

def plain_session(c,src,doc):
    """Fichas sin Schema.org con etiquetas explícitas. Nunca usar la ciudad del club como sede."""
    import evidencia,panorama
    from student import plain,organizer_matches,save_event,key
    url,text,soup=doc
    if src.get('adapter')!='detail' or len(soup.select('h1'))!=1:return
    title=plain(soup.h1)
    if not 5<len(title)<180 or not re.search(r'hackath|hackató|taller|charla|meetup|\bCTF\b|game jam|workshop',title,re.I):return
    excluded=re.compile(r'cancelad|aplazad|pospuest|\bonline\b|en línea|virtual|inscripci[oó]n cerrada',re.I)
    if excluded.search(title):return
    fields={}
    for node in soup.select('p,li,dd'):
        label,_,value=plain(node).partition(':')
        name=estilos.norm(label)
        if node.name=='dd' and node.find_previous_sibling('dt'):
            name=estilos.norm(plain(node.find_previous_sibling('dt')))
            value=plain(node)
        if name in ('modalidad','formato','estado','modalitat','estat','status') and excluded.search(value):return
        if name in ('fecha','data','ciudad','municipio','ciutat','organiza','organizador') and value.strip():
            fields.setdefault(name,set()).add(value.strip())
    def single(*names):
        values=set().union(*(fields.get(n,set()) for n in names))
        if len(values)==1:return values.pop()
    stamp=single('fecha','data')
    locality=single('ciudad','municipio','ciutat')
    owner=single('organiza','organizador')
    if not stamp or not locality or not owner:return
    city=geografia.CITY_KEYS.get(estilos.norm(locality))
    if not city or not any(p.fullmatch(stamp) for p in evidencia.DATES):return
    try:a,b=evidencia.interval(stamp)
    except ValueError:return
    if b<descubrir.today() or not 0<=(b-a).days<=14:return
    item=dict(name=title,url=url,city=city,organizer=owner,type=panorama.category(title),start=str(a),end=str(b))
    if not organizer_matches(c,src,item):return
    org=src['organization_id']
    import rastreo
    rastreo.session(c,org,item,doc,dict(name=(title,title),eligibility=('organizer',owner),
               start=(str(a),stamp),end=(str(b),stamp),city=(city,locality)),single=True)
    return True
