"""Planificación e identidad de las sesiones de los canales estudiantiles."""
from datetime import datetime,timedelta,timezone
import json
import socket
import subprocess
import estilos


def diagnostic(exc):
    # No registrar la orden de curl, cabeceras ni la URL de una redirección.
    if isinstance(exc,socket.gaierror):return 'dns'
    if isinstance(exc,(TimeoutError,subprocess.TimeoutExpired)):return 'timeout'
    if isinstance(exc,subprocess.CalledProcessError):
        return {6:'dns',7:'conexion',28:'timeout',35:'tls',60:'certificado'}.get(exc.returncode,'transporte')
    if isinstance(exc,ValueError):
        msg=str(exc)
        if msg in ('robots','robots sin confirmar','espera larga'):return msg
        if msg.startswith('HTTP ') and len(msg)==8 and msg[5:].isdigit():return msg
        return 'validacion'
    return 'interno'


def channel_failure(c,source):
    if not source.get('organization_id') or not source.get('id'):return
    c.execute("""UPDATE organization_channels SET failures=failures+1,
        next_check_at=datetime('now',CASE WHEN failures=0 THEN '+12 hours'
             WHEN failures=1 THEN '+24 hours' ELSE '+48 hours' END) WHERE id=? AND url=?""",
        (source['id'],source['url']))


def history(c,started,mode,ok):
    c.execute("""CREATE TABLE IF NOT EXISTS scan_history(
        started TEXT PRIMARY KEY,finished TEXT,mode TEXT,success INTEGER,attempts INTEGER,errors INTEGER)""")
    c.execute("""INSERT OR REPLACE INTO scan_history
        SELECT ?,datetime('now'),?,?,count(*),count(error) FROM monitored
        WHERE datetime(last_attempt)>=datetime(?)""",(started,mode,int(ok),started))
    c.execute("DELETE FROM scan_history WHERE finished<datetime('now','-30 days')")
    c.commit()
    return dict(c.execute("""SELECT min(started) desde,count(*) ciclos,
        count(CASE WHEN success THEN 1 END) correctos,
        count(CASE WHEN mode='full' AND success THEN 1 END) completos,
        coalesce(max(gap),0) intervalo_maximo_minutos
        FROM (SELECT *,round((julianday(started)-julianday(lag(started) OVER (ORDER BY started)))*1440,1) gap
        FROM scan_history WHERE datetime(started)>=datetime('now','-72 hours'))""").fetchone())


def setup(c):
    if c.execute("SELECT 1 FROM sqlite_master WHERE name='monitored'").fetchone():
        c.execute("DELETE FROM monitored WHERE kind='convocatoria' AND datetime(last_attempt)<datetime('now','-90 days')")
    c.execute("""CREATE TABLE IF NOT EXISTS detail_visits(
        channel TEXT, url TEXT, turn INTEGER NOT NULL, visited TEXT NOT NULL,
        PRIMARY KEY(channel,url))""")
    c.execute("""CREATE TABLE IF NOT EXISTS session_keys(
        organization TEXT, feed TEXT, uid TEXT, event_id TEXT REFERENCES events,
        PRIMARY KEY(organization,feed,uid))""")


def batch(c,details,limit=6):
    """Solo enlaces aún presentes en un canal acreditado. Rotación persistente por club."""
    from student import now
    c.execute("DELETE FROM detail_visits WHERE datetime(visited)<datetime('now','-90 days')")
    previous={(r[0],r[1]):r[2] for r in c.execute('SELECT channel,url,turn FROM detail_visits')}
    turn=max(previous.values(),default=0)+1
    chosen=[]
    for group in details.values():
        def order(pair):
            priority,link=pair
            return previous.get((link['id'],link['url']),0),priority
        chosen.extend(link for _,link in sorted(group.values(),key=order)[:limit])
    c.executemany("INSERT OR REPLACE INTO detail_visits VALUES(?,?,?,?)",
                  [(link['id'],link['url'],turn,now()) for link in chosen])
    return chosen


def session(c,org,item,doc,fields,*,uid=None,single=False,previous=None,feed_key=None):
    """Un UID o una ficha individual identifica una convocatoria aunque cambie la fecha.
    En listados compartidos la fecha sigue distinguiendo sesiones y sedes.
    """
    from student import key,save_event,hold
    target,start=item['url'],item['start']
    feed=feed_key or doc[0]
    name=estilos.norm(item['name'])
    mapping=(org,feed,str(uid))
    old=c.execute('SELECT event_id FROM session_keys WHERE organization=? AND feed=? AND uid=?',mapping).fetchone() if uid else None
    rows=c.execute("""SELECT id,name,start,payload,organization_id,state,status FROM events WHERE source_url=?
                      AND (status='active' OR status_reason='changed_session')""",(target,)).fetchall()
    same=[r for r in rows if r['organization_id']==org and estilos.norm(r['name'])==name]
    if any(r['status']=='quarantine' for r in same):
        hold(c,'event',target,'pending_session_review',item)
        return
    exact=[r for r in same if r['start']==start]
    ident=old[0] if old else None
    when=item.get('startAt')
    if when and not single and not previous:
        exact=[r for r in exact if json.loads(r['payload']).get('startAt') in (None,when)]
    if not ident and previous and same and not exact:
        matches=[r for r in same if (r['start'] or json.loads(r['payload']).get('previousStart'))==previous]
        if len(matches)!=1:
            hold(c,'event',target,'change_without_match',item)
            return
        ident=matches[0]['id']
    if not ident and len(exact)==1:
        ident=exact[0]['id']
    if not ident and single and len(same)==1 and not uid and (same[0]['start'] is not None or same[0]['state']=='postponed'):
        ident=same[0]['id']
    if not ident:
        if any(r['start']==start and estilos.norm(r['name'])==name
               and (not when or json.loads(r['payload']).get('startAt') in (None,when)) for r in rows):
            hold(c,'event',target,'ambiguous_session',item)
            return
        ident=key(org,target,start)
        if c.execute('SELECT 1 FROM events WHERE id=?',(ident,)).fetchone():
            ident=key(org,target,start,uid or (name,when))
    changed=bool(old or previous or single)
    if not save_event(c,ident,item,org,doc,fields,reschedule=changed):return
    if uid:
        c.execute('INSERT OR IGNORE INTO session_keys VALUES(?,?,?,?)',(*mapping,ident))
    return ident


def description_interval(text):
    """Solo rangos sin indicios de inscripción o fechas alternativas."""
    import re,evidencia
    if re.search(r'cancelad|aplazad|pospuest|suspendid|cancelled|postponed',text,re.I):return
    matches=[m for pat in evidencia.DATES for m in pat.finditer(text)]
    if len(matches)==1 and matches[0].groupdict().get('last'):
        # Una frase posterior sobre el cierre de inscripciones no cambia la fecha del evento.
        fragment=text[:matches[0].end()]+re.split(r'[.!?]',text[matches[0].end():],1)[0]
        if re.search(r'inscri|registr|plazo|solicitud|deadline|ticket|postul|apertura|entrega|cierre|env[ií]o|propuesta|cfp|abiert[ao]|votaci[oó]n|fase|appl[yi]|entradas',fragment,re.I):return
        try:return evidencia.interval(matches[0][0])
        except ValueError:return


def registration(soup,url):
    """Un enlace rotulado acredita el destino, no que todavía queden plazas."""
    from student import plain
    import descubrir,re
    from urllib.parse import urlsplit
    choices={}
    for anchor in soup.select('a[href]') if soup else ():
        text=plain(anchor).strip(' ¡!→↗')
        if not re.fullmatch(r'(?:formulario de )?(?:pre[- ]?)?(?:inscri(?:pci[oó]n|pciones|birme|birse|pción abierta)|inscr[ií]bete|ap[uú]ntate|registro|register|sign up|apply now|inscripci[oó])(?: aquí)?',text,re.I):continue
        target=descubrir.public_url(anchor['href'],url)
        if not target or target==url or len(target)>500:continue
        parts=urlsplit(target)
        if parts.fragment and not soup.find(id=parts.fragment):continue
        if re.search(r'(?:token|auth|password|email|session)=',parts.query,re.I):continue
        choices[target]=str(anchor)
    if len(choices)==1:return next(iter(choices.items()))


def signup(c,ident,url,item,anchor):
    from student import proof
    if anchor and (item.get('registration') or {}).get('url')==anchor[0]:
        proof(c,'event',ident,(url,anchor[1],'a[href]'),'registration.url',anchor[0],anchor[1])


def cancel_uid(c,org,feed,uid,raw,*,source=None):
    """Una baja solo afecta al UID comprobado previamente en el mismo calendario."""
    from student import change,hold
    if not uid:return
    row=c.execute("""SELECT e.* FROM session_keys k JOIN events e ON e.id=k.event_id
                     WHERE k.organization=? AND k.feed=? AND k.uid=?""",(org,feed,uid)).fetchone()
    if not row:
        hold(c,'event',feed,'unknown_cancelled_uid',dict(uid=uid))
    elif row['status']=='active':
        change(c,org,row['source_url'],dict(name=row['name'],startDate=row['start_at'] or row['start']),
               'EventCancelled',(source or feed,raw,'VEVENT '+uid+' STATUS:CANCELLED'))


def due(c,config,stamp):
    """Sondeo entre barridos. No volver a visitar todas las escuelas cada media hora."""
    from datetime import datetime,timedelta
    for group in ('events','watch'):
        for src in config[group]:
            if group=='events':
                row=c.execute("SELECT due,status FROM events WHERE id=?",(src['id'],)).fetchone()
                if row and (row[1]!='active' or datetime.fromisoformat(row[0])>stamp):continue
            elif src['adapter'] not in ('school_calendar','mlh','student_calendar','first','cansat','stem4girls'):continue
            check=c.execute('SELECT last_attempt,failures FROM monitored WHERE url=?',(src['url'],)).fetchone()
            if check:
                wait=min(360,30*2**min(4,check[1]-1)) if check[1] else (180 if group=='watch' else 25)
                if datetime.fromisoformat(check[0])+timedelta(minutes=wait)>stamp:continue
            yield group,src


def monitored_sources(c,config):
    """Conservar el historial. No alertar por índices que ya no están configurados."""
    configured={row['url'] for row in config.get('watch',()) if row.get('adapter')=='symposium'}
    for row in c.execute('SELECT * FROM monitored ORDER BY url'):
        current=row['kind']!='symposium' or 'watch' not in config or row['url'] in configured
        yield dict(row,vigente=current)


def metrics(c,config):
    from collections import Counter
    manual={e['id'] for e in config['events']}
    rows=list(c.execute("""SELECT e.id,e.source_url,e.registration_url,e.municipality_id,m.region,
         e.verified_at, e.start, json_extract(e.payload,'$.place') site,e.category
         FROM events e LEFT JOIN municipalities m ON m.id=e.municipality_id WHERE e.status='active'"""))
    origins=Counter(estilos.host(row[1]).removeprefix('www.') for row in rows if row[0] not in manual)
    auto=[row for row in rows if row[0] not in manual]
    errors=Counter((r['error'] or 'desconocido').partition(' · ')[0] for r in monitored_sources(c,config)
                   if r['vigente'] and r['failures'])
    return dict(errores_por_motivo=dict(errors.most_common()),
                canales_en_espera=c.execute("""SELECT count(*) FROM organization_channels
                    WHERE enabled AND failures>0 AND datetime(next_check_at)>datetime('now')""").fetchone()[0],
                automaticos_por_dominio=dict(origins.most_common()),
                urls_distintas_automaticas=len({r[1] for r in auto}),
                automaticos_por_categoria=dict(Counter(r[8] for r in auto).most_common()),
                dominios_automaticos=len(origins),
                municipios=len({row[3] for row in rows if row[3]}),
                territorios=sorted({row[4] for row in rows if row[4]}),
                con_inscripcion=sum(bool(row[2]) for row in rows),
                con_sede_o_direccion=sum(bool(set(json.loads(row[7] or '{}')) & {'address','venue'}) for row in rows),
                con_fecha=sum(bool(row[6]) for row in rows),
                sin_verificar_72h=[r[0] for r in c.execute("""SELECT id FROM events WHERE status='active'
                    AND datetime(verified_at)<datetime('now','-72 hours') ORDER BY id""")],
                fuentes_con_error=sum(errors.values()),
                detalles_intentados=c.execute('SELECT count(*) FROM detail_visits').fetchone()[0])


def verify_documents(c):
    """Verificar el archivo de evidencias activas antes de cambiar la versión pública."""
    from hashlib import sha256
    query="""SELECT DISTINCT e.document_sha256 FROM evidence e
        WHERE EXISTS(SELECT 1 FROM events a WHERE e.event_id=a.id AND a.status='active')
           OR EXISTS(SELECT 1 FROM organizations o WHERE e.organization_id=o.id AND o.status='active')
           OR EXISTS(SELECT 1 FROM startups s WHERE e.startup_id=s.id AND s.status='active')"""
    for digest,body in c.execute('SELECT x.document_sha256,d.body FROM ('+query+
                                 ') x LEFT JOIN documents d ON d.digest=x.document_sha256'):
        if not body or sha256(body.encode()).hexdigest()!=digest:
            raise ValueError('Falta o está dañada una fuente de evidencia')
    if c.execute("""SELECT 1 FROM evidence e JOIN documents d ON e.document_sha256=d.digest
            WHERE e.method='literal' AND instr(d.body,e.quote)=0 LIMIT 1""").fetchone():
        raise ValueError('Cita ausente en la fuente de evidencia')


def audit_records(records):
    """Bloquear duplicados de la misma sesión, sin confundir horarios ni sedes."""
    seen=set()
    for row in records['events']:
        slot=(estilos.norm(row['name']),row['city'],row.get('startAt') or row['start'],
              estilos.norm((row.get('place') or {}).get('venue','')),row['url'])
        if slot in seen:
            raise ValueError('Sesión repetida en la agenda · '+row['name'])
        seen.add(slot)


def registration_dates(text):
    """Las fechas de alta llevan etiqueta explícita. Si hay dos plazos distintos se revisan."""
    import descubrir,re
    date=r'(?:\d{1,2}(?:/\d{1,2}/20\d\d| de [a-z]+ de 20\d\d)|20\d\d-\d\d-\d\d)\b'
    label=r'\b(?:inscripci[oó]n|inscripciones|registro)\b'
    patterns=[
        label+r'\s*:?\s*del \d{1,2} al '+date,
        label+r'\s*:?\s*(?:del?|desde el) '+date+r' (?:al|hasta el) '+date,
        r'(?:(?:apertura|inicio|cierre|fin|fecha l[ií]mite) de (?:las? )?'+label+
        r'|'+label+r' (?:desde|hasta))\s*:?\s*(?:el )?'+date]
    evidence={}
    ignored=[]
    for pattern in patterns:
        for m in re.finditer(pattern,text,re.I):
            if any(start<=m.start()<end for start,end in ignored):continue
            ignored.append(m.span())
            for key,day in descubrir.registration_text(m[0],'').items():
                if key in ('opens','closes'):evidence.setdefault(key,{})[day]=m[0]
    fields={k:next(iter(d.items())) for k,d in evidence.items() if len(d)==1}
    if 'opens' in fields and 'closes' in fields and fields['opens'][0]>fields['closes'][0]:fields={}
    return fields,ignored
