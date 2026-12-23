"""Publicación de una revisión estudiantil auditable y reversible."""
from collections import defaultdict
from datetime import datetime,timezone
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from html import escape
import json,re,os,shutil
import actualidad,geografia,destinos
import agenda_html,auditar,publicacion,student,territorio,estilos

FILES={'events':'agenda.json','organizations':'organizaciones.json','startups':'startups.json'}
BASES={'organizations':'organizaciones','startups':'startups'}
MARK='<!-- osix-student -->'
def encoded(data):
    return json.dumps(data,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()


def location_key(event):
    return student.key(event['url'],event.get('city'),event.get('place'),event.get('start'))


def rows(c):
    import charlas
    socials=charlas.social_links(c)
    excluded=destinos.blocked(c)
    result={name:[] for name in FILES}
    for singular,table in student.TABLE.items():
        for r in c.execute(f"SELECT * FROM {table} WHERE status='active' ORDER BY name,id"):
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
            if table=='events':
                data=json.loads(r['payload'])
                for field in ('type','access','dateRangeOnly','city','region','url','registration','place','osixAction','origin','expected','organizer','startAt','endAt','coords'):
                    if field in data:item[field]=data[field]
                if data.get('sponsors') and c.execute("""SELECT 1 FROM evidence WHERE event_id=? AND field_path='sponsors'
                        AND json(value_json)=json(?)""",(ident,json.dumps(data['sponsors'],ensure_ascii=False))).fetchone():
                    item['sponsors']=[s for s in data['sponsors'] if isinstance(s,str) and 0<len(s)<180]
                for field in ('place','registration'):
                    for k in ('url','source'):
                        if (item.get(field) or {}).get(k):estilos.host(item[field][k])
                saved=c.execute('SELECT place FROM venue_points WHERE event_id=? AND signature=?',(ident,location_key(data))).fetchone()
                if saved:
                    place=json.loads(saved[0])
                    if c.execute("""SELECT 1 FROM evidence WHERE event_id=? AND field_path='place.point'
                        AND source_url=? AND json(value_json)=json(?)""",
                        (ident,place.get('geo'),json.dumps(place.get('point')))).fetchone():item['place']=place
                reg=item.get('registration') or {}
                if reg.get('status')=='open':
                    today=str(student.descubrir.today())
                    if reg.get('closes','9999')<today:reg['status']='closed'
                    elif reg.get('opens','')>today:reg.pop('status')
                if r['state']=='postponed':
                    for field in ('startAt','endAt','registration'):item.pop(field,None)
                # Cubrir también registros de SQLite anteriores a la normalización.
                if data.get('city'):
                    item['city']=geografia.canonical_city(data['city']) or data['city']
                item.update(territorio.lugar(item))
                item.update(organizationId=r['organization_id'],organizationRoles=[],eligibility=r['eligibility'],
                    start=r['start'],end=r['end'],eventState=r['event_state'],timezone=r['timezone'],
                    seriesId=r['series_id'],modality=r['modality'],news=dict(at=r['verified_at'],labels=['Verificado']))
            else:
                uni=c.execute('SELECT id,name FROM universities WHERE id=?',(r['university_id'],)).fetchone()
                item.update(website=r['website'],university=dict(uni) if uni else None)
                if item['website']:estilos.host(item['website'])
                if table=='organizations':
                    geo=c.execute('SELECT * FROM municipalities WHERE id=?',(r['municipality_id'],)).fetchone()
                    review=c.execute('SELECT status FROM activity_reviews WHERE organization_id=?',(ident,)).fetchone()
                    item.update(kind=r['kind'],parentId=r['parent_id'],lastActivityAt=r['last_activity_at'],
                        activityStatus=review[0] if review else ('active' if r['last_activity_at'] else 'pending'),
                        city=geo['name'] if geo else None,region=geo['region'] if geo else None,province=geo['province'] if geo else None,
                        channels=[dict(v) for v in c.execute('SELECT kind,url FROM organization_channels WHERE organization_id=? AND enabled=1 AND verified_at IS NOT NULL ORDER BY kind,url',(ident,))])
                    item['channels'].extend(socials.get(ident,[]))
                    for link in item['channels']:estilos.host(link['url'])
                    profile=c.execute("SELECT value_json FROM evidence WHERE organization_id=? AND field_path='profile' ORDER BY id DESC LIMIT 1",(ident,)).fetchone()
                    if profile:
                        item['profile']=json.loads(profile[0])
                        estilos.host(item['profile'])
                    destinos.public_links(item,excluded)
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
        roles={(r[0],r[1]) for r in c.execute('SELECT organization_id,role FROM event_organizations WHERE event_id=?',(row['id'],)) if r[0] in orgs}
        if row['organizationId']:roles.add((row['organizationId'],'organizer'))
        row['organizationRoles']=[dict(organizationId=k,role=v) for k,v in sorted(roles)]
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
        if r.get('profile'):links[r['profile']]='Ficha del equipo'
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


def cancellations(c):
    result=[]
    for r in c.execute("""SELECT * FROM events WHERE status='archived' AND state='cancelled'
            AND verified_at IS NOT NULL AND date(updated_at)>=date('now','-30 days')
            AND EXISTS(SELECT 1 FROM evidence WHERE event_id=events.id AND field_path='eventState')"""):
        estilos.host(r['source_url'])
        result.append(dict(id=r['id'],name=r['name'],city=json.loads(r['payload']).get('city'),
                type=r['category'],url=r['source_url'],start=r['start'],end=r['end'],status='archived',
                eventState='cancelled',verifiedAt=r['verified_at']))
    return result


def featured(c):
    if not c.execute("SELECT 1 FROM sqlite_master WHERE name='showcase'").fetchone():return []
    items=[]
    for item,digest,quotes,body in c.execute("""SELECT payload,document_sha256,quotes,body FROM showcase
            LEFT JOIN documents ON digest=document_sha256 ORDER BY id"""):
        if not body or sha256(body.encode()).hexdigest()!=digest:raise ValueError('Cartel sin fuente')
        text=json.loads(body)['text']
        if not all(q in text for q in json.loads(quotes)):raise ValueError('Cartel sin cita')
        row=json.loads(item)
        estilos.host(row['url'])
        if not row.get('end') or row['end']>=str(student.descubrir.today()):items.append(row)
    return items


def generate(stage,records,meta,assets,cancelled,news,community,posters=()):
    paths={}
    for kind,name in FILES.items():
        body={**meta,kind:records[kind]}
        if kind=='events':
            body.update(cancelled=cancelled,headlines=news,community=community,featured=posters)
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
        manifest[name]=dict(path=name,sha256=sha256(value).hexdigest(),
                            size=len(value),mtimeMs=file.stat().st_mtime_ns//1000000)
    (stage/'manifest.json').write_bytes(encoded(dict(**meta,files=manifest)))


def check_decline(previous,count,kind,stamp):
    # La caducidad prevista no es una caída del rastreador. Sin fecha se sigue contando.
    if kind=='events':
        from zoneinfo import ZoneInfo
        days={z:stamp.astimezone(ZoneInfo(z)).date().isoformat() for z in ('Europe/Madrid','Atlantic/Canary')}
        previous=[e for e in previous if not e.get('end') or
                  e['end']>=days.get(e.get('timezone'),days['Europe/Madrid'])]
    if count*10<len(previous)*7:raise ValueError('Caída superior al 30 % en '+kind)


def publish(c,root,*,migrate=False,assets_override=None):
    import rastreo
    rastreo.verify_documents(c)
    data=rows(c)
    rastreo.audit_records(data)
    counts={k:len(v) for k,v in data.items()}
    posters=featured(c)
    active={e['id'] for e in data['events']+posters}
    assets={}
    for name in ('marcas.json','paletas.json'):
        target=root/name
        source=assets_override[name] if assets_override is not None else json.loads(target.read_text()) if target.exists() else {}
        assets[name]=encoded({k:{a:b for a,b in v.items() if a not in ('point','address','venue')} for k,v in source.items() if k in active})
    baseline=json.loads((root/'agenda.json').read_text()) if (root/'agenda.json').exists() else {}
    if baseline.get('schemaVersion')!=2:
        if not migrate or not all(counts.values()):raise ValueError('Revisar el cambio de ámbito')
    else:
        for kind,name in FILES.items():
            previous=json.loads((root/name).read_text())[kind]
            # Solo se descuentan bajas explícitas y persistidas, nunca una ausencia del rastreo.
            reasons={'startups':{'historical_source','expired_and_down','expired_no_website'},
                     'organizations':{'no_activity'},'events':{'cancelled','osix_featured'}}
            retired={r[0] for r in c.execute(f"SELECT id,status_reason FROM {kind} WHERE status='archived'")
                     if r[1] in reasons[kind]}
            if kind=='events':
                retired.update(r[0] for r in c.execute("""SELECT id FROM events WHERE status='pending'
                    AND status_reason IN ('unknown_duration','expired_estimate')"""))
            check_decline([x for x in previous if x.get('id') not in retired],counts[kind],kind,datetime.now(timezone.utc))
    cancelled=cancellations(c)
    news=actualidad.latest(c)
    community=actualidad.upcoming(c)
    revision=student.key(data,cancelled,news,community,posters,{k:sha256(v).hexdigest() for k,v in assets.items()},os.getenv('OSIX_PUBLIC_URL'))
    if baseline.get('revision')==revision and (root/'manifest.json').exists():
        current=json.loads((root/'manifest.json').read_text())
        if (current.get('revision')==revision and all((root/f/'index.html').is_file() for f in ('agenda',*BASES.values()))
            and all(current.get('files',{}).get(n,{}).get('path')==n and (root/n).is_file()
                    and sha256((root/n).read_bytes()).hexdigest()==current['files'][n].get('sha256')
                    for n in (*FILES.values(),*assets))):
            return counts
    meta=dict(schemaVersion=2,scope='student',updatedAt=student.now(),asOf=str(student.descubrir.today()),revision=revision)
    with TemporaryDirectory() as tmp:
        stage=Path(tmp)
        for name in ['index.html','historia.html']:
            if (root/name).exists():shutil.copy2(root/name,stage/name)
        generate(stage,data,meta,assets,cancelled,news,community,posters)
        audit=auditar.audit(root=stage)
        if audit['errores']:raise ValueError(str(audit['errores'][:2]))
        manifest=json.loads((stage/'manifest.json').read_bytes())
        for name,info in manifest['files'].items():
            value=(stage/name).read_bytes()
            if sha256(value).hexdigest()!=info['sha256']:raise ValueError(name)
        for name in manifest['files']:
            publicacion.atomic(root/'versiones'/revision/name,(stage/name).read_bytes())
        for file in stage.rglob('*'):
            if not file.is_file() or file.name=='manifest.json' or file.parent==stage and file.name.endswith('.html'):continue
            publicacion.atomic(root/file.relative_to(stage),file.read_bytes())
        publicacion.atomic(root/'manifest.json',(stage/'manifest.json').read_bytes())
        for folder in ['agenda',*BASES.values()]:
            for file in (root/folder).rglob('index.html'):
                if not (stage/file.relative_to(root)).exists() and file.read_text().startswith((MARK,agenda_html.MARK)):
                    file.unlink()
                    if not any(file.parent.iterdir()):file.parent.rmdir()
    for old in c.execute('SELECT revision FROM student_runs ORDER BY published_at DESC,rowid DESC LIMIT -1 OFFSET 1'):
        folder=root/'versiones'/old[0]
        if old[0]!=revision and re.fullmatch('[a-f0-9]{24}',old[0]) and folder.is_dir() and not folder.is_symlink():
            shutil.rmtree(folder)
    c.execute('INSERT OR REPLACE INTO student_runs VALUES(?,?,?)',(revision,student.now(),json.dumps(counts)))
    c.commit()
    return counts
