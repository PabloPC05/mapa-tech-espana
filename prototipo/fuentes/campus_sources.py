"""Directorios de escuelas y calendarios con identidad de canal verificable."""
from datetime import datetime
import json,re
from urllib.parse import urljoin,urlsplit,unquote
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

# Las portadas institucionales y los directorios no acreditan el control de una agenda.
SHARED_CAMPUS={'upm.es','ucm.es','uc3m.es','uam.es','uab.cat','urjc.es','ub.edu','upc.edu',
               'web.ub.edu','fib.upc.edu','telecos.upc.edu','informatica.ucm.es','etsit.upm.es',
               'etsiinf.da.upm.es','etsisi.upm.es','industriales.upm.es','ieeespain.org','fsecosystem.es'}

def institutional(url,base=None):
    domain=(urlsplit(url).hostname or '').removeprefix('www.')
    origin=(urlsplit(base or '').hostname or '').removeprefix('www.')
    directory=bool(re.search(r'/(?:asociacion|associaci|clubs?(?:/|$)|directorio|facultad|escuela|grupo)',urlsplit(base or '').path,re.I))
    return (domain in SHARED_CAMPUS or bool(origin and origin.endswith('.'+domain))
            or directory and domain==origin and not domain.startswith('gdg.'))

def within(home,target):
    """Una ruta dentro de un portal no otorga al club el resto del portal."""
    base=urlsplit(home)
    link=urlsplit(target)
    if (link.hostname or '').removeprefix('www.')!=(base.hostname or '').removeprefix('www.'):return False
    path=unquote(link.path).rstrip('/')
    if '\\' in path or '..' in path.split('/') or '%' in path:return False
    start=unquote(base.path).rstrip('/')
    return path==start or path.startswith(start+'/')

def generic_channel(url,base=None):
    if not institutional(url,base):return False
    path=urlsplit(url).path.strip('/').lower()
    return bool(not path or re.fullmatch(r'(?:(?:es|ca|en|gl)/)?(?:agenda|eventos|noticias|events|home|inicio|index\.html|asociaciones|es|en|ca|gl|organizacion)(?:/.*)?',path))

def websites(anchors,base=None):
    for a in anchors:
        href=a['href'].strip()
        if not href or href.startswith(('#','?','mailto:','tel:')):continue
        if base:
            href=urljoin(base,href)
            if generic_channel(href,base):continue
            if href.split('#')[0].rstrip('/')==base.rstrip('/'):continue
        if urlsplit(href).path.startswith('/cdn-cgi/'):continue
        if re.search(r'\.(?:jpe?g|gif|png|webp|svg|mp4|pdf|zip)$',urlsplit(href).path,re.I):continue
        if href.startswith('http://'):href='https://'+href[7:]
        if not href.startswith('https://') or re.search(r'[\s@]',href):continue
        try:domain=estilos.host(href).removeprefix('www.')
        except ValueError:continue
        if domain not in {'x.com','twitter.com','youtube.com','linkedin.com','facebook.com','t.me','allmylinks.com','discord.gg'}:
            yield href

TECH_GROUP=re.compile(r'\b(?:ciberseguridad|ciberseguretat|programaci[oó]n?|software|rob[oòó]tica|hackers?|coding|linux|inform[aá]tica|machine learning|inteligencia artificial|intel·ligència artificial|electr[oòó]nica|dr[oó]nes|blockchain|CTF|open source)\b',re.I)
OUTSIDE=re.compile(r'\b(?:tuna|teatr[oe]|deportiv\w*|esportiu|lectura|ajedrez|alumni|antiguos|rugby|música)\b',re.I)

def faculty(c,src,doc):
    from student import plain,organization,supplement
    selector,heading,links,pattern=FACULTIES[src['adapter']]
    count=0
    for card in doc[2].select(selector):
        c.execute('SAVEPOINT faculty_card')
        try:
            title=card.select_one(heading) if heading else card
            if not title:continue
            name=plain(card).split(":")[0] if src["adapter"]=="uam" else plain(title)
            if not name and heading:
                name=next((plain(h) for h in card.select(heading) if plain(h)),'')
            name=name.rstrip('→ ').strip()
            # En listados dedicados, el marcado de una ficha acredita al colectivo.
            # En menús o párrafos libres el nombre por sí solo no basta.
            dedicated=src['adapter'] in {'etsiinf','etsit','urjc','fib','telecos','etsisi','fdi','ub'}
            if not name or re.search(r'alumni\b|antiguos alumnos|^normativa\b',name,re.I):continue
            listed=dedicated and (src.get('url')==doc[0] or card.select_one('a[href]') or len(plain(card))>len(name))
            if not listed and not re.fullmatch(pattern,name,re.I):
                if not re.search(r'\b(?:associaci[oó]|asociaci[oó]n|grup|club|equip[o]?|estudiants?|estudiantes|delegaci[oó]n?|colectivo)\b',name,re.I) and not (
                        TECH_GROUP.search(name) and not OUTSIDE.search(name)):continue
                if not re.match(r'(?:asociaci[oó]n|associaci[oó]|delegaci[oó]n?)\b',name,re.I) and re.search(r'\b(?:m[aàá]ster|grau|grado|doctorat|doctorado|diploma|posgrado|postgrau|assignatura|asignatura|curso|departamento?|facultat|facultad|titulaci[oó]n?)\b',name,re.I):continue
                # Algunos selectores genéricos también recorren la navegación de la escuela.
                if src['adapter']=='uab' and not re.search(r'\b(?:associaci[oó]|grup|club|equip|estudiants?|delegaci[oó])\b',plain(card),re.I):continue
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
            sites=list(websites(card.select(links) if links else [card],doc[0]))
            ident=None
            if estilos.norm(name)=='clubdeportivo':
                from student import key
                prev=c.execute("SELECT id FROM organizations WHERE source_url=? AND name=?",(doc[0],name)).fetchone()
                ident=prev[0] if prev else key('faculty',src['adapter'],src['university'],name)
            ident=organization(c,doc,name,'Asociación estudiantil',name,src['university'],city,sites,ident)
            if src['adapter'] in {'ub','urjc','etsit','fdi','etsisi'}:
                import charlas
                charlas.links_in_card(c,ident,doc[0],card.select('a[href]'),social_only=True)
            supplement(c,'organization',ident,(doc[0],str(card),selector),'channels',sites,str(card))
            count+=1
        except (ValueError,TypeError,KeyError,AttributeError) as error:
            c.execute('ROLLBACK TO faculty_card')
            from student import hold
            hold(c,'organization',doc[0],'invalid_profile',dict(card=plain(card)[:180],error=type(error).__name__))
        finally:
            c.execute('RELEASE faculty_card')
    if not count:raise ValueError('Directorio de escuela sin asociaciones reconocidas')

def profile(c,src,doc):
    from student import plain,supplement,channel
    url,_,page=doc
    if url!=src['url']:raise ValueError('Cambio de perfil')
    for a in page.select('a[href]'):
        if 'Web oficial' not in plain(a):continue
        for site in websites([a],doc[0]):
            ident=src['team']
            supplement(c,'organization',ident,(url,str(a),'a[href] Web oficial'),'website',site,str(a))
            channel(c,ident,site,url)
            c.execute('UPDATE organizations SET website=? WHERE id=?',(site,ident))
            return

def gdg_links(c,sources):
    from student import monitored
    chapters={urlsplit(s['url']).path.strip('/'):s for s in sources
              if urlsplit(s['url']).hostname=='gdg.community.dev' and '/gdg-on-campus-' in s['url']}
    if not chapters:return
    day=descubrir.today()
    successes=0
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
        successes+=1
        for link,slug in re.findall(r'<loc>(https://gdg\.community\.dev/events/details/google-([\w-]+?)-presents-[\w-]+/?)</loc>',xml):
            if slug in chapters:yield dict(chapters[slug],_listing=url),link

    from rastreo import channel_failure
    from student import now
    for ch in chapters.values():
        if successes==3:
            c.execute("""UPDATE organization_channels SET last_ok=?,failures=0,
                      next_check_at=datetime('now','+12 hours') WHERE id=?""",(now(),ch['id']))
        elif successes:
            # Las fichas encontradas siguen siendo válidas. Reintentar antes sin declarar éxito.
            c.execute("""UPDATE organization_channels SET failures=failures+1,
                      next_check_at=datetime('now','+3 hours') WHERE id=?""",(ch['id'],))
        else:channel_failure(c,ch)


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
            if b<descubrir.local_day(city) or not 0<=(b-a).days<=14:continue
            if row.get('status') not in ('active','pending','upcoming','live'):raise ValueError()
            if not row.get('id'):raise ValueError()
            ident=key('mlh',row['id'])
        except (KeyError,ValueError,TypeError,AttributeError):
            hold(c,'event',url,'mlh_incomplete',row)
            continue
        from convocatorias import identity
        if any(identity(link)==identity(target) or (stamp==str(a) and estilos.norm(name)==estilos.norm(row['name']))
               for link,name,stamp in c.execute("SELECT source_url,name,start FROM events WHERE status='active' AND id<>?",(ident,))):continue
        from symposium import audience_match
        description=row.get('description')
        match=audience_match(description) if isinstance(description,str) else None
        if not match:
            hold(c,'event',target,'mlh_eligibility',dict(name=row['name'],source=url))
            continue
        item=dict(url=target,city=city,name=row['name'],type='Hackathons',start=str(a),end=str(b),listingUrl=url)
        raw=str(node.string)
        from student import json_quote
        save_event(c,ident,item,None,(url,raw,'props.upcomingEvents '+str(row['id'])),
                   {'session':(item,raw)},eligibility_doc=(url,raw,json_quote(raw,match[0])))

def school_calendar(c,src,doc):
    """El calendario de la escuela no acredita por sí solo a un organizador."""
    from icalendar import Calendar
    from bs4 import BeautifulSoup
    from student import change,university
    import rastreo,conectores
    import panorama
    url,raw,_=doc
    groups={}
    for r in c.execute("""SELECT o.id,ch.url,o.name FROM organizations o JOIN organization_channels ch
        ON o.id=ch.organization_id WHERE o.university_id=?
        AND (o.status='active' OR o.status_reason='no_activity') AND ch.enabled AND ch.verified_at IS NOT NULL AND ch.kind='website'""",(university(c,src['university']),)):
        domain=estilos.host(r[1]).removeprefix('www.')
        if institutional(r[1]) or domain in PLATFORMS or domain in {'gdg.community.dev','sites.google.com','github.com'}:continue
        if domain==estilos.host(url).removeprefix('www.'):continue
        if any(domain==base or domain.endswith('.'+base) for base in src.get('shared_domains',())):continue
        group=groups.setdefault(domain,{}).setdefault(r[0],(r[2],set()))
        group[1].add(urlsplit(r[1]).path.rstrip('/'))
    calendar=Calendar.from_ical(raw)
    cancelled=str(calendar.get('METHOD')).upper()=='CANCEL'
    for e in calendar.walk('VEVENT'):
        if (cancelled or e.get('STATUS')=='CANCELLED') and e.get('UID'):
            rastreo.cancel_uid(c,None,url,conectores.calendar_uid(e,cancelled=True),e.to_ical().decode())
    if cancelled:return
    for e in conectores.occurrences(calendar,src):
        if 'DTSTART' not in e or str(e.get('CLASS','PUBLIC'))!='PUBLIC':continue
        start=e.decoded('DTSTART')
        end=e.decoded('DTEND') if 'DTEND' in e else start+e.decoded('DURATION') if 'DURATION' in e else start
        if isinstance(start,datetime)!=isinstance(end,datetime):continue
        if isinstance(start,datetime):
            zone=ZoneInfo(src.get('timezone','Europe/Madrid'))
            if start.tzinfo:start=start.astimezone(zone)
            if end.tzinfo:end=end.astimezone(zone)
            if bool(start.tzinfo)!=bool(end.tzinfo):continue
            first=start.date()
            last=end.date() if 'DTEND' in e or 'DURATION' in e else None
        else:
            from datetime import timedelta
            first,last=start,end-timedelta(days=1) if end>start else end
        if end<start or (last or first)<descubrir.local_day(src['city']):continue
        title=str(e.get('SUMMARY') or '').strip()
        if not title:continue
        venue=str(e.get('LOCATION') or '').strip()
        if venue not in src.get('venues',[]) and not venue.endswith(', '+src['city']):continue
        body=BeautifulSoup(str(e.get('DESCRIPTION','')),'html.parser')
        primary=str(e.get('URL') or '')
        links=[primary]+[a['href'] for a in body.select('a[href]')]
        links.extend(re.findall(r'https://[^\s<>"\x27]+',body.get_text()))
        matches={}
        for link in links:
            target=descubrir.public_url(link,url)
            if not target:continue
            owners=groups.get(estilos.host(target).removeprefix('www.'),{})
            if len(owners)!=1:continue
            org,(name,paths)=next(iter(owners.items()))
            path=urlsplit(target).path.rstrip('/')
            if not any(path==base or path.startswith(base+'/') for base in paths):continue
            # Un enlace secundario a la portada no demuestra quién organiza el acto.
            title_match=estilos.norm(re.sub(r'\b20\d\d\b','',title))==estilos.norm(name)
            attributed=re.search(r'\b(?:organiza|organitza|organized by)\s*:?\s*'+re.escape(name)+r'(?!\w)',
                                 body.get_text(' ',strip=True),re.I)
            if not (title_match or attributed or link==primary and urlsplit(target).path.strip('/')):continue
            matches.setdefault(org,target)
        if len(matches)==1:
            org,target=next(iter(matches.items()))
            data=e.to_ical().decode()
            evidence=(url,data,'VEVENT '+str(e.get('UID')))
            if e.get('STATUS')=='CANCELLED':
                change(c,org,target,dict(name=title,startDate=str(first)),'EventCancelled',evidence)
                continue
            if e.get('STATUS','CONFIRMED')!='CONFIRMED':continue
            record=dict(name=title,city=src['city'],type=panorama.category(title),url=target,listingUrl=url,
                        place=dict(venue=venue,source=url),start=str(first),end=str(last) if last else None)
            if isinstance(start,datetime):
                record['startAt']=start.isoformat()
                if end!=start:record['endAt']=end.isoformat()
            rastreo.session(c,org,record,evidence,{'eligibility':('organizer',data),'session':(record,data)},
                             uid=conectores.calendar_uid(e),series=str(e.get('UID') or ''))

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
    import programas,rastreo
    if programas.STOP.search(text):return rastreo.review_status(c,url,text,name=src['name'])
    if domain=='olimpiada-informatica.cat':
        import academicas
        if academicas.regional_rounds(c,src,doc):return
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
        if programas.STOP.search(sub[1]):return rastreo.review_status(c,sub[0],sub[1],name=src['name'])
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
        if save_event(c,ident,record,None,(url,text,None),fields,eligibility_doc=src['audience'],reschedule=True):
            rastreo.signup(c,ident,url,record,signup)

def plain_session(c,src,doc):
    """Fichas sin Schema.org con etiquetas explícitas. Nunca usar la ciudad del club como sede."""
    import evidencia,panorama,charlas
    from student import plain,organizer_matches,save_event,key
    url,text,soup=doc
    if src.get('adapter')!='detail' or len(soup.select('h1'))!=1:return
    title=plain(soup.h1)
    if not 5<len(title)<180 or not (charlas.TALK.search(title) or re.search(r'hackath|hackató|taller|charla|meetup|\bCTF\b|game jam|workshop',title,re.I)):return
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
        name={'date':'fecha','data':'fecha','city':'ciudad','cidade':'ciudad','hiria':'ciudad',
              'organitza':'organiza','organizacion':'organiza','organiser':'organiza','organizer':'organiza',
              'antolatzailea':'organiza'}.get(name,name)
        if name in ('fecha','ciudad','municipio','ciutat','organiza','organizador') and value.strip():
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


def council(c,src,doc):
    """Una página institucional acredita la delegación, sin convertir el campus en su canal."""
    from student import organization,supplement,town,reviewed
    url,text,soup=doc
    if (url!=src['url'] or not town(c,src['city']) or src['location'] not in text
            or src['city'].casefold() not in src['location'].casefold()):
        raise ValueError('Delegación sin centro acreditado')
    if reviewed(c,'organization',src['id']):return
    links=[x for x in src['links'] if x==url or soup.find('a',href=x)]
    ident=organization(c,doc,src['name'],'Representación estudiantil',src['quote'],
                       src['university'],src['city'],links,src['id'])
    supplement(c,'organization',ident,doc,'city',src['city'],src['location'])


def ceet(c,src,doc):
    """Cada tarjeta del consejo estatal identifica una delegación de telecomunicación."""
    from student import document,hold,organization,plain,supplement,town,key,reviewed
    url,text,soup=doc
    cards=soup.select('.tmm_socios .tmm_member')
    if url!=src['url'] or not cards:raise ValueError('Directorio CEET desconocido')
    campuses={(row['school'],row['university']):row for row in src.get('campuses',())}
    seen=set()
    for card in cards:
        parts=[card.select_one(css) for css in ('.tmm_names','.tmm_job','.tmm_desc')]
        if not all(parts):continue
        name,school,uni=map(plain,parts)
        if not (re.match(r'^(?:Consejo|Consell|Delegaci[oó]n?|Junta) ',name)
                and school and uni.startswith(('Universidad ','Universitat '))):continue
        ident=key('ceet',estilos.norm(uni),estilos.norm(school))
        if ident in seen or reviewed(c,'organization',ident):continue
        seen.add(ident)
        quote=plain(card)
        label=name+' · '+school
        if not quote or quote not in text or len(label)>170:
            hold(c,'organization',url,'ceet_card',dict(school=school,university=uni))
            continue
        links=[]
        # La universidad puede tener varios campus. Nunca inferir la sede por su nombre.
        city=None
        location=doc
        address=school
        match=re.search(r' de ([A-ZÁÉÍÓÚ][\wÀ-ÿ-]+)$',school)
        if match and town(c,match[1]):city=match[1]
        ref=campuses.get((school,uni))
        if ref:
            try:
                page=document(ref['source'])
                if (page[0]!=ref['source'] or ref['campus'] not in page[1] or ref['address'] not in page[1]
                        or ref['city'].casefold() not in ref['address'].casefold() or not town(c,ref['city'])):
                    raise ValueError('Sede no acreditada')
                city,address,location=ref['city'],ref['address'],page
                if ref['channel'] and card.find('a',href=page[0]):links.append(page[0])
            except Exception as exc:
                hold(c,'organization',ref['source'],'ceet_campus',dict(school=school,error=type(exc).__name__))
        import charlas
        # La pertenencia al consejo y la sede son datos independientes. Exigir
        # una ficha con contacto propio si no hay una localidad acreditada.
        contacts=[]
        for a in card.select('.tmm_sociallink[href]'):
            href=a['href'].strip()
            target=descubrir.public_url(href,url)
            if not target:continue
            host=charlas.domain(target)
            path=urlsplit(target).path
            if (host in ('x.com','twitter.com','instagram.com') and re.fullmatch(r'/[\w.]{2,30}/?',path)
                and re.match(r'^(?:deleg|dele_|de[aeit]|da[._a-z]|ce[aeiu]|rep[._]|estudi|consej|junta)',path.strip('/'),re.I)
                and path.strip('/').casefold() not in charlas.GLOBAL|charlas.RESERVED):
                contacts.append(a)
            elif (host.endswith(('.es','.edu','.cat','.gal','.eus')) and not urlsplit(target).query
                  and re.search(r'(?:estudiant|alumn|asociacionismo|^dat\.)',host+path,re.I)
                  and re.search(r'(?:delegaci|consejo[-_]?(?:alum|estud)|/asociacionismo/da|^dat\.)',host+path,re.I)):
                contacts.append(a)
        if not city:
            hold(c,'organization',url,'ceet_location',dict(school=school,university=uni))
            if not contacts:continue
        organization(c,doc,label,'Representación estudiantil',quote,uni,city,links,ident)
        supplement(c,'organization',ident,doc,'university',uni,quote)
        if city:supplement(c,'organization',ident,location,'city',city,address)
        charlas.links_in_card(c,ident,url,contacts)
        for link in contacts:
            href=link['href']
            if charlas.domain(href) in ('instagram.com','twitter.com','x.com'):continue
            if c.execute("SELECT 1 FROM organization_channels WHERE organization_id=? AND url=?",(ident,href)).fetchone():
                c.execute("UPDATE organizations SET website=coalesce(website,?) WHERE id=?",(href,ident))
    if not seen:raise ValueError('Directorio CEET sin delegaciones')
