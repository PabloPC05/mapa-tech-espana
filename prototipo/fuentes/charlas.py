"""Pistas de canales públicos. Solo la ficha acreditada puede crear una convocatoria."""
from collections import Counter,defaultdict
from datetime import datetime,timezone
from http.client import HTTPSConnection, HTTPException
from urllib.parse import urlsplit,urlencode
import json,os,re

import estilos,descubrir,oncef
from bs4 import BeautifulSoup

TALK=re.compile(r"\b(?:charlas?|confer[eèê]nci(?:as?|es)|hitzaurreak|parladoiros?|xerrad(?:a|es)|pon[eè]ncia(?:s)?|seminari(?:o?s?)?|seminars?|talks?|tech[ -]?talks?|hitzaldi(?:a|ak)?|solasaldi(?:a|ak)?|relatorios?|faladoiros?|palestras?|coloquios?|col·loqui|keynotes?|lectures?|webinars?|mesa redonda|taula rodona)\b",re.I)
AI=re.compile(r"\b(?:ia|ai|iak|llms?|rag|genai|chatgpt|gemini|aprendizaje autom[aá]tico|machine learning|deep learning|intel(?:·l|l)?ig[eèê]ncia artificial|intelixencia artificial|artificial intelligence|adimen artifiziala|modelos? de lenguaje|agents? [di]'?ia|agentes? de ia)\b",re.I)
AGENDA=re.compile(r'\b(?:agenda|programaci[oó]n|programaci[oó]|programa|activida(?:d|des)|activitats?|events?|eventos?|esdeveniments?|ekitaldiak|calendari[os]?|meetups?|encontros?|encuentros?|topaketak)\b',re.I)
RESERVED={'i','share','intent','home','settings','search','hashtag','explore','notifications','login','messages'}
GLOBAL={'googledevgroups','googledevelopers','google','gdg','ieeeorg','ieeespain','wordpress','youtube'}
PLATFORMS={'luma.com','lu.ma','eventbrite.es','eventbrite.com','meetup.com'}


def setup(c):
    import diario
    diario.setup(c)
    oncef.setup(c)
    c.execute("""CREATE TABLE IF NOT EXISTS talk_profiles(
        channel TEXT REFERENCES organization_channels(id) ON DELETE CASCADE,
        handle TEXT,relation TEXT,url TEXT,seen TEXT,PRIMARY KEY(channel,handle))""")
    c.execute("""CREATE TABLE IF NOT EXISTS talk_links(
        channel TEXT REFERENCES organization_channels(id) ON DELETE CASCADE,
        url TEXT,source TEXT,kind TEXT,observed TEXT,PRIMARY KEY(channel,url,kind))""")
    c.execute("""CREATE TABLE IF NOT EXISTS discovery_runs(
        id INTEGER PRIMARY KEY,started TEXT NOT NULL,report TEXT NOT NULL)""")
    c.execute("""CREATE TEMP TABLE IF NOT EXISTS observed_links(
        event TEXT,source TEXT,PRIMARY KEY(event,source))""")
    c.execute("""CREATE TABLE IF NOT EXISTS school_offers(
        url TEXT PRIMARY KEY,title TEXT,dates TEXT,territory TEXT,source TEXT,quote TEXT,observed TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS social_contacts(
        organization_id TEXT NOT NULL REFERENCES organizations,kind TEXT,url TEXT,directory TEXT,seen TEXT,
        PRIMARY KEY(organization_id,url))""")
    c.execute("""CREATE TABLE IF NOT EXISTS directory_profiles(
        id TEXT PRIMARY KEY,organization_id TEXT NOT NULL REFERENCES organizations,
        handle TEXT NOT NULL,directory TEXT NOT NULL,seen TEXT NOT NULL,
        UNIQUE(organization_id,handle,directory))""")
    c.execute("""CREATE TABLE IF NOT EXISTS talk_access(
        handle TEXT PRIMARY KEY,checked TEXT NOT NULL)""")


def domain(url):
    try:return estilos.host(url).removeprefix('www.')
    except ValueError:return ''


def related(src,doc,handle,node):
    from campus_sources import institutional
    root=domain(src['url'])
    if handle in GLOBAL:return 'global'
    if root!=domain(doc[0]):return 'unconfirmed'
    if root=='gdg.community.dev':
        label=node.get('aria-label','').split(' on X')[0]
        if (urlsplit(src['url']).path.startswith('/gdg-on-campus-') and
                estilos.norm(label)==estilos.norm(src['name']) and
                urlsplit(src['url']).path.rstrip('/')==urlsplit(doc[0]).path.rstrip('/')):
            return 'club'
        return 'unconfirmed'
    if institutional(src['url'],src.get('source_url')):return 'institution'
    if root in PLATFORMS or root in ('sites.google.com','github.com'):return 'unconfirmed'
    slug=estilos.norm(handle)
    brand=estilos.norm(root.split('.')[0])
    name=estilos.norm(src['name'])
    if len(slug)>=3 and slug in (name,brand) and (
            node.find_parent('footer') or node.get('rel') and 'me' in node['rel']
            or node.find_parent(class_=re.compile('social',re.I))
            or re.search('twitter|^x$',node.get('aria-label',''),re.I)):
        return 'club'
    return 'unconfirmed'


def observe(c,src,doc):
    """Guardar el ancla original. Una cuenta general jamás acredita al club."""
    from student import supplement,now
    url,_,page=doc
    if not page or not src.get('id'):return
    for a in page.select('a[href]'):
        href=a['href'].strip()
        match=re.fullmatch(r'https?://(?:www\.|mobile\.)?(?:x|twitter)\.com/(\w{1,15})(?:/status/(\d+))?/?(?:[?#].*)?',href,re.A|re.I)
        if not match or match[1].lower() in RESERVED:continue
        handle=match[1].lower()
        kind='post' if match[2] else related(src,doc,handle,a)
        if kind!='post':
            c.execute('INSERT OR REPLACE INTO talk_profiles VALUES(?,?,?,?,?)',(src['id'],handle,kind,url,now()))
        else:
            c.execute("INSERT OR REPLACE INTO talk_links VALUES(?,?,?,?,?)",(src['id'],href,url,'embedded',now()))
        supplement(c,'organization',src['organization_id'],(url,str(a),None),'xReference',href,href if href in str(a) else str(a))


def links_in_card(c,org,url,anchors,*,social_only=False):
    """Un contacto debe estar dentro de la propia ficha del colectivo."""
    from student import channel,supplement,now,key
    import campus_sources
    for a in anchors:
        href=a['href'].strip()
        match=re.fullmatch(r'https?://(?:www\.)?(?:x|twitter)\.com/(\w{1,15})/?(?:[?#].*)?',href,re.A|re.I)
        if match:
            handle=match[1].lower()
            if handle in RESERVED:continue
            c.execute("INSERT OR REPLACE INTO directory_profiles VALUES(?,?,?,?,?)",
                (key(org,url,handle),org,handle,url,now()))
            supplement(c,'organization',org,(url,str(a),None),'xReference',handle,str(a))
            continue
        # El censo puede almacenar el usuario como www.instagram.com/club sin protocolo.
        if re.fullmatch(r'(?:www\.)?(?:instagram\.com|github\.com|linktr\.ee)/[\w.-]+/?',href,re.I):
            href='https://'+href
        if not href.startswith(('https://','http://')):continue
        platform=domain(re.sub("^http:", "https:", href))
        profiles={'linkedin.com':('LinkedIn',r'/(?:company|school)/[\w.-]+/?'),
                  'youtube.com':('YouTube',r'/(?:@[\w.-]+|(?:channel|c|user)/[\w.-]+)/?'),
                  't.me':('Telegram',r'/[a-zA-Z0-9_]{5,32}'),
                  'linktr.ee':('Linktree',r'/[a-zA-Z0-9._]+/?')}
        if platform in profiles:
            label,pattern=profiles[platform]
            if re.fullmatch(pattern,urlsplit(href).path):
                target='https://'+platform+urlsplit(href).path.rstrip('/')
                c.execute('INSERT OR REPLACE INTO social_contacts VALUES(?,?,?,?,?)',(org,label,target,url,now()))
                supplement(c,'organization',org,(url,str(a),None),'contact',target,str(a))
            continue
        if social_only:continue
        website=a
        if href!=a['href'].strip():
            from copy import copy
            website=copy(a)
            website['href']=href
        for target in campus_sources.websites([website],url):
            host=domain(target)
            if not host or host in {'wa.link','linktr.ee','docs.google.com','forms.gle','tiktok.com'}:continue
            if host=='instagram.com' and not re.fullmatch('/[a-zA-Z0-9._]+/?',urlsplit(target).path):continue
            if host=='instagram.com':target='https://www.instagram.com/'+urlsplit(target).path.strip('/')+'/'
            if host in PLATFORMS and re.search(r'/events?/|/e/',urlsplit(target).path):continue
            channel(c,org,target,url)
            supplement(c,'organization',org,(url,str(a),None),'channel',target,str(a))


def directories(c):
    return [dict(id=key,organization_id=org,name=name,url=directory,kind='social_hint',
                 source_url=directory,adapter='detail',handle=handle)
            for key,org,name,directory,handle in c.execute("""SELECT p.id,o.id,o.name,p.directory,p.handle
            FROM directory_profiles p JOIN organizations o ON p.organization_id=o.id
            WHERE o.status='active' AND datetime(p.seen)>=datetime('now','-30 days')""")]


def ownership(c):
    # La misma cuenta en entidades distintas no se asigna automáticamente.
    rows=c.execute("""SELECT p.handle,p.relation,p.channel,ch.organization_id FROM talk_profiles p
        JOIN organization_channels ch ON p.channel=ch.id JOIN organizations o ON o.id=ch.organization_id
        WHERE ch.enabled AND ch.verified_at IS NOT NULL AND o.status='active'
        AND datetime(p.seen)>=datetime('now','-30 days') ORDER BY p.handle,ch.url""")
    by_handle=defaultdict(list)
    for handle,kind,channel,org in rows:by_handle[handle].append((kind,channel,org))
    for src in directories(c):
        by_handle[src['handle']].append(('club',src['id'],src['organization_id']))
    for handle,claims in by_handle.items():
        club=next((v for v in claims if v[0]=='club'),None)
        if handle in GLOBAL:yield handle,'global',None
        elif len({v[2] for v in claims})>1:yield handle,'shared',None
        elif club:yield handle,'club',club[1]
        else:yield handle,claims[0][0],None


def recent(handles,token):
    """Solo se invoca tras la activación explícita de la API. Sin redirecciones."""
    query='('+' OR '.join('from:'+h for h in handles)+') -is:retweet has:links'
    params=urlencode({'query':query,'expansions':'author_id','tweet.fields':'entities,created_at','max_results':10})
    conn=HTTPSConnection('api.x.com',timeout=10)
    try:
        conn.request('GET','/2/tweets/search/recent?'+params,headers={'Authorization':'Bearer '+token})
        response=conn.getresponse()
        if response.status!=200:raise ValueError('Respuesta de X '+str(response.status))
        return json.loads(response.read(512000))
    finally:conn.close()


def embedded(c,src,doc,queue):
    """Los enlaces de un mensaje incrustado son pistas, nunca prueba de la convocatoria."""
    from student import now,plain,supplement
    from descubrir import public_url
    if not doc[2]:return
    handles={h for h,scope,owner in ownership(c) if scope=='club' and owner==src['id']}
    for post in doc[2].select('blockquote.twitter-tweet')[:10]:
        if not navigation(doc[0],plain(post)):continue
        links=[public_url(a['href'],doc[0]) for a in post.select('a[href]')]
        posts=[v for v in links if v and domain(v) in ('x.com','twitter.com') and
               re.fullmatch(r'/[A-Za-z0-9_]+/status/\d+/?',urlsplit(v).path)]
        if len(posts)!=1 or urlsplit(posts[0]).path.split('/')[1].lower() not in handles:continue
        for target in links:
            if not target or domain(target) not in PLATFORMS|{domain(src['url'])}:continue
            if not urlsplit(target).path.strip('/'):continue
            supplement(c,'organization',src['organization_id'],(doc[0],str(post),None),'xLink',target,str(post))
            c.execute("INSERT OR REPLACE INTO talk_links VALUES(?,?,?,?,?)",(src['id'],target,posts[0],'x',now()))
            queue(dict(src,x_signal=posts[0]),target)


def signals(c,sources,queue):
    """Admite una exportación local o una búsqueda acotada. Las entradas de X no son un canal directo."""
    from student import hold,now,supplement
    by_id={s['id']:s for s in [*sources,*directories(c)]}
    known={h:by_id[k] for h,scope,k in ownership(c) if scope=='club' and k in by_id}
    if not known:return
    path=os.getenv('OSIX_X_EXPORT')
    token=os.getenv('OSIX_X_BEARER_TOKEN')
    try:
        if path:
            with open(path,'rb') as f:raw=json.loads(f.read(1024000))
        elif os.getenv('OSIX_X_ENABLE_PAID')=='1' and token:
            times=dict(c.execute("SELECT handle,checked FROM talk_access"))
            if c.execute("SELECT 1 FROM talk_access WHERE datetime(checked)>datetime('now','-12 hours')").fetchone():return
            handles=sorted(known,key=lambda h:times.get(h,''))[:8]
            c.executemany("INSERT OR REPLACE INTO talk_access VALUES(?,?)",[(h,now())for h in handles])
            raw=recent(handles,token)
        else:return
        authors={u['id']:u['username'].lower() for u in raw.get('includes',{}).get('users',[])}
        for post in raw.get('data',[])[:60]:
            handle=authors.get(post.get('author_id'))
            if handle not in known or not re.fullmatch(r'\d+',post.get('id','')):continue
            if not (TALK.search(post['text']) or AI.search(post['text']) or AGENDA.search(post['text'])):continue
            stamp=datetime.fromisoformat(post['created_at'])
            if not stamp.tzinfo or not 0<=(datetime.now(timezone.utc)-stamp).days<15:continue
            src=known[handle]
            origin='https://x.com/'+handle+'/status/'+post['id']
            for link in post.get('entities',{}).get('urls',[])[:5]:
                target=link.get('expanded_url')
                if not target or not link.get('url') or link['url'] not in post['text']:continue
                if (not target.startswith('https://') or
                        (domain(target) not in PLATFORMS and (src['kind']=='social_hint' or domain(target)!=domain(src['url'])))) or not urlsplit(target).path.strip('/'):
                    hold(c,'event',origin,'x_target_review',dict(url=target,quote=post['text'][:600]))
                    continue
                if src['kind']!='social_hint':
                    c.execute('INSERT OR REPLACE INTO talk_links VALUES(?,?,?,?,?)',(src['id'],target,origin,'x',now()))
                supplement(c,'organization',src['organization_id'],(origin,json.dumps(post,ensure_ascii=False),None),
                           'xLink',target,json.dumps(link,ensure_ascii=False))
                queue(dict(src,x_signal=origin),target)
    except (OSError,HTTPException,ValueError,TypeError,KeyError,AttributeError) as error:
        hold(c,'source','https://api.x.com/','x_unavailable',dict(error=type(error).__name__))


def virtual_session(soup,url,bevy):
    """Bevy traduce el título del JSON-LD y a veces marca is_virtual_event=False.
    El capítulo y la URL identifican la ficha. Las dos fuentes deben coincidir en fechas.
    """
    from convocatorias import local_stamp
    slug=bevy.get('chapter_slug') or ''
    chapter=bevy.get('chapter_title') or ''
    if (not slug.startswith('gdg-on-campus-') or not slug.endswith('-spain')
            or not re.search(r', (?:Spain|España)$',chapter)
            or not urlsplit(url).path.startswith('/events/details/google-'+slug+'-presents-')
            or str(bevy.get('url')).rstrip('/')!=url.rstrip('/') or not bevy.get('id')
            or bevy.get('status')!='Published' or bevy.get('is_hidden') or not bevy.get('title')
            or bevy.get('venue_city') or bevy.get('venue_address') or bevy.get('venue_zip_code')
            or bevy.get('venue_name') and not re.fullmatch(r'virtual|online|en línea',str(bevy['venue_name']),re.I)):return
    rows=[]
    for script in soup.select('script[type="application/ld+json"]'):
        try:rows.extend((record,str(script.string)) for record in descubrir.events(json.loads(script.string)))
        except (ValueError,TypeError):continue
    if len(rows)!=1:return
    data,raw=rows[0]
    place=data.get('location')
    if (data.get('eventAttendanceMode')!='https://schema.org/OnlineEventAttendanceMode'
            or data.get('eventStatus')!='https://schema.org/EventScheduled'
            or not isinstance(place,dict) or place.get('@type')!='VirtualLocation'
            or str(data.get('url',url)).rstrip('/')!=url.rstrip('/')):return
    a,b=bevy.get('start_date_iso'),bevy.get('end_date_iso')
    if not a or not b or a!=data.get('startDate') or b!=data.get('endDate'):return
    try:
        start,end=local_stamp(a,{}),local_stamp(b,{})
        if not start or not end or datetime.fromisoformat(b)<datetime.fromisoformat(a) or end<start:return
    except (TypeError,ValueError,OverflowError):return
    title=bevy['title']
    desc=BeautifulSoup(bevy.get('description') or '','html.parser').get_text(' ',strip=True)
    label=title+' '+desc[:320]
    if re.search(r'\b(?:workshop|taller|obradoiro)\b',label,re.I):kind='Talleres'
    elif re.search(r'\b(?:hackathon|hackatón)\b',title,re.I):kind='Hackathons'
    elif TALK.search(title) or is_presentation(bevy):kind='Charlas'
    else:kind='Meetups'
    item=dict(name=chapter+' · '+title,organizer=chapter,city=None,modality='online',
        region='España',start=start,end=end,startAt=a,endAt=b,type=kind,
        origin=estilos.host(url),url=url,sourceId='gdg-'+str(bevy['id']))
    if bevy.get('registration_required'):item['registration']=dict(url=url)
    return item,raw


def is_presentation(event):
    """El título del capítulo a menudo omite el formato anunciado en el detalle."""
    from bs4 import BeautifulSoup
    from student import plain
    body=plain(BeautifulSoup(event.get('description') or '', 'html.parser'))
    if re.search(r'\b(?:workshop|taller|hackathon|competition|concurso|curso)\b',body+' '+str(event.get('title')),re.I):
        return False
    return bool(re.search(r'\b(?:(?:esta |la )?(?:charla|ponencia|conferencia)|this talk|talk by|session by|xerrada|faladoiro|hitzaldia)\b',body,re.I))


def listing(href,label=''):
    """Los archivos editoriales conducen a fichas, el archivo no es una convocatoria."""
    name=urlsplit(href).path.rstrip('/').split('/')[-1]
    return navigation(href,label) or bool(re.fullmatch(
        r'noticias|notícies|novas|actualidad|actualitat|actualidade|news|berriak|blog|event-list|upcoming',
        name,re.I))


def navigation(href,label):
    text=re.sub('[-_/]+',' ',urlsplit(href).path+' '+label)
    return bool(TALK.search(text) or AGENDA.search(text) or AI.search(text))


def coverage(c):
    """Medir municipios por INE. Un evento en línea no añade una ciudad."""
    return {table:{tuple(r) for r in c.execute(f"""SELECT DISTINCT m.id,m.province,m.region
        FROM {table} t JOIN municipalities m ON t.municipality_id=m.id
        WHERE t.status='active' {extra}""",args)}
        for table,extra,args in [('organizations','',()),
            ('events',"AND t.state='confirmed' AND coalesce(t.end,t.start)>=?",(str(descubrir.today()),))]}


def coverage_delta(c,previous):
    results={}
    for table,areas in coverage(c).items():
        old=previous.get('geography',{}).get(table,set())
        results[table]={}
        for i,key in enumerate(('municipios','provincias','territorios')):
            current={row[i] for row in areas if row[i]}
            before={row[i] for row in old if row[i]}
            results[table][key]=dict(total=len(current),altas=sorted(current-before),bajas=sorted(before-current))
    return results


def initial(c):
    c.execute('DELETE FROM observed_links')
    return dict(events={r[0]:(estilos.norm(r[1]),r[2],r[3]) for r in c.execute(
        'SELECT id,name,category,status FROM events')},
        geography=coverage(c),concertadas=oncef.known(c),
        channels={r[0] for r in c.execute('SELECT id FROM organization_channels')},
        organizations={r[0] for r in c.execute('SELECT id FROM organizations')},
        offers={estilos.norm(r[0]) for r in c.execute('SELECT title FROM school_offers')})


def observe_results(c,previous,when,config,*,periodic=False):
    """Contar solo descubrimientos que sobrevivieron a la verificación de la ficha."""
    import descubrir
    known=previous['events']
    seen={v[0] for v in known.values()}
    manual={v['id'] for v in config['events']}
    manual.update(r[0] for r in c.execute("SELECT entity_id FROM approved_sources WHERE kind='event'"))
    configured={s['url'] for group in ('directories','watch','events') for s in config.get(group,[])}
    direct={s['url'] for group in ('directories','watch','events') for s in config.get(group,[])
            if s.get('id') or s.get('adapter') in ('program','congreso_estudiantes','filosofia','cyberlehia')}
    direct.update(url for directory in config.get('directories',[]) for url in directory.get('links',[]))
    configured.update(direct)
    origins=defaultdict(set)
    for eid,feed in c.execute("SELECT event,source FROM observed_links"):origins[eid].add(feed)
    by_url={(url,oid):source for url,source,oid in c.execute(
        'SELECT url,source_url,organization_id FROM organization_channels WHERE enabled AND verified_at IS NOT NULL')}
    totals=Counter()
    discovered=dict(c.execute("SELECT url,directory FROM discovered_agendas WHERE datetime(seen)>=datetime('now','-15 days')"))
    channel_totals=defaultdict(Counter)
    new=[]
    sightings=[]
    for eid,name,kind,city,src,org in c.execute("""SELECT e.id,e.name,e.category,m.name,e.source_url,e.organization_id
            FROM events e LEFT JOIN municipalities m ON m.id=e.municipality_id WHERE e.status='active'
            AND e.state='confirmed' AND coalesce(e.end,e.start)>=? ORDER BY e.start,e.id""",(str(descubrir.today()),)):
        title=estilos.norm(name)
        if eid in manual:status='manual'
        elif eid in known:
            status=('titulo_modificado' if known[eid][0]!=title else
                    'reclasificada' if known[eid][1]!=kind else
                    'reactivada' if known[eid][2]!='active' else
                    'redescubierta' if eid in origins else 'conservada')
        else:status='repeticion' if title in seen else 'nueva'
        seen.add(title)
        totals[status]+=1
        chain=sorted(origins[eid])
        channels=[u for u in chain if (u,org) in by_url]
        agendas=[u for u in chain if u in discovered]
        configured_roots=[u for u in chain if u in configured]
        channel=next(iter(channels or agendas or configured_roots),None)
        directory=by_url[channel,org] if channel in channels else discovered.get(channel)
        if not channel and any(domain(u)=='x.com' for u in chain):
            channel=next(u for u in chain if domain(u)=='x.com')
        if eid in manual:origin='manual'
        elif src in configured or channel in direct:origin='ficha_configurada'
        elif channel in configured:origin='indice_configurado'
        elif any(domain(u)=='x.com' for u in chain):origin='pista_x'
        elif channels or agendas:origin='descubierto'
        else:origin='sin clasificar'
        ordered=list(dict.fromkeys(u for u in (directory,channel,*chain,src) if u and u!=src))
        if channels:
            import indices_web
            ordered=indices_web.trace(c,org,channel,ordered)
        ordered.append(src)
        if directory:
            import red_estudiantil,red_nacional
            ordered=red_estudiantil.trace(c,directory)+ordered
            ordered=red_nacional.ancestry(c,ordered[0] if ordered else directory)+ordered
        if status!='conservada':channel_totals[origin][status]+=1
        entry=dict(id=eid,titulo=name,tipo=kind,ciudad=city,estado=status,
            ia=bool(AI.search(name)),ficha=src,directorio=directory,canal=channel,
            origen=origin,recorrido=ordered)
        if eid in origins or status in ('manual','nueva','repeticion'):sightings.append(entry)
        if status in ('nueva','repeticion','reclasificada','titulo_modificado'):new.append(entry)
    import diario
    diario.stage(c,when,sightings)
    found_offers={estilos.norm(r['title']):r for r in offers(c)}
    fresh=[r for k,r in found_offers.items() if k not in previous.get('offers',set())]
    report=dict(modo='sondeo' if periodic else 'completo',cobertura=coverage_delta(c,previous),eventos=dict(totals),altas=new,agendas_descubiertas=len(discovered),
        concertadas=oncef.metrics(c,previous.get('concertadas',set())),
        reservas=dict(titulos=len(found_offers),nuevos=len(fresh),nuevos_ia=sum(bool(AI.search(r['title'])) for r in fresh),
                      fuentes=[r['url'] for r in fresh]),
        por_origen=dict(channel_totals),pendientes_fecha=c.execute(
            "SELECT count(*) FROM events WHERE status='active' AND state='pending'").fetchone()[0],
        fuentes_enlazadas=dict(c.execute('''SELECT kind,count(DISTINCT url) FROM talk_links
            WHERE datetime(observed)>datetime('now','-7 days') GROUP BY kind''')),
        canales_nuevos=sum(key not in previous['channels'] for key, in c.execute(
            "SELECT id FROM organization_channels WHERE enabled AND verified_at IS NOT NULL")),
        organizaciones_nuevas=sum(key not in previous['organizations'] for key, in c.execute(
            "SELECT id FROM organizations WHERE status='active'")))
    c.execute('INSERT INTO discovery_runs(started,report) VALUES(?,?)',(when,json.dumps(report,ensure_ascii=False)))
    c.execute("DELETE FROM discovery_runs WHERE id<=(SELECT max(id)-30 FROM discovery_runs)")
    c.execute("DELETE FROM talk_links WHERE datetime(observed)<datetime('now','-90 days')")


def metrics(c):
    import descubrir,red_estudiantil,diario,indices_web,red_nacional,agendas_json
    groups=defaultdict(set)
    titles=set()
    cities=set()
    ai=set()
    counts=Counter()
    for name,source,region,city in c.execute("""SELECT e.name,e.source_url,
           coalesce(m.region,'Sin territorio'),m.name
           FROM events e LEFT JOIN municipalities m ON m.id=e.municipality_id
           WHERE e.status='active' AND e.category='Charlas' AND e.state='confirmed' AND coalesce(e.end,e.start)>=?""",
           (str(descubrir.today()),)):
        label=estilos.norm(name)
        titles.add(label)
        if city:cities.add(city)
        if AI.search(name):ai.add(label)
        key=domain(source),region
        groups[key].add(label)
        counts[key]+=1
    last=c.execute('SELECT started,report FROM discovery_runs ORDER BY id DESC LIMIT 1').fetchone()
    full=c.execute("""SELECT started,report FROM discovery_runs
        WHERE coalesce(json_extract(report,'$.modo'),'completo')='completo' ORDER BY id DESC LIMIT 1""").fetchone()
    import destinos
    return dict(destinos=destinos.metrics(c),agendas_json=agendas_json.metrics(c),novedades_diarias=diario.metrics(c),red_nacional=red_nacional.metrics(c),indices_web=indices_web.metrics(c),red=red_estudiantil.metrics(c),sesiones=sum(counts.values()),titulos=len(titles),titulos_ia=len(ai),ciudades=sorted(cities),
        ultimo_ciclo=dict(inicio=last[0],**json.loads(last[1])) if last else None,
        ultimo_barrido=dict(inicio=full[0],**json.loads(full[1])) if full and full!=last else None,
        oportunidades_para_centros=len(offers(c)),perfiles_x=dict(Counter(k for h,k,_ in ownership(c))),
        desglose=[dict(canal=a,territorio=b,titulos=len(v),sesiones=counts[a,b])for (a,b),v in sorted(groups.items())])


def platform(c,src,doc,node,target,host):
    from student import now,plain,channel,supplement,same_landing
    import campus_sources
    if not same_landing(src['url'],doc[0]) or campus_sources.institutional(src['url'],src.get('source_url')):return
    path=urlsplit(target).path
    owner=estilos.norm(src['name'])
    slug=estilos.norm(path.rstrip('/').split('/')[-1])
    c.execute('INSERT OR REPLACE INTO talk_links VALUES(?,?,?,?,?)',(src['id'],target,doc[0],'platform',now()))
    # Un enlace a una ficha individual de Luma se trata siempre como detalle.
    profile=(host in ('lu.ma','luma.com') and not urlsplit(target).query
             and re.fullmatch(r'/(?:user/)?[a-zA-Z0-9._-]+/?',path)
             and not re.fullmatch(r'/[a-zA-Z0-9]{8}/?',path)
             and re.search(r'\b(?:agenda|calendari[oa]?|calendar|próximos eventos|upcoming events)\b',plain(node),re.I)
             and slug==owner and len(owner)>=5)
    group=(profile or host=='meetup.com' and re.fullmatch(r'/(?:[a-z]{2}-[A-Z]{2}/)?[^/]+/?',path) or
           host.startswith('eventbrite.') and path.startswith('/o/'))
    if not group or len(owner)<3 or owner not in (slug,re.sub('[0-9]+$','',slug)):return
    channel(c,src['organization_id'],target,doc[0])
    supplement(c,'organization',src['organization_id'],(doc[0],str(node),'a[href]'),'calendar',target,str(node))


def school_offer(c,url,row):
    """La reserva de una visita no acredita municipio, horario ni celebración."""
    import descubrir,programas
    from student import now
    body=row.get('description') or ''
    c.execute('DELETE FROM school_offers WHERE url=?',(url,))
    if (not isinstance(row.get('location'),dict) or not isinstance(body,str) or not isinstance(row.get('name'),str)
            or not str(row.get('eventStatus','EventScheduled')).endswith('EventScheduled')
            or re.search('cancelad[ao]|aplazad[ao]|suspendid[ao]',body+' '+row['name'],re.I)):return
    if not (re.search(r'Actividad adecuada para público:.{0,340}(?:ESO|Bach|FP|[ºª] de EP)',body,re.I)
            and 'PONENTE:' in body and 'Centro educativo'==(row.get('location') or {}).get('name')
            and re.search(r'acordará con el centro|según su disponibilidad',body,re.I)):return
    block=re.search(r'ZONA GEOGRÁFICA(.{1,440}?)FECHAS DISPONIBLES:(.{1,415}?)Posibilidad de evento',body,re.S)
    if not block or not re.search(r'(Comunidad de Madrid|Madrid ciudad)',block[1]):return
    dates=[programas.day(m[0]) for m in re.finditer(programas.DATE,block[2])]
    if not dates or not all(dates):return
    if (str(min(dates)),str(max(dates)))!=(descubrir.iso_day(row.get('startDate')),descubrir.iso_day(row.get('endDate'))):return
    c.execute('INSERT INTO school_offers VALUES(?,?,?,?,?,?,?)',(url,row['name'],json.dumps(sorted(set(map(str,dates)))),
        'Comunidad de Madrid','URJC',body,now()))


def offers(c):
    import descubrir
    if not c.execute("SELECT 1 FROM sqlite_master WHERE name='school_offers'").fetchone():return []
    result=[]
    for url,title,dates,zone,name in c.execute("""SELECT url,title,dates,territory,source FROM school_offers
           WHERE datetime(observed)>=datetime('now','-7 days') AND NOT EXISTS
           (SELECT 1 FROM events e WHERE e.source_url=school_offers.url AND e.status='active')"""):
        upcoming=[t for t in json.loads(dates) if t>=str(descubrir.today())]
        if upcoming:result.append(dict(url=url,title=title,source=name+' · Solicitud para centros',city=zone,
            start=upcoming[0],end=upcoming[-1],availableDates=upcoming,kind='Visita bajo reserva'))
    return sorted(result,key=lambda r:(not bool(AI.search(r['title'])),r['start'],r['url']))


def chapter(c,src,doc,queue):
    """Los próximos eventos de un capítulo tienen prioridad sobre el archivo mensual."""
    from student import destination,supplement,json_quote,organizer_matches
    from zoneinfo import ZoneInfo
    import descubrir
    node=doc[2].find('script',id='__NEXT_DATA__')
    if not node or not node.string:return
    raw=str(node.string)
    try:
        props=json.loads(raw)['props']['pageProps']
        group=props['chapterData']
        entries=props['customBlockData']['prefetchedData']
        if (not group.get('id') or destination(group['url'])!=destination(src['url'])
                or destination(group['url'])!=destination(doc[0])
                or estilos.norm(group['title'])!=estilos.norm(src['name'])):return
    except (TypeError,KeyError,ValueError,AttributeError):return
    def walk(obj):
        if isinstance(obj,dict):
            if obj.get('chapter_id')==group['id'] and obj.get('start_date'):yield obj
            else:
                for v in obj.values():yield from walk(v)
        elif isinstance(obj,list):
            for v in obj:yield from walk(v)
    past=[]
    today=descubrir.today()
    for item in walk(entries):
        url=descubrir.public_url(item.get('url'),doc[0])
        if not url or not item.get('title') or not organizer_matches(c,src,dict(url=url)):continue
        if item.get('is_hidden') or item.get('status') in ('Cancelled','Canceled','Draft'):continue
        try:
            stamp=datetime.fromisoformat(item['start_date'])
            if not stamp.tzinfo:continue
            day=stamp.astimezone(ZoneInfo('Europe/Madrid')).date()
        except (ValueError,TypeError,OverflowError):continue
        if day>=today:
            queue(dict(src,_upcoming=str(day)),url)
        elif (today-day).days<=365:past.append((day,url,item['start_date']))
    if past:
        day,target,stamp=max(past)
        ident=src['organization_id']
        last=c.execute('SELECT last_activity_at FROM organizations WHERE id=?',(ident,)).fetchone()
        if last and (not last[0] or last[0]<str(day)):
            # El archivo prueba actividad pública del capítulo, no asistencia ni aforo.
            supplement(c,'organization',ident,(doc[0],raw,None),'lastActivityAt',str(day),json_quote(raw,stamp))
            supplement(c,'organization',ident,(doc[0],raw,None),'activityListing',target,json_quote(raw,target))
            c.execute("""UPDATE organizations SET last_activity_at=?,activity_state='active'
                         WHERE id=? AND status='active'""",(str(day),ident))


def future_review(c,src,doc):
    """Texto libre con indicios de fecha. No derivar sede, inscripción o día de una mención."""
    from student import hold,plain
    import descubrir,evidencia
    url,text,soup=doc
    if not soup:return
    candidates=[]
    for card in soup.select('article,.event-card,[itemtype$="/Event"]')[:35] or [soup.find('main') or soup]:
        excerpt=plain(card)
        if not (TALK.search(excerpt) or AI.search(excerpt) or re.search(r'\b(?:meetup|taller|datathon|workshop|hackathon|CTF)\b',excerpt,re.I)):continue
        stamp=next((x['datetime'] for x in card.select('time[datetime]')
                   if (descubrir.iso_day(x['datetime']) or '')>=str(descubrir.today())),None)
        point=0
        if not stamp:
            for pattern in evidencia.DATES:
                for m in pattern.finditer(excerpt):
                    try:_,end=evidencia.interval(m.group())
                    except (ValueError,TypeError):continue
                    if end>=descubrir.today():
                        point=m.start()
                        stamp=m.group()
                        break
                if stamp:break
        if not stamp:
            match=re.search(r'\b(?:20\d\d-\d\d-\d\d|\d{1,2}[/-]\d{1,2}[/-]20\d\d)\b',excerpt)
            if match:
                try:
                    value=match[0].replace('/','-')
                    day=datetime.strptime(value,'%Y-%m-%d' if len(value.split('-')[0])==4 else '%d-%m-%Y').date()
                    if day>=descubrir.today():point=match.start();stamp=match[0]
                except ValueError:pass
        if stamp:
            candidates.append((card,excerpt,stamp))
            hold(c,'event',url,'future_unstructured',dict(organization=src.get('organization_id'),
                 quote=excerpt[max(point-120,0):point+230],stamp=stamp,channel=src.get('_channel') or src.get('url',url)))

    # Una sola noticia futura, con fecha visible. Nada de menús, archivos o portadas.
    if len(candidates)!=1:return
    card,excerpt,stamp=candidates[0]
    if (stamp not in excerpt or len(excerpt)>18000 or len(card.select('h1'))>1 or
            re.search(r'\b(?:cancelad[ao]|aplazad[ao]|suspendid[ao]|cancelled|postponed)\b',excerpt,re.I)):return
    position=excerpt.find(stamp)
    if evidencia.non_event_date(excerpt,position,position+len(stamp)):return
    result=evidencia.analyze(c,excerpt,'event',evidencia.registration_links(card,url))
    if result:
        hold(c,'event',url,'model_review',dict(fields=result,channel=src.get('_channel'),
             organization=src.get('organization_id'),source=url))


def social_links(c):
    """Referencias públicas de contacto, fuera de la cola de descargas."""
    if not c.execute("SELECT 1 FROM sqlite_master WHERE name='directory_profiles'").fetchone():return {}
    ids={row[0]:row[1] for row in c.execute('SELECT id,organization_id FROM organization_channels')}
    ids.update({d['id']:d['organization_id'] for d in directories(c)})
    links=defaultdict(list)
    for org,kind,url in c.execute('''SELECT organization_id,kind,url FROM social_contacts
            WHERE datetime(seen)>=datetime('now','-30 days') AND url IN
             (SELECT url FROM social_contacts GROUP BY url HAVING count(DISTINCT organization_id)=1)
             ORDER BY url'''):
        links[org].append(dict(kind=kind,url=url))
    for handle,kind,owner in ownership(c):
        if kind=='club' and owner in ids:
            links[ids[owner]].append(dict(kind='x',url='https://x.com/'+handle))
    return links


def card_fields(page):
    """Metadatos visibles de una única sesión. Un enlace de alta o el pie no aportan fecha."""
    from student import plain
    head=page.h1
    main=head.find_parent(['article','main']) or page
    labels={'date':r'fecha(?: y hora)?|data(?: i hora)?|día|date|eguna',
            'where':r'lugar|lloc|lugar de celebración|localización|location|venue|lekua',
            'by':r'organiza|organizado por|organitza|organised by|organized by|antolatzailea',
            'speaker':r'ponente|speaker|relator|ponent|hizlaria|palestrante'}
    fields=defaultdict(set)
    for key,css in [('date','i.fa-calendar, i.fa-calendar-alt, i.fa-calendar-days'),
                    ('where','i.fa-map-marker-alt, i.fa-location-dot, i.fa-map-marker')]:
        for icon in main.select(css):
            if not icon.find_parent(['nav','aside','footer']):fields[key].add(plain(icon.parent))
    for node in main.select('p,li,div,dt,th'):
        if node.find_parent(['aside','nav','footer']) or node.find(['div','li','p','dt','th']):continue
        line=plain(node)
        if len(line)>250:continue
        for key,label in labels.items():
            m=re.fullmatch(r'(?:'+label+r')\s*:\s*(.+)',line,re.I)
            if m:fields[key].add(m[1].strip())
            elif node.name in ('dt','th') and re.fullmatch(r'(?:'+label+r')\s*:?',line,re.I):
                value=node.find_next_sibling()
                if value and value.name==('dd' if node.name=='dt' else 'td'):
                    fields[key].add(plain(value))
    if any(len(fields[k])!=1 for k in ('date','where','speaker')) or len(fields['by'])>1:return
    return {k:next(iter(v)) for k,v in fields.items() if v}


def card_date(day):
    import evidencia
    m=re.fullmatch(r'(.+?)(?:,?\s+(?:(?:a las|a les|de|ás|at)\s+)?(\d\d?:\d\d)(?:\s*(?:[-–]|a|to)\s*(\d\d?:\d\d))?\s*h?)?',day,re.I)
    if not m:return
    try:
        stamp,last=evidencia.interval(m[1])
        start,end=[datetime.strptime(t,'%H:%M').time() if t else None for t in (m[2],m[3])]
    except ValueError:return
    if stamp!=last or (end and end<=start):return
    return stamp,start,end


def club_card(c,src,doc):
    """Tarjeta de ponencia con calendario, ponente y lugar explícitos en la propia web."""
    import descubrir,geografia,panorama,rastreo,campus_sources
    from student import plain,supplement,organizer_matches,hold
    url,text,page=doc
    home=src.get('_channel')
    if (src.get('adapter')!='detail' or not home or src.get('x_signal')
            or domain(url)!=domain(home) or domain(home) in PLATFORMS
            or campus_sources.institutional(home,src.get('source_url'))
            or len(page.select('h1'))!=1):return
    parts=card_fields(page)
    if not parts or not all(v and v in text for v in parts.values()):return
    title=plain(page.h1)
    if not (6<len(title)<=170 and title in text):return
    day,where=parts['date'],parts['where']
    parsed=card_date(day)
    if not parsed or not re.search(r'\w{2}',parts['speaker']):return
    stamp,start,end=parsed
    if re.search(r'\b(?:cancelad[ao]|cancel·lat|ajornat|aplazad[ao]|adiad[ao]|postponed|cancelled|suspendid[ao]|en línea|en liña|virtual|online)\b',
                 re.sub(r'\binscripci[oó]n online\b','',text,flags=re.I),re.I):return
    # El dominio solo no demuestra que la asociación anuncie un acto propio.
    brand=src['name'].split(' (')[0].strip()
    if len(brand)<4:return
    if parts.get('by'):
        if estilos.norm(parts['by']) not in {estilos.norm(brand),estilos.norm(src['name'])}:return
        if not TALK.search(title):return
    elif not re.search(r'(?<!\w)'+re.escape(brand)+r'(?!\w)',title,re.I):return
    if not organizer_matches(c,src,dict(url=url,organizer=src['name'])):return
    oid=src['organization_id']
    today=descubrir.today()
    if stamp<today:
        if (today-stamp).days<=365:
            last=c.execute('SELECT last_activity_at FROM organizations WHERE id=?',(oid,)).fetchone()
            if last and (not last[0] or last[0]<str(stamp)):
                supplement(c,'organization',oid,doc,'lastActivityAt',str(stamp),day)
                supplement(c,'organization',oid,doc,'activityListing',url,title)
                c.execute("UPDATE organizations SET last_activity_at=?,activity_state='active' WHERE id=? AND status='active'",
                          (str(stamp),oid))
        return True
    # La ciudad ha de leerse en un segmento de la sede, nunca heredarse de la asociación.
    cities={}
    for segment in re.split(r'[,;·]',where):
        matches=re.fullmatch(r'(?:EPS |Campus (?:de )?)?([\w À-ÿ-]+?)(?: \([A-Z0-9]+\))?',segment.strip())
        if not matches:continue
        city=geografia.canonical_city(matches[1])
        if city:cities[city]=matches[1]
    if len(cities)!=1 or src.get('club_city') and geografia.canonical_city(src['club_city']) not in cities:
        hold(c,'event',url,'venue_review',dict(title=title,quote=where,date=day))
        return True
    city,quote=next(iter(cities.items()))
    import conectores
    if conectores.local_city(where,city)!=city:
        hold(c,'event',url,'venue_review',dict(title=title,quote=where,date=day))
        return True
    if (stamp-today).days>365:return
    category=panorama.category(title)
    if category=='Conferencias':category='Charlas'
    event=dict(name=title,url=url,city=city,type=category,start=str(stamp),end=str(stamp),
               place=dict(venue=where,source=url))
    if start:event['startAt']=datetime.combine(stamp,start).isoformat()
    if end:event['endAt']=datetime.combine(stamp,end).isoformat()
    fields={k:(event[k],day) for k in ('start','end','startAt','endAt') if k in event}
    fields.update(name=(title,title),city=(city,quote),eligibility=('organizer',parts.get('by',title)),
                  **{'place.venue':(where,where),'speaker':(parts['speaker'],parts['speaker'])})
    rastreo.session(c,oid,event,doc,fields,single=True)
    return True
