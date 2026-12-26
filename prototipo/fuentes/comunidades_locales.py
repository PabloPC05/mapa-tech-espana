"""Comunidades de ciudad sin red. Los índices y organizadores solo aportan pistas.

Community Builders ES, https://directory.communitybuilders.dev/ (CC BY 4.0).
«Todos los datos del directorio son abiertos (CC BY 4.0) y se pueden descargar
directamente». Selección de webs locales, sin importar contactos ni coordenadas.
"""
from collections import Counter
from datetime import datetime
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
import turnos


KIND = 'Comunidad tecnológica'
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
        return (descubridores.allowed(url) and directorio.kind(url)=='website'
                and host not in ('wiki.hackerspaces.org','web.archive.org','eventos.wiki',
                                 'sites.google.com','github.com','saraos.tech','notion.site','web.fourvenues.com')
                and not urlsplit(url).query)
    except ValueError:
        return False


def hint(c,name,city,url,source,feed=None):
    if not isinstance(source,str) or not isinstance(name,str) or not 3<=len(name)<=100 or NETWORK.search(name) or EXCLUDED.search(name):return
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


def directory(c,url,rows):
    for row in rows:
        if not isinstance(row,dict) or row.get('status')!='active' or row.get('parentId') is not None:continue
        if row.get('communityType') not in ('tech-meetup','hacklab','collaborative-group','mutual-aid'):continue
        places = row.get('locations')
        if row.get('eventFormat')=='online' or not isinstance(places,list) or len(places)!=1:continue
        if not isinstance(places[0],dict):continue
        city = geografia.CITY_KEYS.get(estilos.norm(str(places[0].get('name')).split(',')[0]))
        feed = next((x.get('url') for x in row.get('urls') or [] if isinstance(x,dict) and x.get('kind')=='ote'),None)
        hint(c,row.get('name'),city,row.get('communityUrl'),url,feed)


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
    if 'about' in links and (not nonprofit(src,home) or not PUBLIC.search(home[1])):docs.append(load(links['about']))
    if not any(nonprofit(src,doc) for doc in docs):return docs
    if src['feed']:
        raw,final = estilos.fetch(src['feed'],allow=same)
        docs.append((final,raw,'OTE'))
    elif target:=links.get('agenda') or links.get('detail'):
        docs.append(load(target))
    return docs


def identity(src,doc):
    _,text,soup = doc
    title = ' '.join(student.plain(n) for n in soup.select('title,h1')[:3])
    return (re.search(r'(?<!\w)'+re.escape(src['name'])+r'(?!\w)',title,re.I)
            and not EXCLUDED.search(title) and not NETWORK.search(title)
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
    url,raw,soup = doc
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
                      and (not o.get('url') or (allowed(o['url']) and canales.normalized_host(o['url'])==src['host']))),None)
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
        if (dates['end']>=str(descubrir.today()) and target and allowed(target) and
                (access:=PUBLIC.search(description)) and (TECH.search(name) or descubrir.TOPIC.search(name))):
            fields['access'] = access[0]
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
        same = old['website'] and canales.normalized_host(old['website'])==src['host']
        if not same and estilos.norm(old['name'])!=estilos.norm(name):continue
        if old['id']!=ident or old['kind']!=KIND or old['university_id'] or old['municipality_id']!=mid:
            student.hold(c,'organization',src['url'],'community_conflict',dict(name=name,city=src['city']))
            return
        if old['status']!='active' and old['status_reason']!='no_activity':return
    c.execute("""INSERT INTO organizations(id,name,kind,municipality_id,source_url,website,activity_state)
        VALUES(?,?,?,?,?,?,'active') ON CONFLICT(id) DO UPDATE SET activity_state='active'""",
        (ident,name,KIND,mid,src['url'],src['url']))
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
    profiles = [doc for doc in docs if doc[2]!='OTE' and identity(src,doc)]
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
    if not {'name','topic','open','city'}<=fields.keys():return
    day = descubrir.today()
    today = day.isoformat()
    try:cutoff = day.replace(year=day.year-1).isoformat()
    except ValueError:cutoff = day.replace(year=day.year-1,day=28).isoformat()
    activities = []
    for doc in docs:
        if doc[2]!='OTE':activities.extend(cards(src,doc))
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
                    directory(c,final,rows)
                    stats['local_index'] += 1
                    student.monitored(c,src,rows)
                except Exception as exc:student.monitored(c,src,exc)
                c.commit()
            sites = c.execute("""SELECT s.*,m.last_attempt,m.failures,o.id,ch.next_check_at FROM local_sites s
                LEFT JOIN monitored m ON m.url=s.url AND m.kind='local_calendar'
                LEFT JOIN organizations o ON o.website=s.url AND o.status='active' AND o.kind=?
                LEFT JOIN organization_channels ch ON ch.organization_id=o.id AND ch.url=s.url
                WHERE coalesce(ch.enabled,1)=1 ORDER BY o.id IS NULL,m.last_attempt,s.host""",(KIND,))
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
