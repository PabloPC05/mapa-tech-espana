"""Pistas de canales públicos. Solo la ficha acreditada puede crear una convocatoria."""
from collections import Counter,defaultdict
from datetime import datetime,timezone
from http.client import HTTPSConnection, HTTPException
from urllib.parse import urlsplit,urlencode
import json,os,re

import estilos

TALK=re.compile(r"\b(?:charlas?|xerrad(?:a|es)|pon[eè]ncia(?:s)?|seminari(?:o?s?)?|seminars?|talks?|tech[ -]?talks?|hitzaldi(?:a|ak)?|solasaldi(?:a|ak)?|relatorios?|faladoiros?|palestras?|coloquios?|col·loqui|keynotes?|lectures?|webinars?|mesa redonda|taula rodona)\b",re.I)
AI=re.compile(r"\b(?:ia|ai|iak|llms?|rag|genai|chatgpt|gemini|aprendizaje autom[aá]tico|machine learning|deep learning|intel(?:·l|l)?ig[eèê]ncia artificial|intelixencia artificial|artificial intelligence|adimen artifiziala|modelos? de lenguaje|agents? [di]'?ia|agentes? de ia)\b",re.I)
AGENDA=re.compile(r'\b(?:agenda|programaci[oó]n|programaci[oó]|programa|activida(?:d|des)|activitats?|events?|eventos?|esdeveniments?|ekitaldiak|calendari[os]?|meetups?|encontros?|encuentros?|topaketak)\b',re.I)
RESERVED={'i','share','intent','home','settings','search','hashtag','explore','notifications','login','messages'}
GLOBAL={'googledevgroups','googledevelopers','google','gdg','ieeeorg','ieeespain','wordpress','youtube'}
PLATFORMS={'luma.com','lu.ma','eventbrite.es','eventbrite.com','meetup.com'}


def setup(c):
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


def links_in_card(c,org,url,anchors):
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
        if not href.startswith(('https://','http://')):continue
        for target in campus_sources.websites([a],url):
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


def navigation(href,label):
    text=re.sub('[-_/]+',' ',urlsplit(href).path+' '+label)
    return bool(TALK.search(text) or AGENDA.search(text) or AI.search(text))


def initial(c):
    c.execute('DELETE FROM observed_links')
    return dict(events={r[0]:(estilos.norm(r[1]),r[2],r[3]) for r in c.execute(
        'SELECT id,name,category,status FROM events')},
        channels={r[0] for r in c.execute('SELECT id FROM organization_channels')},
        organizations={r[0] for r in c.execute('SELECT id FROM organizations')})


def observe_results(c,previous,when,config):
    """Contar solo descubrimientos que sobrevivieron a la verificación de la ficha."""
    import descubrir
    known=previous['events']
    seen={v[0] for v in known.values()}
    manual={v['id'] for v in config['events']}
    manual.update(r[0] for r in c.execute("SELECT entity_id FROM approved_sources WHERE kind='event'"))
    configured={s['url'] for group in ('directories','watch','events') for s in config.get(group,[])}
    origins=defaultdict(set)
    for eid,feed in c.execute("SELECT event,source FROM observed_links"):origins[eid].add(feed)
    by_url={url:(source,oid) for url,source,oid in c.execute(
        'SELECT url,source_url,organization_id FROM organization_channels WHERE enabled AND verified_at IS NOT NULL')}
    totals=Counter()
    discovered=dict(c.execute("SELECT url,directory FROM discovered_agendas"))
    new=[]
    for eid,name,kind,city,src,org in c.execute("""SELECT e.id,e.name,e.category,m.name,e.source_url,e.organization_id
            FROM events e LEFT JOIN municipalities m ON m.id=e.municipality_id WHERE e.status='active'
            AND e.state='confirmed' AND e.end>=? ORDER BY e.start,e.id""",(str(descubrir.today()),)):
        title=estilos.norm(name)
        if eid in manual:status='manual'
        elif eid in known:
            status=('reclasificada' if known[eid][1]!=kind else
                    'reactivada' if known[eid][2]!='active' else
                    'redescubierta' if eid in origins else 'conservada')
        else:status='repeticion' if title in seen else 'nueva'
        seen.add(title)
        totals[status]+=1
        if status in ('nueva','repeticion','reclasificada'):
            chain=sorted(origins[eid])
            channels=[u for u in chain if u in by_url and by_url[u][1]==org]
            agendas=[u for u in chain if u in discovered]
            configured_roots=[u for u in chain if u in configured]
            channel=next(iter(channels or agendas or configured_roots),None)
            directory=by_url[channel][0] if channel in channels else discovered.get(channel)
            new.append(dict(id=eid,titulo=name,tipo=kind,ciudad=city,estado=status,
                ia=bool(AI.search(name)),ficha=src,directorio=directory,canal=channel,
                origen='configurado' if channel in configured else 'descubierto' if channels or agendas else 'sin clasificar',
                recorrido=chain))
    report=dict(eventos=dict(totals),altas=new,agendas_descubiertas=len(discovered),
        canales_nuevos=sum(key not in previous['channels'] for key, in c.execute(
            "SELECT id FROM organization_channels WHERE enabled AND verified_at IS NOT NULL")),
        organizaciones_nuevas=sum(key not in previous['organizations'] for key, in c.execute(
            "SELECT id FROM organizations WHERE status='active'")))
    c.execute('INSERT INTO discovery_runs(started,report) VALUES(?,?)',(when,json.dumps(report,ensure_ascii=False)))
    c.execute("DELETE FROM discovery_runs WHERE id<=(SELECT max(id)-30 FROM discovery_runs)")
    c.execute("DELETE FROM talk_links WHERE datetime(observed)<datetime('now','-90 days')")


def metrics(c):
    import descubrir
    groups=defaultdict(set)
    titles=set()
    cities=set()
    ai=set()
    counts=Counter()
    for name,source,region,city in c.execute("""SELECT e.name,e.source_url,
           coalesce(m.region,'Sin territorio'),m.name
           FROM events e LEFT JOIN municipalities m ON m.id=e.municipality_id
           WHERE e.status='active' AND e.category='Charlas' AND e.state='confirmed' AND e.end>=?""",
           (str(descubrir.today()),)):
        label=estilos.norm(name)
        titles.add(label)
        if city:cities.add(city)
        if AI.search(name):ai.add(label)
        key=domain(source),region
        groups[key].add(label)
        counts[key]+=1
    last=c.execute('SELECT started,report FROM discovery_runs ORDER BY id DESC LIMIT 1').fetchone()
    return dict(sesiones=sum(counts.values()),titulos=len(titles),titulos_ia=len(ai),ciudades=sorted(cities),
        ultimo_ciclo=dict(inicio=last[0],**json.loads(last[1])) if last else None,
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
    group=(host=='meetup.com' and re.fullmatch(r'/(?:[a-z]{2}-[A-Z]{2}/)?[^/]+/?',path) or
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
