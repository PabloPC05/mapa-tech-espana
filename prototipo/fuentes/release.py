"""Publicación de una revisión estudiantil auditable y reversible."""
from collections import defaultdict
from datetime import datetime,timedelta,timezone
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from html import escape
import json,re,os,shutil
import comunidades_red
from event_schema import CB_INDEX, CB_CREDIT, review_cutoff
import ciudades
import actividad,convocatoria
import operacion,hygiene,agenda_html,auditar,publicacion,student,territorio,estilos

FILES={'events':'agenda.json','organizations':'organizaciones.json','startups':'startups.json'}
BASES={'organizations':'organizaciones','startups':'startups'}
MARK='<!-- osix-student -->'


PREUNIVERSITY=re.compile(r'\b(?:ESO|primaria|secundaria|secundària|bachillerato|batxillerat|bacharelato|'
                         r'preuniversitari\w*|ciclos? (?:formativos? )?(?:de grado )?medio|institutos)\b',re.I)
UNIVERSITY=re.compile(r'\buniversi\w*|\bgrado(?! medio)\b|\bm[aá]ster\w*|\bgrado superior\b|\bFP\b|\bformaci[oó]n profesional\b',re.I)


def excluded(c,ident,event):
    return convocatoria.social(event.get('name') or '',convocatoria.details(c,ident,event)) or school(c,ident,event)


def school(c,ident,event):
    """El catálogo es universitario y de FP. OSIX_ESCOLAR=1 vuelve a mostrar lo preuniversitario."""
    if os.getenv('OSIX_ESCOLAR')=='1':return False
    name=event.get('name') or ''
    if event.get('nivel'):return event['nivel']=='escolar'
    if re.search(r'\bolimp[ií]ad',name,re.I) and not re.search(r'\buniversitari',name,re.I):return True
    quotes=[q for q, in c.execute("""SELECT quote FROM evidence WHERE event_id=? AND field_path='eligibility'
        AND quote IS NOT NULL ORDER BY id DESC LIMIT 1""",(ident,))]
    return any(PREUNIVERSITY.search(q) and not UNIVERSITY.search(q) for q in quotes)


def encoded(data):
    return json.dumps(data,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()


def organizers(event):
    return {event['organizationId']} | {r['organizationId'] for r in event.get('organizationRoles',[])
                                      if r['role'] in ('organizer','coorganizer')}


def rows(c,stamp=None):
    today=hygiene.local_day(stamp or datetime.now(timezone.utc))
    proof=actividad.evidence(c,today)
    social_dates={}
    result={name:[] for name in FILES}
    campuses=dict(c.execute("SELECT organization_id,cities FROM organization_campuses"))
    communities={r[0] for r in c.execute('SELECT id FROM organizations WHERE kind=?',(comunidades_red.KIND,))}
    for singular,table in student.TABLE.items():
        for r in c.execute(f"SELECT * FROM {table} WHERE status='active' ORDER BY name,id"):
            if table=='events' and r['status_reason']=='date_unconfirmed':continue
            ident=r['id']
            community=(table=='organizations' and ident in communities or
                       table=='events' and r['organization_id'] in communities)
            if community and not comunidades_red.enabled():continue
            if not re.fullmatch('[a-zA-Z0-9_-]+',ident):raise ValueError('ID no válido')
            sources=defaultdict(set)
            for e in c.execute(f"SELECT * FROM evidence WHERE {singular}_id=?",(ident,)):
                estilos.host(e['source_url'])
                sources[e['source_url']].add(e['field_path'])
            if not any('eligibility' in fields for fields in sources.values()):raise ValueError('Ficha sin evidencia')
            estilos.host(r['source_url'])
            item=dict(id=ident,name=r['name'],status='active',sourceUrl=r['source_url'],
                      checkedAt=r['checked_at'],verifiedAt=r['verified_at'])
            if r['status_reason'] in ('stale_verification','activity_unverified'):item['verification']='stale'
            if table=='events':
                data=json.loads(r['payload'])
                if community:
                    item['kind']=comunidades_red.KIND
                    if r['modality']!='presencial' or not r['municipality_id'] or r['state']!='confirmed':continue
                description=convocatoria.details(c,ident,data)
                if convocatoria.social(data['name'],description):
                    # Una convocatoria social también acredita vigencia. No es actividad pasada.
                    org=r['organization_id']
                    if community and r['start'] and r['start']>today and c.execute("""SELECT 1 FROM evidence
                            WHERE organization_id=? AND field_path='activityDate'
                            AND json_extract(value_json,'$')=?""",(org,r['start'])).fetchone():
                        social_dates[org]=min(social_dates.get(org,r['start']),r['start'])
                    continue
                if school(c,ident,data):continue
                item['name']=convocatoria.title(data,description)
                for field in ('type','city','url','nivel','registration','place','osixAction','origin','expected','organizer','startAt','endAt','coords'):
                    if field in data:item[field]=data[field]
                for field in ('place','registration'):
                    for k in ('url','source'):
                        if (item.get(field) or {}).get(k):estilos.host(item[field][k])
                item.update(territorio.lugar(data))
                item.update(organizationId=r['organization_id'],organizationRoles=[],eligibility=r['eligibility'],
                    start=r['start'],end=r['end'],eventState=r['event_state'],timezone=r['timezone'],
                    seriesId=r['series_id'],modality=r['modality'],news=dict(at=r['verified_at'],labels=['Pendiente de reverificación' if item.get('verification')=='stale' else 'Verificado']))
            else:
                uni=c.execute('SELECT id,name FROM universities WHERE id=?',(r['university_id'],)).fetchone()
                item.update(website=r['website'],university=dict(uni) if uni else None)
                if item['website']:estilos.host(item['website'])
                if table=='organizations':
                    if ident in campuses:
                        item['cities']=json.loads(campuses[ident])
                        geo={'cityBasis':'evidence'}
                    else:
                        geo=ciudades.published(c,r['municipality_id'],uni['name'] if uni else None)
                    actividad.annotate(item,r,sources,today,proof)
                    item.update(kind=r['kind'],parentId=r['parent_id'],
                        city=geo.get('city'),region=geo.get('region'),province=geo.get('province'),cityBasis=geo.get('cityBasis'),
                        channels=[dict(v) for v in c.execute('SELECT kind,url FROM organization_channels WHERE organization_id=? AND enabled=1 AND verified_at IS NOT NULL ORDER BY kind,url',(ident,))])
                    for link in item['channels']:estilos.host(link['url'])
                    if community:
                        record=c.execute('SELECT * FROM cb_registry WHERE organization_id=?',(ident,)).fetchone()
                        if record:
                            if record['link']:estilos.host(record['link'])
                            item['communityBuilders']=dict(name=CB_CREDIT,url=CB_INDEX,id=record['record_id'],
                                lastReviewed=record['reviewed'],communityUrl=record['link'])
                else:
                    item.update(programOrHackathon=r['program_or_hackathon'],stage=r['stage'],lastConfirmedAt=r['last_confirmed_at'],
                                organizationIds=[],originEventId=r['origin_event_id'])
            item['sources']=[dict(url=u,fields=sorted(f)) for u,f in sorted(sources.items())]
            result[table].append(item)
    orgs={v['id']:v for v in result['organizations']}
    events={v['id'] for v in result['events']}
    for row in result['startups']:
        if row['originEventId'] not in events:row['originEventId']=None
        row['organizationIds']=[r[0] for r in c.execute('SELECT DISTINCT organization_id FROM startup_organizations WHERE startup_id=?',(row['id'],)) if r[0] in orgs]
    for row in result['organizations']:
        if row['parentId'] not in orgs:row['parentId']=None
    for row in result['events']:
        if row['organizationId'] and row['organizationId'] not in orgs:raise ValueError('Organización inactiva')
        if row['organizationId']:
            row['organizerActivityStatus']=orgs[row['organizationId']]['activityStatus']
        row['organizationRoles']=[dict(organizationId=r[0],role=r[1]) for r in c.execute('SELECT organization_id,role FROM event_organizations WHERE event_id=?',(row['id'],)) if r[0] in orgs]
    result['events'].sort(key=lambda x:x['start'] or '9999')
    upcoming={}
    for event in result['events']:
        if event['eventState']=='confirmed' and event['start'] and event['start']>=today:
            for org in organizers(event):upcoming.setdefault(org,event['start'])
    for row in result['organizations']:
        row['nextEventAt']=upcoming.get(row['id'])
        if row['id'] in social_dates and not row['nextEventAt']:
            row['scheduledActivityAt']=social_dates[row['id']]
    result['organizations'].sort(key=lambda o:(o['activityStatus']!='confirmed',
        o['nextEventAt'] or '9999',estilos.norm(o['name']),o['id']))
    return result


def page(root,path,title,description,content,data):
    site=os.getenv('OSIX_PUBLIC_URL','http://127.0.0.1:8753').rstrip('/')+'/'
    base='../'*path.count('/')
    canonical=escape(site+path)
    label=escape(title)
    summary=escape(description)
    ld=json.dumps(dict(data,**{'@context':'https://schema.org','url':site+path}),ensure_ascii=False).replace('<',r'\u003c')
    html=f"""{MARK}<!doctype html><html lang="es"><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{label} · OSIX Action</title><link rel="canonical" href="{canonical}"><meta name="description" content="{summary}">
<meta property="og:title" content="{label}"><meta property="og:description" content="{summary}"><meta property="og:url" content="{canonical}">
<link rel="icon" href="{base}favicon.svg"><link rel="stylesheet" href="{base}agenda.css">
<script type="application/ld+json">{ld}</script><script defer src="{base}fichas.js"></script>
<body class="static-agenda"><header><a id="back" href="{'../' if path.count('/')>1 else base}">← Volver</a>
<a href="{base}"><img src="{base}propios/action.svg" alt="OSIX Action"></a></header>
<main><small>OSIX Action / Ecosistema estudiantil</small><h1>{label}</h1>{content}</main>
<footer><nav><a href="{base}#eventos">Mapa</a> · <a href="{base}agenda/">Eventos</a> · <a href="{base}organizaciones/">Organizaciones</a> · <a href="{base}startups/">Startups</a> · <a href="{base}#alta">Proponer una ficha ↗</a></nav></footer></body></html>"""
    publicacion.atomic(root/path/'index.html',html.encode())


def municipalities(record):
    if record.get('cityBasis')!='evidence':return []
    return record.get('cities') or ([record['city']] if record.get('city') else [])


def filters(records):
    def options(values):
        return ''.join(f'<option>{escape(v)}</option>' for v in sorted(values,key=estilos.norm))
    kinds=options({o['kind'] for o in records})
    cities=options({city for o in records for city in municipalities(o)})
    return f'''<label>Actividad<select name="status"><option value="">Todas</option>
        <option value="confirmed">Confirmada</option><option value="unconfirmed">Sin confirmar</option>
        <option value="listed">En censo sin actividad confirmada</option>
        <option value="upcoming">Con próximos eventos</option></select></label>
        <label>Tipo<select name="kind"><option value="">Todos</option>{kinds}</select></label>
        <label>Municipio acreditado<select name="city"><option value="">Todos</option>{cities}</select></label>'''


def directory(root,kind,records,events):
    path=BASES[kind]+'/'
    groups=kind=='organizations'
    title='Organizaciones' if groups else 'Startups y proyectos'
    subtitle='Encuentra colectivos estudiantiles y comunidades tecnológicas y sigue sus convocatorias.' if groups else 'Descubre proyectos nacidos en universidades y hackathones de España.'
    cards=[]
    by_org=defaultdict(list)
    if groups:
        for event in events:
            for org in organizers(event):by_org[org].append(event)
    for r in records:
        name=r['name'];slug=r['id']+'/'
        uni=(r['university'] or {}).get('name')
        tag=r.get('kind') or r['stage']
        area=r.get('city') or r.get('programOrHackathon') or uni or 'España'
        attrs=detail=''
        if groups:
            cities=municipalities(r)
            area=', '.join(cities) or 'Sede sin confirmar'
            status=r['activityStatus']
            label='Actividad confirmada' if status=='confirmed' else 'Actividad sin confirmar'
            attrs=f' data-status="{status or ""}" data-city="{escape("|".join(cities))}"'
            detail=f'<span>{label}</span>'
            if r['nextEventAt']:
                attrs+=' data-upcoming'
                detail+=f'<span>Próximo evento · {escape(r["nextEventAt"])}</span>'
        cards.append(f'<a href="{slug}" data-search="{escape(uni or "")}"{attrs}><small>{escape(tag)}</small>'
                     f'<div><strong>{escape(name)} ↗</strong>{detail}</div><span>{escape(area)}</span></a>')
        place='Ciudad de la universidad' if r.get('cityBasis')=='university' else 'Municipio'
        if r.get('cities'):place='Municipios'
        fields=[('Tipo' if groups else 'Etapa',tag)]
        if groups:
            fields.append(('Actividad',label+(' · En censo vigente' if status=='listed' else '')))
            if r.get('activityEdition'):fields.append(('Participación en competición',r['activityEdition']))
            fields.append(('Última actividad',r['lastActivityAt']))
        fields.extend([('Universidad',uni),(place,', '.join(r.get('cities',[])) or r.get('city')),('Programa',r.get('programOrHackathon')),('Fuente revisada',r['verifiedAt'][:10])])
        registry=r.get('communityBuilders')
        if registry:fields.append(('Revisión del directorio',registry['lastReviewed']))
        parts=''.join(f'<dt>{k}</dt><dd>{escape(v)}</dd>' for k,v in fields if v)
        links={v['url']:v['kind'].capitalize() for v in r.get('channels',[])}
        if r['website']:links[r['website']]='Sitio web'
        for i,source in enumerate(r['sources']):
            reference='Fuente '+str(i+1)
            if 'lastActivityAt' in source['fields'] or 'pastActivityDate' in source['fields']:
                reference='Actividad documentada'
            elif r.get('activityEdition') and 'network' in source['fields']:
                reference='Participantes de la competición'
            links.setdefault(source['url'],reference)
        if registry:
            links[registry['url']]=registry['name']
            if registry['communityUrl']:links.setdefault(registry['communityUrl'],'Enlace de la comunidad')
        actions=''.join(agenda_html.link(u,t+' ↗') for u,t in links.items())
        content=f'<dl>{parts}</dl><nav>{actions}</nav>'
        if by_org.get(r['id']):
            heading='Próximos eventos' if r['nextEventAt'] else 'Convocatorias'
            content+=f'<h2>{heading}</h2><nav>'+''.join(agenda_html.link('../../agenda/eventos/'+e['id']+'/',
                (e['start'] or 'Fecha por confirmar')+' · '+e['name']+' ↗') for e in by_org[r['id']])+'</nav>'
        data={'@type':'Organization' if groups or tag=='constituida' else 'CreativeWork','name':name,'sameAs':list(links)}
        page(root,path+slug,name,' · '.join(v for _,v in fields[:4] if v),content,data)
    content=f'''<p>{subtitle}</p><div hidden class="find"><label>Buscar en {len(cards)} fichas<input type="search" placeholder="Nombre, universidad o lugar"></label>
    {filters(records) if groups else ''}</div><p hidden role="status">No hay coincidencias.</p><section>{''.join(cards)}</section>'''
    page(root,path,title,subtitle,content,{'@type':'CollectionPage','name':title})


def cancellations(c,stamp=None):
    stamp=stamp or datetime.now(timezone.utc)
    result=[]
    for r in c.execute("""SELECT * FROM events WHERE status='archived' AND state='cancelled'
            AND verified_at IS NOT NULL AND date(updated_at)>=date(?,'-30 days')
            AND EXISTS(SELECT 1 FROM evidence WHERE event_id=events.id AND field_path='eventState')""",(stamp.isoformat(),)):
        data=json.loads(r['payload'])
        if excluded(c,r['id'],{**data,'name':r['name']}):continue
        if not comunidades_red.enabled() and c.execute('SELECT 1 FROM organizations WHERE id=? AND kind=?',
                (r['organization_id'],comunidades_red.KIND)).fetchone():continue
        estilos.host(r['source_url'])
        result.append(dict(id=r['id'],name=convocatoria.clean(r['name']),city=data.get('city'),
                type=r['category'],url=r['source_url'],start=r['start'],end=r['end'],status='archived',
                eventState='cancelled',verifiedAt=r['verified_at']))
    return result


def generate(stage,records,meta,assets,cancelled):
    paths={}
    for kind,name in FILES.items():
        body={**meta,kind:records[kind]}
        if kind=='events':
            body.update(cancelled=cancelled,headlines=[dict(title=i['name'],source=i.get('organizer') or i['city'] or estilos.host(i['url']),
                published=i['verifiedAt'],eventId=i['id'],url=i['url'],kind='Convocatoria') for i in records[kind]])
            agenda_html.generate(body,stage)
        else:directory(stage,kind,records[kind],records['events'])
        paths[name]=encoded(body)
    paths.update(assets)
    site=os.getenv('OSIX_PUBLIC_URL','http://127.0.0.1:8753').rstrip('/')+'/'
    extra=''.join(f'<url><loc>{escape(site+file.parent.relative_to(stage).as_posix())}/</loc><lastmod>{meta["asOf"]}</lastmod></url>'
        for folder in BASES.values() for file in sorted((stage/folder).rglob('index.html')))
    sm=stage/'sitemap.xml'
    sm.write_text(sm.read_text().replace('</urlset>',extra+'</urlset>'))
    manifest={}
    for name,value in paths.items():
        file=stage/name
        file.write_bytes(value)
        manifest[name]=dict(path='versiones/'+meta['revision']+'/'+name,sha256=sha256(value).hexdigest(),
                            size=len(value),mtimeMs=file.stat().st_mtime_ns//1000000)
    (stage/'manifest.json').write_bytes(encoded(dict(**meta,files=manifest)))


# Un ciclo de asociaciones y un día de reintentos.
INHERITED = timedelta(days=8)


def explained(c,table,old,stamp):
    """Solo descontar bajas demostrables de la última publicación comparable."""
    ident=old['id']
    if table in ('organizations','events') and old.get('kind')==comunidades_red.KIND and not comunidades_red.enabled():return True
    if table=='events' and excluded(c,ident,old):return True
    if table=='events' and old.get('verifiedAt') and old.get('end'):
        if hygiene.finished(old['end'],old.get('timezone'),stamp):return True
    if table=='events' and old.get('verifiedAt') and not old.get('start'):
        hidden=c.execute("""SELECT * FROM events WHERE id=? AND status='active' AND start IS NULL
            AND status_reason='date_unconfirmed' AND verified_at IS NOT NULL""",(ident,)).fetchone()
        if hidden and hygiene.undated_expired(hidden,hygiene.local_day(stamp)):return True
    row=c.execute(f"""SELECT * FROM {table} WHERE id=? AND status='archived'
                      AND trim(status_reason)!='' AND verified_at IS NOT NULL""",(ident,)).fetchone()
    if not row:return False
    reason=row['status_reason']
    col={'events':'event_id','organizations':'organization_id','startups':'startup_id'}[table]
    def proof(field,value):
        return c.execute(f"""SELECT 1 FROM evidence e JOIN documents d ON d.digest=e.document_sha256
            WHERE {col}=? AND field_path=? AND json_extract(value_json,'$')=? AND source_url LIKE 'https://%'
            AND (method='structured' OR instr(d.body,quote)>0)""",(ident,field,value)).fetchone()
    if table=='events' and row['state']=='cancelled':
        return proof('eventState','EventCancelled') or proof('eventState','cancelled')
    if table=='organizations' and reason.startswith('cb_') and row['kind']==comunidades_red.KIND:
        record=c.execute('SELECT * FROM cb_registry WHERE organization_id=?',(ident,)).fetchone()
        if not record or row['activity_state']!='dormant':return False
        if reason=='cb_stale':
            return record['reviewed']<review_cutoff(hygiene.local_day(stamp)) and proof('lastReviewed',record['reviewed'])
        return (reason in ('cb_inactive','cb_merged','cb_missing') and record['reason']==reason
                and record['misses']>=2 and proof('registryState',reason))
    if table=='organizations' and reason=='no_activity':
        if row['kind']==comunidades_red.KIND and row['activity_state']=='dormant':
            day=row['last_activity_at']
            if day and day<=comunidades_red.cutoff(hygiene.local_day(stamp)) and proof('activityDate',day):return True
            return not day and any(explained(c,'events',dict(id=e[0]),stamp) for e in c.execute(
                "SELECT id FROM events WHERE organization_id=? AND state='cancelled'",(ident,)))
        known=row['last_activity_at']==old.get('lastActivityAt') or c.execute(
            "SELECT 1 FROM activity WHERE organization_id=? AND day=?",(ident,row['last_activity_at'])).fetchone()
        return row['activity_state']=='dormant' and known and c.execute(
            "SELECT date(?)<date(?,'-18 months')",(row['last_activity_at'],hygiene.local_day(stamp))).fetchone()[0]
    if table=='startups' and reason=='expired_and_down':
        return row['website'] and row['http_strikes']>=3 and c.execute("""SELECT 1 FROM confirmations
            WHERE startup_id=? AND sent_at IS NOT NULL AND consumed_at IS NULL
            AND julianday(expires_at)<=julianday(?)""",(ident,stamp.isoformat())).fetchone()
    return proof('status_reason',reason) or proof('statusReason',reason)


def contradicted(c,ident):
    """Fichas que la propia fuente desmiente. Ediciones las retira al leerla con éxito."""
    return bool(c.execute("""SELECT 1 FROM events WHERE id=? AND status='quarantine'
        AND trim(status_reason)!='' AND verified_at IS NOT NULL AND checked>=verified_at""",(ident,)).fetchone())


def inherited(c,kind,losses,grown,stamp):
    """Fichas de un catálogo que publicó otra base y que esta aún no ha leído.

    Una sola web caída no debe retener un censo nuevo que ya supera al anterior.
    Tampoco una o dos fichas sueltas. En otro caso se espera un ciclo completo.
    """
    if c.execute('SELECT 1 FROM student_runs').fetchone():return []
    unread=[i for i in losses if not c.execute(f'SELECT 1 FROM {kind} WHERE id=?',(i,)).fetchone()]
    since=operacion.get(c,'instalacion').get('fecha')
    settled=since and stamp-datetime.fromisoformat(since)>=INHERITED
    return unread if grown or settled or len(unread)<=2 else []


def guard(c,kind,previous,current,stamp):
    active={row['id'] for row in current}
    missing=[row for row in previous if row['id'] not in active]
    losses=[row['id'] for row in missing if not explained(c,kind,row,stamp)]
    unread=inherited(c,kind,losses,len(current)>=len(previous),stamp)
    losses=[i for i in losses if i not in unread]
    if kind=='events':
        # Una o dos retiradas son normales. Muchas a la vez apuntan a un fallo del extractor.
        withdrawn=[i for i in losses if contradicted(c,i)]
        if len(withdrawn)<=2:losses=[i for i in losses if i not in withdrawn]
    base=len(previous)-len(missing)+len(losses)
    if len(losses)*10>base*3:
        raise ValueError(f'Caída superior al 30 % en {kind}: {len(losses)}/{base} sin justificar ({", ".join(losses[:3])})')


RESOURCES = (*FILES.values(), 'marcas.json', 'paletas.json')


def current_snapshot(root):
    """Solo el manifiesto comprometido es base de comparación tras un corte."""
    path=root/'manifest.json'
    manifest=json.loads(path.read_bytes()) if path.exists() else {}
    if manifest.get('schemaVersion')!=2:return {},{}
    revision=manifest['revision']
    if not re.fullmatch('[a-f0-9]{24}',revision):raise ValueError('Revisión no válida')
    snapshot={}
    for name in RESOURCES:
        info=manifest['files'][name]
        if info['path']!=f'versiones/{revision}/{name}':raise ValueError('Ruta versionada incorrecta')
        value=(root/info['path']).read_bytes()
        if sha256(value).hexdigest()!=info['sha256']:raise ValueError('Recurso alterado: '+name)
        snapshot[name]=value
    return manifest,snapshot


def complete(root,receipt,revision):
    if receipt.get('revision')!=revision:return False
    try:
        return all(sha256((root/name).read_bytes()).hexdigest()==digest
                   for name,digest in receipt['files'].items())
    except FileNotFoundError:
        return False


def prune_versions(root,manifest):
    # También recoge escrituras abortadas que nunca llegaron a student_runs.
    keep={manifest['revision'],manifest.get('previousRevision')}
    for folder in (root/'versiones').iterdir():
        if folder.name in keep or not re.fullmatch('[a-f0-9]{24}',folder.name):continue
        if folder.is_symlink() or not folder.is_dir():continue
        if all(f.name in RESOURCES or re.fullmatch('tmp[a-z0-9_]{8}',f.name) for f in folder.iterdir()):
            shutil.rmtree(folder)


def publish(c,root,*,migrate=False,stamp=None):
    stamp=stamp or datetime.now(timezone.utc)
    data=rows(c,stamp)
    counts={k:len(v) for k,v in data.items()}
    active={e['id'] for e in data['events']}
    current,snapshot=current_snapshot(root)

    def read(name):
        if name in snapshot:return json.loads(snapshot[name])
        path=root/name
        return json.loads(path.read_bytes()) if path.exists() else {}

    assets={}
    for name in ('marcas.json','paletas.json'):
        assets[name]=encoded({k:{a:b for a,b in v.items() if a not in ('point','address','venue')}
                              for k,v in read(name).items() if k in active})
    if read('agenda.json').get('schemaVersion')!=2:
        if not migrate or not all(counts.values()):raise ValueError('Revisar el cambio de ámbito')
    else:
        if not c.execute('SELECT 1 FROM student_runs').fetchone() and not operacion.get(c,'instalacion'):
            operacion.store(c,'instalacion',dict(fecha=stamp.isoformat()))
            c.commit()
        for kind,name in FILES.items():
            guard(c,kind,read(name)[kind],data[kind],stamp)
    cancelled=cancellations(c,stamp)
    revision=student.key(data,cancelled,{k:sha256(v).hexdigest() for k,v in assets.items()},
                         os.getenv('OSIX_PUBLIC_URL'),os.getenv('OSIX_GPTBOT'))
    same=current.get('revision')==revision
    if same and complete(root,operacion.get(c,'publicacion'),revision):
        prune_versions(root,current)
        return counts
    meta=dict(schemaVersion=2,scope='student',updatedAt=stamp.isoformat(),asOf=hygiene.local_day(stamp),revision=revision)
    if same:meta.update(updatedAt=current['updatedAt'],asOf=current['asOf'])
    with TemporaryDirectory() as tmp:
        stage=Path(tmp)
        for name in ['index.html','historia.html']:
            if (root/name).exists():shutil.copy2(root/name,stage/name)
        generate(stage,data,meta,assets,cancelled)
        audit=auditar.audit(root=stage)
        if audit['errores']:raise ValueError(str(audit['errores'][:2]))
        manifest=json.loads((stage/'manifest.json').read_bytes())
        # Si se interrumpe incluso la retirada de HTML antiguo hay que repetir
        # todo el volcado, aunque la siguiente pasada vuelva a la revisión inicial.
        operacion.store(c,'publicacion',{})
        c.commit()
        if same:
            # Nunca reescribir los recursos que está leyendo la aplicación.
            manifest=current
        else:
            if current:manifest['previousRevision']=current['revision']
            for name,info in manifest['files'].items():
                value=(stage/name).read_bytes()
                if sha256(value).hexdigest()!=info['sha256']:raise ValueError(name)
                publicacion.atomic(root/info['path'],value)
        hashes={}
        for file in sorted(stage.rglob('*')):
            if not file.is_file() or file.name=='manifest.json' or file.parent==stage and file.suffix=='.html':continue
            name=file.relative_to(stage).as_posix()
            value=snapshot[name] if same and name in snapshot else file.read_bytes()
            publicacion.atomic(root/name,value)
            hashes[name]=sha256(value).hexdigest()
        for folder in ('agenda',*BASES.values()):
            for file in (root/folder).rglob('index.html'):
                if not (stage/file.relative_to(root)).exists() and file.read_text().startswith((MARK,agenda_html.MARK)):
                    file.unlink()
                    if not any(file.parent.iterdir()):file.parent.rmdir()
        publicacion.atomic(root/'manifest.json',encoded(manifest))
    operacion.store(c,'publicacion',dict(revision=revision,files=hashes))
    c.execute('INSERT OR REPLACE INTO student_runs VALUES(?,?,?)',(revision,manifest['updatedAt'],json.dumps(counts)))
    c.execute('DELETE FROM student_runs WHERE revision NOT IN (?,?)',(revision,manifest.get('previousRevision','')))
    c.commit()
    prune_versions(root,manifest)
    return counts
