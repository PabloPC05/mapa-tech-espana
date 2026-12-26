"""Ingesta estudiantil. El material original se queda en SQLite."""
from typing import NamedTuple
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from time import monotonic
import turnos
from bs4 import BeautifulSoup
import json,re
import estilos, geografia, db, descubrir, ediciones

ROOT=Path(__file__).parent
CONFIG=ROOT/'student.json'
TABLE={'organization':'organizations','startup':'startups','event':'events'}
def load():
    """Configuración común más un archivo por ámbito en «semillas/», con las mismas claves."""
    config=json.loads(CONFIG.read_text())
    config.setdefault('events',[])
    for path in sorted((CONFIG.parent/'semillas').glob('*.json')):
        for group,rows in json.loads(path.read_text()).items():
            config.setdefault(group,[]).extend(rows)
    return config

def now():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()

def key(*parts):
    return sha256(json.dumps(parts,sort_keys=True,ensure_ascii=False).encode()).hexdigest()[:24]

def plain(node):
    return ' '.join(' '.join(node.stripped_strings).split())

def document(url, *, allow=None, volatile=False):
    options={'allow':allow} if allow else {}
    if volatile:options['volatile']=True
    html,final=estilos.fetch(url,binary=True,**options)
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

    import operacion,revision,comunidades_red
    comunidades_red.setup(c)
    operacion.setup(c)
    turnos.setup(c)
    revision.setup(c)
    ediciones.setup(c)
    import redes_estudiantiles
    redes_estudiantiles.migrate(c)

def hold(c,kind,source,reason,row):
    import revision
    revision.hold(c,kind,source,reason,row)

class Citation(NamedTuple):
    """Cita literal de otro documento oficial de la misma edición."""
    document: tuple
    quote: str

def proof(c,kind,ident,doc,field,value,quote,*,fetched_at=None):
    if isinstance(quote,Citation):doc,quote=quote
    url,text,selector=doc
    if isinstance(quote,ediciones.Markup):
        text,selector=quote.raw,quote.selector
        quote=text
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
        VALUES(?,?,?,?,?,?,?,?,?)''',(ident,field,data,url,fetched_at or now(),digest,
        'structured' if structured else 'literal',None if structured else quote,selector if structured else None)).lastrowid

def verify(c,kind,ident,doc,fields):
    ids=[proof(c,kind,ident,doc,field,value,quote) for field,(value,quote) in fields.items()]
    t=now()
    checked='checked' if kind=='event' else 'checked_at'
    table=TABLE[kind]
    c.execute(f"""UPDATE {table} SET status='active',status_reason=NULL,{checked}=?,verified_at=?,updated_at=? WHERE id=?""",(t,t,t,ident))
    payload=json.dumps({f:v for f,(v,_) in fields.items()},ensure_ascii=False,sort_keys=True)
    col=kind+'_id'
    latest=c.execute(f"SELECT id,payload,actor FROM revisions WHERE {col}=? AND (actor='student' OR reason='changed_session') ORDER BY id DESC LIMIT 1",(ident,)).fetchone()
    if latest and latest['actor']=='student' and latest['payload']==payload:
        revision=latest['id']
    else:
        revision=c.execute(f"""INSERT INTO revisions({col},status,reason,actor,payload)
            VALUES(?,'active','evidence','student',?)""",(ident,payload)).lastrowid
    c.executemany('INSERT OR IGNORE INTO revision_evidence VALUES(?,?)',[(revision,i) for i in ids])
    return revision

def university(c,name,url=None,*,create=True):
    if not name:return None
    import redes
    name=redes.institution(name)
    # Una universidad publicada solo por su alias conserva su ID al corregir el nombre.
    existing=c.execute('SELECT id FROM universities WHERE name=?',(name,)).fetchone()
    if existing:return existing[0]
    ident=key('uni',estilos.norm(name))
    if create:c.execute('INSERT OR IGNORE INTO universities VALUES(?,?,?)',(ident,name,url))
    return ident

def town(c,city):
    if not city:return None
    rows=c.execute('SELECT id FROM municipalities WHERE name=?',(city,)).fetchall()
    return rows[0][0] if len(rows)==1 else None

def channel(c,ident,url,source,adapter=None):
    import directorio
    try:kind=directorio.kind(url)
    except ValueError:return
    if not kind:return
    for old, in c.execute('SELECT url FROM organization_channels WHERE organization_id=? AND kind=?',(ident,kind)):
        if old!=url and directorio.canonical(old)==directorio.canonical(url):
            c.execute('UPDATE organization_channels SET verified_at=? WHERE organization_id=? AND kind=? AND url=?',
                      (now(),ident,kind,old))
            return
    c.execute('''INSERT INTO organization_channels(id,organization_id,kind,url,adapter,source_url,verified_at,enabled,next_check_at)
        VALUES(?,?,?,?,?,?,?,1,?) ON CONFLICT(organization_id,kind,url) DO UPDATE SET verified_at=excluded.verified_at,source_url=excluded.source_url''',
        (key(ident,url),ident,kind,url,adapter or kind,source,now(),now()))

def organization(c,doc,name,kind,quote,uni=None,city=None,links=(),ident=None):
    url,text,_=doc
    if not name or len(name)>170 or quote not in text:raise ValueError('Nombre de grupo sin respaldo')
    import directorio
    import comunidades_red
    if kind==comunidades_red.KIND:raise ValueError("Falta acreditar actividad de la comunidad")
    uid=university(c,uni)
    mid=town(c,city)
    anchors=directorio.backed(doc,links)
    site=next((x for x in anchors if directorio.kind(x)=='website'),None)
    ident=ident or directorio.identity(c,name,uid,mid,site,key(kind,uni,estilos.norm(name)))
    old=c.execute("SELECT * FROM organizations WHERE id=?",(ident,)).fetchone()
    if old and old['kind']==comunidades_red.KIND:raise ValueError('Comunidad independiente')
    if old and old['status']=='archived':return ident
    if old and uid and old['university_id'] and uid!=old['university_id']:
        previous=c.execute('SELECT name FROM universities WHERE id=?',(old['university_id'],)).fetchone()
        if previous and university(c,previous[0])==uid:
            c.execute('UPDATE organizations SET university_id=? WHERE id=?',(uid,ident))
    c.execute('''INSERT INTO organizations(id,name,kind,university_id,municipality_id,source_url,website)
        VALUES(?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET website=coalesce(organizations.website,excluded.website),
        municipality_id=coalesce(organizations.municipality_id,excluded.municipality_id),
        university_id=coalesce(organizations.university_id,excluded.university_id)''',
        (ident,name,kind,uid,mid,url,site))
    if old and old['status']=='active' and (old['name']!=name or old['kind']!=kind):
        proof(c,'organization',ident,doc,'alias',name,quote)
        proof(c,'organization',ident,doc,'eligibility',kind,quote)
    else:
        verify(c,'organization',ident,doc,{'eligibility':(kind,quote),'name':(name,quote)})
    if not mid and not (old and old['municipality_id']):
        import redes_estudiantiles
        redes_estudiantiles.locate(c,ident,doc,quote)
    for link,a in anchors.items():
        if a:directorio.attest(c,ident,link,url,a)
        else:
            proof(c,'organization',ident,doc,'channel',link,quote)
            channel(c,ident,link,url)
    return ident

def gdg_rows(soup):
    script=next(x.string for x in soup.select('script') if x.string and 'localChapters =' in x.string)
    return json.JSONDecoder().raw_decode(script,re.search(r'localChapters\s*=\s*',script).end())[0]


def directories(c,src,doc):
    import canales_propios
    url,text,soup=doc
    kind=src['adapter']
    import directorio
    import redes
    if kind=='directory' and src.get('studentNetwork'):
        import redes_estudiantiles
        redes_estudiantiles.ingest(c,src,doc)
    elif kind in redes.ADAPTERS:
        redes.ingest(c,src,doc)
    elif kind in ('ieee','upm','directory'):
        directorio.ingest(c,src,doc)
        if src.get('locations'):
            import ciudades
            ciudades.details(c,src,doc)
    elif kind=='gdg':
        import comunidades_red
        rows=gdg_rows(soup)
        comunidades_red.gdg_index(c,rows)
        confirmed=0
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
                confirmed+=1
            except Exception as exc:hold(c,'organization',link,type(exc).__name__,{'city':city})
        if not confirmed:raise ValueError('Índice GDG sin capítulos españoles confirmados')
    else:
        ident=organization(c,doc,src['name'],src['kind'],src['quote'],src.get('university'),src.get('city'),
                           src.get('links',[]),src.get('id'))
        if kind in ('ritsi','branch'):
            directorio.own(c,ident,src['name'],doc)

    canales_propios.collect(c,src,doc)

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
    try:
        if src.get('census'):return document(src['url'],volatile=True)
        return document(src['url'])
    except Exception as exc:return exc

def each(c,sources,process,*,reader=None):
    import revision,evidencia
    for src,doc in turnos.read(sources,reader or read):
        origin=dict(url=src['url'],adapter=src['adapter'])
        if not isinstance(doc,Exception):
            c.execute('SAVEPOINT one_source')
            token=evidencia.source.set(doc[0])
            try:
                process(c,src,doc)
                revision.recovered(c,origin)
            except turnos.Deferred:
                c.execute('ROLLBACK TO one_source')
                raise
            except Exception as exc:
                c.execute('ROLLBACK TO one_source')
                doc=exc
                hold(c,'source',origin['url'],type(exc).__name__,{'adapter':origin['adapter']})
            finally:
                evidencia.source.reset(token)
                c.execute('RELEASE one_source')
        monitored(c,origin,doc)
        if process is directories and not isinstance(doc,Exception):
            productive=c.execute('SELECT 1 FROM observations WHERE url=? AND adapter=? LIMIT 1',
                                 (origin['url'],origin['adapter'])).fetchone()
            turnos.observe(c,'asociaciones',origin['url'],now(),productive)
        if src.get('_tracked'):ediciones.schedule_read(c,src,doc)
        c.commit()
        if isinstance(doc,Exception):print(src['url'],type(doc).__name__,str(doc)[:85],flush=True)


def startup(c,src,doc):
    import startups
    if src.get('quote'):
        return startups.reviewed(c,src,doc)
    return startups.process(c,doc,src)


def save_event(c,ident,item,org,doc,fields,*,continuity=None,from_channel=False):
    import seguimiento
    if org:
        import comunidades_red
        if c.execute("SELECT 1 FROM organizations WHERE id=? AND kind=?",(org,comunidades_red.KIND)).fetchone():
            if (item.get('kind')!=comunidades_red.KIND or item.get('modality')!='presencial'
                    or not item.get('start') or not comunidades_red.municipality(c,item.get('city'))):
                raise ValueError('Evento de comunidad sin convocatoria presencial acreditada')
    online=item.get('modality')=='online'
    unlocated=from_channel and org and item.get('start') and not item.get('city') and (
        isinstance(doc[2],str) or {'name','organizer','eligibility','start','end','url'} <= fields.keys())
    if (item.get('modality')=='presencial' and not item.get('city') and item.get('start')
            and fields.get('country',(None,))[0]=='ES' and 'modality' in fields and 'eligibility' in fields):
        unlocated=True
    if online or unlocated:
        item['city']=None
        item.pop('place',None)
    old=c.execute('SELECT * FROM events WHERE id=?',(ident,)).fetchone()
    if old and old['status']=='archived':return
    if org and item.get('start') and item['start']>=str(descubrir.today()):
        c.execute("UPDATE organizations SET status='active',activity_state='active',status_reason=NULL WHERE id=? AND status_reason='no_activity'",(org,))
    if org and not c.execute("SELECT 1 FROM organizations WHERE id=? AND status='active'",(org,)).fetchone():
        raise ValueError('Organización pendiente')
    if old and old['verified_at']:
        if old['start'] and not item.get('start') and not item.get('expected'):return
        if not ediciones.trusted_change(c,old,item,org,doc,fields,continuity):
            db.quarantine(c,ident,item,'changed_session')
            return
    item.setdefault('city',None)
    item.update(id=ident,coords=geografia.coords(item['city'],{}) if item['city'] and not online else None,origin=estilos.host(item['url']))
    if not item['coords'] and not (online or unlocated):raise ValueError('Municipio sin confirmar')
    if org:item['organizer']=c.execute('SELECT name FROM organizations WHERE id=?',(org,)).fetchone()[0]
    if isinstance(doc[2],str) and 'session' not in fields:
        fields=dict(fields,url=(item['url'],doc[1]))
        if venue:=item.get('place',{}).get('venue'):fields['place.venue']=(venue,doc[1])
    if old and old['status']=='active' and json.loads(old['payload'])!={'sponsors':[],**item}:
        c.execute("UPDATE events SET status='pending' WHERE id=?",(ident,))
    seguimiento.put(c,item,checked=now())
    if from_channel and item.get('end') and item['end']>=descubrir.channel_day(item.get('timezone')):
        # El escritor heredado calcula «past» con el día de Madrid para todas las sedes.
        c.execute("UPDATE events SET state='confirmed' WHERE id=? AND state='past'",(ident,))
    c.execute('UPDATE events SET eligibility=?,organization_id=?,municipality_id=?,series_id=coalesce(?,series_id),modality=? WHERE id=?',
              ('organizer' if org else 'audience',org,town(c,item['city']),item.get('seriesId'),item.get('modality'),ident))
    c.execute("""UPDATE events SET timezone=CASE WHEN municipality_id IS NULL THEN ?
              WHEN (SELECT province FROM municipalities WHERE id=municipality_id) IN ('Las Palmas','Santa Cruz de Tenerife')
              THEN 'Atlantic/Canary' ELSE 'Europe/Madrid' END WHERE id=?""",(item.get('timezone'),ident))
    verify(c,'event',ident,doc,fields)
    if not item.get('seriesId'):ediciones.learn(c,ident)
    if old and not item.get('start'):c.execute('DELETE FROM activity WHERE event_id=?',(ident,))
    if org and item.get('start'):
        c.execute('INSERT OR REPLACE INTO activity VALUES(?,?,?)',(org,ident,item['start']))
    return ident

def event(c,src,doc):
    if not src.get('reviewed'):
        import comunidades_locales
        comunidades_locales.observe(c,doc)
    if src.get('_tracked'):return ediciones.follow(c,src,doc)
    ediciones.ingest(c,src,doc)

def structured(c,src,doc):
    import canales
    return canales.structured(c,src,doc)


def change(c,org,target,row,state,doc):
    import canales
    return canales.change(c,org,target,row,state,doc)


def channels(c,config):
    import canales_propios
    canales_propios.refresh(c)
    import canales
    return canales.channels(c,config)


def watch(c,src,doc):
    import startups
    startups.watch(c,src,doc)


def refresh(c):
    import operacion,revision,agregadores,noticias,comunidades_red
    operacion.begin(c)
    c.commit()
    config=revision.approved(c,load())
    if config.get('comunidades_locales'):
        import comunidades_locales
        comunidades_locales.setup(c)
    if any(s['adapter']=='mlh' for s in config.get('agregadores',[])):
        config['watch']=[s for s in config['watch'] if 'mlh.com/seasons/' not in s['url']]
    for source in config['watch']:
        if 'mlh.com/seasons/' in source['url']:
            source['url']=re.sub(r'/seasons/\d+/',f'/seasons/{descubrir.today().year+int(descubrir.today().month>=7)}/',source['url'])
    errors={}
    started=monotonic()
    elapsed={}
    deferred=[]
    # Los grupos siguientes pueden aprovechar tiempo sobrante de los anteriores.
    shares=dict(directories=.20,events=.27,startups=.30,watch=.38,comunidades=.43,channels=.65,
                agregadores=.80,review=.83,noticias=1)
    for name,handler in [('directories',directories),('events',event),('startups',startup),
                         ('watch',watch),('comunidades',comunidades_red.refresh),('channels',channels),('agregadores',agregadores.refresh),('review',revision.revisit),
                         ('noticias',noticias.refresh)]:
        begin=monotonic()
        try:
            with turnos.until(started+turnos.SECONDS*shares[name]):
                turnos.check()
                if name=='comunidades':
                    with turnos.until(begin+30):handler(c,config)
                elif name in ('channels','agregadores','review','noticias'):handler(c,config)
                elif name=='events':each(c,ediciones.sources(c,config),handler)
                elif name=='directories':
                    import redes_eventos
                    redes_eventos.prepare(c,config)
                    each(c,turnos.directories(c,config[name],datetime.fromisoformat(now())),handler)
                else:each(c,config[name],handler)
                c.commit()
        except turnos.Deferred:
            c.rollback()
            deferred.append(name)
        except Exception as exc:
            c.rollback()
            errors[name]=type(exc).__name__
        elapsed[name]=round(monotonic()-begin,3)
    operacion.suggestions(c)
    c.commit()
    result=operacion.result(c,errors)
    if deferred:result['completo']=False
    result.update(segundos=elapsed,aplazados=deferred)
    if config.get('noticias') or config.get('agendas') or config.get('directories') or config.get('agregadores'):
        result['intervaloHoras']=turnos.HOURS
    return result
