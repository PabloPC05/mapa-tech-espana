"""Publicación de una revisión estudiantil auditable y reversible."""
from collections import defaultdict
from datetime import datetime,timezone
from hashlib import sha256
from pathlib import Path
from html import escape
import json,re,os,shutil
import hygiene,agenda_html,auditar,publicacion,student,territorio,estilos

FILES={'events':'agenda.json','organizations':'organizaciones.json','startups':'startups.json'}
BASES={'organizations':'organizaciones','startups':'startups'}
MARK='<!-- osix-student -->'
def encoded(data):
    return json.dumps(data,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()


def rows(c):
    result={name:[] for name in FILES}
    for singular,table in student.TABLE.items():
        for r in c.execute(f"SELECT * FROM {table} WHERE status='active' ORDER BY name,id"):
            if table=='events' and r['status_reason']=='date_unconfirmed':continue
            ident=r['id']
            if not re.fullmatch('[a-zA-Z0-9_-]+',ident):raise ValueError('ID no válido')
            sources=defaultdict(set)
            for e in c.execute(f"SELECT * FROM evidence WHERE {singular}_id=?",(ident,)):
                estilos.host(e['source_url'])
                sources[e['source_url']].add(e['field_path'])
            if not any('eligibility' in fields for fields in sources.values()):raise ValueError('Ficha sin evidencia')
            estilos.host(r['source_url'])
            item=dict(id=ident,name=r['name'],status='active',sourceUrl=r['source_url'],
                      checkedAt=r['checked_at'],verifiedAt=r['verified_at'],
                      sources=[dict(url=u,fields=sorted(f)) for u,f in sorted(sources.items())])
            if r['status_reason'] in ('stale_verification','activity_unverified'):item['verification']='stale'
            if table=='events':
                data=json.loads(r['payload'])
                for field in ('type','city','url','registration','place','osixAction','origin','expected','organizer','startAt','endAt','coords'):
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
                    geo=c.execute('SELECT * FROM municipalities WHERE id=?',(r['municipality_id'],)).fetchone()
                    item.update(kind=r['kind'],parentId=r['parent_id'],lastActivityAt=r['last_activity_at'],
                        city=geo['name'] if geo else None,region=geo['region'] if geo else None,province=geo['province'] if geo else None,
                        channels=[dict(v) for v in c.execute('SELECT kind,url FROM organization_channels WHERE organization_id=? AND enabled=1 AND verified_at IS NOT NULL ORDER BY kind,url',(ident,))])
                    for link in item['channels']:estilos.host(link['url'])
                else:
                    item.update(programOrHackathon=r['program_or_hackathon'],stage=r['stage'],lastConfirmedAt=r['last_confirmed_at'],
                                organizationIds=[],originEventId=r['origin_event_id'])
            result[table].append(item)
    orgs={v['id'] for v in result['organizations']}
    events={v['id'] for v in result['events']}
    for row in result['startups']:
        if row['originEventId'] not in events:row['originEventId']=None
        row['organizationIds']=[r[0] for r in c.execute('SELECT DISTINCT organization_id FROM startup_organizations WHERE startup_id=?',(row['id'],)) if r[0] in orgs]
    for row in result['organizations']:
        if row['parentId'] not in orgs:row['parentId']=None
    for row in result['events']:
        if row['organizationId'] and row['organizationId'] not in orgs:raise ValueError('Organización inactiva')
        row['organizationRoles']=[dict(organizationId=r[0],role=r[1]) for r in c.execute('SELECT organization_id,role FROM event_organizations WHERE event_id=?',(row['id'],)) if r[0] in orgs]
    result['events'].sort(key=lambda x:x['start'] or '9999')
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


def directory(root,kind,records,events):
    path=BASES[kind]+'/'
    groups=kind=='organizations'
    title='Organizaciones' if groups else 'Startups y proyectos'
    subtitle='Encuentra un grupo de estudiantes y sigue sus próximas convocatorias.' if groups else 'Descubre proyectos nacidos en universidades y hackathones de España.'
    cards=[]
    for r in records:
        name=r['name'];slug=r['id']+'/'
        uni=(r['university'] or {}).get('name')
        tag=r.get('kind') or r['stage']
        area=r.get('city') or r.get('programOrHackathon') or uni or 'España'
        cards.append(f'<a href="{slug}" data-search="{escape(uni or "")}"><small>{escape(tag)}</small><strong>{escape(name)} ↗</strong><span>{escape(area)}</span></a>')
        fields=[('Tipo' if groups else 'Etapa',tag),('Universidad',uni),('Municipio',r.get('city')),('Programa',r.get('programOrHackathon')),('Fuente revisada',r['verifiedAt'][:10])]
        parts=''.join(f'<dt>{k}</dt><dd>{escape(v)}</dd>' for k,v in fields if v)
        links={v['url']:v['kind'].capitalize() for v in r.get('channels',[])}
        if r['website']:links[r['website']]='Sitio web'
        for i,source in enumerate(r['sources']):links.setdefault(source['url'],'Fuente '+str(i+1))
        actions=''.join(agenda_html.link(u,t+' ↗') for u,t in links.items())
        content=f'<dl>{parts}</dl><nav>{actions}</nav>'
        upcoming=[e for e in events if e['organizationId']==r['id']] if groups else []
        if upcoming:
            content+='<h2>Próximos eventos</h2>'+''.join(agenda_html.link('../../agenda/eventos/'+e['id']+'/',e['name']+' ↗') for e in upcoming)
        data={'@type':'Organization' if groups or tag=='constituida' else 'CreativeWork','name':name,'sameAs':list(links)}
        page(root,path+slug,name,' · '.join(v for _,v in fields[:4] if v),content,data)
    content=f'''<p>{subtitle}</p><label hidden class="find">Buscar en {len(cards)} fichas<input type="search" placeholder="Nombre, universidad o lugar"></label>
    <p hidden role="status">No hay coincidencias.</p><section>{''.join(cards)}</section>'''
    page(root,path,title,subtitle,content,{'@type':'CollectionPage','name':title})


def cancellations(c,stamp=None):
    stamp=stamp or datetime.now(timezone.utc)
    result=[]
    for r in c.execute("""SELECT * FROM events WHERE status='archived' AND state='cancelled'
            AND verified_at IS NOT NULL AND date(updated_at)>=date(?,'-30 days')
            AND EXISTS(SELECT 1 FROM evidence WHERE event_id=events.id AND field_path='eventState')""",(stamp.isoformat(),)):
        estilos.host(r['source_url'])
        result.append(dict(id=r['id'],name=r['name'],city=json.loads(r['payload']).get('city'),
                type=r['category'],url=r['source_url'],start=r['start'],end=r['end'],status='archived',
                eventState='cancelled',verifiedAt=r['verified_at']))
    return result


def generate(stage,records,meta,assets,cancelled):
    paths={}
    for kind,name in FILES.items():
        body={**meta,kind:records[kind]}
        if kind=='events':
            body.update(cancelled=cancelled,headlines=[dict(title=i['name'],source=i.get('organizer') or i['city'],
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


def explained(c,table,old,stamp):
    """Solo descontar bajas demostrables de la última publicación comparable."""
    ident=old['id']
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
    if table=='organizations' and reason=='no_activity':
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


def guard(c,kind,previous,current,stamp):
    active={row['id'] for row in current}
    missing=[row for row in previous if row['id'] not in active]
    losses=[row['id'] for row in missing if not explained(c,kind,row,stamp)]
    if kind=='events':
        # Una o dos retiradas son normales. Muchas a la vez apuntan a un fallo del extractor.
        withdrawn=[i for i in losses if contradicted(c,i)]
        if len(withdrawn)<=2:losses=[i for i in losses if i not in withdrawn]
    base=len(previous)-len(missing)+len(losses)
    if len(losses)*10>base*3:
        raise ValueError(f'Caída superior al 30 % en {kind}: {len(losses)}/{base} sin justificar ({", ".join(losses[:3])})')


# Todos los nombres públicos pasan por el mismo enlace. Cambiarlo con replace
# es el único punto de publicación, también para HTML, sitemap y robots.
CURRENT = '.osix-actual'
PUBLIC = (*FILES.values(), 'marcas.json', 'paletas.json', 'manifest.json',
          'sitemap.xml', 'robots.txt', 'agenda', *BASES.values())


def switch(root, target, name=CURRENT):
    path = root/name
    link = root/'.osix-enlace'
    if link.is_symlink():
        link.unlink()
    elif link.is_dir():
        # Interrupción después del intercambio inicial. La copia sigue publicada.
        shutil.rmtree(link)
    link.symlink_to(target)
    if path.is_dir() and not path.is_symlink():
        # Solo al convertir el árbol plano. replace no puede cambiar
        # un directorio no vacío por un enlace sin dejar un hueco.
        import ctypes
        libc = ctypes.CDLL(None, use_errno=True)
        # RENAME_EXCHANGE (Linux, AT_FDCWD) o RENAME_SWAP (macOS).
        a,b = os.fsencode(link),os.fsencode(path)
        result = libc.renameat2(-100,a,-100,b,2) if hasattr(libc,'renameat2') else libc.renamex_np(a,b,2)
        if result:
            raise OSError(ctypes.get_errno(), 'No se pudo intercambiar '+name)
        shutil.rmtree(link)
    else:
        link.replace(path)


def prepare_links(root):
    current = root/CURRENT
    if not current.is_symlink():
        # Hasta la primera conmutación, tanto los enlaces como los nombres
        # todavía planos sirven exactamente los mismos bytes.
        legacy = root/'versiones'/'osix-inicial'
        if legacy.exists():
            shutil.rmtree(legacy)
        legacy.mkdir()
        for name in PUBLIC:
            path = root/name
            if path.is_dir():
                shutil.copytree(path, legacy/name, copy_function=os.link, symlinks=True)
            elif path.is_file():
                os.link(path, legacy/name)
        switch(root, legacy.relative_to(root))
    for name in PUBLIC:
        path = root/name
        target = Path(CURRENT)/name
        if not path.is_symlink() or path.readlink()!=target:
            switch(root, target, name)


def preserve(root, stage):
    """No hacer desaparecer material ajeno al generador en las carpetas públicas."""
    for folder in ('agenda',*BASES.values()):
        for file in (root/folder).rglob('*'):
            if not file.is_file() or file.is_symlink():continue
            target=stage/file.relative_to(root)
            if target.exists():continue
            if file.name=='index.html' and file.read_bytes().startswith((MARK.encode(),agenda_html.MARK.encode())):
                continue
            target.parent.mkdir(parents=True,exist_ok=True)
            os.link(file,target)


def finish(c, root, revision, counts, stamp):
    # Repetible incluso si el proceso murió tras conmutar y antes del COMMIT.
    versions = root/'versiones'
    previous = json.loads((versions/revision/'.osix').read_bytes())['previous']
    trash = versions/'.osix-retirada'
    if trash.exists():shutil.rmtree(trash)
    for path in list(versions.iterdir()):
        if path.name in (revision,previous) or path.is_symlink():
            continue
        if path.name=='osix-inicial' or (re.fullmatch('[a-f0-9]{24}',path.name) and (path/'.osix').is_file()):
            path.rename(trash)
            shutil.rmtree(trash)
    c.execute('INSERT OR IGNORE INTO student_runs VALUES(?,?,?)',(revision,stamp.isoformat(),json.dumps(counts)))
    c.execute('DELETE FROM student_runs WHERE revision NOT IN (?,?)',(revision,previous))
    c.commit()
    return counts


def publish(c,root,*,migrate=False,stamp=None):
    stamp=stamp or datetime.now(timezone.utc)
    data=rows(c)
    counts={k:len(v) for k,v in data.items()}
    active={e['id'] for e in data['events']}
    assets={}
    for name in ('marcas.json','paletas.json'):
        target=root/name
        source=json.loads(target.read_text()) if target.exists() else {}
        assets[name]=encoded({k:{a:b for a,b in v.items() if a not in ('point','address','venue')} for k,v in source.items() if k in active})
    baseline=json.loads((root/'agenda.json').read_text()) if (root/'agenda.json').exists() else {}
    if baseline.get('schemaVersion')!=2:
        if not migrate or not all(counts.values()):raise ValueError('Revisar el cambio de ámbito')
    else:
        for kind,name in FILES.items():
            previous=json.loads((root/name).read_text())[kind]
            guard(c,kind,previous,data[kind],stamp)
    cancelled=cancellations(c,stamp)
    fingerprint=student.key(data,cancelled,{k:sha256(v).hexdigest() for k,v in assets.items()},
                            os.getenv('OSIX_PUBLIC_URL'),os.getenv('OSIX_GPTBOT'))
    versions=root/'versiones'
    versions.mkdir(exist_ok=True)
    stage=versions/'.osix-preparando'
    if stage.exists():shutil.rmtree(stage)
    current=root/CURRENT
    previous=current.readlink().name if current.is_symlink() else 'osix-inicial'
    if (current/'.osix').is_file() and json.loads((current/'.osix').read_bytes())['fingerprint']==fingerprint:
        if all((root/name).exists() for name in PUBLIC):
            return finish(c,root,previous,counts,stamp)
    revision=student.key(fingerprint,previous,stamp.isoformat())
    meta=dict(schemaVersion=2,scope='student',updatedAt=stamp.isoformat(),asOf=hygiene.local_day(stamp),revision=revision)
    stage.mkdir()
    try:
        for name in ['index.html','historia.html']:
            if (root/name).exists():shutil.copy2(root/name,stage/name)
        generate(stage,data,meta,assets,cancelled)
        preserve(root,stage)
        audit=auditar.audit(root=stage)
        if audit['errores']:raise ValueError(str(audit['errores'][:2]))
        manifest=json.loads((stage/'manifest.json').read_bytes())
        for name,info in manifest['files'].items():
            if sha256((stage/name).read_bytes()).hexdigest()!=info['sha256']:raise ValueError(name)
        for name in ['index.html','historia.html']:
            (stage/name).unlink(missing_ok=True)
        (stage/'.osix').write_bytes(encoded(dict(previous=previous,fingerprint=fingerprint)))
        prepare_links(root)
        destination=versions/revision
        if (destination/'.osix').is_file():shutil.rmtree(destination)
        stage.rename(destination)
        switch(root,destination.relative_to(root))
    finally:
        if stage.exists():shutil.rmtree(stage)
    return finish(c,root,revision,counts,stamp)
