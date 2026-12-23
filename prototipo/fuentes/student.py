"""Ingesta estudiantil. El material original se queda en SQLite."""
from contextvars import ContextVar
import charlas,agendas,red_estudiantil,indices_web,red_nacional,destinos
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from concurrent.futures import ThreadPoolExecutor
from bs4 import BeautifulSoup
import json,re
import actualidad,campus_sources as campus,rastreo,listados
import estilos, geografia, db, descubrir

# Cadena efectiva de índices y canales. Cada descarga conserva su propia fuente literal.
TRACE=ContextVar('source_chain',default=())
ROOT=Path(__file__).parent
CONFIG=ROOT/'student.json'
TABLE={'organization':'organizations','startup':'startups','event':'events'}
def now():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()

def key(*parts):
    return sha256(json.dumps(parts,sort_keys=True,ensure_ascii=False).encode()).hexdigest()[:24]

def plain(node):
    return ' '.join(' '.join(node.stripped_strings).split())

def reviewed(c,kind,ident):
    return bool(c.execute("SELECT 1 FROM approved_sources WHERE kind=? AND entity_id=?",(kind,ident)).fetchone())


def document(url):
    html,final=estilos.fetch(url,binary=True)
    if isinstance(html,bytes):
        html=indices_web.unpack(html)
        encoding='iso-8859-15' if b'iso-8859-15' in html[:6000].lower() else 'cp1252' if re.search(br'charset=["\s\']*(?:iso-8859-1|windows-1252)',html[:6000],re.I) else 'utf8'
        html=html.decode(encoding,'replace')
    if html.lstrip().startswith('<?xml'):
        html=html.partition('?>')[2] if re.search(r'<!DOCTYPE html\b|<html\b',html[:700],re.I) else ''
    soup=BeautifulSoup(html,'html.parser')
    return final,plain(soup),soup

def setup(c):
    rastreo.setup(c)
    destinos.setup(c)
    listados.setup(c)
    charlas.setup(c)
    agendas.setup(c)
    import agendas_json
    agendas_json.setup(c)
    red_estudiantil.setup(c)
    red_nacional.setup(c)
    indices_web.setup(c)
    c.execute("""CREATE TABLE IF NOT EXISTS approved_sources(
        kind TEXT NOT NULL,entity_id TEXT NOT NULL,source_url TEXT NOT NULL,
        page_hash TEXT NOT NULL,revision INTEGER NOT NULL REFERENCES revisions,
        PRIMARY KEY(kind,entity_id))""")
    c.execute('''CREATE TABLE IF NOT EXISTS activity_reviews(
        organization_id TEXT PRIMARY KEY REFERENCES organizations,
        status TEXT NOT NULL CHECK(status IN ('pending','active','archived')),
        verified_day TEXT, CHECK(status!='active' OR verified_day IS NOT NULL))''')
    c.execute('''CREATE TABLE IF NOT EXISTS quote_spans(evidence_id INTEGER REFERENCES evidence,
              start INTEGER,stop INTEGER,PRIMARY KEY(evidence_id,start))''')
    c.execute('CREATE TABLE IF NOT EXISTS showcase(id TEXT PRIMARY KEY,payload TEXT NOT NULL,document_sha256 TEXT,quotes TEXT)')
    for sql in [
        'CREATE TABLE IF NOT EXISTS venue_points(event_id TEXT PRIMARY KEY REFERENCES events,signature TEXT,place TEXT)',
        'CREATE TABLE IF NOT EXISTS community_links(url TEXT PRIMARY KEY,title TEXT,publisher TEXT,city TEXT,start TEXT,end TEXT,feed TEXT)',
        'CREATE TABLE IF NOT EXISTS press(url TEXT PRIMARY KEY,title TEXT,publisher TEXT,published TEXT,feed TEXT)',
        'CREATE TABLE IF NOT EXISTS documents(digest TEXT PRIMARY KEY,body TEXT NOT NULL)',
        'CREATE TABLE IF NOT EXISTS calendar_stats(channel TEXT PRIMARY KEY REFERENCES organization_channels(id) ON DELETE CASCADE,updated_at TEXT,counts TEXT)',
        'CREATE TABLE IF NOT EXISTS monitor_failures(url TEXT,kind TEXT,last_attempt TEXT,error TEXT,failures INTEGER,PRIMARY KEY(url,kind))',
        'CREATE TABLE IF NOT EXISTS monitored(url TEXT PRIMARY KEY,kind TEXT,last_attempt TEXT,last_ok TEXT,error TEXT,failures INTEGER DEFAULT 0)',
        'CREATE TABLE IF NOT EXISTS activity(organization_id TEXT REFERENCES organizations, event_id TEXT REFERENCES events, day TEXT, PRIMARY KEY(organization_id,event_id))',
        'CREATE TABLE IF NOT EXISTS review_queue(id TEXT PRIMARY KEY, kind TEXT, source TEXT, reason TEXT, draft TEXT, created TEXT)',
        'CREATE TABLE IF NOT EXISTS startup_contacts(startup_id TEXT PRIMARY KEY REFERENCES startups,email TEXT NOT NULL,authorized_at TEXT NOT NULL)',
        'CREATE TABLE IF NOT EXISTS website_checks(startup_id TEXT PRIMARY KEY REFERENCES startups,checked_at TEXT,result TEXT)',
        'CREATE INDEX IF NOT EXISTS proof_lookup ON evidence(document_sha256,field_path)',
        'CREATE TABLE IF NOT EXISTS student_runs(revision TEXT PRIMARY KEY, published_at TEXT,counts TEXT)']:
        c.execute(sql)
    c.execute('''INSERT OR IGNORE INTO monitor_failures
                 SELECT url,kind,last_attempt,error,failures FROM monitored WHERE failures>0''')
    c.execute("DELETE FROM monitor_failures WHERE datetime(last_attempt)<datetime('now','-90 days')")
    for table,column in (('organizations','organization_id'),('startups','startup_id')):
        c.execute(f"""CREATE TRIGGER IF NOT EXISTS lifecycle_{table} AFTER UPDATE OF status ON {table}
            WHEN OLD.status IS NOT NEW.status AND OLD.status!='pending'
            BEGIN INSERT INTO revisions({column},status,reason,actor,payload)
              VALUES(NEW.id,NEW.status,coalesce(NEW.status_reason,'reactivated'),'lifecycle',
                     json_object('name',NEW.name,'previous',OLD.status,'source',NEW.source_url));
            END""")
    for row in c.execute("SELECT id,website,source_url FROM organizations WHERE website IS NOT NULL").fetchall():
        if not usable_channel(row['website']) or campus.generic_channel(row['website'],row['source_url']):
            c.execute('UPDATE organizations SET website=NULL WHERE id=?',(row['id'],))
    for row in c.execute("SELECT id,url,source_url FROM organization_channels WHERE enabled").fetchall():
        if not usable_channel(row['url']) or campus.generic_channel(row['url'],row['source_url']):
            c.execute('UPDATE organization_channels SET enabled=0 WHERE id=?',(row['id'],))
            c.execute('UPDATE organizations SET website=NULL WHERE website=?',(row['url'],))
    # Migrar solo documentos que nunca tuvieron localización de citas.
    if not c.execute("SELECT 1 FROM jobs WHERE name='positions_v2'").fetchone():
        for r in c.execute("""SELECT e.id,e.quote,d.body FROM evidence e JOIN documents d ON e.document_sha256=d.digest
            WHERE e.method='literal' AND NOT EXISTS(SELECT 1 FROM quote_spans q WHERE q.evidence_id=e.id)"""):
            record_position(c,r[0],r[2],r[1])
        c.execute("INSERT INTO jobs VALUES('positions_v2',?)",(now(),))
    # Los enlaces de correo protegido contienen identificadores de contacto, no son canales.
    c.execute("UPDATE organization_channels SET enabled=0 WHERE enabled AND url LIKE '%/cdn-cgi/l/email-protection%'")
    c.execute("UPDATE organizations SET website=NULL WHERE website LIKE '%/cdn-cgi/l/email-protection%'")
    c.execute("DELETE FROM monitored WHERE url LIKE '%/cdn-cgi/l/email-protection%'")

def hold(c,kind,source,reason,row):
    c.execute('INSERT OR IGNORE INTO review_queue VALUES(?,?,?,?,?,?)',
              (key(kind,source,reason,row),kind,source,reason,json.dumps(row,ensure_ascii=False),now()))

class LocatedQuote(str):
    def __new__(cls,match):
        value=super().__new__(cls,match.group())
        value.offset=match.start()
        return value


def record_position(c,proof_id,text,quote):
    """Acotar el literal por su fragmento de origen o las demás citas de su misma ficha."""
    offset=getattr(quote,'offset',None)
    positions=[offset] if offset is not None else [m.start() for m in re.finditer(re.escape(quote),text)]
    if not positions:raise ValueError('Cita ausente')
    if len(positions)>1:
        anchors=c.execute("""SELECT q.start,q.stop FROM evidence src JOIN evidence other
             ON src.document_sha256=other.document_sha256 AND src.id!=other.id AND
             (src.event_id=other.event_id OR src.organization_id=other.organization_id OR src.startup_id=other.startup_id)
             JOIN quote_spans q ON q.evidence_id=other.id
             WHERE src.id=? AND other.field_path IN ('name','session','start','place.venue','program')""",(proof_id,)).fetchall()
        if anchors:
            distance=lambda p:min(max(a-p,p+len(quote)-b,0) for a,b in anchors)
            best=min(map(distance,positions))
            positions=[p for p in positions if distance(p)==best]
    # En un empate se conservan todas las coincidencias que tienen el mismo respaldo.
    for offset in positions:
        if text[offset:offset+len(quote)]!=quote:raise ValueError('Posición sin verificar')
        c.execute('INSERT OR IGNORE INTO quote_spans VALUES(?,?,?)',(proof_id,offset,offset+len(quote)))


def json_quote(raw,quote):
    """Conservar las posiciones del texto en el bloque original, incluso con escapes JSON."""
    if not isinstance(quote,str) or not quote:raise ValueError('Cita JSON ausente')
    for literal in (quote,json.dumps(quote,ensure_ascii=False)[1:-1],json.dumps(quote)[1:-1]):
        if literal in raw:return literal
    raise ValueError('Cita ajena al bloque JSON')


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
    if existing:proof_id=existing[0]
    else:proof_id=c.execute(f'''INSERT INTO evidence({col},field_path,value_json,source_url,fetched_at,document_sha256,method,quote,selector)
        VALUES(?,?,?,?,?,?,?,?,?)''',(ident,field,data,url,now(),digest,
        'structured' if structured else 'literal',None if structured else quote,selector if structured else None)).lastrowid
    if not structured:
        record_position(c,proof_id,text,quote)
    return proof_id


def supplement(c,kind,ident,*args):
    # Citas verificadas después del guardado principal, asociadas a esa misma revisión.
    proof_id=proof(c,kind,ident,*args)
    col=kind+'_id'
    c.execute(f'''INSERT OR IGNORE INTO revision_evidence SELECT id,? FROM revisions
               WHERE {col}=? AND actor='student' AND status='active' ORDER BY id DESC LIMIT 1''',(proof_id,ident))
    return proof_id


def verify(c,kind,ident,doc,fields,extra=(),*,unchanged=False):
    if c.execute(f"SELECT 1 FROM {TABLE[kind]} WHERE id=? AND status='quarantine'",(ident,)).fetchone():
        hold(c,kind,doc[0],'quarantine_review',dict(id=ident))
        return
    ids=list(extra)+[proof(c,kind,ident,doc,field,value,quote) for field,(value,quote) in fields.items()]
    for feed in set(TRACE.get()):
        record_source(c,ident,feed,doc[0],kind)
    t=now()
    checked='checked' if kind=='event' else 'checked_at'
    table=TABLE[kind]
    c.execute(f"""UPDATE {table} SET status='active',status_reason=NULL,{checked}=?,verified_at=?,updated_at=? WHERE id=?""",(t,t,t,ident))
    payload=json.dumps({f:v for f,(v,_) in fields.items()},ensure_ascii=False,sort_keys=True)
    if kind=='organization':
        c.execute('''INSERT OR IGNORE INTO activity_reviews VALUES(?,'pending',NULL)''',(ident,))
    col=kind+'_id'
    latest=c.execute(f"SELECT id,payload FROM revisions WHERE {col}=? AND actor='student' ORDER BY id DESC LIMIT 1",(ident,)).fetchone()
    if latest and (unchanged or latest['payload']==payload):
        revision=latest['id']
    else:
        revision=c.execute(f"""INSERT INTO revisions({col},status,reason,actor,payload)
            VALUES(?,'active','evidence','student',?)""",(ident,payload)).lastrowid
    c.executemany('INSERT OR IGNORE INTO revision_evidence VALUES(?,?)',[(revision,i) for i in ids])

def university(c,name,url=None):
    if not name:return None
    name=re.sub(r'^(Universidad .+?)\. (?:ETS[A-Z]+|Campus .+)$',r'\1',name)
    name={'UPC':'Universitat Politècnica de Catalunya',
          'Autonomous University of Madrid':'Universidad Autónoma de Madrid',
          'Universidad Politécnica de Valencia':'Universitat Politècnica de València',
          'Universidad de Valencia':'Universitat de València',
          'Polytechnic University of Valencia':'Universitat Politècnica de València',
          'Autonomous University of Barcelona':'Universitat Autònoma de Barcelona'}.get(name,name)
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
    # Una sigla institucional compartida (IEEE, UPM…) no identifica un capítulo.
    return bool(left and right and left[0]==right[0]=='ACM' and (len(left)==1 or len(right)==1))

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
    row=c.execute("""SELECT url,kind,source_url FROM organization_channels WHERE id=? AND organization_id=?
        AND enabled=1 AND verified_at IS NOT NULL""",(src.get('id'),src['organization_id'])).fetchone()
    if src.get('x_signal'):
        if not row and not c.execute('''SELECT 1 FROM directory_profiles WHERE id=? AND organization_id=?
                AND datetime(seen)>=datetime('now','-30 days')''',(src.get('id'),src['organization_id'])).fetchone():
            return False
        # La cuenta solo originó la pista. La convocatoria debe identificar al colectivo.
        return bool(exact and destination(src['url'])==destination(item['url'])==destination(src.get('final',src['url'])))
    if not row:return bool(exact and not src.get('id'))
    channel_url,kind,directory=row
    if kind=='website' and c.execute("SELECT 1 FROM channel_destinations WHERE channel=? AND state='changed'",(src['id'],)).fetchone():return False
    if campus.generic_channel(channel_url,directory):return False
    if campus.institutional(channel_url,directory) and not exact:return False
    base,target=urlsplit(channel_url),urlsplit(item['url'])
    domain=base.hostname.removeprefix('www.')
    if domain=='meetup.com':
        base=base._replace(path=re.sub(r'^/[a-z]{2}-[A-Z]{2}/','/',base.path))
        target=target._replace(path=re.sub(r'^/[a-z]{2}-[A-Z]{2}/','/',target.path))
    scoped=target.hostname.removeprefix('www.')==domain
    shared=domain in {'gdg.community.dev','luma.com','lu.ma','eventbrite.com','eventbrite.es','meetup.com','mlh.io','mlh.com'}
    if domain=='gdg.community.dev':
        slug=base.path.strip('/')
        return scoped and slug.startswith('gdg-on-campus-') and target.path.startswith('/events/details/google-'+slug+'-presents-')
    owners=src.get('owners',[])
    destination_event=destination(item['url'])
    profile=destination(channel_url)
    if shared and profile[0] in ('luma.com','eventbrite.com'):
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
            return bool(exact or actual and abbreviated(src['name'],item['organizer']))
    if not shared and kind=='website' and scoped and not campus.within(channel_url,item['url']):
        return False
    if exact and not shared:return True
    if shared:
        slug=base.path.strip('/').split('/')[0]
        if not scoped or not slug:return False
        scoped=target.path.startswith('/'+slug+'/') and slug not in ('e','o','event','events','calendar')
    elif base.path.strip('/') and src.get('adapter')!='tribe' and kind!='ical':
        scoped=scoped and (target.path==base.path or target.path.startswith(base.path.rstrip('/')+'/'))
    if not scoped:return False
    if not actual or exact:return True
    full=estilos.norm(src['name'])
    # Sigla explícita en el nombre oficial y en el dominio exclusivo del club.
    if (kind=='website' and not shared and not base.path.strip('/') and
        re.fullmatch('[A-Z]{3,5}',src['name']) and full not in {'gdg','ieee','acm'} and
        domain.split('.')[0]==full and re.search(r'\('+src['name']+r'\)\s*$',item['organizer'])):
        return not any(estilos.host(r[0]).removeprefix('www.')==domain for r in c.execute("""
            SELECT ch.url FROM organization_channels ch JOIN organizations o ON o.id=ch.organization_id
            WHERE o.status='active' AND ch.organization_id<>? AND ch.enabled AND ch.verified_at IS NOT NULL
            AND ch.kind='website'""",(src['organization_id'],)))
    alias=estilos.norm(re.split(r'\s+[-–]\s+',src['name'])[0])
    return len(actual)>=6 and (actual==alias or (len(full)>=6 and full in actual) or
        (actual.startswith(('ieee','gdgoncampus')) and len(actual)>12 and actual in full))


def usable_channel(url):
    from urllib.parse import urlsplit
    try:domain=estilos.host(url)
    except ValueError:return False
    return '.' in domain and not domain.endswith('.') and not any(domain==s or domain.endswith('.'+s) for s in (
        'facebook.com','linkedin.com','x.com','twitter.com','youtube.com','youtu.be','threads.net',
        'urldefense.com','tiktok.com','twitch.tv','discord.gg','discord.com','wa.me','t.me','linktr.ee'))


def channel(c,ident,url,source,adapter=None):
    if not usable_channel(url) or campus.generic_channel(url,source):return
    if '/cdn-cgi/' in url:return
    try:domain=estilos.host(url).removeprefix('www.')
    except ValueError:return
    kind={'luma.com':'luma','lu.ma':'luma','instagram.com':'instagram','meetup.com':'meetup',
          'github.com':'github','eventbrite.es':'eventbrite','eventbrite.com':'eventbrite'}.get(domain,'website')
    if adapter=='ical' or urlsplit(url).path.endswith('.ics'):kind='ical'
    c.execute('''INSERT INTO organization_channels(id,organization_id,kind,url,adapter,source_url,verified_at,enabled,next_check_at)
        VALUES(?,?,?,?,?,?,?,1,?) ON CONFLICT(id) DO UPDATE SET verified_at=excluded.verified_at,source_url=excluded.source_url''',
        (key(ident,url),ident,kind,url,adapter or kind,source,now(),now()))

def organization(c,doc,name,kind,quote,uni=None,city=None,links=(),ident=None):
    url,text,_=doc
    if not name or len(name)>170 or quote not in text:raise ValueError('Nombre de grupo sin respaldo')
    uid=university(c,uni)
    if not ident and uid:
        # Una asociación acreditada puede figurar además en el directorio de su escuela.
        matches=[oid for oid,label in c.execute("""SELECT o.id,o.name FROM organizations o
            WHERE o.university_id=? """,(uid,))
            if estilos.norm(name)==estilos.norm(label)]
        if len(matches)==1:ident=matches[0]
    ident=ident or key(kind,uni,estilos.norm(name))
    if listados.seen_groups.get() is not None:listados.seen_groups.get().add(ident)
    if reviewed(c,'organization',ident):return ident
    # Reconsiderar solo exclusiones temáticas antiguas, con evidencia nueva
    # de la misma entidad en su directorio original. Respetar conflictos manuales.
    c.execute("""UPDATE organizations SET status='pending',status_reason=NULL
                 WHERE id=? AND source_url=? AND status='quarantine' AND status_reason='outside_tech'""",(ident,url))
    if c.execute("SELECT 1 FROM organizations WHERE id=? AND status='quarantine'",(ident,)).fetchone():
        hold(c,'organization',url,'quarantine_review',dict(id=ident))
        return ident
    if c.execute("SELECT 1 FROM organizations WHERE id=? AND status='archived'",(ident,)).fetchone():
        for link in links:channel(c,ident,link,url)
        return ident
    links=[x for x in links if '/cdn-cgi/' not in x and usable_channel(x) and not campus.generic_channel(x,url)]
    site=next((x for x in links if x.startswith('https://') and not re.search(r'instagram.com|github.com',x)),None)
    c.execute('''INSERT INTO organizations(id,name,kind,university_id,municipality_id,source_url,website)
        VALUES(?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET website=coalesce(excluded.website,organizations.website),municipality_id=coalesce(organizations.municipality_id,excluded.municipality_id),
        name=excluded.name,university_id=coalesce(organizations.university_id,excluded.university_id)''',
        (ident,name,kind,uid,town(c,city),url,site))
    verify(c,'organization',ident,doc,{'eligibility':(kind,quote),'name':(name,quote)})
    for link in links:channel(c,ident,link,url)
    return ident

def directories(c,src,doc):
    listados.directory(c,src,doc,parse_directory)
    agendas.discover(c,src,doc)
    red_estudiantil.observe(c,src,doc)


def parse_directory(c,src,doc):
    url,text,soup=doc
    kind=src['adapter']
    if kind in red_nacional.ROOTS:return red_nacional.directory(c,src,doc)
    if kind in listados.REGISTERS:return listados.registry(c,src,doc)
    if kind=='uma':return listados.uma(c,src,doc)
    if kind in campus.FACULTIES:return campus.faculty(c,src,doc)
    if kind=='ceet':return campus.ceet(c,src,doc)
    if kind=='council':return campus.council(c,src,doc)
    if kind in ('formula','uc3m'):return actualidad.directory(c,src,doc)
    extracted=0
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
            extracted+=1
            ident=organization(c,doc,'IEEE · '+name,'IEEE Student Branch',name,name,city,links)
            if reference:
                supplement(c,'organization',ident,page,'website',target,reference[1])
                c.execute('UPDATE organization_channels SET source_url=? WHERE organization_id=? AND url=?',(page[0],ident,target))
    elif kind=='upm':
        if 'Asociaciones de estudiantes' not in text:raise ValueError('Índice UPM desconocido')
        for node in soup.select('.jet-listing-grid__item'):
            title=node.select_one('h3.jet-listing-dynamic-field__content')
            if not title:continue
            # El directorio oficial abarca todos los ámbitos estudiantiles.
            # Un encabezado aislado fuera de una ficha no prueba pertenencia.
            if not (node.select_one('a[href],p') or len(plain(node))>len(plain(title))
                    or re.search(r'\b(?:asociaci[oó]n|equipo|estudiantes|alumnado)\b',plain(title),re.I)):continue
            if re.search(r'\b(?:alumni|antiguos alumnos)\b',plain(title),re.I):continue
            links=[a['href'] for a in node.select('a[href^="https://"]') if not re.search('twitter.com|facebook.com|linkedin.com|x.com/|youtube.com|discord.gg',a['href'])]
            extracted+=1
            organization(c,doc,plain(title),'Asociación estudiantil',plain(title),'Universidad Politécnica de Madrid','Madrid',links)
    elif kind=='gdg':
        script=next(x.string for x in soup.select('script') if x.string and 'localChapters =' in x.string)
        rows=json.JSONDecoder().raw_decode(script,re.search(r'localChapters\s*=\s*',script).end())[0]
        for row in rows:
            if not isinstance(row,dict) or row.get('country')!='Spain' or not str(row.get('url') or '').startswith('https://gdg.community.dev/gdg-on-campus-'):continue
            link=row['url']
            city=geografia.CITY_KEYS.get(estilos.norm(str(row.get('city') or '').split(',')[0]))
            try:
                chapter=document(link)
                name=plain(chapter[2].title)
                name=re.sub(r'^Google Developer Groups\s*(?:[|–—:-]\s*)?','',name)
                if 'GDG on Campus' not in name or chapter[0].rstrip('/')!=link.rstrip('/'):raise ValueError('Capítulo sin confirmar')
                suffix=re.search(r' - ([^,]+), (?:Spain|España)$',name)
                if not city and suffix:city=geografia.canonical_city(suffix[1])
                chapter_id=organization(c,chapter,name,'GDG on Campus',name,name.split(' - ')[0].removeprefix('GDG on Campus '),city,[link],key('gdg',link))
                # La URL de la delegación es el canal. El índice acredita cómo se encontró.
                marker=json_quote(script,link)
                supplement(c,'organization',chapter_id,(url,marker,'localChapters[].url'),'chapterDirectory',link,marker)
                c.execute('UPDATE organization_channels SET source_url=? WHERE organization_id=? AND url=?',(url,chapter_id,link))
                if suffix and city==geografia.canonical_city(suffix[1]):
                    supplement(c,'organization',chapter_id,chapter,'city',city,suffix[1])
                extracted+=1
            except Exception as exc:hold(c,'organization',link,type(exc).__name__,{'city':city})
    else:
        anchored=[urljoin(url,a['href']) for a in soup.select('a[href]')]
        links=[link for link in src.get('links',[]) if link in anchored or link==url]
        organization(c,doc,src['name'],src['kind'],src['quote'],src.get('university'),src.get('city'),links,src['id'])

    if kind in {'gdg','upm','ieee'} and not extracted:raise ValueError('Directorio sin organizaciones reconocibles')

def monitored(c,src,doc):
    if isinstance(doc,ValueError) and str(doc) in ('HTTP 404','HTTP 410'):
        for row in c.execute("SELECT id,source_url FROM events WHERE status='active'"):
            if rastreo.same_url(row['source_url'],src['url']):
                hold(c,'event',src['url'],'missing_detail',dict(id=row['id']))
    if src['adapter']=='recheck':
        # El sondeo directo no debe alterar la rotación ni la salud del índice.
        src=dict(src,url=src['url']+'#osix-recheck')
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
        c.execute("""INSERT INTO monitor_failures VALUES(?,?,?,?,1) ON CONFLICT(url,kind) DO UPDATE SET
            failures=failures+1,last_attempt=excluded.last_attempt,error=excluded.error""",
            (src['url'],src['adapter'],now(),err))
    else:
        c.execute('DELETE FROM monitor_failures WHERE url=? AND kind=?',(src['url'],src['adapter']))
        c.execute("DELETE FROM review_queue WHERE kind='source' AND source=? AND json_extract(draft,'$.adapter')=?",
                  (src['url'],src['adapter']))
    # El agregado por URL solo se recupera cuando se han recuperado sus lectores.
    problem=c.execute("""SELECT kind,error,failures FROM monitor_failures WHERE url=?
                         ORDER BY failures DESC,last_attempt DESC,kind LIMIT 1""",(src['url'],)).fetchone()
    if problem:
        c.execute("""INSERT INTO monitored VALUES(?,?,?,NULL,?,?) ON CONFLICT(url) DO UPDATE SET
            kind=excluded.kind,failures=excluded.failures,last_attempt=excluded.last_attempt,error=excluded.error""",
            (src['url'],problem[0],now(),problem[1],problem[2]))
    else:
        c.execute('INSERT OR REPLACE INTO monitored VALUES(?,?,?,?,NULL,0)',(src['url'],src['adapter'],now(),now()))


def read(src):
    if src['adapter'] in ('ical','tribe') or src.get('kind')=='meetup' and src['adapter']!='detail':
        return None
    try:
        if src['adapter'] in ('calendar_script','public_calendar','rss','cafe','school_calendar','symposium','fp_sitemap','club_sitemap'):
            raw,url=estilos.fetch(src['url'],binary=True)
            return url,raw,None
        return document(src['url'])
    except Exception as exc:return exc

def each(c,sources,process,*,nested=False):
    with ThreadPoolExecutor(5) as pool:
        for src,doc in zip(sources,pool.map(read,sources)):
            if not isinstance(doc,Exception):
                c.execute('SAVEPOINT one_source')
                ancestry=tuple(x for x in (src.get('_channel'),src.get('_listing'),src.get('x_signal'),src['url']) if x)
                token=TRACE.set(TRACE.get()+ancestry)
                try:
                    process(c,src,doc)
                    if doc and doc[2] and not src.get('_blocked') and src['adapter'] not in ('chapter_profile','symposium_detail'):
                        agendas.credit(c,doc)
                except Exception as exc:
                    c.execute('ROLLBACK TO one_source')
                    doc=exc
                    hold(c,'source',src['url'],type(exc).__name__,{'adapter':src['adapter']})
                finally:
                    TRACE.reset(token)
                    c.execute('RELEASE one_source')
            if not src.pop('_partial',False):monitored(c,src,doc)
            if not nested:c.commit()
            if isinstance(doc,Exception):print(src['url'],type(doc).__name__,rastreo.diagnostic(doc),flush=True)


def startup(c,src,doc):
    url,text,_=doc
    name=src['name']
    if not all(q in text for q in (name,src['program'],src['quote'])):raise ValueError('Programa o fundadores sin prueba')
    uid=university(c,src['university'])
    candidates=[r for r in c.execute('SELECT * FROM startups WHERE university_id=?',(uid,))
                if estilos.norm(r['name'])==estilos.norm(name)]
    if len(candidates)>1 or candidates and candidates[0]['program_or_hackathon']!=src['program']:
        return hold(c,'startup',url,'program_change',dict(name=name,program=src['program']))
    ident=candidates[0]['id'] if candidates else key('startup',estilos.norm(name),uid)
    if reviewed(c,'startup',ident):return
    if c.execute("SELECT 1 FROM startups WHERE id=? AND status IN ('archived','quarantine')",(ident,)).fetchone():return
    basis=src.get('founder_basis','student')
    dates={}
    if basis=='student' and src.get('adapter') in ('program','project'):
        origin=src['quote']
        if src.get('founderPrefix'):
            span=re.search(re.escape(src['founderPrefix'])+r' [^.!?;]{2,160} '+re.escape(origin),text)
            if not span:return hold(c,'startup',url,'founder_review',dict(name=name))
            origin=span[0]
            src=dict(src,quote=origin)
        if (name not in origin or not re.search(r'\b(?:estudiantes?|estudiants?|alumn[oa]s?|alumnado|students?)\b',origin,re.I)
                or not re.search(r'\b(?:fundad|cread|idead|desarrollad|impulsad|cofundad|founde|create)\w*',origin,re.I)):
            return hold(c,'startup',url,'founder_review',dict(name=name))
    founded=src.get('founded_on')
    if basis=='recent_graduate' or src.get('graduated_on'):
        # Las dos fechas deben pertenecer a la misma prueba del vínculo fundador.
        import calendar
        quote=src['quote']
        try:
            graduated=datetime.strptime(src['graduated_on'],'%Y-%m-%d').date()
            birth=datetime.strptime(founded,'%Y-%m-%d').date()
            limit=graduated.replace(year=graduated.year+2,day=min(graduated.day,calendar.monthrange(graduated.year+2,graduated.month)[1]))
            valid=(str(graduated) in quote and str(birth) in quote and name in quote
                   and re.search(r'\b(?:gradu|titul|egres)\w*',quote,re.I)
                   and re.search(r'\b(?:fund|cre|found)\w*',quote,re.I)
                   and graduated<=birth<=min(limit,descubrir.today()))
        except (ValueError,TypeError,KeyError,OverflowError):valid=False
        if not valid:
            return hold(c,'startup',url,'ambiguous_graduation',dict(name=name,quote=quote))
        basis='recent_graduate'
        dates=dict(graduated_on=(str(graduated),quote),founded_on=(str(birth),quote))
    elif basis!='student':
        return hold(c,'startup',url,'founder_review',dict(name=name))
    elif founded:
        if (founded not in src['quote'] or name not in src['quote']
                or not re.search(r'\b(?:fund|crea|found)\w*',src['quote'],re.I)
                or datetime.strptime(founded,'%Y-%m-%d').date()>descubrir.today()):
            return hold(c,'startup',url,'founder_review',dict(name=name))
        dates['founded_on']=(founded,src['quote'])
    if candidates and (basis!=candidates[0]['founder_basis'] or founded!=candidates[0]['founded_on']):
        return hold(c,'startup',url,'founder_change',dict(id=ident,name=name))
    if src.get('website'):estilos.host(src['website'])
    published=src.get('published')
    if not published and src.get('adapter')=='program':
        hold(c,'startup',url,'unknown_publication_date',dict(name=name))
        return
    if published:
        if published not in text:raise ValueError('Fecha de publicación sin verificar')
        import evidencia
        try:day=datetime.strptime(published.replace('.','/').replace(' | ','/'),'%d/%m/%Y').date().isoformat()
        except ValueError:
            if re.fullmatch(r'\d{4}-\d\d-\d\d',published):
                date_from=date_to=datetime.strptime(published,'%Y-%m-%d').date()
            else:date_from,date_to=evidencia.interval(published)
            if date_from!=date_to:raise ValueError('Publicación sin fecha única')
            day=str(date_from)
        if founded and day<founded:raise ValueError('Noticia anterior a la fundación')
        if day>str(descubrir.today()):raise ValueError('Publicación futura')
        if c.execute("SELECT date(?)<date('now','-24 months')",(day,)).fetchone()[0] and not c.execute(
                "SELECT 1 FROM startups WHERE id=? AND date(last_confirmed_at)>=date('now','-24 months')",(ident,)).fetchone():
            c.execute("UPDATE startups SET status='archived',status_reason='historical_source' WHERE id=? AND (last_confirmed_at IS NULL OR date(last_confirmed_at)<date('now','-24 months'))",(ident,))
            hold(c,'startup',url,'historical_source',dict(name=name,quote=published))
            return
    if candidates and any(candidates[0][field]!=v for field,v in
            [('name',name),('stage',src['stage']),('website',src.get('website')),('source_url',url)]):
        return hold(c,'startup',url,'program_change',dict(id=ident,name=name))
    legal=document(src['legal']) if src.get('legal') else doc
    stage=src['stage']
    c.execute('''INSERT INTO startups(id,name,university_id,program_or_hackathon,founder_basis,founded_on,stage,source_url,website,reconfirm_due_at)
        VALUES(?,?,?,?,?,?,?,?,?,datetime('now','+6 months')) ON CONFLICT(id) DO NOTHING''',
        (ident,name,university(c,src['university']),src['program'],basis,founded,stage,url,src.get('website')))
    proofs=[proof(c,'startup',ident,legal,'stage',stage,src.get('legalQuote') or src['stageQuote'])]
    if published:proofs.append(proof(c,'startup',ident,doc,'datePublished',day,published))
    verify(c,'startup',ident,doc,dict(**dates,eligibility=(basis,src['quote']),name=(name,name),program=(src['program'],src['program'])),proofs)
    return ident

def record_source(c,ident,feed,url,kind='event'):
    if kind=='event':
        c.execute("INSERT OR IGNORE INTO observed_links VALUES(?,?)",(ident,feed))
        c.execute("INSERT OR IGNORE INTO discovery_sightings VALUES(?,?,?,?,NULL)",(ident,feed,url,now()))
    sid=key('student-source',feed)
    if kind not in TABLE:raise ValueError('Tipo de entidad')
    c.execute("INSERT OR IGNORE INTO sources(source_id,kind,url) VALUES(?,'student',?)",(sid,feed))
    c.execute(f"""INSERT INTO source_records(source_id,external_id,occurrence_key,{kind}_id,url,last_seen_at)
              VALUES(?,?,?,?,?,?) ON CONFLICT(source_id,external_id,occurrence_key)
              DO UPDATE SET last_seen_at=excluded.last_seen_at,url=excluded.url,missing_since=NULL""",
              (sid,ident,kind,ident,url,now()))


def save_event(c,ident,item,org,doc,fields,eligibility_doc=None,*,reschedule=False,extra_proofs=(),remote_correction=False):
    import seguimiento
    old=c.execute('SELECT * FROM events WHERE id=?',(ident,)).fetchone()
    if old and reviewed(c,'event',ident):return
    if old and rastreo.same_url(old['source_url'],item['url']):
        item['url']=old['source_url']
    if old and old['status'] in ('archived','quarantine'):return
    if old and old['state']=='postponed' and item.get('start') and old['status']=='active':
        before=json.loads(old['payload'])
        if before.get('previousStart')==item['start'] or 'session' in fields:
            hold(c,'event',doc[0],'postponement_conflict',dict(id=ident,proposed=item['start']))
            return
    # Incluir sede y hora en la comprobación previa. Si dos fichas convergen,
    # conservar la última versión íntegra hasta poder resolver su identidad.
    before=json.loads(old['payload']) if old else {}
    if (not old or any(before.get(k)!=item.get(k) for k in ('name','start','city','region','place','startAt'))
            or old['status']=='pending') and rastreo.duplicate(c,item,ident):
        if old and old['status']=='active' and (old['name'],old['start'],before.get('city'))==(item.get('name'),item.get('start'),item.get('city')):
            return
        if old and old['status']=='active':
            rastreo.review_status(c,old['source_url'],doc[1],ident=ident,reason='possible_duplicate',source=doc[0])
        return
    if org and item.get('start') and (item.get('end') or item['start'])>=str(descubrir.local_day(item.get('city'))):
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
        if org is None and old['organization_id'] and not changed_date and (
                old['source_url'].rstrip('/')==item['url'].rstrip('/') and
                before.get('city')==item.get('city') and estilos.norm(old['name'])==estilos.norm(item['name'])):
            # La agenda general vuelve a acreditar la sesión sin ser autoridad sobre su club.
            for field,(value,quote) in fields.items():
                supplement(c,'event',ident,doc,field,value,quote)
            for feed in set(TRACE.get()+(doc[0],)):
                record_source(c,ident,feed,item['url'])
            c.execute('UPDATE events SET checked=? WHERE id=?',(now(),ident))
            return True
        same_session=(reschedule and item.get('start') and estilos.norm(old['name'])==estilos.norm(item['name']))
        promotion=(org and not old['organization_id'] and not changed_date
                   and estilos.norm(old['name'])==estilos.norm(item['name']) and item.get('start'))
        if (changed_date and not same_session or old['source_url']!=item['url']
                or before.get('city')!=item['city'] and not (remote_correction and same_session and not changed_date
                    and before.get('city') and item.get('modality')=='online')
                or old['organization_id']!=org and not promotion):
            db.quarantine(c,ident,item,'changed_session')
            hold(c,'event',doc[0],'changed_session',dict(id=ident,previous=old['start'],proposed=item.get('start')))
            c.execute("UPDATE events SET status='quarantine',status_reason='changed_session',updated_at=? WHERE id=?",
                      (now(),ident))
            c.execute('DELETE FROM activity WHERE event_id=?',(ident,))
            return
    if item.get('start') and not item.get('end'):
        item['endUnknown']=True
        fields.pop('end',None)
    online=item.get('modality')=='online'
    if online and ((fields.get('modality',(None,))[0]!='online' and not any(
                        field=='modality' and value=='online' and doc[0]==item['url']
                        for doc,field,value,_ in extra_proofs))
                   or item.get('city') or item.get('place') or item.get('coords')
                   or not {'region','eligibility'}<=fields.keys()
                   or fields['region'][0]!=item.get('region') or not item.get('region')):
        raise ValueError('Prueba en línea sin ámbito acreditado o con sede física')
    item.update(id=ident,coords=None if online else geografia.coords(item['city'],{}),origin=estilos.host(item['url']))
    if not online and not item['coords']:raise ValueError('Municipio sin confirmar')
    if org:item['organizer']=c.execute('SELECT name FROM organizations WHERE id=?',(org,)).fetchone()[0]
    if old and old['status'] in ('active','pending'):
        before=json.loads(old['payload'])
        # El calendario aporta sesiones, el detalle sus inscripciones. Mantener el
        # origen del listado y los datos del detalle solo para la misma convocatoria.
        if (old['status']=='active' and old['start']==item.get('start') and old['end']==item.get('end')
                and old['organization_id']==org and before.get('city')==item.get('city')
                and rastreo.same_url(old['source_url'],item['url'])):
            if 'session' in fields and isinstance(doc[2],str) and doc[2].startswith(('ical ','tribe ')):
                if before.get('detailSource')==before.get('url'):
                    item['detailSource']=before['detailSource']
                if not item.get('registration') and before.get('registration'):
                    item['registration']=before['registration']
                if before.get('place') and not item.get('place'):
                    item['place']=before['place']
            elif before.get('listingUrl') and not rastreo.same_url(before['listingUrl'],item['url']):
                item['listingUrl']=before['listingUrl']
        if 'sponsors' not in fields and not any(p[1]=='sponsors' for p in extra_proofs) and c.execute("""SELECT 1 FROM evidence WHERE event_id=?
                AND field_path='sponsors' AND json(value_json)=json(?)""",
                (ident,json.dumps(before.get('sponsors'),ensure_ascii=False))).fetchone():
            for field in ('sponsors','sponsorLogos','sponsorSource'):
                if field in before:item[field]=before[field]
        if before!=seguimiento.normalized_event(item):
            c.execute("UPDATE events SET status='pending' WHERE id=?",(ident,))
    zone='Atlantic/Canary' if item.get('region')=='Canarias' or (item.get('coords') and item['coords'][1]<30) else 'Europe/Madrid'
    seguimiento.put(c,item,checked=now(),local_zone=zone)
    saved=c.execute('SELECT state,payload FROM events WHERE id=?',(ident,)).fetchone()
    if not saved or saved[0] in ('past','cancelled','excluded','missing'):return
    if (json.loads(saved[1]).get('sponsors') or [])!=(item.get('sponsors') or []):
        raise ValueError('Persistencia incompleta de patrocinadores')
    c.execute('UPDATE events SET eligibility=?,organization_id=?,municipality_id=?,modality=? WHERE id=?',
              ('organizer' if org else 'audience',org,None if online else town(c,item['city']),item.get('modality'),ident))
    c.execute("""UPDATE events SET timezone=CASE WHEN ?='Canarias' OR
        (SELECT province FROM municipalities WHERE id=municipality_id) IN ('Las Palmas','Santa Cruz de Tenerife')
        THEN 'Atlantic/Canary' ELSE 'Europe/Madrid' END WHERE id=?""",(item.get('region'),ident))
    extra=[proof(c,'event',ident,*args) for args in extra_proofs]
    if eligibility_doc:
        parent,body,quote=eligibility_doc
        extra.append(proof(c,'event',ident,(parent,body,None),'eligibility','audience',quote))
    unchanged=bool(old and old['status']=='active' and old['payload']==saved[1] and old['organization_id']==org)
    verify(c,'event',ident,doc,fields,extra,unchanged=unchanged)
    record_source(c,ident,doc[0],item['url'])
    if org:
        c.execute("INSERT OR IGNORE INTO event_organizations VALUES(?,?,'organizer')",(ident,org))
    if org and item.get('start'):
        c.execute('INSERT OR REPLACE INTO activity VALUES(?,?,?)',(org,ident,item['start']))
    return True

def local_date(row,field='startDate',zone=None):
    from convocatorias import local_stamp
    try:return local_stamp(row.get(field),row,zone)
    except (ValueError,TypeError,KeyError,AttributeError):return None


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
            a,b=(local_date(row,k) for k in ('startDate','endDate'))
            if a and b and a<=b and b>=str(descubrir.local_day(city)):matches.append((a,b,raw))
    if len(matches)==1:return matches[0]


def showcase(c,src,item,doc,fields):
    """Cartel propio de la portada. Tiene fuente y citas, pero no acredita público estudiantil."""
    url,text,soup=doc
    quotes=[src['quote']]+[q for k,(_,q) in fields.items() if k!='eligibility']
    if not all(q and q in text for q in quotes):raise ValueError('Cartel sin evidencia')
    signup=item.get('registration',{}).get('url')
    if signup and not any(urljoin(url,a['href'])==signup for a in soup.select('a[href]')):
        raise ValueError('Inscripción sin enlace')
    item.update(id=src['id'],osixAction=True,scope='osix',origin=estilos.host(url),sourceUrl=url,coords=geografia.coords(item['city'],{}))
    body=json.dumps(dict(text=text,html=str(soup)),ensure_ascii=False)
    digest=sha256(body.encode()).hexdigest()
    c.execute('INSERT OR IGNORE INTO documents VALUES (?,?)',(digest,body))
    c.execute('INSERT OR REPLACE INTO showcase VALUES(?,?,?,?)',
              (src['id'],json.dumps(item,ensure_ascii=False),digest,json.dumps(quotes)))
    c.execute("UPDATE events SET status='archived',status_reason='osix_featured' WHERE id=?",(src['id'],))


def event(c,src,doc):
    import evidencia
    url,text,soup=doc
    ident=src['id']
    city=src['city']
    locality=src.get('locality',city)
    label=src['name']
    if soup:
        for node in soup.select('script[type="application/ld+json"]'):
            raw=str(node.string or '')
            try:items=list(descubrir.events(json.loads(raw)))
            except ValueError:continue
            for row in items:
                status=str(row.get('eventStatus') or '').split('/')[-1]
                if status not in ('EventCancelled','EventPostponed'):continue
                if estilos.norm(row.get('name') or '')!=estilos.norm(src.get('structuredName',label)):continue
                target=src.get('public',url)
                if row.get('url') and destination(row['url'])!=destination(target):continue
                return change(c,src.get('organization'),target,dict(row,name=label),status,(url,raw,'Event.eventStatus'))
    if reviewed(c,'event',ident):return
    if not all(q in text for q in (label,src['quote'],locality)):raise ValueError('Nombre, ámbito o localidad sin evidencia')
    if re.search(r'\b(?:evento|jornada|hackath[oó]n|edición|taller|actividad|convocatoria)\s+(?:ha sido |se ha )?(?:cancelad[oa]|suspendid[oa]|aplazad[oa]|pospuest[oa])\b',text,re.I):
        rastreo.review_status(c,src.get('public',url),text,ident=ident,reason='status_review',source=url)
        return
    org=src.get('organization')
    if not org and re.search(r'\bde todo tipo de perfiles:\s*.{0,180}\b(?:profesorado|profesionales|trabajadores)\b',text,re.I):
        rastreo.review_status(c,src.get('public',url),text,ident=ident,reason='mixed_audience',source=url)
        hold(c,'event',url,'mixed_audience',dict(id=ident,quote=src['quote']))
        return
    fields=dict(eligibility=('organizer' if org else 'audience',src['quote']),name=(label,label),city=(city,locality))
    item=dict(name=label,url=src.get('public',url),type=src.get('type','Hackathons'),city=city,start=None,end=None)
    registration,ignored=rastreo.registration_dates(text)
    interval=confirmed_interval(soup,src.get('structuredName',label),city)
    if interval:
        item.update(start=interval[0],end=interval[1])
    elif src.get('dates') or src.get('dateMode'):
        def celebration(match):
            if any(left<match.end() and match.start()<right for left,right in ignored):return False
            if evidencia.non_event_date(text,*match.span()):return False
            near=text[max(0,match.start()-220):match.end()+132]
            return label in near or locality in near or bool(re.search(
                r'\b(?:se celebra(?:rá)?|tendrá lugar|gran final|hacka(?:t|th)[oó]n|fechas?|fase [iv]+|campus|edición|takes place|evento|presencial)\b|📅',near,re.I))
        quote=src.get('dates')
        if src.get('dateMode'):
            found={}
            for pattern in evidencia.DATES:
                for match in pattern.finditer(text):
                    if not celebration(match):continue
                    if bool(match.groupdict().get('last'))!=(src['dateMode']=='range'):continue
                    try:found[evidencia.interval(match.group())]=LocatedQuote(match)
                    except ValueError:continue
            if len(found)==1:quote=next(iter(found.values()))
        elif quote:
            quote=next((LocatedQuote(m) for m in re.finditer(re.escape(quote),text) if celebration(m)),None)
        if not quote:
            hold(c,'event',url,'date_review',dict(id=ident))
            return
        a,b=evidencia.interval(quote)
        if c.execute("SELECT 1 FROM events WHERE id=? AND status='archived'",(ident,)).fetchone() and b>=descubrir.today():
            hold(c,'event',url,'new_edition',dict(id=ident,quote=quote))
            return
        if b<descubrir.local_day(city):return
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
                    or local_date(record)!=item['start']
                    or geografia.event_place(record)[0]!=city):continue
            location=descubrir.fields(record,url).get('place')
            if location and not record.get('hide_location'):
                if location.get('address')==location.get('venue'):location.pop('address',None)
                item['place']=location
                fields.pop('place.venue',None)
            break
    editorial_signup=None
    if src.get('signup'):
        target=urljoin(url,src['signup'])
        if target==url or any(urljoin(url,a['href'])==target for a in soup.select('a[href]')):
            item['registration']=dict(url=target,source=url)
            link=next((str(a) for a in soup.select('a[href]') if urljoin(url,a['href'])==target),url)
            editorial_signup=(target,link)
    signup=editorial_signup or rastreo.registration(soup,url)
    if signup and not item.get('registration'):
        item['registration']=dict(url=signup[0],source=url)
    if item.get('start') and all(v[0]<=item['end'] for v in registration.values()):
        for field,(stamp,quote) in registration.items():
            item.setdefault('registration',dict(source=url))[field]=stamp
            fields['registration.'+field]=(stamp,quote)
    if src.get('scope')=='osix':
        item.update(organizer=src['organizer'])
        fields['organizer']=(src['organizer'],src['organizerQuote'])
        return showcase(c,src,item,doc,fields)
    extra=[]
    if org and src['quote']==label:
        # El título por sí solo no prueba quién organiza. Vincular al canal y
        # conservar también la acreditación del colectivo en la revisión.
        proof_row=c.execute("""SELECT e.source_url,d.body,e.quote FROM evidence e JOIN documents d
            ON d.digest=e.document_sha256 JOIN organizations o ON o.id=e.organization_id
            WHERE o.id=? AND o.status='active' AND e.field_path='eligibility' AND e.quote IS NOT NULL
            ORDER BY e.id DESC LIMIT 1""",(org,)).fetchone()
        if not proof_row or not any(rastreo.same_url(r[0],url) for r in c.execute(
                "SELECT url FROM organization_channels WHERE organization_id=? AND enabled=1 AND verified_at IS NOT NULL",(org,))):
            return hold(c,'event',url,'organizer_review',dict(id=ident))
        del fields['eligibility']
        extra.append(((proof_row[0],proof_row[1],None),'eligibility','organizer',proof_row[2]))
    prior=c.execute("SELECT start,name,source_url,status FROM events WHERE id=?",(ident,)).fetchone()
    # La ficha editorial individual con una única fecha inequívoca es autoridad
    # para su propia edición. Un cambio de año no acredita continuidad.
    revise=bool(prior and prior[3]=='active' and prior[0] and item.get('start')
                and prior[0][:4]==item['start'][:4] and prior[1]==label
                and rastreo.same_url(url,prior[2]) and (interval or (src.get('dateMode') and org and soup)))
    if not save_event(c,ident,item,org,doc,fields,reschedule=revise,extra_proofs=extra):return
    if revise and prior[0]!=item['start']:
        hold(c,'event',url,'date_changed',dict(id=ident,previous=prior[0],current=item['start']))
    rastreo.signup(c,ident,url,item,signup)
    if interval:
        if item.get('place') and 'place.venue' not in fields:
            supplement(c,'event',ident,(url,interval[2],'Event.location'),'place',item['place'],interval[2])
        for field in ('start','end'):
            supplement(c,'event',ident,(url,interval[2],'Event.'+field+'Date'),field,item[field],interval[2])
    elif not item['start']:
        suggestion=evidencia.analyze(c,text,'event',evidencia.registration_links(soup,url))
        if suggestion:hold(c,'event',url,'model_review',suggestion)
    return ident

def structured(c,src,doc):
    """Solo fichas con vinculación del canal al organizador, sin atribuir agendas de terceros."""
    import panorama,evidencia
    url,text,soup=doc
    org=src['organization_id']
    src=dict(src,final=url)
    found=False
    if estilos.host(url)=='gdg.community.dev' and '/events/details/' in url:
        node=soup.find('script',id='__NEXT_DATA__')
        if node:
            try:bevy=json.loads(node.string)['props']['pageProps']['eventData']
            except (TypeError,ValueError,KeyError):bevy={}
            state={'Canceled':'EventCancelled','Cancelled':'EventCancelled','Postponed':'EventPostponed'}.get(bevy.get('status'))
            if (state and str(bevy.get('url')).rstrip('/')==url.rstrip('/') and
                    organizer_matches(c,src,dict(url=url))):
                return change(c,org,url,dict(name=bevy.get('title'),startDate=bevy.get('start_date_iso')),state,
                              (url,str(node.string),'__NEXT_DATA__.props.pageProps.eventData.status'))
        remote=charlas.virtual_session(soup,url,bevy) if node else None
        row=remote[0] if remote else descubrir.gdg_event(str(soup),url)
        if not row and node:
            day=descubrir.iso_day(bevy.get('start_date_iso')) or src.get('_upcoming')
            if day and day>=str(descubrir.today()):
                hold(c,'event',url,'incomplete_chapter_event',dict(start=day,organization=org,
                     title=bevy.get('title'),channel=src.get('_channel'),selector='__NEXT_DATA__.props.pageProps.eventData'))
                return
        if node and row and row['end']>=str(descubrir.local_day(row['city'])):
            if row['type']=='Meetups' and (charlas.TALK.search(row['name']) or charlas.is_presentation(bevy)):
                row['type']='Charlas'
            raw=str(node.string)
            if not organizer_matches(c,src,row):
                hold(c,'event',url,'chapter_mismatch',row)
                return
            metadata='__NEXT_DATA__.props.pageProps'
            info=(url,raw,metadata+'.eventData')
            facts={'eligibility':('organizer',raw),'session':({k:v for k,v in row.items()
                   if k not in ('registration','sponsorLogos','sponsorSource','sponsors','collaborators')},raw)}
            extra=[]
            if remote:
                # Dos pruebas independientes para el capítulo español y la modalidad.
                if not src.get('id') or not c.execute('''SELECT 1 FROM organization_channels ch JOIN organizations o
                    ON o.id=ch.organization_id WHERE ch.id=? AND o.id=? AND o.kind='GDG on Campus'
                    AND ch.enabled AND ch.verified_at IS NOT NULL''',(src['id'],org)).fetchone():return
                facts['region']=('España',json_quote(raw,bevy['chapter_title']))
                extra.append(((url,remote[1],'Event.eventAttendanceMode'),'modality','online',remote[1]))
            if row.get('registration'):
                tickets=next((str(s.string) for s in soup.select('script') if s.string and
                              re.search(r'Globals\.eventInfo\.tickets\s*=',s.string)),None)
                if tickets:
                    extra.append(((url,tickets,'Globals.eventInfo.tickets'),'registration',row['registration'],tickets))
                else:extra.append((info,'registration',row['registration'],raw))
            if row.get('sponsors'):
                extra.append(((url,raw,metadata+'.customBlockData.prefetchedData.event_sponsor'),
                              'sponsors',row['sponsors'],raw))
            save_event(c,key(org,row['sourceId']),row,org,info,facts,reschedule=True,extra_proofs=extra)
            return
    records=[]
    for node in soup.select('script[type="application/ld+json"]'):
        raw=node.string or ''
        try:items=list(descubrir.events(json.loads(raw)))
        except ValueError:continue
        records.extend((row,str(raw)) for row in items)
    observed={}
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
        span=None
        if (not row.get('startDate') and not row.get('endDate') and len(records)==1 and destination(target)==destination(url)
                and isinstance(row.get('description'),str)):
            original_description=row['description']
            span=rastreo.description_interval(original_description)
            if span:row=dict(row,startDate=str(span[0]),endDate=str(span[1]))
        if target.rstrip('/')==url.rstrip('/'):target=url
        item=panorama.session(row,target,dict(kind=src['kind'],url=url))
        if not item:
            if (descubrir.iso_day(row.get('startDate')) or '')>=str(descubrir.today()):
                hold(c,'event',url,'incomplete_structured_event',dict(title=row.get('name'),start=row['startDate'],
                     organization=org,target=target,selector='JSON-LD Event'))
            continue
        if not descubrir.iso_day(row.get('endDate')):
            item.update(end=None,endUnknown=True)
            item.pop('endAt',None)
        if (item['type']=='Conferencias' and estilos.norm(item['name']).startswith('hack')
                and re.search(r'\bhacka(?:th|t)[oó]n\b',str(row.get('description','')),re.I)):
            item['type']='Hackathons'
        owners=row.get('organizer') or []
        if isinstance(owners,dict):owners=[owners]
        links=[str(o['url']).rstrip('/') for o in owners if isinstance(o,dict) and o.get('url')]
        if not organizer_matches(c,dict(src,owners=links),item):
            hold(c,'event',target,'organizer_mismatch',item)
            continue
        previous=local_date(row,'previousStartDate')
        if not row.get('offers'):item.pop('registration',None)
        signup=rastreo.registration(soup,url) if len(records)==1 and url==target else None
        if signup and not item.get('registration'):
            item['registration']=dict(url=signup[0],source=url)
        fields={k:(v,raw) for k,v in dict(eligibility='organizer',name=item['name'],start=item['start'],end=item['end'],city=item['city']).items()}
        if item.get('registration') and row.get('offers'):fields['registration']=(item['registration'],raw)
        if item.get('sponsors') and row.get('sponsor'):fields['sponsors']=(item['sponsors'],raw)
        if span:
            fields.pop('start',None)
            fields.pop('end',None)
        ident=rastreo.session(c,org,item,(url,raw,'JSON-LD Event '+item['name']),fields,
            single=len(records)==1 and (target==url or urlsplit(target).path not in ('','/')),
            previous=previous,uid=row.get('@id') if row.get('@id') and len(records)==1 else None)
        if ident and span:
            supplement(c,'event',ident,(url,raw,'Event.description'),'description',original_description,raw)
            for field in ('start','end'):
                quote=next(m[0] for pat in evidencia.DATES for m in pat.finditer(original_description) if m.groupdict().get('last'))
                supplement(c,'event',ident,(url,raw,None),field,item[field],json_quote(raw,quote))
        if ident:
            import diario
            diario.announcement(c,ident,url,row,raw)
            observed[ident]=True
            rastreo.signup(c,ident,url,item,signup)
        if ident and src.get('anchor'):
            supplement(c,'event',ident,(src.get('_listing',src['direct'][0]),src['anchor'],'a[href]'),'channelLink',target,src['anchor'])
    if len(records)>1:
        if len(observed)!=len(records):observed[None]=False
        rastreo.reconcile_series(c,org,url,records,observed)
    if not found and charlas.club_card(c,src,doc):return
    if not found and campus.plain_session(c,src,doc):return
    if not found and src.get('adapter')=='detail':charlas.future_review(c,src,doc)


def change(c,org,target,row,state,doc,*,event_id=None):
    day=local_date(row)
    if row.get('startDate') and not day:return hold(c,'event',target,'change_without_match',row)
    def same_name(r):
        label=r['name']
        if estilos.host(target)=='gdg.community.dev' and ' · ' in label:
            label=label.split(' · ',1)[1]
        return estilos.norm(row.get('name') or '') in {estilos.norm(r['name']),estilos.norm(label)}
    rows=[]
    for r in c.execute("""SELECT * FROM events WHERE status='active'
                           AND (organization_id IS ? OR ? IS NULL)""",(org,org)):
        if not rastreo.same_url(r['source_url'],target):continue
        if event_id and r['id']!=event_id:continue
        if not same_name(r) and not (day and rastreo.single_listing(target)):continue
        local=local_date(row,zone=r['timezone'])
        if day and local!=(r['start'] or json.loads(r['payload']).get('previousStart')):continue
        rows.append(r)
    if len(rows)>1 and row.get('startDate'):
        rows=[r for r in rows if json.loads(r['payload']).get('startAt')==row['startDate']]
    if not rows:
        prior='cancelled' if state=='EventCancelled' else 'postponed'
        for past in c.execute('SELECT * FROM events WHERE state=?',(prior,)):
            if (rastreo.same_url(past['source_url'],target) and same_name(past)
                    and (not day or local_date(row,zone=past['timezone'])==(past['start'] or json.loads(past['payload']).get('previousStart')))):return
    if len(rows)!=1:
        hold(c,'event',target,'change_without_match',row)
        return
    ident=rows[0]['id']
    cancelled=state=='EventCancelled'
    supplement(c,'event',ident,doc,'eventState',state,row.get('_status_quote') or doc[1])
    data=json.loads(rows[0]['payload'])
    if cancelled:
        start=rows[0]['start'] or data.pop('previousStart',None)
        end=rows[0]['end'] or data.pop('previousEnd',None)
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


def channels(c,config,scheduled=False,*,due=None):
    import conectores,agendas_json
    known={e['url'] for e in config['events']}
    sources=[dict(r) for r in c.execute("""SELECT ch.*,o.name,m.name club_city FROM organization_channels ch
       JOIN organizations o ON o.id=ch.organization_id LEFT JOIN municipalities m ON m.id=o.municipality_id
       WHERE (o.status='active' OR o.status_reason='no_activity') AND ch.enabled=1 AND ch.verified_at IS NOT NULL AND ch.kind NOT IN ('instagram','github')
       AND (?=0 OR ch.failures=0 OR ch.next_check_at IS NULL OR datetime(ch.next_check_at)<=datetime('now'))
       ORDER BY ch.next_check_at,ch.id""",(int(scheduled),)) if r['url'] not in known]
    if due is not None:
        sources=[s for s in sources if s['id'] in due]
    shared=destinos.conflicts(c) if due is None else destinos.blocked(c)
    sources=[s for s in sources if destinos.identity(s['url']) not in shared]
    details={}
    year=descubrir.today().year
    def queue(src,target,anchor=None):
        org=src['organization_id']
        target=target.partition('#')[0]
        if not target or target in known or target.rstrip('/')==src['url'].rstrip('/'):return
        if re.search(r'(?:^|&)(?:share|replytocom|print|add-to-cart)=',urlsplit(target).query,re.I):return
        years=[int(v) for v in re.findall(r'(?<!\d)20\d{2}(?!\d)',target)]
        if years and max(years)<year:return
        if charlas.domain(target) in ('docs.google.com','forms.gle','forms.office.com'):return
        link=dict(src,url=target,adapter='detail',_channel=src['url'])
        if anchor:
            link['direct']=(src['url'],target)
            link['anchor']=str(anchor)
        if estilos.host(target) in ('lu.ma','luma.com'):link['kind']='luma'
        priority=0 if year in years or year+1 in years else 1
        topic=re.sub(r'[-_/]+',' ',target+' '+(plain(anchor) if anchor else ''))
        if charlas.TALK.search(topic):priority-=2
        if charlas.AI.search(topic):priority-=2
        if re.search(r'\bml engineer\b',topic,re.I):priority-=2
        if src.get('_upcoming'):priority=-10
        group=details.setdefault(org,{})
        if target not in group or priority<group[target][0]:group[target]=(priority,link)
    for src,target in campus.gdg_links(c,sources):queue(src,target)
    embeds=[]
    def chapter(c,src,doc):
        charlas.observe(c,src,doc)
        charlas.chapter(c,src,doc,queue)
    chapters=[dict(s,adapter='chapter_profile') for s in sources if estilos.host(s['url'])=='gdg.community.dev']
    each(c,chapters,chapter)
    sources=[s for s in sources if estilos.host(s['url'])!='gdg.community.dev']
    def parse(c,src,doc):
        url=src['url']
        origin=src
        if src['adapter'] in ('ical','tribe') or src['kind']=='meetup':
            from collections import Counter
            src['_stats']=Counter()
            src['_capture']=True
            src['_club_calendar']=True
            # País del directorio. La localidad debe constar en la convocatoria.
            src['country']='ES'
            if src['kind']=='meetup':
                parts=urlsplit(url)
                match=re.fullmatch(r'(/(?:[a-z]{2}-[A-Z]{2}/)?[^/]+)(?:/events(?:/ical)?)?/?',parts.path)
                if not match:raise ValueError('Se requiere un grupo de Meetup')
                src=dict(src,url=parts._replace(path=match[1]+'/events/ical/',query='',fragment='').geturl())
            rows=conectores.tribe(src) if src['adapter']=='tribe' else conectores.calendar(src)
            for item in rows:
                if not item:continue
                if not organizer_matches(c,src,item):
                    if item.get('_uid'):
                        rastreo.review_calendar_uid(c,src,item['_uid'],'calendar_organizer')
                    hold(c,'event',item['url'],'calendar_organizer',item)
                    continue
                raw=src['_raw']
                uid=item.pop('_uid',None)
                series=item.pop('_series',None)
                detail=item.pop('_detail',None)
                ident=rastreo.session(c,src['organization_id'],item,
                    (src.get('_source',src['url']),raw,src['adapter']+' '+item['name']),{'eligibility':('organizer',raw),'session':(item,raw)},uid=uid,feed_key=src['url'],series=series)
                if ident and detail:
                    supplement(c,'event',ident,detail,'location',item.get('place') or item.get('city'),detail[1])
            c.execute('INSERT OR REPLACE INTO calendar_stats VALUES(?,?,?)',
                      (src['id'],now(),json.dumps(src['_stats'],sort_keys=True)))
            for uid in src.get('_out_of_scope',()):
                rastreo.review_calendar_uid(c,src,uid,'calendar_scope')
            for series,uid in src.get('_excluded',()):
                rastreo.exclude_instance(c,src['organization_id'],src['url'],series,uid,src['_raw'],src.get('_source'))
            for uid in src.get('_cancelled',()):
                rastreo.cancel_uid(c,src['organization_id'],src['url'],uid,src['_raw'],source=src.get('_source'))
            if src.get('_complete_calendar') and not src.get('_issues'):
                rastreo.check_calendar_index(c,src)
        else:
            if src.get('kind')=='website':
                if not destinos.record(c,src,doc[0]):
                    src['_blocked']=True
                    destinos.revalidate(c,src,doc)
                    return
                charlas.observe(c,src,doc)
                agendas.feed_links(c,src,doc)
                indices_web.observe(c,src,doc)
                agendas_json.discover(c,src,doc)
                if doc[2].select_one('blockquote.twitter-tweet'):embeds.append((src,doc))
            structured(c,src,doc)
            if re.search(r'ganador|winner|premiad',doc[1],re.I):watch(c,src,doc)
            for a in doc[2].select('a[href],link[type="text/calendar"][href]'):
                when=a.select_one('time[datetime]')
                if when:
                    day=descubrir.iso_day(when['datetime'])
                    if day and day<str(descubrir.today()):continue
                if a.find_parent('blockquote',class_='twitter-tweet'):continue
                target=descubrir.public_url(a['href'],doc[0])
                if not target or target in known or target==doc[0]:continue
                host=estilos.host(target).removeprefix('www.')
                base=estilos.host(doc[0]).removeprefix('www.')
                if host==base and host not in campus.PLATFORMS and not campus.within(src['url'],target):continue
                subpage=(host in ('talks.'+base,'events.'+base,'agenda.'+base) and not campus.institutional(doc[0]))
                if host!=base and host not in campus.PLATFORMS and not subpage:continue
                if urlsplit(target).query=='ical=1':continue
                if not subpage and urlsplit(target).path in ('','/'):continue
                if re.search(r'\.(?:pdf|jpg|webp|png|svg|zip|ics|jpeg)$',urlsplit(target).path,re.I):continue
                if not subpage and host not in campus.PLATFORMS and not (charlas.listing(target,plain(a)) or
                        re.search(r'/e/|hackathon|taller|inscri|workshop|CTF',target+' '+plain(a),re.I)):continue
                if host in campus.PLATFORMS and not re.search(r'/events?/\d+|/e/[^/]+',urlsplit(target).path):
                    charlas.platform(c,src,doc,a,target,host)
                queue(src,target,a if same_landing(src['url'],doc[0]) else None)
        if src.get('_issues'):
            hold(c,'source',url,'partial_channel',dict(issues=src['_issues'][:5]))
            monitored(c,origin,ValueError('Lectura parcial'))
            origin['_partial']=True
            return
        c.execute("UPDATE organization_channels SET failures=0,last_ok=?,next_check_at=datetime('now','+12 hours') WHERE id=?",(now(),src['id']))
    if due is None:
        each(c,sources,parse)
        blocked=destinos.blocked(c)
        sources=[s for s in sources if destinos.identity(s['url']) not in blocked]
        for src,doc in embeds:charlas.embedded(c,src,doc,queue)
        charlas.signals(c,[*sources,*chapters],queue)
        indices_web.scan(c,sources,queue)
        agendas_json.scan(c,sources,queue)
    else:
        each(c,[s for s in sources if s['adapter']=='ical'],parse)
    agendas.feeds(c,sources,queue,due=due)
    batch=rastreo.batch(c,details,limit=2 if due is not None else 6)
    visited={(s['organization_id'],s['url']) for s in batch}
    details.clear()
    def second(c,src,doc):
        structured(c,src,doc)
        if due is not None or src.get('x_signal') or src['kind']!='website':return
        home=src['_channel']
        if campus.institutional(home,src.get('source_url')):return
        path=urlsplit(src['url']).path.rstrip('/')
        if not (charlas.listing(src['url']) and not re.search(r'/\d+(?:/|$)',path)):return
        base=charlas.domain(home)
        if not base or charlas.domain(doc[0]) not in (base,'talks.'+base,'agenda.'+base,'events.'+base):return
        agendas.feed_links(c,src,doc)
        for a in doc[2].select('a[href]'):
            target=descubrir.public_url(a['href'],doc[0])
            if not target or urlsplit(target).query=='ical=1' or target in (home,doc[0]) or (src['organization_id'],target) in visited:continue
            host=charlas.domain(target)
            if a.find_parent("blockquote",class_="twitter-tweet"):continue
            if host not in campus.PLATFORMS and (host!=charlas.domain(doc[0]) or not charlas.navigation(target,plain(a))):continue
            if re.search(r'\.(?:jpg|jpeg|webp|png|svg|pdf|zip|ics)$',urlsplit(target).path,re.I):continue
            if host==base and host not in campus.PLATFORMS and not campus.within(home,target):continue
            inner=dict(src,url=home,_listing=doc[0])
            inner.pop('direct',None)
            queue(inner,target,a)
    each(c,batch,second)
    each(c,rastreo.batch(c,details,limit=3),structured)

def watch(c,src,doc):
    """Resultados publicados por programas, premios y canales. La detección no acredita al ganador."""
    url,text,soup=doc
    import programas,convocatorias,divulgacion,oncef
    if src['adapter']=='oncef':return oncef.index(c,src,doc)
    if src['adapter'] in divulgacion.ROOTS or src['adapter']=='cafe':
        return divulgacion.watch(c,src,doc)
    red_estudiantil.observe(c,src,doc)
    if src['adapter'] in convocatorias.SOURCES:return convocatorias.index(c,src,doc)
    import academicas
    if src['adapter'] in academicas.SOURCES:return academicas.SOURCES[src['adapter']](c,src,doc)
    if src['adapter']=='formula_results':return listados.formula_results(c,src,doc)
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
    import submit
    config=configuration(c)
    national_config=config.copy()
    previous=charlas.initial(c)
    started=now()
    if scheduled:
        for group in ('directories','events','startups','watch'):
            def ready(src):
                row=c.execute("""SELECT last_attempt,failures FROM monitor_failures
                              WHERE url=? AND kind=?""",(src['url'],src['adapter'])).fetchone()
                if not row:return True
                delay=min(86400,1800*2**min(6,row[1]-1))
                return (datetime.fromisoformat(started)-datetime.fromisoformat(row[0])).total_seconds()>=delay
            config[group]=[s for s in config[group] if ready(s)]
    submit.revalidate(c)
    for name,handler in [('directories',directories),('events',event),('startups',startup)]:
        each(c,config[name],handler)
        c.commit()
    each(c,missing_profiles(c),campus.profile)
    expanded=red_nacional.campuses(c,config)
    red_estudiantil.scan(c,expanded)
    listados.verify_sites(c)
    listados.consolidate(c)
    channels(c,config,scheduled=scheduled)
    agendas.scan(c,expanded)
    red_nacional.scan(c,national_config)
    each(c,config['watch'],watch)
    rastreo.revisit(c,started)
    prepare_candidates(c)
    charlas.observe_results(c,previous,started,configuration(c))
    c.commit()
    for group in ('directories','events','startups','watch'):
        if config[group] and not any(c.execute('SELECT 1 FROM monitored WHERE url=? AND failures=0',(src['url'],)).fetchone()
                                     for src in config[group]):
            hold(c,'source',config[group][0]['url'],'group_unavailable',dict(group=group))
    if not any(c.execute('SELECT 1 FROM monitored WHERE url=? AND failures=0',(s['url'],)).fetchone()
               for group in ('directories','events','startups','watch') for s in config[group]):
        raise RuntimeError('No se pudo consultar ninguna fuente estudiantil')

def configuration(c=None):
    config=json.loads(CONFIG.read_text())
    # Una noticia fija que ya excede el límite no vuelve a ser una semilla de actualidad.
    today=descubrir.today()
    cutoff=today.replace(year=today.year-2,day=28 if (today.month,today.day)==(2,29) else today.day)
    current={r[0] for r in c.execute("""SELECT source_url FROM startups WHERE status='active'
             AND date(last_confirmed_at)>=?""",(str(cutoff),))} if c is not None else set()
    config['startups']=[s for s in config['startups'] if s['url'] in current or s.get('adapter')!='program' or not s.get('published')
                        or datetime.strptime(s['published'].replace('.','/'),'%d/%m/%Y').date()>=cutoff]
    for source in config['watch']:
        if 'mlh.com/seasons/' in source['url']:
            source['url']=re.sub(r'/seasons/\d+/',f'/seasons/{descubrir.today().year+int(descubrir.today().month>=7)}/',source['url'])
    return config

def prepare_candidates(c,limit=4):
    """Pasar pistas con señal a la misma cola de revisión que las altas externas."""
    import submit
    rows=c.execute("""WITH normalized AS
        (SELECT substr(source,1,instr(source||'#','#')-1) source,kind,reason,draft FROM review_queue)
        SELECT DISTINCT source FROM normalized q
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
    published={r[0] for r in c.execute("SELECT id FROM events WHERE status='active'")}
    return dict(eventos_manuales=len(published & seeds),eventos_descubiertos=len(published-seeds))
