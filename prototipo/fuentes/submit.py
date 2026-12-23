"""Entrada de URL por CLI y HTTP. El trabajador descarga fuera de la petición."""
from contextlib import closing
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlsplit,unquote_plus
import argparse,json,re,secrets
import geografia,rastreo
import db,estilos,student,evidencia,descubrir

DATABASE=Path(__file__).resolve().parents[2]/'datos/agenda.sqlite3'


def validate(url):
    if not isinstance(url,str) or len(url)>1800 or re.search(r'[\s\\\x00-\x1f\x7f]',url):raise ValueError('URL')
    host=estilos.host(url)
    if '.' not in host or host.endswith(('.local','.internal','.localhost','.')) or not re.fullmatch(r'[a-z0-9.-]+\.[a-z]{2,63}',host):
        raise ValueError('Dominio')
    parts=urlsplit(url)
    if re.search(r'(?:token|secret|password|signature|api_key)=',unquote_plus(parts.query),re.I):raise ValueError('URL privada')
    return parts._replace(fragment='').geturl()


def enqueue(c,url,kind):
    if kind not in ('organization','event','startup','auto'):raise ValueError('Tipo')
    url=validate(url)
    existing=c.execute("SELECT id FROM submissions WHERE url=? AND status='queued'",(url,)).fetchone()
    if existing:return existing[0]
    if c.execute("SELECT count(*) FROM submissions WHERE status='queued'").fetchone()[0]>=100:raise ValueError('Cola llena')
    ident=secrets.token_urlsafe(20)
    c.execute("INSERT INTO submissions(id,url,kind,status) VALUES(?,?,?,'queued')",(ident,url,kind))
    return ident


def page_hash(text,soup):
    """Pruebas que se pueden aprobar. No incluir cookies, nonces ni controles de sesión."""
    blocks=[]
    for node in soup.select('script[type="application/ld+json"]'):
        raw=node.string or ''
        try:blocks.append(json.loads(raw))
        except ValueError:blocks.append(raw)
    links=[a['href'] for a in soup.select('a[href]')]
    data=json.dumps([text,blocks,links],ensure_ascii=False,sort_keys=True)
    return sha256(data.encode()).hexdigest()


def draft(url,kind,*,include_document=False):
    from bs4 import BeautifulSoup
    validate(url)
    # estilos.fetch valida DNS, fija la IP pública en curl y revisa cada redirección.
    raw,final=estilos.fetch(url,validate_html=validate)
    validate(final)
    if not re.search(r'<(?:html|title|script|h1|main|body)\b',raw,re.I):raise ValueError('Se requiere HTML')
    soup=BeautifulSoup(raw,'html.parser')
    text=student.plain(soup)
    title=soup.find('h1') or soup.title
    out=dict(source=final,sha256=sha256(text.encode()).hexdigest(),type=kind,fields={},pageHash=page_hash(text,soup))
    if title and student.plain(title):
        name=student.plain(title)[:170]
        out['fields']['name']=dict(value=name,quote=name)
    for node in soup.select('script[type="application/ld+json"]'):
        try:items=list(descubrir.events(json.loads(node.string or '')))
        except ValueError:continue
        if kind in ('auto','event') and len(items)==1:
            out['type']='event'
            city,_=geografia.event_place(items[0])
            location=items[0].get('location')
            venue=location.get('name') if isinstance(location,dict) else None
            signup=descubrir.registration(items[0],final) or {}
            for field,value,path in [('city',city,'location.address'),('venue',venue,'location.name'),
                                     ('registration',signup.get('url'),'offers.url'),('registrationStatus',signup.get('status'),'offers.availability')]:
                if isinstance(value,str) and value:out['fields'][field]=dict(value=value,selector='Event.'+path)
            for field in ('name','startDate','endDate','eventStatus'):
                value=items[0].get(field)
                if isinstance(value,str) and len(value)<=170 and (not field.endswith('Date') or descubrir.iso_day(value)):
                    out['fields'][field]=dict(value=value,selector='Event.'+field)
            break
    if kind=='auto':
        signals={'startup':r'startup|start-up|spin-off','organization':r'asociaci|student branch|club ',
                 'event':r'hackathon|meetup|taller|evento|CTF|charla|jornada'}
        out['hints']=[k for k,pattern in signals.items() if re.search(pattern,text,re.I) or k==out['type']]
        out['type']='auto'
    for field,pattern in [('university',r'(?:Universidad|Universitat|Universidade) [^|,.\n]{2,55}'),
                          ('audience',r'.{0,35}\b(?:estudiantes|alumnado|students)\b.{0,45}')]:
        match=re.search(pattern,text,re.I)
        if match:out['fields'][field]=dict(value=match[0],quote=match[0])
    if not out['fields'].get('name'):raise ValueError('Sin título')
    if include_document:return out,(final,text,soup)
    return out,text,evidencia.registration_links(soup,final)


def differences(c,data):
    if data['type']=='auto':
        return [r for kind in student.TABLE for r in differences(c,dict(data,type=kind))]
    table=student.TABLE.get(data['type'])
    if not table:return []
    result=[]
    for row in c.execute(f"SELECT * FROM {table} WHERE status IN ('active','quarantine')"):
        if not rastreo.same_url(row['source_url'],data['source']):continue
        changes={}
        previous=dict(row)
        if table=='events':
            item=json.loads(row['payload'])
            previous.update(city=item.get('city'),venue=(item.get('place') or {}).get('venue'))
        for key,col in [('name','name'),('startDate','start'),('endDate','end'),('city','city'),('venue','venue'),
                        ('registration','registration_url'),('registrationStatus','registration_status'),('eventStatus','state')]:
            if col not in previous or key not in data['fields']:continue
            val=data['fields'][key]['value']
            if col in ('start','end'):val=student.local_date({key:val},key,row['timezone'])
            if key=='eventStatus':
                status=val.split('/')[-1]
                val={'EventCancelled':'cancelled','EventPostponed':'postponed','EventScheduled':'confirmed'}.get(status,status)
            if val!=previous[col]:changes[key]=dict(previous=previous[col],suggested=val)
        revision=c.execute(f"SELECT max(id) FROM revisions WHERE {data['type']}_id=?",(row['id'],)).fetchone()[0]
        result.append(dict(id=row['id'],kind=data['type'],revision=revision,status=row['status'],changes=changes))
    return result


def process(c,limit=5):
    rows=c.execute("SELECT * FROM submissions WHERE status='queued' ORDER BY created_at LIMIT ?",(limit,)).fetchall()
    for row in rows:
        try:
            data,text,links=draft(row['url'],row['kind'])
            data['differences']=differences(c,data)
            if 'audience' not in data['fields']:data['scope']=evidencia.analyze(c,text,'scope')
            if (data['type']=='event' or 'event' in data.get('hints',[])) and 'startDate' not in data['fields']:data['suggestions']=evidencia.analyze(c,text,'event',links)
            c.execute('INSERT OR IGNORE INTO documents VALUES(?,?)',(data['sha256'],text))
        except Exception as error:data=dict(source=row['url'],error=type(error).__name__)
        c.execute("UPDATE submissions SET status='quarantine',draft_json=? WHERE id=?",
                  (json.dumps(data,ensure_ascii=False),row['id']))
        c.commit()


def revalidate(c):
    """Seguir la URL aprobada por el mismo canal restringido que creó el borrador."""
    for row in c.execute("SELECT * FROM approved_sources ORDER BY revision").fetchall():
        kind,ident,url=row['kind'],row['entity_id'],row['source_url']
        table=student.TABLE[kind]
        if not c.execute(f"SELECT 1 FROM {table} WHERE id=? AND status='active'",(ident,)).fetchone():continue
        source=dict(url=url,adapter='approved')
        try:
            current,doc=draft(url,kind,include_document=True)
            if current['source']!=url:raise ValueError('URL aprobada redirigida')
            with c:
                stamp=student.now()
                key='checked' if kind=='event' else 'checked_at'
                c.execute(f"UPDATE {table} SET {key}=? WHERE id=?",(stamp,ident))
                if row['page_hash']==current['pageHash']:
                    c.execute(f"UPDATE {table} SET verified_at=? WHERE id=?",(stamp,ident))
                    student.record_source(c,ident,url,url,kind)
                    c.execute("""DELETE FROM review_queue WHERE kind=? AND reason='approved_change'
                              AND json_extract(draft,'$.id')=?""",(kind,ident))
                else:
                    if kind=='event':rastreo.check_status(c,source,doc)
                    student.hold(c,kind,url,'approved_change',dict(id=ident,revision=row['revision']))
                student.monitored(c,source,doc)
        except Exception as exc:
            with c:student.monitored(c,source,exc)


def approve(c,ident,path):
    """Solo CLI del propietario de SQLite. La cola HTTP nunca acepta decisiones."""
    import os,pwd,stat,release
    owner=os.geteuid()
    dbfile=Path(c.execute('PRAGMA database_list').fetchone()[2])
    if not dbfile.is_file() or dbfile.stat().st_uid!=owner:raise PermissionError('Propietario de la base requerido')
    actor='local:'+pwd.getpwuid(owner).pw_name
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)) as f:
        mode=os.fstat(f.fileno())
        if mode.st_uid!=owner or mode.st_mode&0o077 or not stat.S_ISREG(mode.st_mode) or mode.st_size>32768:
            raise PermissionError('La decisión debe ser un fichero privado del responsable')
        decision=json.load(f)
    row=c.execute("SELECT * FROM submissions WHERE id=? AND status='quarantine'",(ident,)).fetchone()
    if not row or decision['submission']!=ident or not decision['reason'].strip():raise ValueError('Decisión incompleta')
    snapshot=json.loads(row['draft_json'])
    if snapshot.get('pageHash')!=decision['pageHash']:raise ValueError('Revisar el borrador vigente')
    current,doc=draft(row['url'],row['kind'],include_document=True)
    if current['pageHash']!=snapshot['pageHash'] or current['source']!=snapshot['source']:
        raise ValueError('La página ha cambiado')
    kind=decision['kind']
    if kind not in student.TABLE or current['type'] not in (kind,'auto'):raise ValueError('Tipo incompatible')
    source,text,_=doc
    fields=decision['fields']
    quote=fields['quote']
    name=fields['name']
    if not name.strip() or name not in text or not quote.strip() or quote not in text:
        raise ValueError('Faltan citas literales')
    table=student.TABLE[kind]
    col=kind+'_id'
    with c:
        if c.execute("UPDATE submissions SET status='approved' WHERE id=? AND status='quarantine' AND draft_json=?",
                     (ident,row['draft_json'])).rowcount!=1:raise ValueError('El borrador ya no está disponible')
        before=differences(c,dict(current,type=kind))
        target=decision.get('target')
        if before or target:
            matching=[r for r in before if target and r['id']==target]
            if len(matching)!=1 or not matching[0]['revision'] or matching[0]['revision']!=decision.get('revision'):
                raise ValueError('Revisar la versión actual de la ficha')
        old=c.execute(f"SELECT * FROM {table} WHERE id=? AND status IN ('active','quarantine')",(target,)).fetchone() if target else None
        if old:
            # La aprobación ya contrastó fuente, huella y revisión. Una excepción
            # posterior revierte el cambio provisional junto con la solicitud.
            if old['status']=='quarantine':
                c.execute(f"UPDATE {table} SET status='pending' WHERE id=?",(target,))
            c.execute('DELETE FROM approved_sources WHERE kind=? AND entity_id=?',(kind,target))
        city=fields.get('city')
        if kind!='startup' and (not city or city not in text or not student.town(c,city)):raise ValueError('Municipio sin cita')
        club=None
        if kind=='event':
            club=old['organization_id'] if old else fields.get('organization')
            if club:
                org=c.execute("SELECT name FROM organizations WHERE id=? AND status='active'",(club,)).fetchone()
                if not org:raise ValueError('Organización sin acreditar')
                if (not old or old['status']=='quarantine') and (org['name'] not in quote or not re.search(r'organiza|organized by|organitza',quote,re.I)):
                    raise ValueError('No consta el organizador')
        if not club and not re.search(r'estudiant|alumnado|alumnos|student|estudant|graduad|titulad|egresad',quote,re.I):
            raise ValueError('Sin prueba explícita de ámbito')
        if kind=='event':
            eid=target or student.key('submission',source,name)
            if not target and c.execute('SELECT 1 FROM events WHERE id=?',(eid,)).fetchone():raise ValueError('Evento existente')
            if current['fields'].get('eventStatus',{}).get('value','').split('/')[-1] not in ('','EventScheduled'):
                raise ValueError('Estado sin confirmar')
            src={k:fields[k] for k in ('name','quote','city','type','dates','venue') if fields.get(k)}
            if src.get('type') not in ('Hackathons','Talleres','Charlas','Conferencias','Meetups','Competiciones','Jams','CTF'):
                raise ValueError('Categoría')
            if not (src.get('dates') or student.confirmed_interval(doc[2],name,city)):
                raise ValueError('Falta fecha')
            if club:src['organization']=club
            if old:
                # Solo la decisión local revisada puede modificar una sesión en esta transacción.
                c.execute("UPDATE events SET status='pending' WHERE id=?",(target,))
                c.execute("DELETE FROM activity WHERE event_id=?",(target,))
            if student.event(c,dict(src,id=eid),doc)!=eid:raise ValueError('Evento sin validar')
        else:
            uni=fields['university']
            if not uni or uni not in text:raise ValueError('Universidad sin cita')
            uid=student.university(c,uni)
            if any(r['id']!=target and estilos.norm(r['name'])==estilos.norm(name)
                   for r in c.execute(f"SELECT id,name FROM {table} WHERE university_id=?",(uid,))):
                raise ValueError('Revisar entidad ya existente')
            if kind=='organization':
                if name not in quote:raise ValueError('La cita debe identificar al grupo')
                if old:
                    c.execute("""UPDATE organizations SET university_id=?,municipality_id=?,kind=?,source_url=?
                              WHERE id=?""",(uid,student.town(c,city),fields['category'],source,target))
                eid=student.organization(c,doc,name,fields['category'],quote,uni,city,ident=target)
            else:
                src={k:fields[k] for k in ('name','quote','university','program','published','stage','stageQuote',
                                           'founder_basis','founded_on','graduated_on') if fields.get(k)}
                if old:src['website']=old['website']
                if fields.get('website'):
                    site=validate(fields['website'])
                    link=next((str(a) for a in doc[2].select('a[href]') if student.urljoin(source,a['href'])==site),None)
                    if not link:raise ValueError('Web sin evidencia')
                    src['website']=site
                if old:
                    # Identidad y versión comprobadas arriba. La ingesta revalida todas las pruebas.
                    basis=src.get('founder_basis','recent_graduate' if src.get('graduated_on') else 'student')
                    c.execute("""UPDATE startups SET name=?,program_or_hackathon=?,founder_basis=?,founded_on=?,
                              university_id=?,source_url=?,stage=?,website=?,
                              http_strikes=CASE WHEN website IS ? THEN http_strikes ELSE 0 END WHERE id=?""",
                              (name,src['program'],basis,src.get('founded_on'),uid,source,src['stage'],
                               src.get('website'),src.get('website'),target))
                # Las noticias requieren fecha. Una web del propio proyecto puede acreditar
                # el vínculo fundador sin simular que existe una fecha de publicación.
                mode=fields.get('sourceKind','news')
                if mode=='project':
                    if (name not in quote or not re.search(r'fund|crea|found',quote,re.I)
                            or (src.get('website') and not rastreo.same_url(src['website'],source))):
                        raise ValueError('La fuente debe identificar al proyecto y su origen')
                elif mode!='news':raise ValueError('Fuente desconocida')
                eid=student.startup(c,dict(src,adapter='program' if mode=='news' else 'project'),doc)
                if not eid:raise ValueError('Proyecto sin validar')
                if fields.get('website'):student.supplement(c,kind,eid,(source,link,'a[href]'),'website',site,link)
            student.supplement(c,kind,eid,doc,'university',uni,uni)
            if kind=='organization':student.supplement(c,kind,eid,doc,'city',city,city)
        if target and eid!=target:raise ValueError('Identidad diferente')
        active=c.execute(f"SELECT * FROM {table} WHERE id=? AND status='active' AND source_url=?",(eid,source)).fetchone()
        if (not active or active['name']!=name or (kind=='event' and not active['start'])
                or (kind=='organization' and (active['municipality_id']!=student.town(c,city)
                   or active['university_id']!=uid or active['kind']!=fields['category']))):
            raise ValueError('La ficha no supera la validación')
        if kind=='event' and (active['category']!=src['type'] or active['municipality_id']!=student.town(c,city)
                              or (old and active['organization_id']!=old['organization_id'])):
            raise ValueError('Corrección incompleta')
        rastreo.verify_documents(c)
        rastreo.audit_records(release.rows(c))
        rev=c.execute(f"""INSERT INTO revisions({col},status,reason,actor,payload)
                         VALUES(?,'active',?,?,?)""",(eid,decision['reason'],actor,json.dumps(decision))).lastrowid
        c.execute(f"INSERT INTO revision_evidence SELECT ?,id FROM evidence WHERE {col}=?",(rev,eid))
        c.execute("INSERT INTO approved_sources VALUES(?,?,?,?,?)",(kind,eid,source,current['pageHash'],rev))
        c.execute("DELETE FROM review_queue WHERE kind=? AND reason='approved_change' AND json_extract(draft,'$.id')=?",(kind,eid))
    return rev


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    commands=parser.add_mutually_exclusive_group(required=True)
    commands.add_argument('url',nargs='?')
    commands.add_argument('--approve',metavar='ID')
    parser.add_argument('--decision',type=Path)
    parser.add_argument('--kind',default='auto')
    args=parser.parse_args()
    import actualizar
    with actualizar.lock(),closing(db.connect(DATABASE)) as c:
        student.setup(c)
        if args.approve:
            if not args.decision:parser.error('Se requiere --decision')
            print(approve(c,args.approve,args.decision))
            raise SystemExit(0)
        ident=enqueue(c,args.url,args.kind)
        c.commit()
        process(c,100)
        print(ident,c.execute('SELECT draft_json FROM submissions WHERE id=?',(ident,)).fetchone()[0])
