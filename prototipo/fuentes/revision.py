"""Revisión privada de propuestas. Ejecutar bajo el bloqueo del actualizador."""
from contextlib import closing
from hashlib import sha256
from urllib.parse import urldefrag
import argparse,json,re,shlex
import db,student,submit


def identity(kind,source,reason,row):
    # La cita, publicidad y demás metadatos volátiles no identifican una sesión.
    subject=row.get('sourceId') or row.get('id') or row.get('name')
    if kind=='startup' and reason=='project':return subject
    if reason in ('candidate','model_review'):subject=row.get('organization_id')
    if kind=='source':reason,subject='source',row.get('adapter')
    return student.key(kind,urldefrag(source)[0].rstrip('/'),reason,subject)


def setup(c):
    c.execute('''CREATE TABLE IF NOT EXISTS decisions(ticket TEXT PRIMARY KEY,decision TEXT NOT NULL,
        actor TEXT NOT NULL,reason TEXT NOT NULL,decided_at TEXT NOT NULL,entity TEXT,snapshot TEXT NOT NULL)''')
    c.execute('''CREATE TABLE IF NOT EXISTS approved_sources(kind TEXT,id TEXT,source TEXT NOT NULL,
        PRIMARY KEY(kind,id))''')
    c.execute('CREATE INDEX IF NOT EXISTS submissions_lookup ON submissions(url,kind,status)')
    if 'identity_key' in {r[1] for r in c.execute('PRAGMA table_info(review_queue)')}:return
    c.execute('SAVEPOINT queue_schema')
    try:
        c.execute('ALTER TABLE review_queue ADD COLUMN identity_key TEXT')
        for name in ('last_check','digest','title'):
            c.execute(f'ALTER TABLE review_queue ADD COLUMN {name} TEXT')
        c.execute('CREATE UNIQUE INDEX review_identity ON review_queue(identity_key)')
        for q in c.execute('SELECT * FROM review_queue ORDER BY created DESC,rowid DESC').fetchall():
            key=identity(q['kind'],q['source'],q['reason'],json.loads(q['draft']))
            if not c.execute('UPDATE OR IGNORE review_queue SET identity_key=? WHERE id=?',(key,q['id'])).rowcount:
                close(c,'cola:'+q['id'],'rejected','sistema','duplicado')
    except Exception:
        c.execute('ROLLBACK TO queue_schema')
        raise
    finally:c.execute('RELEASE queue_schema')


def hold(c,kind,source,reason,row):
    key=identity(kind,source,reason,row)
    draft=json.dumps(row,ensure_ascii=False,sort_keys=True)
    old=c.execute('SELECT * FROM review_queue WHERE identity_key=?',(key,)).fetchone()
    if not old and kind=='event' and row.get('series'):
        # La web de una serie puede redirigir a otra URL durante la incidencia.
        old=c.execute("""SELECT * FROM review_queue q WHERE kind='event' AND reason=?
            AND json_extract(draft,'$.series')=? AND NOT EXISTS(
            SELECT 1 FROM decisions WHERE ticket='cola:'||q.id)""",(reason,row['series'])).fetchone()
    if old:
        done=c.execute("SELECT decision FROM decisions WHERE ticket=?",('cola:'+old['id'],)).fetchone()
        if not done:
            c.execute('UPDATE review_queue SET draft=?,reason=?,source=? WHERE id=?',(draft,reason,source,old['id']))
            return
        if done[0]!='recovered' and json.loads(old['draft'])==row:return
        c.execute('UPDATE review_queue SET identity_key=NULL WHERE id=?',(old['id'],))
    ident=student.key(key,old['id'] if old else None,draft)
    c.execute('INSERT INTO review_queue(id,kind,source,reason,draft,created,identity_key) VALUES(?,?,?,?,?,?,?)',
              (ident,kind,source,reason,draft,student.now(),key))


PENDING="""SELECT 'cola:'||id ticket,kind,source,reason,draft,created FROM review_queue
    UNION ALL SELECT 'alta:'||id,kind,url,'external',draft_json,created_at FROM submissions WHERE status='quarantine'
    UNION ALL SELECT 'revision:'||r.id,CASE WHEN r.event_id IS NOT NULL THEN 'event'
        WHEN r.organization_id IS NOT NULL THEN 'organization' ELSE 'startup' END,
        coalesce(json_extract(r.payload,'$.url'),e.source_url,o.source_url,s.source_url),
        r.reason,r.payload,r.changed_at FROM revisions r
        LEFT JOIN events e ON r.event_id=e.id LEFT JOIN organizations o ON r.organization_id=o.id
        LEFT JOIN startups s ON r.startup_id=s.id WHERE r.status='quarantine'"""
UNDECIDED=f"SELECT * FROM ({PENDING}) p WHERE NOT EXISTS(SELECT 1 FROM decisions d WHERE d.ticket=p.ticket)"
# suspend() deja un aviso por convocatoria y el trigger una revisión por sesión.
# La serie es estable aunque cambie la URL pública. Sin serie exigimos nombre y fuente.
SUSPENSIONS="""SELECT 'cola:'||q.id ticket,'revision:'||r.id child,r.event_id
    FROM review_queue q JOIN revisions r ON r.reason=q.reason
    JOIN events e ON e.id=r.event_id
    WHERE q.kind='event' AND json_type(q.draft,'$.series') IS NOT NULL
    AND r.actor='catalog' AND r.status='quarantine'
    AND (json_extract(q.draft,'$.series')=e.series_id OR
        (json_extract(q.draft,'$.series') IS NULL AND json_extract(q.draft,'$.name')=json_extract(r.payload,'$.name')
         AND (q.source=json_extract(r.payload,'$.url') OR EXISTS(
             SELECT 1 FROM evidence WHERE event_id=e.id AND field_path='eligibility' AND source_url=q.source))))
    AND NOT EXISTS(SELECT 1 FROM decisions WHERE ticket='cola:'||q.id)
    AND NOT EXISTS(SELECT 1 FROM decisions WHERE ticket='revision:'||r.id)"""
OPEN=UNDECIDED+f" AND ticket NOT IN (SELECT child FROM ({SUSPENSIONS}))"


def sizes(c):
    counts=dict(cola=0,alta=0,revision=0)
    counts.update(c.execute(f"SELECT substr(ticket,1,instr(ticket,':')-1),count(*) FROM ({OPEN}) GROUP BY 1"))
    counts['descarga']=c.execute("SELECT count(*) FROM submissions WHERE status='queued'").fetchone()[0]
    return counts


def view(c,ticket):
    row=c.execute(UNDECIDED+' AND ticket=?',(ticket,)).fetchone()
    if not row:raise ValueError('Propuesta inexistente o ya resuelta')
    item=dict(row)
    item['draft']=json.loads(item['draft'] or '{}')
    if ticket.startswith('cola:'):
        item['page']=dict(c.execute('SELECT title,digest,last_check FROM review_queue WHERE id=?',
                                    (ticket.split(':')[1],)).fetchone())
    return item


def close(c,ticket,decision,actor,reason,entity=None):
    item=view(c,ticket)
    if item['reason']=='changed_session' and decision not in ('rejected','expired','verified','archived'):
        raise ValueError('Cambio de sesión reservado al adaptador de ediciones')
    if not actor.strip() or not reason.strip():raise ValueError('Faltan responsable o motivo')
    if ticket.startswith('cola:') and 'series' in item['draft']:
        for r in c.execute(f'SELECT * FROM ({SUSPENSIONS}) WHERE ticket=?',(ticket,)).fetchall():
            close(c,r['child'],decision,actor,reason,r['event_id'])
    c.execute('INSERT INTO decisions VALUES(?,?,?,?,?,?,?)',
              (ticket,decision,actor,reason,student.now(),entity,json.dumps(item,ensure_ascii=False)))
    if ticket.startswith('alta:'):
        c.execute("UPDATE submissions SET status=? WHERE id=?",(decision,ticket.split(':',1)[1]))


def resolve_events(c):
    """Una lectura anterior al conflicto, incluso en el mismo segundo, no lo resuelve."""
    parents={r[0] for r in c.execute(f'SELECT DISTINCT ticket FROM ({SUSPENSIONS})')}
    for r in c.execute("""SELECT 'revision:'||r.id child,e.id,e.status
        FROM revisions r JOIN events e ON e.id=r.event_id
        WHERE r.status='quarantine' AND (r.reason='changed_session' OR r.actor='catalog')
        AND NOT EXISTS(SELECT 1 FROM decisions WHERE ticket='revision:'||r.id)
        AND (e.status='archived' OR (e.status='active' AND EXISTS(
            SELECT 1 FROM revisions v WHERE v.event_id=e.id AND v.id>r.id AND v.status='active'
            AND ((v.actor='student' AND EXISTS(SELECT 1 FROM revision_evidence re
                JOIN evidence p ON p.id=re.evidence_id WHERE re.revision_id=v.id AND p.event_id=e.id
                AND p.field_path='eligibility')) OR (r.actor='catalog' AND v.actor='catalog'
                AND EXISTS(SELECT 1 FROM evidence WHERE event_id=e.id AND field_path='eligibility')))
        )))""").fetchall():
        archived=r['status']=='archived'
        close(c,r['child'],'archived' if archived else 'verified','sistema',
              'Ficha archivada' if archived else 'Sesión verificada de nuevo por el adaptador',r['id'])
    for ticket in parents:
        if not c.execute(f'SELECT 1 FROM ({SUSPENSIONS}) WHERE ticket=?',(ticket,)).fetchone():
            close(c,ticket,'recovered','sistema','Todas las sesiones afectadas se verificaron o archivaron')


def recovered(c,src):
    for r in c.execute("""SELECT id FROM review_queue q WHERE kind='source' AND source=?
           AND json_extract(draft,'$.adapter')=? AND NOT EXISTS
           (SELECT 1 FROM decisions WHERE ticket='cola:'||q.id)""",(src['url'],src['adapter'])).fetchall():
        close(c,'cola:'+r[0],'recovered','sistema','lectura correcta')


def noise(title,target,source,today):
    if not 8<len(title)<240 or urldefrag(target)[0].rstrip('/')==urldefrag(source)[0].rstrip('/'):return True
    if not re.search(r'\b(?:hackath?[oó]n|hackudc|hackupc|ctf)\b',title,re.I):return True
    if re.search(r'ganador|ganan?\b|winner|premiad|guanyador|finalista|crónica|ediciones anteriores|past editions|'
                 r'/software/|devpost\.com|triplete|asistió|participó|participaron|resumen|m[oó]dulo|'
                 r'resultados|recap|celebrouse|se celebró|pasada fin de semana|took place',title+' '+target,re.I):return True
    years=re.findall(r'(?<!\d)20\d\d(?!\d)',title+' '+target)
    return bool(years and max(map(int,years))<today.year)


def clean(c,stamp):
    resolve_events(c)
    for q in c.execute(OPEN).fetchall():
        ticket=q['ticket']
        if q['reason']=='candidate':
            draft=json.loads(q['draft'])
            if q['kind']=='startup' or noise(draft.get('quote',''),q['source'],draft.get('source',''),stamp.date()):
                close(c,ticket,'rejected','sistema','índice, premio o edición pasada')
                continue
        if c.execute("SELECT julianday(?)-julianday(?)>=90",(stamp.isoformat(),q['created'])).fetchone()[0]:
            close(c,ticket,'expired','sistema','90 días en revisión')


def inspect_candidate(c,src,doc):
    """Actualizar un borrador de un índice sin otorgar autoridad al enlace."""
    digest=sha256(str(doc[2]).encode()).hexdigest()
    if digest==src['digest']:return
    title=doc[2].find('h1') or doc[2].title
    name=student.plain(title)[:170] if title else None
    c.execute("UPDATE review_queue SET digest=?,title=? WHERE id=?",(digest,name,src['ticket']))


def revisit(c,config):
    """Los enlaces de canales acreditados pasan por el mismo adaptador que el canal."""
    links=[]
    drafts=[]
    for q in c.execute("""SELECT q.* FROM review_queue q WHERE reason='candidate'
            AND NOT EXISTS(SELECT 1 FROM decisions WHERE ticket='cola:'||q.id)
            AND NOT EXISTS(SELECT 1 FROM attempts WHERE url=q.source) ORDER BY last_check,created LIMIT 10""").fetchall():
        draft=json.loads(q['draft'])
        sources=c.execute("""SELECT ch.*,o.name FROM organization_channels ch
            JOIN organizations o ON o.id=ch.organization_id WHERE ch.enabled AND ch.verified_at IS NOT NULL
            AND o.status='active' AND ch.url=? AND (? IS NULL OR ch.organization_id=?)""",
            (draft.get('source'),draft.get('organization_id'),draft.get('organization_id'))).fetchall()
        if q['kind']=='event' and len(sources)==1:
            links.append(dict(sources[0],url=q['source'],adapter='detail'))
        else:
            drafts.append(dict(url=q['source'],adapter='candidate',digest=q['digest'],ticket=q['id']))
        c.execute('UPDATE review_queue SET last_check=? WHERE id=?',(student.now(),q['id']))
    if links:student.each(c,links,student.structured)
    if drafts:student.each(c,drafts,inspect_candidate)
    resolve_events(c)
    # La prueba procede de esta pasada y de los adaptadores, nunca del borrador.
    for q in c.execute(OPEN+f""" AND ticket LIKE 'cola:%' AND (reason IN
            ('candidate','chapter_mismatch','organizer_mismatch','calendar_organizer')
            OR (kind='event' AND json_type(draft,'$.series') IS NOT NULL
                AND ticket NOT IN (SELECT ticket FROM ({SUSPENSIONS}))))""").fetchall():
        table=student.TABLE.get(q['kind'])
        if not table:continue
        matches=c.execute(f"""SELECT DISTINCT e.id,e.name FROM {table} e JOIN observations o ON
            o.collection=? AND e.id=o.id WHERE e.status='active' AND e.source_url=? AND EXISTS(
            SELECT 1 FROM evidence WHERE {q['kind']}_id=e.id AND field_path='eligibility')""",
            (table,q['source'])).fetchall()
        draft=json.loads(q['draft'])
        if len(matches)==1 and (not draft.get('name') or draft['name']==matches[0]['name']):
            decision='recovered' if 'series' in draft else 'verified'
            close(c,q['ticket'],decision,'sistema','verificado por el adaptador',matches[0]['id'])


def approved(c,config):
    for kind,raw in c.execute('SELECT kind,source FROM approved_sources'):
        group='directories' if kind=='organization' else student.TABLE[kind]
        src=json.loads(raw)
        if not any(r.get('id')==src['id'] for r in config[group]):config[group].append(src)
    return config


def approve(c,ticket,actor,reason,fields):
    """El revisor aporta citas de la convocatoria. No se copian campos de un modelo."""
    q=view(c,ticket)
    if q['reason']=='changed_session' or q['kind']=='source':raise ValueError('Propuesta no aprobable')
    kind=fields.get('tipo') or (q['draft'].get('type') if q['kind']=='auto' else q['kind'])
    if kind not in student.TABLE or q['kind'] not in ('auto',kind):raise ValueError('Falta el tipo correcto')
    url=submit.validate(q['source'])
    doc=student.document(url)
    submit.validate(doc[0])
    fields=fields.copy()
    if kind=='startup' and q['reason']=='project':
        draft=q['draft']
        for field,key in [('nombre','name'),('universidad','university'),('programa','program'),('etapa','stage')]:
            if not fields.get(field):fields[field]=draft.get(key)
        for field,key in [('cita','eligibility'),('cita_etapa','stage')]:
            if not fields.get(field):fields[field]=draft.get('quotes',{}).get(key)
    name=fields.get('nombre')
    quote=fields.get('cita')
    if not name or not quote or name not in doc[1] or quote not in doc[1]:raise ValueError('Faltan nombre y cita literales')
    if not re.search(r'estudiant|alumn|student|estudant|universitari|on campus|bachillerato|ciclos formativos',quote,re.I):
        raise ValueError('Cita sin vínculo estudiantil explícito')
    table=student.TABLE[kind]
    targets=c.execute(f'SELECT id FROM {table} WHERE source_url=? AND name=?',(doc[0],name)).fetchall()
    if len(targets)>1:raise ValueError('Identidad ambigua')
    ident=targets[0][0] if targets else student.key(kind,doc[0],name)
    if ticket.startswith('cola:') and 'series' in q['draft']:
        affected={r[0] for r in c.execute(f'SELECT event_id FROM ({SUSPENSIONS}) WHERE ticket=?',(ticket,))}
        if affected and affected!={ident}:raise ValueError('La ficha no coincide con las sesiones suspendidas')
    src=dict(url=url,id=ident,name=name,quote=quote,adapter='reviewed')
    if kind=='event':
        if not fields.get('ciudad') or not fields.get('fechas'):raise ValueError('Faltan ciudad y fechas literales')
        import panorama
        src.update(city=fields['ciudad'],dates=fields['fechas'],type=panorama.category(name),adapter='event',reviewed=True)
        handler=student.event
    elif kind=='organization':
        if not fields.get('clase'):raise ValueError('Falta la clase de organización')
        src.update(kind=fields['clase'],university=fields.get('universidad'),city=fields.get('ciudad'),links=[doc[0]])
        handler=student.directories
    else:
        if not all(fields.get(k) for k in ('universidad','programa','etapa','cita_etapa')):raise ValueError('Faltan datos de origen y etapa')
        if fields['etapa'] not in ('proyecto','pre-seed','constituida'):raise ValueError('Etapa no válida')
        src.update(university=fields['universidad'],program=fields['programa'],stage=fields['etapa'],stageQuote=fields['cita_etapa'])
        import startups
        src['originQuote']=startups.review_fields(name,fields,q['draft'] if q['reason']=='project' else {})
        ident=src['id']=startups.identity(c,src)
        handler=student.startup
    if any(v and v not in doc[1] for v in (src.get('city'),src.get('university'))):raise ValueError('Ciudad o universidad sin cita')
    if ticket.startswith('revision:'):
        original=c.execute(f"SELECT {kind}_id FROM revisions WHERE id=?",(ticket.split(':')[1],)).fetchone()
        if original[0]!=ident:raise ValueError('La ficha no coincide con la revisión')
    c.execute('SAVEPOINT approval')
    try:
        c.execute('DELETE FROM observations')
        handler(c,src,doc)
        if not c.execute('SELECT 1 FROM observations WHERE collection=? AND id=?',(table,ident)).fetchone():
            raise ValueError('Sin verificación nueva de esta ficha')
        c.execute('INSERT OR REPLACE INTO approved_sources VALUES(?,?,?)',(kind,ident,json.dumps(src)))
        c.execute("INSERT OR IGNORE INTO origins VALUES(?,?,'manual')",(table,ident))
        close(c,ticket,'approved',actor,reason,ident)
    except Exception:
        c.execute('ROLLBACK TO approval')
        raise
    finally:c.execute('RELEASE approval')


REASONS={
    'changed_session':'Otra fuente propone cambiar la sesión. Contrasta la ficha original o rechaza el cambio.',
    'unverified_change':'Hay cambios sin verificar en la ficha.',
    'external':'Alta externa. Comprueba identidad, ámbito y citas en la página original.',
    'model_review':'Sugerencia del modelo. Contrasta las citas con la convocatoria.',
    'channel_unavailable':'No se pudo leer el canal de la organización.',
    'directory_mismatch':'La web enlazada no confirma la identidad del colectivo del directorio.',
    'directory_limit':'Quedan enlaces del directorio por consultar.',
    'chapter_mismatch':'El capítulo anunciado no coincide con el canal.',
    'organizer_mismatch':'El organizador anunciado no coincide con el del canal.',
    'calendar_organizer':'Falta confirmar quién organiza la sesión del calendario.',
    'change_without_match':'El cambio anunciado no identifica una única sesión.',
    'gdg_incomplete':'El capítulo publicó una convocatoria incompleta. Revisa fechas y lugar.',
    'ambiguous_dates':'La convocatoria contiene fechas contradictorias.',
    'ambiguous_edition':'Hay varias ediciones posibles.',
    'ambiguous_event':'La página describe varios eventos posibles.',
    'ambiguous_session':'No se puede identificar una única sesión.',
    'ambiguous_location':'Hay varias localidades posibles.',
    'ambiguous_venue':'Hay varias sedes posibles.',
    'unverified_location':'Falta confirmar el municipio.',
    'audience_unverified':'La convocatoria ya no acredita el vínculo estudiantil.',
    'invalid_dates':'Las fechas no forman un intervalo válido.',
    'tentative_dates':'La convocatoria mezcla fechas provisionales y confirmadas.',
    'event_unconfirmed':'La fecha dejó de estar confirmada. Comprueba si hay cancelación o aplazamiento.',
    'invalid_url':'No se pudo validar la URL de la convocatoria.',
    'review_outdated':'Las citas aprobadas ya no aparecen en la página.',
}


MISSING={'university':'universidad','program':'programa de origen','eligibility':'vínculo estudiantil de los fundadores',
         'stage':'etapa','development':'desarrollo en el programa','audience':'público estudiantil','date':'fecha con año',
         'location':'municipio o modalidad','name':'nombre'}


def commands(ticket,kind,draft,reason):
    base=['.venv/bin/python','prototipo/fuentes/revision.py']
    def command(action):
        return shlex.join([*base,action,ticket])+' --responsable "$REVISOR" --motivo "$MOTIVO"'
    out=dict(rechazar=command('rechazar'))
    if kind=='auto':kind=draft.get('type')
    if kind not in student.TABLE or reason not in ('candidate','external','model_review','project') or draft.get('error'):
        return out
    fields={'event':['ciudad','fechas'],'organization':['clase'],
            'startup':['universidad','programa','etapa','cita-etapa']}
    # Solo precargar literales del HTML. Las sugerencias del modelo requieren transcripción humana.
    literals=draft.get('fields',{}) if reason=='external' else {}
    if reason=='project':
        # approve() ya toma del borrador lo encontrado. Pedir solo lo que falta.
        missing=draft.get('missing',[])
        need=[f for f,k in [('universidad','university'),('programa','program'),('etapa','stage'),
                            ('cita','eligibility'),('cita-etapa','stage')] if k in missing]
        out['aprobar']=' '.join([command('aprobar'),*('--'+k+'="$'+k.upper().replace('-','_')+'"' for k in need)])
        return out
    args=[command('aprobar'),'--tipo='+kind]
    for key in ['nombre','cita',*fields[kind]]:
        field={'nombre':'name','cita':'audience','universidad':'university'}.get(key)
        value=literals.get(field,{}).get('quote')
        arg=shlex.quote(value) if value and value.isprintable() else '"$'+key.upper().replace('-','_')+'"'
        args.append('--'+key+'='+arg)
    out['aprobar']=' '.join(args)
    return out


def guide(c,item):
    """Ayuda de lectura. Ninguna cita del borrador sustituye la descarga de approve()."""
    ticket,kind,reason=item['ticket'],item['kind'],item['reason']
    draft=item['draft']
    url=item['source']
    title=draft.get('name') or draft.get('title')
    quotes=[]
    def add(field,text,source):
        if isinstance(text,str) and text and not any(q['texto']==text and q['fuente']==source for q in quotes):
            quotes.append(dict(campo=field,texto=text,fuente=source))
    add('enlace' if reason=='candidate' else 'convocatoria',draft.get('quote'),draft.get('source') or url)
    if reason=='gdg_incomplete':add('título',title,url)
    if reason=='project':
        for field,text in draft.get('quotes',{}).items():
            if field!='name':add(MISSING.get(field,field),text,url)
        add('contexto',draft.get('context'),url)
    if reason=='external':
        for group in ('fields','scope','suggestions'):
            for field,value in draft.get(group,{}).items():
                if isinstance(value,dict):
                    add(field,value.get('quote') or (value.get('value') if value.get('selector') else None),
                        draft.get('source') or url)
    if reason=='model_review':
        for field,value in draft.items():
            if isinstance(value,dict):add(field,value.get('quote'),url)
    if kind=='organization' and isinstance(draft.get('organization'),str):
        for q in c.execute("""SELECT quote,source_url FROM evidence WHERE organization_id=?
                AND field_path='eligibility' AND quote IS NOT NULL ORDER BY id DESC LIMIT 2""",(draft['organization'],)):
            add('directorio',q[0],q[1])
    if ticket.startswith('revision:') or 'series' in draft:
        for q in c.execute(f"""SELECT field_path,quote,source_url FROM evidence
                WHERE event_id IN (SELECT event_id FROM revisions WHERE 'revision:'||id=?
                    UNION SELECT event_id FROM ({SUSPENSIONS}) WHERE ticket=?)
                AND field_path IN ('eligibility','start','end') AND quote IS NOT NULL ORDER BY id DESC LIMIT 6""",
                (ticket,ticket)):
            add('ficha anterior · '+q[0],q[1],q[2])
    if reason=='candidate':
        why=('Falta confirmar origen y vínculo estudiantil de los fundadores.' if kind=='startup'
             else 'El enlace no acredita por sí solo convocatoria, fechas y público.')
    elif reason=='project':
        why='Proyecto sin acreditar. Pendiente: '+', '.join(MISSING.get(k,k) for k in draft.get('missing',[]))+'.'
    elif reason.startswith('aggregate_missing_'):
        why='Convocatoria de un organizador no fichado. Falta: '+MISSING.get(reason[18:],reason[18:])+'.'
    elif reason in ('aggregate_cancelled','aggregate_unsupported'):
        why=('La web oficial anuncia una cancelación o aplazamiento.' if reason=='aggregate_cancelled'
             else 'La web oficial ya no respalda la ficha en dos lecturas seguidas.')
    elif reason=='gdg_date_conflict':
        why=f"El calendario indica {draft.get('start')}. La descripción da otra fecha."
    elif kind=='source' or reason=='external' and draft.get('error'):
        why='No se pudo leer la fuente. Comprueba el acceso y el formato.'
    else:why=REASONS.get(reason,'Revisa el origen y los datos que faltan para acreditar la ficha.')
    if draft.get('error'):why+=' ('+str(draft['error'])+')'
    return dict(motivo=why,citas=quotes,**({'nombre':title} if title else {}),
                **commands(ticket,kind,draft,reason))


def listing(c):
    # Primero fichas afectadas y discrepancias concretas. Después altas, enlaces y fallos de lectura.
    rows=c.execute(OPEN+""" ORDER BY CASE
        WHEN ticket LIKE 'revision:%' OR kind='event' AND json_type(draft,'$.series') IS NOT NULL THEN 0
        WHEN kind='event' AND reason NOT IN ('candidate','external','model_review') THEN 1
        WHEN reason IN ('external','model_review') AND json_extract(draft,'$.error') IS NULL THEN 2
        WHEN reason='directory_mismatch' OR kind='event' AND reason='candidate' THEN 3
        WHEN reason='candidate' THEN 4 ELSE 5 END,created,ticket""")
    for row in rows:
        item=dict(row)
        item['draft']=json.loads(item['draft'] or '{}')
        item.update(guide(c,item))
        del item['draft']
        yield item


def show(items):
    def plain(text):
        return ''.join(ch if ch.isprintable() else ' ' for ch in str(text))
    for item in items:
        print(item['ticket'],plain(item.get('nombre','')),plain(item['source']))
        print(' ',plain(item['motivo']))
        for q in item['citas']:print(' ',plain(q['campo']),'·',plain(q['texto']),'·',plain(q['fuente']))
        if not item['citas']:print('  Sin cita disponible.')
        if 'aprobar' in item:print(' ',item['aprobar'])
        print(' ',item['rechazar'],end='\n\n')


def main():
    import actualizar
    parser=argparse.ArgumentParser(description=__doc__)
    commands=parser.add_subparsers(dest='action',required=True)
    for action,text in [('listar','Todas las propuestas abiertas'),('proyectos','Citas y campos pendientes de cada proyecto detectado')]:
        commands.add_parser(action,help=text).add_argument('--texto',action='store_true',help='Comandos para copiar en la terminal')
    for action in ('ver','aprobar','rechazar'):
        cmd=commands.add_parser(action)
        cmd.add_argument('ticket')
        if action!='ver':
            cmd.add_argument('--responsable',required=True)
            cmd.add_argument('--motivo',required=True)
        if action=='aprobar':
            for field in ('tipo','nombre','cita','clase','ciudad','fechas','universidad','programa','etapa','cita-etapa','cita-origen'):
                cmd.add_argument('--'+field)
    args=parser.parse_args()
    with actualizar.lock(),closing(db.connect(submit.DATABASE)) as c:
        student.setup(c)
        try:
            if args.action=='listar':
                out=list(listing(c))
            elif args.action=='proyectos':
                out=[r for r in listing(c) if r['kind']=='startup' and r['reason']=='project']
            elif args.action=='ver':
                done=c.execute('SELECT * FROM decisions WHERE ticket=?',(args.ticket,)).fetchone()
                out=dict(done) if done else view(c,args.ticket)
                if done:out['snapshot']=json.loads(out['snapshot'])
                else:out.update(guide(c,out))
            else:
                if args.action=='aprobar':approve(c,args.ticket,args.responsable,args.motivo,vars(args))
                else:close(c,args.ticket,'rejected',args.responsable,args.motivo)
                out=dict(c.execute('SELECT * FROM decisions WHERE ticket=?',(args.ticket,)).fetchone())
            c.commit()
            if getattr(args,'texto',False):show(out)
            else:print(json.dumps(out,ensure_ascii=False,indent=2))
        except ValueError as exc:parser.error(str(exc))


if __name__=='__main__':main()
