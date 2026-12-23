"""Ingesta estudiantil. El material original se queda en SQLite."""
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from concurrent.futures import ThreadPoolExecutor
from bs4 import BeautifulSoup
import json,re
import estilos, geografia, db, descubrir

ROOT=Path(__file__).parent
CONFIG=ROOT/'student.json'
TABLE={'organization':'organizations','startup':'startups','event':'events'}
def now():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()

def key(*parts):
    return sha256(json.dumps(parts,sort_keys=True,ensure_ascii=False).encode()).hexdigest()[:24]

def plain(node):
    return ' '.join(' '.join(node.stripped_strings).split())

def document(url):
    html,final=estilos.fetch(url,binary=True)
    if isinstance(html,bytes):
        encoding='iso-8859-15' if b'iso-8859-15' in html[:6000].lower() else 'cp1252' if re.search(br'charset=["\s\']*(?:iso-8859-1|windows-1252)',html[:6000],re.I) else 'utf8'
        html=html.decode(encoding,'replace')
    soup=BeautifulSoup('' if html.lstrip().startswith('<?xml') else html,'html.parser')
    return final,plain(soup),soup

def setup(c):
    for sql in [
        'CREATE TABLE IF NOT EXISTS documents(digest TEXT PRIMARY KEY,body TEXT NOT NULL)',
        'CREATE TABLE IF NOT EXISTS activity(organization_id TEXT REFERENCES organizations, event_id TEXT REFERENCES events, day TEXT, PRIMARY KEY(organization_id,event_id))',
        'CREATE TABLE IF NOT EXISTS review_queue(id TEXT PRIMARY KEY, kind TEXT, source TEXT, reason TEXT, draft TEXT, created TEXT)',
        'CREATE TABLE IF NOT EXISTS startup_contacts(startup_id TEXT PRIMARY KEY REFERENCES startups,email TEXT NOT NULL,authorized_at TEXT NOT NULL)',
        'CREATE TABLE IF NOT EXISTS website_checks(startup_id TEXT PRIMARY KEY REFERENCES startups,checked_at TEXT,result TEXT)',
        'CREATE INDEX IF NOT EXISTS proof_lookup ON evidence(document_sha256,field_path)',
        'CREATE TABLE IF NOT EXISTS student_runs(revision TEXT PRIMARY KEY, published_at TEXT,counts TEXT)']:
        c.execute(sql)

    import operacion,revision
    operacion.setup(c)
    revision.setup(c)

def hold(c,kind,source,reason,row):
    import revision
    revision.hold(c,kind,source,reason,row)

def proof(c,kind,ident,doc,field,value,quote):
    url,text,selector=doc
    structured=isinstance(selector,str)
    if not quote or quote not in text:raise ValueError('Falta cita literal de '+field)
    digest=sha256(text.encode()).hexdigest()
    c.execute('INSERT OR IGNORE INTO documents VALUES(?,?)',(digest,text))
    col=kind+'_id'
    data=json.dumps(value,ensure_ascii=False,sort_keys=True)
    existing=c.execute(f'''SELECT id FROM evidence WHERE {col}=? AND field_path=?
        AND value_json=? AND document_sha256=? AND source_url=? AND coalesce(quote,selector)=?''',
        (ident,field,data,digest,url,selector if structured else quote)).fetchone()
    if existing:return existing[0]
    return c.execute(f'''INSERT INTO evidence({col},field_path,value_json,source_url,fetched_at,document_sha256,method,quote,selector)
        VALUES(?,?,?,?,?,?,?,?,?)''',(ident,field,data,url,now(),digest,
        'structured' if structured else 'literal',None if structured else quote,selector if structured else None)).lastrowid

def verify(c,kind,ident,doc,fields):
    ids=[proof(c,kind,ident,doc,field,value,quote) for field,(value,quote) in fields.items()]
    t=now()
    checked='checked' if kind=='event' else 'checked_at'
    table=TABLE[kind]
    c.execute(f"""UPDATE {table} SET status='active',status_reason=NULL,{checked}=?,verified_at=?,updated_at=? WHERE id=?""",(t,t,t,ident))
    payload=json.dumps({f:v for f,(v,_) in fields.items()},ensure_ascii=False,sort_keys=True)
    col=kind+'_id'
    latest=c.execute(f"SELECT id,payload FROM revisions WHERE {col}=? AND actor='student' ORDER BY id DESC LIMIT 1",(ident,)).fetchone()
    if latest and latest['payload']==payload:
        revision=latest['id']
    else:
        revision=c.execute(f"""INSERT INTO revisions({col},status,reason,actor,payload)
            VALUES(?,'active','evidence','student',?)""",(ident,payload)).lastrowid
    c.executemany('INSERT OR IGNORE INTO revision_evidence VALUES(?,?)',[(revision,i) for i in ids])

def university(c,name,url=None):
    if not name:return None
    ident=key('uni',estilos.norm(name))
    c.execute('INSERT OR IGNORE INTO universities VALUES(?,?,?)',(ident,name,url))
    return ident

def town(c,city):
    if not city:return None
    rows=c.execute('SELECT id FROM municipalities WHERE name=?',(city,)).fetchall()
    return rows[0][0] if len(rows)==1 else None

def channel(c,ident,url,source,adapter=None):
    try:domain=estilos.host(url).removeprefix('www.')
    except ValueError:return
    kind={'luma.com':'luma','lu.ma':'luma','instagram.com':'instagram','meetup.com':'meetup',
          'github.com':'github','eventbrite.es':'eventbrite','eventbrite.com':'eventbrite'}.get(domain,'website')
    if urlsplit(url).path.endswith('.ics'):kind='ical'
    c.execute('''INSERT INTO organization_channels(id,organization_id,kind,url,adapter,source_url,verified_at,enabled,next_check_at)
        VALUES(?,?,?,?,?,?,?,1,?) ON CONFLICT(id) DO UPDATE SET verified_at=excluded.verified_at,source_url=excluded.source_url''',
        (key(ident,url),ident,kind,url,adapter or kind,source,now(),now()))

def organization(c,doc,name,kind,quote,uni=None,city=None,links=(),ident=None):
    url,text,_=doc
    if not name or len(name)>170 or quote not in text:raise ValueError('Nombre de grupo sin respaldo')
    ident=ident or key(kind,uni,estilos.norm(name))
    if c.execute("SELECT 1 FROM organizations WHERE id=? AND status='archived'",(ident,)).fetchone():return ident
    uid=university(c,uni)
    site=next((x for x in links if x.startswith('https://') and not re.search(r'instagram.com|github.com',x)),None)
    c.execute('''INSERT INTO organizations(id,name,kind,university_id,municipality_id,source_url,website)
        VALUES(?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET website=excluded.website,municipality_id=excluded.municipality_id,
        name=excluded.name,university_id=excluded.university_id,source_url=excluded.source_url''',
        (ident,name,kind,uid,town(c,city),url,site))
    verify(c,'organization',ident,doc,{'eligibility':(kind,quote),'name':(name,quote)})
    for link in links:channel(c,ident,link,url)
    return ident

def directories(c,src,doc):
    url,text,soup=doc
    kind=src['adapter']
    if kind=='ieee':
        if 'Ramas de Estudiantes' not in text:raise ValueError('Índice IEEE desconocido')
        for node in soup.select('.tmm_member .tmm_names'):
            name=plain(node)
            links=[a['href'] for a in node.find_parent(class_='tmm_member').select('a[href^="https://"]')]
            organization(c,doc,'IEEE · '+name,'IEEE Student Branch',name,name,links=links)
    elif kind=='upm':
        if 'Asociaciones de estudiantes' not in text:raise ValueError('Índice UPM desconocido')
        for node in soup.select('.jet-listing-grid__item'):
            title=node.select_one('h3.jet-listing-dynamic-field__content')
            if not title:continue
            links=[a['href'] for a in node.select('a[href^="https://"]') if not re.search('twitter.com|facebook.com|linkedin.com|x.com/|youtube.com|discord.gg',a['href'])]
            organization(c,doc,plain(title),'Asociación estudiantil',plain(title),'Universidad Politécnica de Madrid','Madrid',links)
    elif kind=='gdg':
        script=next(x.string for x in soup.select('script') if x.string and 'localChapters =' in x.string)
        rows=json.JSONDecoder().raw_decode(script,re.search(r'localChapters\s*=\s*',script).end())[0]
        for row in rows:
            if row.get('country')!='Spain' or not row.get('url','').startswith('https://gdg.community.dev/gdg-on-campus-'):continue
            link=row['url']
            city=geografia.CITY_KEYS.get(estilos.norm(row['city'].split(',')[0]))
            try:
                chapter=document(link)
                name=plain(chapter[2].title)
                name=re.sub(r'^Google Developer Groups\s*(?:[|–—:-]\s*)?','',name)
                if 'GDG on Campus' not in name or chapter[0].rstrip('/')!=link.rstrip('/'):raise ValueError('Capítulo sin confirmar')
                organization(c,chapter,name,'GDG on Campus',name,name.split(' - ')[0].removeprefix('GDG on Campus '),city,[link],key('gdg',link))
            except Exception as exc:hold(c,'organization',link,type(exc).__name__,{'city':city})
    else:
        anchored=[urljoin(url,a['href']) for a in soup.select('a[href]')]
        links=[link for link in src.get('links',[]) if link in anchored or link==url]
        organization(c,doc,src['name'],src['kind'],src['quote'],src.get('university'),src.get('city'),links,src['id'])

def monitored(c,src,doc):
    url,adapter=src['url'],src['adapter']
    c.execute('INSERT INTO attempts VALUES(?,?,?)',(url,adapter,type(doc).__name__ if isinstance(doc,Exception) else None))
    c.execute('UPDATE observations SET url=?,adapter=? WHERE adapter IS NULL',(url,adapter))
    if isinstance(doc,Exception):
        err=type(doc).__name__+(' '+str(doc)[:90] if isinstance(doc,ValueError) else '')
        c.execute('''INSERT INTO monitored VALUES(?,?,?,NULL,?,1) ON CONFLICT(url,kind) DO UPDATE SET
            failures=failures+1,last_attempt=excluded.last_attempt,error=excluded.error''',(src['url'],src['adapter'],now(),err))
        return
    c.execute('INSERT OR REPLACE INTO monitored VALUES(?,?,?,?,NULL,0)',(src['url'],src['adapter'],now(),now()))

def read(src):
    try:return document(src['url'])
    except Exception as exc:return exc

def each(c,sources,process):
    import revision,evidencia
    sources=list(sources)
    with ThreadPoolExecutor(5) as pool:
        for src,doc in zip(sources,pool.map(read,sources)):
            origin=dict(url=src['url'],adapter=src['adapter'])
            if not isinstance(doc,Exception):
                c.execute('SAVEPOINT one_source')
                token=evidencia.source.set(doc[0])
                try:
                    process(c,src,doc)
                    revision.recovered(c,origin)
                except Exception as exc:
                    c.execute('ROLLBACK TO one_source')
                    doc=exc
                    hold(c,'source',origin['url'],type(exc).__name__,{'adapter':origin['adapter']})
                finally:
                    evidencia.source.reset(token)
                    c.execute('RELEASE one_source')
            monitored(c,origin,doc)
            c.commit()
            if isinstance(doc,Exception):print(src['url'],type(doc).__name__,str(doc)[:85],flush=True)


def startup(c,src,doc):
    url,text,_=doc
    name=src['name']
    if not all(q in text for q in (name,src['program'],src['quote'])):raise ValueError('Programa o fundadores sin prueba')
    ident=key('startup',name,src['university'])
    if c.execute("SELECT 1 FROM startups WHERE id=? AND status='archived'",(ident,)).fetchone():return
    legal=document(src['legal']) if src.get('legal') else doc
    stage=src['stage']
    c.execute('''INSERT INTO startups(id,name,university_id,program_or_hackathon,founder_basis,stage,source_url,website,reconfirm_due_at)
        VALUES(?,?,?,?,'student',?,?,?,datetime('now','+6 months')) ON CONFLICT(id) DO NOTHING''',
        (ident,name,university(c,src['university']),src['program'],stage,url,src.get('website')))
    proof(c,'startup',ident,legal,'stage',stage,src.get('legalQuote') or src['stageQuote'])
    verify(c,'startup',ident,doc,dict(eligibility=('student',src['quote']),name=(name,name),program=(src['program'],src['program'])))

def save_event(c,ident,item,org,doc,fields):
    import seguimiento
    old=c.execute('SELECT * FROM events WHERE id=?',(ident,)).fetchone()
    if old and old['status']=='archived':return
    if org and item.get('start') and item['start']>=str(descubrir.today()):
        c.execute("UPDATE organizations SET status='active',activity_state='active',status_reason=NULL WHERE id=? AND status_reason='no_activity'",(org,))
    if org and not c.execute("SELECT 1 FROM organizations WHERE id=? AND status='active'",(org,)).fetchone():
        raise ValueError('Organización pendiente')
    if old and old['status']=='active' and ((old['start'] and (old['start']!=item.get('start') or old['end']!=item.get('end'))) or
            old['source_url']!=item['url'] or json.loads(old['payload']).get('city')!=item['city']):
        db.quarantine(c,ident,item,'changed_session')
        return
    item.update(id=ident,coords=geografia.coords(item['city'],{}),origin=estilos.host(item['url']))
    if not item['coords']:raise ValueError('Municipio sin confirmar')
    if org:item['organizer']=c.execute('SELECT name FROM organizations WHERE id=?',(org,)).fetchone()[0]
    if old and old['status']=='active':
        before=json.loads(old['payload'])
        if any(before.get(k)!=v for k,v in item.items()):
            c.execute("UPDATE events SET status='pending' WHERE id=?",(ident,))
    seguimiento.put(c,item,checked=now())
    c.execute('UPDATE events SET eligibility=?,organization_id=?,municipality_id=? WHERE id=?',
              ('organizer' if org else 'audience',org,town(c,item['city']),ident))
    c.execute("UPDATE events SET timezone=CASE WHEN (SELECT province FROM municipalities WHERE id=municipality_id) IN ('Las Palmas','Santa Cruz de Tenerife') THEN 'Atlantic/Canary' ELSE 'Europe/Madrid' END WHERE id=?",(ident,))
    verify(c,'event',ident,doc,fields)
    if org and item.get('start'):
        c.execute('INSERT OR REPLACE INTO activity VALUES(?,?,?)',(org,ident,item['start']))

def confirmed_interval(soup,label,city):
    if not soup:return
    matches=[]
    for node in soup.select('script[type="application/ld+json"]'):
        raw=str(node.string or '')
        try:items=list(descubrir.events(json.loads(raw)))
        except ValueError:continue
        for row in items:
            if estilos.norm(str(row.get('name') or ''))!=estilos.norm(label):continue
            if str(row.get('eventStatus','EventScheduled')).split('/')[-1]!='EventScheduled':continue
            if geografia.event_place(row)[0]!=city:continue
            a,b=(descubrir.iso_day(row.get(k)) for k in ('startDate','endDate'))
            if a and b and a<=b and b>=str(descubrir.today()):matches.append((a,b,raw))
    if len(matches)==1:return matches[0]


def event(c,src,doc):
    import evidencia
    url,text,soup=doc
    ident=src['id']
    city=src['city']
    locality=src.get('locality',city)
    label=src['name']
    if not all(q in text for q in (label,src['quote'],locality)):raise ValueError('Nombre, ámbito o localidad sin evidencia')
    org=src.get('organization')
    fields=dict(eligibility=('organizer' if org else 'audience',src['quote']),name=(label,label),city=(city,locality))
    item=dict(name=label,url=src.get('public',url),type=src.get('type','Hackathons'),city=city,start=None,end=None)
    interval=confirmed_interval(soup,label,city)
    if interval and not src.get('dates'):
        item.update(start=interval[0],end=interval[1])
    elif src.get('dates'):
        quote=src['dates']
        if quote not in text:raise ValueError('Fecha modificada')
        a,b=evidencia.interval(quote)
        if b<descubrir.today():return
        item.update(start=a.isoformat(),end=b.isoformat())
        fields['start']=(item['start'],quote)
        fields['end']=(item['end'],quote)
    elif src.get('expected'):
        item['expected']=' · '.join(filter(None,[src['expected'],src.get('extra')]))
        fields['expected']=(src['expected'],src['expected'])
    if src.get('venue') and src['venue'] in text:
        item['place']=dict(venue=src['venue'],source=url)
        fields['place.venue']=(src['venue'],src['venue'])
    if src.get('signup'):
        target=urljoin(url,src['signup'])
        if target==url or any(urljoin(url,a['href'])==target for a in soup.select('a[href]')):
            item['registration']=dict(url=target,source=url)
    if ident=='impacthon2027':
        item.update(osixAction=True,organizer='OSIX Tech')
        fields['organizer']=('OSIX Tech','Organizado por OSIX Tech')
    save_event(c,ident,item,org,doc,fields)
    if interval and not src.get('dates'):
        for field in ('start','end'):
            proof(c,'event',ident,(url,interval[2],'Event.'+field+'Date'),field,item[field],interval[2])
    elif not item['start']:
        suggestion=evidencia.analyze(c,text,'event')
        if suggestion:hold(c,'event',url,'model_review',suggestion)

def structured(c,src,doc):
    """Solo fichas con vinculación del canal al organizador, sin atribuir agendas de terceros."""
    import panorama,evidencia
    url,text,soup=doc
    org=src['organization_id']
    orgname=src['name']
    found=False
    if estilos.host(url)=='gdg.community.dev' and '/events/details/' in url:
        node=soup.find('script',id='__NEXT_DATA__')
        row=descubrir.gdg_event(str(soup),url)
        if node and row and row['end']>=str(descubrir.today()):
            raw=str(node.string)
            if estilos.norm(row['organizer'])!=estilos.norm(orgname):
                hold(c,'event',url,'chapter_mismatch',row)
                return
            save_event(c,key(org,row['sourceId']),row,org,(url,raw,'__NEXT_DATA__.props.pageProps.eventData'),
                       {'eligibility':('organizer',raw),'session':(row,raw)})
            return
    for node in soup.select('script[type="application/ld+json"]'):
        raw=node.string or ''
        try:items=list(descubrir.events(json.loads(raw)))
        except ValueError:continue
        for row in items:
            found=True
            target=descubrir.public_url(row.get('url') or url,url)
            if not target:continue
            state=str(row.get('eventStatus','')).split('/')[-1]
            if state in ('EventCancelled','EventPostponed'):
                change(c,org,target,row,state,(url,str(raw),'JSON-LD Event.eventStatus'))
                continue
            item=panorama.session(row,target,dict(kind=src['kind'],url=url))
            if not item:continue
            if estilos.norm(item.get('organizer',''))!=estilos.norm(orgname):
                hold(c,'event',target,'organizer_mismatch',item)
                continue
            previous=c.execute("SELECT id FROM events WHERE source_url=? AND start=? AND status='active'",(target,item['start'])).fetchone()
            if previous and previous[0]!=key(org,target,item['start']):continue
            ident=key(org,target,item['start'])
            body=str(raw)
            save_event(c,ident,item,org,(url,body,'JSON-LD Event '+item['name']),{k:(v,body) for k,v in dict(eligibility='organizer',name=item['name'],start=item['start'],end=item['end'],city=item['city']).items()})
    if not found and re.search(r'hackathon|taller|meetup|convocatoria|CTF',text,re.I):
        result=evidencia.analyze(c,text,'event')
        if result:hold(c,'event',url,'model_review',result)

def change(c,org,target,row,state,doc):
    rows=c.execute("""SELECT * FROM events WHERE organization_id=? AND source_url=? AND status='active'
        AND start=?""",(org,target,str(descubrir.iso_day(row.get('startDate'))))).fetchall()
    if len(rows)!=1 or estilos.norm(rows[0]['name'])!=estilos.norm(row.get('name') or ''):
        hold(c,'event',target,'change_without_match',row)
        return
    ident=rows[0]['id']
    cancelled=state=='EventCancelled'
    proof(c,'event',ident,doc,'eventState',state,doc[1])
    c.execute("""UPDATE events SET state=?,start=CASE WHEN ? THEN start END,end=CASE WHEN ? THEN end END,
              checked=?,verified_at=?,updated_at=? WHERE id=?""",
              ('cancelled' if cancelled else 'postponed',cancelled,cancelled,now(),now(),now(),ident))
    c.execute('DELETE FROM activity WHERE event_id=?',(ident,))


def channels(c,config):
    import conectores
    known={e['url'] for e in config['events']}
    sources=[dict(r) for r in c.execute("""SELECT ch.*,o.name,m.name city FROM organization_channels ch
       JOIN organizations o ON o.id=ch.organization_id LEFT JOIN municipalities m ON m.id=o.municipality_id
       WHERE o.status='active' AND ch.enabled=1 AND ch.verified_at IS NOT NULL AND ch.kind NOT IN ('instagram','github')
       ORDER BY ch.next_check_at LIMIT 60""") if r['url'] not in known]
    details={}
    def parse(c,src,doc):
        url=src['url']
        if src['adapter'] in ('ical','tribe') or src['kind']=='meetup':
            src['_capture']=True
            if src['kind']=='meetup':src['url']=url.rstrip('/')+'/events/ical/'
            rows=conectores.tribe(src) if src['adapter']=='tribe' else conectores.calendar(src)
            for item in rows:
                if not item:continue
                if estilos.norm(item.get('organizer') or '')!=estilos.norm(src['name']):
                    hold(c,'event',item['url'],'calendar_organizer',item)
                    continue
                raw=src['_raw']
                save_event(c,key(src['organization_id'],item['url'],item['start']),item,src['organization_id'],
                    (src.get('_source',src['url']),raw,src['adapter']+' '+item['name']),{'eligibility':('organizer',raw),'session':(item,raw)})
        else:
            structured(c,src,doc)
            if re.search(r'ganador|winner|premiad',doc[1],re.I):watch(c,src,doc)
            for a in doc[2].select('a[href]'):
                target=descubrir.public_url(a['href'],doc[0])
                if not target or target in known or target==doc[0]:continue
                host=estilos.host(target).removeprefix('www.')
                if host!=estilos.host(doc[0]).removeprefix('www.') and host not in ('luma.com','lu.ma','eventbrite.es','eventbrite.com','meetup.com'):continue
                if not re.search(r'/events?/|/eventos?/|/e/|hackathon|taller|inscri|workshop|charla|CTF',target+' '+plain(a),re.I):continue
                if len(details)<40:details.setdefault(target,dict(src,url=target,adapter='detail',kind='luma' if host in ('lu.ma','luma.com') else src['kind']))
        c.execute("UPDATE organization_channels SET last_ok=?,next_check_at=datetime('now','+12 hours') WHERE id=?",(now(),src['id']))
    each(c,sources,parse)
    each(c,list(details.values()),structured)

def watch(c,src,doc):
    """Resultados publicados por programas, premios y canales. La detección no acredita al ganador."""
    url,text,soup=doc
    if 'rss' in url:
        from defusedxml import ElementTree
        xml=estilos.fetch(url,binary=True)[0]
        links=[(n.findtext('title') or '',n.findtext('link') or '') for n in ElementTree.fromstring(xml).findall('.//item')]
    else:
        links=[(plain(a),a['href']) for a in soup.select('a[href]')
               if not a.find_parent(['nav','header','footer','aside']) and not a.find_parent(attrs={'role':'navigation'})]
    import revision
    seen=set()
    for title,href in links:
        target=descubrir.public_url(href,url)
        if not target or target in seen or revision.noise(title,target,url,descubrir.today()):continue
        kind='event' if re.search(r'hackath[oó]n|hackudc|\bctf\b',title,re.I) else 'startup'
        hold(c,kind,target,'candidate',dict(source=url,quote=title,organization_id=src.get('organization_id')))
        seen.add(target)
        if len(seen)>=15:break

def refresh(c):
    import operacion,revision
    operacion.begin(c)
    c.commit()
    config=revision.approved(c,json.loads(CONFIG.read_text()))
    for source in config['watch']:
        if 'mlh.com/seasons/' in source['url']:
            source['url']=re.sub(r'/seasons/\d+/',f'/seasons/{descubrir.today().year+int(descubrir.today().month>=7)}/',source['url'])
    errors={}
    for name,handler in [('directories',directories),('events',event),('startups',startup),
                         ('watch',watch),('channels',channels),('review',revision.revisit)]:
        try:
            if name in ('channels','review'):handler(c,config)
            else:each(c,config[name],handler)
            c.commit()
        except Exception as exc:
            c.rollback()
            errors[name]=type(exc).__name__
    operacion.suggestions(c)
    c.commit()
    return operacion.result(c,errors)
