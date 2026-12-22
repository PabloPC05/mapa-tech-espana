"""Ingesta estudiantil. El material original se queda en SQLite."""
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from concurrent.futures import ThreadPoolExecutor
from bs4 import BeautifulSoup
import json,re
import actualidad,campus_sources as campus,rastreo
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
    if html.lstrip().startswith('<?xml'):
        html=html.partition('?>')[2] if re.search(r'<!DOCTYPE html\b|<html\b',html[:700],re.I) else ''
    soup=BeautifulSoup(html,'html.parser')
    return final,plain(soup),soup

def setup(c):
    rastreo.setup(c)
    for sql in [
        'CREATE TABLE IF NOT EXISTS venue_points(event_id TEXT PRIMARY KEY REFERENCES events,signature TEXT,place TEXT)',
        'CREATE TABLE IF NOT EXISTS community_links(url TEXT PRIMARY KEY,title TEXT,publisher TEXT,city TEXT,start TEXT,end TEXT,feed TEXT)',
        'CREATE TABLE IF NOT EXISTS press(url TEXT PRIMARY KEY,title TEXT,publisher TEXT,published TEXT,feed TEXT)',
        'CREATE TABLE IF NOT EXISTS documents(digest TEXT PRIMARY KEY,body TEXT NOT NULL)',
        'CREATE TABLE IF NOT EXISTS monitored(url TEXT PRIMARY KEY,kind TEXT,last_attempt TEXT,last_ok TEXT,error TEXT,failures INTEGER DEFAULT 0)',
        'CREATE TABLE IF NOT EXISTS activity(organization_id TEXT REFERENCES organizations, event_id TEXT REFERENCES events, day TEXT, PRIMARY KEY(organization_id,event_id))',
        'CREATE TABLE IF NOT EXISTS review_queue(id TEXT PRIMARY KEY, kind TEXT, source TEXT, reason TEXT, draft TEXT, created TEXT)',
        'CREATE TABLE IF NOT EXISTS startup_contacts(startup_id TEXT PRIMARY KEY REFERENCES startups,email TEXT NOT NULL,authorized_at TEXT NOT NULL)',
        'CREATE TABLE IF NOT EXISTS website_checks(startup_id TEXT PRIMARY KEY REFERENCES startups,checked_at TEXT,result TEXT)',
        'CREATE INDEX IF NOT EXISTS proof_lookup ON evidence(document_sha256,field_path)',
        'CREATE TABLE IF NOT EXISTS student_runs(revision TEXT PRIMARY KEY, published_at TEXT,counts TEXT)']:
        c.execute(sql)

def hold(c,kind,source,reason,row):
    c.execute('INSERT OR IGNORE INTO review_queue VALUES(?,?,?,?,?,?)',
              (key(kind,source,reason,row),kind,source,reason,json.dumps(row,ensure_ascii=False),now()))

def proof(c,kind,ident,doc,field,value,quote):
    url,text,selector=doc
    if isinstance(selector,dict):selector=selector[field]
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

def verify(c,kind,ident,doc,fields,extra=()):
    ids=list(extra)+[proof(c,kind,ident,doc,field,value,quote) for field,(value,quote) in fields.items()]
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
    code=geografia.municipality_id(city)
    return code if c.execute('SELECT 1 FROM municipalities WHERE id=?',(code,)).fetchone() else None


def destination(url):
    parts=urlsplit(url)
    domain=estilos.host(url).removeprefix('www.')
    platform={'lu.ma':'luma.com','eventbrite.es':'eventbrite.com'}.get(domain,domain)
    return platform,parts.path.rstrip('/')

def same_landing(channel,final):
    base,path=destination(channel)
    host,target=destination(final)
    if base!=host:return False
    if path==target:return True
    # Admitir la portada localizada, sin delegar la identidad a otra cuenta.
    return not path and base not in campus.PLATFORMS and bool(re.fullmatch('/[a-z]{2}(?:-[a-zA-Z]{2})?',target))

def abbreviated(name,actual):
    # En enlaces directos se permiten variantes de la marca y sufijos de campus.
    def variants(value):
        full=estilos.norm(value)
        names={full}
        base=re.sub(r'\s+[A-Z]{2,6}$','',value.strip())
        if len(estilos.norm(base))>=6:names.add(estilos.norm(base))
        if full.startswith('hackers') and len(full)>9:names.add('hack'+full[7:])
        return names
    if estilos.norm(name) in variants(actual) or estilos.norm(actual) in variants(name):return True
    left=re.findall(r'\b[A-Z0-9]{3,}\b',name)
    right=re.findall(r'\b[A-Z0-9]{3,}\b',actual)
    return bool(left and right and left[0]==right[0] and (len(left)==1 or len(right)==1))

def platform_owner(profile,event,owners):
    """Una cuenta acreditada, no cualquier página del proveedor, debe figurar como organizadora."""
    domain,path=profile
    if not path or domain!=event[0]:return False
    if domain=='eventbrite.com':
        if not path.startswith('/o/') or not event[1].startswith('/e/'):return False
    elif domain=='luma.com':
        if path.startswith('/event/') or path==event[1]:return False
    else:return False
    for url in owners:
        try:
            if destination(url)==profile:return True
        except ValueError:continue
    return False


def organizer_matches(c,src,item):
    # La URL de detalle nunca sustituye al canal acreditado.
    actual=estilos.norm(item.get('organizer') or '')
    exact=actual and actual==estilos.norm(src['name'])
    row=c.execute("""SELECT url,kind FROM organization_channels WHERE id=? AND organization_id=?
        AND enabled=1 AND verified_at IS NOT NULL""",(src.get('id'),src['organization_id'])).fetchone()
    if not row:return bool(exact and not src.get('id'))
    channel_url,kind=row
    base,target=urlsplit(channel_url),urlsplit(item['url'])
    domain=base.hostname.removeprefix('www.')
    scoped=target.hostname.removeprefix('www.')==domain
    shared=domain in {'gdg.community.dev','luma.com','lu.ma','eventbrite.com','eventbrite.es','meetup.com','mlh.io','mlh.com'}
    if domain=='gdg.community.dev':
        slug=base.path.strip('/')
        return scoped and slug.startswith('gdg-on-campus-') and target.path.startswith('/events/details/google-'+slug+'-presents-')
    owners=src.get('owners',[])
    destination_event=destination(item['url'])
    profile=destination(channel_url)
    if shared and profile[0] in ('luma.com','eventbrite.com') and owners:
        return platform_owner(profile,destination_event,owners)
    direct=src.get('direct')
    if direct and direct[0]==channel_url and direct[1]==src['url']:
        expected=destination(direct[1])
        if expected[0] in campus.PLATFORMS:
            final=destination(src.get('final',direct[1]))
            if final[0]!=expected[0] or not final[1]:return False
            if final!=destination_event:
                # Una ficha enlazada no autoriza el resto del catálogo de la plataforma.
                return (not shared and final==expected and platform_owner(final,destination_event,owners)
                        and bool(exact or actual and abbreviated(src['name'],item['organizer'])))
            if final[0]=='eventbrite.com':
                # Un enlace corto puede ganar un título, pero conserva el ID.
                short=re.fullmatch(r'/e/(\d+)',expected[1])
                if short and not re.search(r'(?:/|-)' + short[1] + r'$',final[1]):return False
        if not shared and target.hostname.removeprefix('www.') in campus.PLATFORMS:
            scoped=True
            if not actual or exact or abbreviated(src['name'],item['organizer']):return True
    if exact:return True
    if shared:
        slug=base.path.strip('/').split('/')[0]
        if not scoped or not slug:return False
        scoped=target.path.startswith('/'+slug+'/') and slug not in ('e','o','event','events','calendar')
    elif base.path.strip('/') and src.get('adapter')!='tribe' and kind!='ical':
        scoped=scoped and (target.path==base.path or target.path.startswith(base.path.rstrip('/')+'/'))
    if not scoped:return False
    if not actual:return True
    full=estilos.norm(src['name'])
    alias=estilos.norm(re.split(r'\s+[-–]\s+',src['name'])[0])
    return len(actual)>=6 and (actual==alias or (len(full)>=6 and full in actual) or
        (actual.startswith(('ieee','gdgoncampus')) and len(actual)>12 and actual in full))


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
        VALUES(?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET website=coalesce(excluded.website,organizations.website),municipality_id=excluded.municipality_id,
        name=excluded.name,university_id=excluded.university_id,source_url=excluded.source_url''',
        (ident,name,kind,uid,town(c,city),url,site))
    verify(c,'organization',ident,doc,{'eligibility':(kind,quote),'name':(name,quote)})
    for link in links:channel(c,ident,link,url)
    return ident

def directories(c,src,doc):
    url,text,soup=doc
    kind=src['adapter']
    if kind in campus.FACULTIES:return campus.faculty(c,src,doc)
    if kind in ('formula','uc3m'):return actualidad.directory(c,src,doc)
    if kind=='ieee':
        if 'Ramas de Estudiantes' not in text:raise ValueError('Índice IEEE desconocido')
        for node in soup.select('.tmm_member .tmm_names'):
            name=plain(node)
            links=[a['href'] for a in node.find_parent(class_='tmm_member').select('a[href^="https://"]')]
            city,*reference=src.get('branches',{}).get(name,[None])
            if reference:
                try:
                    page=document(reference[0])
                    if reference[1] not in page[1]:raise ValueError('Rama no acreditada')
                    target=reference[2] if len(reference)>2 else page[0]
                    if target!=page[0] and not page[2].find('a',href=target):raise ValueError('Enlace ausente')
                    links.append(target)
                except Exception:
                    hold(c,'organization',reference[0],'branch_unverified',{'name':name})
                    reference=[]
            ident=organization(c,doc,'IEEE · '+name,'IEEE Student Branch',name,name,city,links)
            if reference:
                proof(c,'organization',ident,page,'website',target,reference[1])
                c.execute('UPDATE organization_channels SET source_url=? WHERE organization_id=? AND url=?',(page[0],ident,target))
    elif kind=='upm':
        if 'Asociaciones de estudiantes' not in text:raise ValueError('Índice UPM desconocido')
        for node in soup.select('.jet-listing-grid__item'):
            title=node.select_one('h3.jet-listing-dynamic-field__content')
            if not title:continue
            if not re.search(r'rob[oó]tica|tecnolog|software|electr[oó]nica|emprend|programaci[oó]n|engineering|technology|videojuegos|formula student|\bRESET\b|\bIAESTE\b',plain(title),re.I):
                ident=key('Asociación estudiantil','Universidad Politécnica de Madrid',estilos.norm(plain(title)))
                c.execute('''UPDATE organizations SET status='quarantine',status_reason='outside_tech'
                    WHERE id=? AND source_url=? AND NOT EXISTS(SELECT 1 FROM events WHERE organization_id=? AND status='active')''',(ident,url,ident))
                continue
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
    if src['adapter']=='convocatoria':
        # No reemplazar el control de una portada o canal por el de un enlace anidado.
        saved=c.execute('SELECT kind FROM monitored WHERE url=?',(src['url'],)).fetchone()
        if saved and saved[0]!='convocatoria':return
    if isinstance(doc,Exception):
        rastreo.channel_failure(c,src)
        err=rastreo.diagnostic(doc)+' · '+type(doc).__name__
        if isinstance(doc,ValueError) and err.startswith('validacion'):
            # No volcar valores de la respuesta en la telemetría.
            import traceback
            frames=traceback.extract_tb(doc.__traceback__)
            if frames:
                site=frames[-1]
                err+=' · '+Path(site.filename).name+' '+site.name+' '+str(site.lineno)
        c.execute('''INSERT INTO monitored VALUES(?,?,?,NULL,?,1) ON CONFLICT(url) DO UPDATE SET
            failures=failures+1,last_attempt=excluded.last_attempt,error=excluded.error''',(src['url'],src['adapter'],now(),err))
        return
    c.execute('INSERT OR REPLACE INTO monitored VALUES(?,?,?,?,NULL,0)',(src['url'],src['adapter'],now(),now()))

def read(src):
    if src['adapter'] in ('ical','tribe') or src.get('kind')=='meetup' and src['adapter']!='detail':
        return None
    try:
        if src['adapter'] in ('rss','school_calendar','symposium','fp_sitemap'):
            raw,url=estilos.fetch(src['url'],binary=True)
            return url,raw,None
        return document(src['url'])
    except Exception as exc:return exc

def each(c,sources,process,*,nested=False):
    with ThreadPoolExecutor(5) as pool:
        for src,doc in zip(sources,pool.map(read,sources)):
            if not isinstance(doc,Exception):
                c.execute('SAVEPOINT one_source')
                try:process(c,src,doc)
                except Exception as exc:
                    c.execute('ROLLBACK TO one_source')
                    doc=exc
                    hold(c,'source',src['url'],type(exc).__name__,{'adapter':src['adapter']})
                finally:c.execute('RELEASE one_source')
            monitored(c,src,doc)
            if not nested:c.commit()
            if isinstance(doc,Exception):print(src['url'],type(doc).__name__,rastreo.diagnostic(doc),flush=True)


def startup(c,src,doc):
    url,text,_=doc
    name=src['name']
    if not all(q in text for q in (name,src['program'],src['quote'])):raise ValueError('Programa o fundadores sin prueba')
    ident=key('startup',name,src['university'])
    if c.execute("SELECT 1 FROM startups WHERE id=? AND status='archived'",(ident,)).fetchone():return
    published=src.get('published')
    if not published and src.get('adapter')=='program':
        hold(c,'startup',url,'unknown_publication_date',dict(name=name))
        return
    if published:
        if published not in text:raise ValueError('Fecha de publicación sin verificar')
        day=datetime.strptime(published.replace('.','/'),'%d/%m/%Y').date().isoformat()
        if day>str(descubrir.today()):raise ValueError('Publicación futura')
        if c.execute("SELECT date(?)<date('now','-24 months')",(day,)).fetchone()[0]:
            c.execute("UPDATE startups SET status='archived',status_reason='historical_source' WHERE id=? AND (last_confirmed_at IS NULL OR date(last_confirmed_at)<date('now','-24 months'))",(ident,))
            hold(c,'startup',url,'historical_source',dict(name=name,quote=published))
            return
    legal=document(src['legal']) if src.get('legal') else doc
    stage=src['stage']
    c.execute('''INSERT INTO startups(id,name,university_id,program_or_hackathon,founder_basis,stage,source_url,website,reconfirm_due_at)
        VALUES(?,?,?,?,'student',?,?,?,datetime('now','+6 months')) ON CONFLICT(id) DO NOTHING''',
        (ident,name,university(c,src['university']),src['program'],stage,url,src.get('website')))
    if published:proof(c,'startup',ident,doc,'datePublished',day,published)
    proof(c,'startup',ident,legal,'stage',stage,src.get('legalQuote') or src['stageQuote'])
    verify(c,'startup',ident,doc,dict(eligibility=('student',src['quote']),name=(name,name),program=(src['program'],src['program'])))

def save_event(c,ident,item,org,doc,fields,eligibility_doc=None,*,reschedule=False,extra_proofs=()):
    import seguimiento
    old=c.execute('SELECT * FROM events WHERE id=?',(ident,)).fetchone()
    if old and (old['status']=='archived' or
                old['status']=='quarantine' and old['status_reason']=='changed_session'):return
    if org and item.get('start') and item['start']>=str(descubrir.today()):
        c.execute("UPDATE organizations SET status='active',activity_state='active',status_reason=NULL WHERE id=? AND status_reason='no_activity'",(org,))
    if org and not c.execute("SELECT 1 FROM organizations WHERE id=? AND status='active'",(org,)).fetchone():
        raise ValueError('Organización pendiente')
    if old and old['status']=='active':
        before=json.loads(old['payload'])
        if old['start'] and not item.get('start'):
            # La omisión de fechas no prueba que hayan cambiado. No renovar verified_at.
            hold(c,'event',item['url'],'missing_date',dict(id=ident))
            return
        changed_date=old['start'] and (old['start'],old['end'])!=(item.get('start'),item.get('end'))
        same_session=(reschedule and item.get('start') and estilos.norm(old['name'])==estilos.norm(item['name']))
        if (changed_date and not same_session or old['source_url']!=item['url']
                or before.get('city')!=item['city'] or old['organization_id']!=org):
            db.quarantine(c,ident,item,'changed_session')
            c.execute("UPDATE events SET status='quarantine',status_reason='changed_session',updated_at=? WHERE id=?",
                      (now(),ident))
            c.execute('DELETE FROM activity WHERE event_id=?',(ident,))
            return
    online=item.get('modality')=='online'
    if online and (fields.get('modality',(None,))[0]!='online' or item.get('city') or item.get('place') or item.get('coords')
                   or not {'modality','region','eligibility'}<=fields.keys()
                   or fields['region'][0]!=item.get('region') or not item.get('region')):
        raise ValueError('Prueba en línea sin ámbito acreditado o con sede física')
    item.update(id=ident,coords=None if online else geografia.coords(item['city'],{}),origin=estilos.host(item['url']))
    if not online and not item['coords']:raise ValueError('Municipio sin confirmar')
    if org:item['organizer']=c.execute('SELECT name FROM organizations WHERE id=?',(org,)).fetchone()[0]
    if old and old['status']=='active':
        if any(before.get(k)!=v for k,v in item.items()) or set(before)-set(item)-{'sponsors'}:
            c.execute("UPDATE events SET status='pending' WHERE id=?",(ident,))
    seguimiento.put(c,item,checked=now())
    c.execute('UPDATE events SET eligibility=?,organization_id=?,municipality_id=?,modality=? WHERE id=?',
              ('organizer' if org else 'audience',org,None if online else town(c,item['city']),item.get('modality'),ident))
    c.execute("""UPDATE events SET timezone=CASE WHEN ?='Canarias' OR
        (SELECT province FROM municipalities WHERE id=municipality_id) IN ('Las Palmas','Santa Cruz de Tenerife')
        THEN 'Atlantic/Canary' ELSE 'Europe/Madrid' END WHERE id=?""",(item.get('region'),ident))
    extra=[proof(c,'event',ident,*args) for args in extra_proofs]
    if eligibility_doc:
        parent,body,quote=eligibility_doc
        extra.append(proof(c,'event',ident,(parent,body,None),'eligibility','audience',quote))
    verify(c,'event',ident,doc,fields,extra)
    if org and item.get('start'):
        c.execute('INSERT OR REPLACE INTO activity VALUES(?,?,?)',(org,ident,item['start']))
    return True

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
    registration,ignored=rastreo.registration_dates(text)
    interval=confirmed_interval(soup,src.get('structuredName',label),city)
    if interval:
        item.update(start=interval[0],end=interval[1])
    elif src.get('dates') or src.get('dateMode'):
        quote=src.get('dates')
        if src.get('dateMode'):
            found={}
            for pattern in evidencia.DATES:
                for match in pattern.finditer(text):
                    if any(left<=match.start()<right for left,right in ignored):continue
                    if bool(match.groupdict().get('last'))!=(src['dateMode']=='range'):continue
                    try:found[evidencia.interval(match.group())]=match.group()
                    except ValueError:continue
            if len(found)==1:quote=next(iter(found.values()))
        if not quote or quote not in text:
            hold(c,'event',url,'date_review',dict(id=ident))
            return
        a,b=evidencia.interval(quote)
        if c.execute("SELECT 1 FROM events WHERE id=? AND status='archived'",(ident,)).fetchone() and b>=descubrir.today():
            hold(c,'event',url,'new_edition',dict(id=ident,quote=quote))
            return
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
    if interval:
        for record in descubrir.events(json.loads(interval[2])):
            if (record.get('name')!=src.get('structuredName',label)
                    or descubrir.iso_day(record.get('startDate'))!=item['start']
                    or geografia.event_place(record)[0]!=city):continue
            location=descubrir.fields(record,url).get('place')
            if location and not record.get('hide_location'):
                if location.get('address')==location.get('venue'):location.pop('address',None)
                item['place']=location
                fields.pop('place.venue',None)
            break
    if src.get('signup'):
        target=urljoin(url,src['signup'])
        if target==url or any(urljoin(url,a['href'])==target for a in soup.select('a[href]')):
            item['registration']=dict(url=target,source=url)
    signup=rastreo.registration(soup,url)
    if signup and not item.get('registration'):
        item['registration']=dict(url=signup[0],source=url)
    if item.get('start') and all(v[0]<=item['end'] for v in registration.values()):
        for field,(stamp,quote) in registration.items():
            item.setdefault('registration',dict(source=url))[field]=stamp
            fields['registration.'+field]=(stamp,quote)
    if ident=='impacthon2027':
        item.update(osixAction=True,organizer='OSIX Tech')
        fields['organizer']=('OSIX Tech','Organizado por OSIX Tech')
    if not save_event(c,ident,item,org,doc,fields):return
    rastreo.signup(c,ident,url,item,signup)
    if interval:
        if item.get('place') and 'place.venue' not in fields:
            proof(c,'event',ident,(url,interval[2],'Event.location'),'place',item['place'],interval[2])
        for field in ('start','end'):
            proof(c,'event',ident,(url,interval[2],'Event.'+field+'Date'),field,item[field],interval[2])
    elif not item['start']:
        suggestion=evidencia.analyze(c,text,'event',evidencia.registration_links(soup,url))
        if suggestion:hold(c,'event',url,'model_review',suggestion)

def structured(c,src,doc):
    """Solo fichas con vinculación del canal al organizador, sin atribuir agendas de terceros."""
    import panorama,evidencia
    url,text,soup=doc
    org=src['organization_id']
    src=dict(src,final=url)
    found=False
    if estilos.host(url)=='gdg.community.dev' and '/events/details/' in url:
        node=soup.find('script',id='__NEXT_DATA__')
        row=descubrir.gdg_event(str(soup),url)
        if node and row and row['end']>=str(descubrir.today()):
            raw=str(node.string)
            if not organizer_matches(c,src,row):
                hold(c,'event',url,'chapter_mismatch',row)
                return
            save_event(c,key(org,row['sourceId']),row,org,(url,raw,'__NEXT_DATA__.props.pageProps.eventData'),
                       {'eligibility':('organizer',raw),'session':(row,raw)},reschedule=True)
            return
    records=[]
    for node in soup.select('script[type="application/ld+json"]'):
        raw=node.string or ''
        try:items=list(descubrir.events(json.loads(raw)))
        except ValueError:continue
        records.extend((row,str(raw)) for row in items)
    for row,raw in records:
        found=True
        target=descubrir.public_url(row.get('url') or url,url)
        if not target:continue
        state=str(row.get('eventStatus','')).split('/')[-1]
        if state=='EventRescheduled':
            row=dict(row,eventStatus='EventScheduled')
        if state in ('EventCancelled','EventPostponed'):
            organizers=row.get('organizer') or []
            if not isinstance(organizers,list):organizers=[organizers]
            names=[o.get('name') if isinstance(o,dict) else o for o in organizers]
            links=[o.get('url') for o in organizers if isinstance(o,dict) and o.get('url')]
            if not organizer_matches(c,dict(src,owners=links),dict(url=target,organizer=next((v for v in names if isinstance(v,str)),''))):
                hold(c,'event',target,'change_without_owner',row)
                continue
            change(c,org,target,row,state,(url,str(raw),'JSON-LD Event.eventStatus'))
            continue
        if estilos.host(url)=='gpul.org' and isinstance(row.get('location'),dict):
            venue=row['location']
            if not venue.get('address') and 'Facultade de Informática' in str(venue.get('name')) and 'Campus de Elviña' in text and 'A Coruña' in text:
                row=dict(row,location=dict(venue,address=dict(addressLocality='A Coruña',addressCountry='ES')))
        # Algunas landings solo incluyen el intervalo en la descripción de Event.
        # Exigir un intervalo explícito único y no interpretar plazos como fechas.
        if (not row.get('startDate') and not row.get('endDate') and len(records)==1 and destination(target)==destination(url)
                and isinstance(row.get('description'),str)):
            span=rastreo.description_interval(row['description'])
            if span:row=dict(row,startDate=str(span[0]),endDate=str(span[1]))
        if target.rstrip('/')==url.rstrip('/'):target=url
        item=panorama.session(row,target,dict(kind=src['kind'],url=url))
        if not item:continue
        if (item['type']=='Conferencias' and estilos.norm(item['name']).startswith('hack')
                and re.search(r'\bhacka(?:th|t)[oó]n\b',str(row.get('description','')),re.I)):
            item['type']='Hackathons'
        owners=row.get('organizer') or []
        if isinstance(owners,dict):owners=[owners]
        links=[str(o['url']).rstrip('/') for o in owners if isinstance(o,dict) and o.get('url')]
        if not organizer_matches(c,dict(src,owners=links),item):
            hold(c,'event',target,'organizer_mismatch',item)
            continue
        previous=descubrir.iso_day(row.get('previousStartDate'))
        signup=rastreo.registration(soup,url) if len(records)==1 and url==target else None
        if signup and not item.get('registration'):
            item['registration']=dict(url=signup[0],source=url)
        fields={k:(v,raw) for k,v in dict(eligibility='organizer',name=item['name'],start=item['start'],end=item['end'],city=item['city']).items()}
        ident=rastreo.session(c,org,item,(url,raw,'JSON-LD Event '+item['name']),fields,
            single=len(records)==1 and (target==url or urlsplit(target).path not in ('','/')),
            previous=previous,uid=row.get('@id') if row.get('@id') and len(records)==1 else None)
        if ident:rastreo.signup(c,ident,url,item,signup)
        if ident and src.get('anchor'):
            proof(c,'event',ident,(src['direct'][0],src['anchor'],'a[href]'),'channelLink',target,src['anchor'])
    if not found and campus.plain_session(c,src,doc):return
    if not found and re.search(r'hackathon|taller|meetup|convocatoria|CTF',text,re.I):
        result=evidencia.analyze(c,text,'event',evidencia.registration_links(soup,url))
        if result:hold(c,'event',url,'model_review',result)

def change(c,org,target,row,state,doc):
    day=descubrir.iso_day(row.get('startDate'))
    rows=c.execute("""SELECT * FROM events WHERE organization_id IS ? AND source_url=? AND status='active'
        AND (start=? OR (state='postponed' AND (json_extract(payload,'$.previousStart')=? OR ? IS NULL)))""",
        (org,target,day,day,day)).fetchall()
    rows=[r for r in rows if estilos.norm(r['name'])==estilos.norm(row.get('name') or '')]
    if len(rows)>1 and row.get('startDate'):
        rows=[r for r in rows if json.loads(r['payload']).get('startAt')==row['startDate']]
    if len(rows)!=1:
        hold(c,'event',target,'change_without_match',row)
        return
    ident=rows[0]['id']
    cancelled=state=='EventCancelled'
    proof(c,'event',ident,doc,'eventState',state,doc[1])
    data=json.loads(rows[0]['payload'])
    if cancelled:
        start=rows[0]['start'] or data.pop('previousStart',None)
        end=rows[0]['end'] or data.pop('previousEnd',None) or start
        data.update(start=start,end=end,cancelled=True)
    else:
        start=end=None
        if rows[0]['start']:
            data.update(previousStart=rows[0]['start'],previousEnd=rows[0]['end'])
        for field in ('start','end','startAt','endAt','registration'):
            data.pop(field,None)
    c.execute("""UPDATE events SET state=?,start=?,end=?,payload=?,
              checked=?,verified_at=?,updated_at=? WHERE id=?""",
              ('cancelled' if cancelled else 'postponed',start,end,json.dumps(data,ensure_ascii=False,sort_keys=True),
               now(),now(),now(),ident))
    c.execute('DELETE FROM activity WHERE event_id=?',(ident,))


def channels(c,config,scheduled=False):
    import conectores
    known={e['url'] for e in config['events']}
    sources=[dict(r) for r in c.execute("""SELECT ch.*,o.name,m.name city FROM organization_channels ch
       JOIN organizations o ON o.id=ch.organization_id LEFT JOIN municipalities m ON m.id=o.municipality_id
       WHERE o.status='active' AND ch.enabled=1 AND ch.verified_at IS NOT NULL AND ch.kind NOT IN ('instagram','github')
       AND (?=0 OR ch.failures=0 OR ch.next_check_at IS NULL OR datetime(ch.next_check_at)<=datetime('now'))
       ORDER BY ch.next_check_at,ch.id""",(int(scheduled),)) if r['url'] not in known]
    details={}
    year=descubrir.today().year
    def queue(src,target,anchor=None):
        org=src['organization_id']
        if target in known:return
        years=[int(v) for v in re.findall(r'(?<!\d)20\d{2}(?!\d)',target)]
        if years and max(years)<year:return
        link=dict(src,url=target,adapter='detail')
        if anchor:
            link['direct']=(src['url'],target)
            link['anchor']=str(anchor)
        if estilos.host(target) in ('lu.ma','luma.com'):link['kind']='luma'
        details.setdefault(org,{})[target]=(0 if year in years or year+1 in years else 1,link)
    for src,target in campus.gdg_links(c,sources):queue(src,target)
    sources=[s for s in sources if estilos.host(s['url'])!='gdg.community.dev']
    def parse(c,src,doc):
        url=src['url']
        if src['adapter'] in ('ical','tribe') or src['kind']=='meetup':
            src['_capture']=True
            if src['kind']=='meetup':src=dict(src,url=url.rstrip('/')+'/events/ical/')
            rows=conectores.tribe(src) if src['adapter']=='tribe' else conectores.calendar(src)
            for item in rows:
                if not item:continue
                if not organizer_matches(c,src,item):
                    hold(c,'event',item['url'],'calendar_organizer',item)
                    continue
                raw=src['_raw']
                uid=item.pop('_uid',None)
                rastreo.session(c,src['organization_id'],item,
                    (src.get('_source',src['url']),raw,src['adapter']+' '+item['name']),{'eligibility':('organizer',raw),'session':(item,raw)},uid=uid,feed_key=src['url'])
            for uid in src.get('_cancelled',()):
                rastreo.cancel_uid(c,src['organization_id'],src['url'],uid,src['_raw'],source=src.get('_source'))
        else:
            structured(c,src,doc)
            if re.search(r'ganador|winner|premiad',doc[1],re.I):watch(c,src,doc)
            for a in doc[2].select('a[href],link[type="text/calendar"][href]'):
                when=a.select_one('time[datetime]')
                if when:
                    day=descubrir.iso_day(when['datetime'])
                    if day and day<str(descubrir.today()):continue
                target=descubrir.public_url(a['href'],doc[0])
                if not target or target in known or target==doc[0]:continue
                host=estilos.host(target).removeprefix('www.')
                if host!=estilos.host(doc[0]).removeprefix('www.') and host not in campus.PLATFORMS:continue
                if (same_landing(src['url'],doc[0]) and host==estilos.host(src['url']).removeprefix('www.')
                        and host not in campus.PLATFORMS and urlsplit(target).path.endswith('.ics')
                        and not urlsplit(target).query and not urlsplit(target).fragment
                        and urlsplit(target).path.startswith(urlsplit(src['url']).path.rstrip('/')+'/')):
                    if not c.execute('SELECT 1 FROM organization_channels WHERE organization_id=? AND url=?',
                                     (src['organization_id'],target)).fetchone():
                        channel(c,src['organization_id'],target,doc[0])
                        proof(c,'organization',src['organization_id'],(doc[0],str(a),'[href]'),'calendar',target,str(a))
                    continue
                if host not in campus.PLATFORMS and not re.search(r'/events?/|/eventos?/|/e/|hackathon|taller|inscri|workshop|charla|CTF',target+' '+plain(a),re.I):continue
                if urlsplit(target).path in ('','/'):continue
                queue(src,target,a if same_landing(src['url'],doc[0]) else None)
        c.execute("UPDATE organization_channels SET failures=0,last_ok=?,next_check_at=datetime('now','+12 hours') WHERE id=?",(now(),src['id']))
    each(c,sources,parse)
    batch=rastreo.batch(c,details)
    each(c,batch,structured)

def watch(c,src,doc):
    """Resultados publicados por programas, premios y canales. La detección no acredita al ganador."""
    url,text,soup=doc
    import programas,convocatorias
    if src['adapter'] in convocatorias.SOURCES:return convocatorias.index(c,src,doc)
    if src['adapter']=='symposium':
        import symposium
        return symposium.index(c,src,doc)
    if src['adapter'] in programas.SOURCES:return programas.SOURCES[src['adapter']](c,src,doc)
    if src['adapter']=='association_calendar':
        if src['quote'] not in text or url!=src['url']:raise ValueError('Agenda sin acreditación')
        channel(c,src['organization'],url,url)
        return
    if src['adapter']=='school_calendar':return campus.school_calendar(c,src,doc)
    if src['adapter']=='olympiads':return campus.regional_index(c,src,doc)
    if src['adapter']=='mlh':return campus.mlh(c,doc)
    if src['adapter']=='student_calendar':return actualidad.community(c,src,doc)
    if src['adapter']=='rss':links=actualidad.feed(c,src,text,url)
    else:links=[(plain(a),a['href']) for a in soup.select('a[href]')]
    count=0
    for title,href in links:
        if not re.search(r'(?:ganador|premiad|premio|emprend|startup|start-up|hackathon|hackudc|guanyador|premi\b|emprèn|winner|finalista)',title,re.I):continue
        target=descubrir.public_url(href,url)
        if target and 8<len(title)<240:
            hold(c,'startup' if 'mlh.io' not in url and 'mlh.com' not in url and 'gpul.org' not in url else 'event',target,'candidate',dict(source=url,quote=title))
            count+=1
        if count>=15:break

def missing_profiles(c):
    return [dict(url=r[1],team=r[0],adapter='team-profile') for r in c.execute('''
        SELECT e.organization_id,json_extract(e.value_json,'$') FROM evidence e
        JOIN organizations o ON o.id=e.organization_id
        WHERE field_path='profile' AND o.kind='Formula Student'
        AND o.status='active' AND o.website IS NULL
        AND e.id=(SELECT max(p.id) FROM evidence p WHERE p.organization_id=o.id AND p.field_path='profile')
    ''')]

def refresh(c,scheduled=False):
    config=configuration()
    for name,handler in [('directories',directories),('events',event),('startups',startup),('watch',watch)]:
        each(c,config[name],handler)
        c.commit()
    each(c,missing_profiles(c),campus.profile)
    channels(c,config,scheduled=scheduled)
    prepare_candidates(c)
    c.commit()
    for group in ('directories','events','startups','watch'):
        if config[group] and not any(c.execute('SELECT 1 FROM monitored WHERE url=? AND failures=0',(src['url'],)).fetchone()
                                     for src in config[group]):
            raise RuntimeError('No se pudo actualizar '+group)

def configuration():
    config=json.loads(CONFIG.read_text())
    # Una noticia fija que ya excede el límite no vuelve a ser una semilla de actualidad.
    today=descubrir.today()
    cutoff=today.replace(year=today.year-2,day=28 if (today.month,today.day)==(2,29) else today.day)
    config['startups']=[s for s in config['startups'] if s.get('adapter')!='program' or not s.get('published')
                        or datetime.strptime(s['published'].replace('.','/'),'%d/%m/%Y').date()>=cutoff]
    for source in config['watch']:
        if 'mlh.com/seasons/' in source['url']:
            source['url']=re.sub(r'/seasons/\d+/',f'/seasons/{descubrir.today().year+int(descubrir.today().month>=7)}/',source['url'])
    return config

def prepare_candidates(c,limit=4):
    """Pasar pistas con señal a la misma cola de revisión que las altas externas."""
    import submit
    rows=c.execute("""SELECT DISTINCT source FROM review_queue q
        WHERE kind='startup' AND reason='candidate' AND NOT EXISTS
        (SELECT 1 FROM submissions s WHERE s.url=q.source)
        AND NOT EXISTS(SELECT 1 FROM startups s WHERE s.source_url=q.source)
        AND (lower(draft) LIKE '%premiad%' OR lower(draft) LIKE '%ganador%'
             OR lower(draft) LIKE '%startup%' OR lower(draft) LIKE '%consigue el oro%')
        ORDER BY source LIMIT ?""",(limit,)).fetchall()
    for row in rows:
        try:submit.enqueue(c,row[0],'startup')
        except ValueError:continue


def discovery_counts(c):
    seeds={e['id'] for e in json.loads(CONFIG.read_text())['events']}
    published={r[0] for r in c.execute("SELECT id FROM events WHERE status='active' AND state IN ('confirmed','pending')")}
    return dict(eventos_manuales=len(published & seeds),eventos_descubiertos=len(published-seeds))
