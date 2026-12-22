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
    c.execute("""CREATE TABLE IF NOT EXISTS calendar_instances(
        organization TEXT, feed TEXT, series TEXT, uid TEXT,
        PRIMARY KEY(organization,feed,series,uid),
        FOREIGN KEY(organization,feed,uid) REFERENCES session_keys(organization,feed,uid))""")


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
            last=previous.get((link['id'],link['url']),0)
            return not bool(link.get('_upcoming')),last,priority,link.get('_upcoming','')
        chosen.extend(link for _,link in sorted(group.values(),key=order)[:limit])
    c.executemany("INSERT OR REPLACE INTO detail_visits VALUES(?,?,?,?)",
                  [(link['id'],link['url'],turn,now()) for link in chosen])
    return chosen


def same_url(a,b):
    from convocatorias import identity
    return identity(a)==identity(b)


def single_listing(url):
    from convocatorias import identity
    host,path,_=identity(url)
    return (host=='luma.com' and bool(path) and not path.startswith('/calendar')
            or host=='eventbrite.com' and path.startswith('/e/'))


def equivalent(a,b):
    if not a.get('start') or a.get('start')!=b.get('start'):return False
    if a.get('city')!=b.get('city') or estilos.norm(a['name'])!=estilos.norm(b['name']):return False
    if not a.get('city') and a.get('region')!=b.get('region'):return False
    x,y=a.get('startAt'),b.get('startAt')
    if bool(x)!=bool(y) and same_url(a['url'],b['url']):return False
    if x and y and x!=y:
        from zoneinfo import ZoneInfo
        import geografia
        def instant(row,stamp):
            value=datetime.fromisoformat(stamp)
            if value.tzinfo is None:
                coords=geografia.coords(row['city'],{}) if row.get('city') else None
                islands=row.get('region')=='Canarias' or (coords and coords[1]<30)
                value=value.replace(tzinfo=ZoneInfo('Atlantic/Canary' if islands else 'Europe/Madrid'))
            return value.astimezone(timezone.utc)
        try:
            if instant(a,x)!=instant(b,y):return False
        except (ValueError,TypeError):return False
    for field in ('address','venue'):
        labels=[estilos.norm((row.get('place') or {}).get(field) or '') for row in (a,b)]
        if all(labels):return labels[0]==labels[1]
    return True


def duplicate(c,item,exclude=None):
    from student import hold
    if not item.get('start'):return False
    for row in c.execute("""SELECT id,payload FROM events WHERE start=? AND status IN ('active','quarantine','archived')""",(item['start'],)):
        if row['id']!=exclude and equivalent(item,json.loads(row['payload'])):
            hold(c,'event',item['url'],'possible_duplicate',dict(existing=row['id'],candidate=item))
            return True
    return False


def review_status(c,url,text,*,name=None,ident=None,reason='status_review',source=None):
    """Retirar solo las fichas afectadas y guardar el aviso original, sin asumir la nueva fecha."""
    from student import hold,now,proof
    matches=[]
    for row in c.execute("SELECT id,name,source_url FROM events WHERE status='active'").fetchall():
        if not same_url(row['source_url'],url) or (ident and row['id']!=ident):continue
        if name and estilos.norm(row['name'])!=estilos.norm(name):continue
        matches.append(row['id'])
    if matches:
        for eid in matches:
            c.execute("""UPDATE events SET status='quarantine',status_reason=?,checked=?,updated_at=?
                         WHERE id=? AND status='active'""",(reason,now(),now(),eid))
            c.execute('DELETE FROM activity WHERE event_id=?',(eid,))
            if text:
                proof_id=proof(c,'event',eid,(source or url,text,None),'review',reason,text)
                c.execute("""INSERT OR IGNORE INTO revision_evidence SELECT id,? FROM revisions
                    WHERE event_id=? ORDER BY id DESC LIMIT 1""",(proof_id,eid))
    hold(c,'event',source or url,reason,dict(ids=matches,name=name))


def session(c,org,item,doc,fields,*,uid=None,single=False,previous=None,feed_key=None,series=None):
    """Un UID o una ficha individual identifica una convocatoria aunque cambie la fecha.
    En listados compartidos la fecha sigue distinguiendo sesiones y sedes.
    """
    from student import key,save_event,hold
    target,start=item['url'],item['start']
    feed=feed_key or doc[0]
    name=estilos.norm(item['name'])
    mapping=(org,feed,str(uid))
    old=c.execute('SELECT event_id FROM session_keys WHERE organization=? AND feed=? AND uid=?',mapping).fetchone() if uid else None
    retired=None
    if old:
        prior=c.execute("SELECT id,status,state,start,end FROM events WHERE id=?",old).fetchone()
        if prior['status']=='archived':
            # Una landing anual reutiliza @id. No reabrir una edición cancelada ni
            # interpretar una corrección tardía de cualquier UID como una nueva alta.
            if (prior['state']=='past' and single and not series and prior['start']
                    and start and start[:4]>prior['start'][:4] and start>(prior['end'] or prior['start'])):
                retired=old[0]
                old=None
            else:
                hold(c,'event',target,'archived_uid',dict(id=old[0],candidate=item))
                return
    rows=[r for r in c.execute("""SELECT id,name,start,payload,organization_id,state,status,source_url FROM events
                      WHERE status IN ('active','quarantine')""") if same_url(r['source_url'],target)]
    if not old and single_listing(target) and any(r['start']==start and estilos.norm(r['name'])!=name for r in rows):
        hold(c,'event',target,'conflicting_platform_title',item)
        return
    if rows:item['url']=rows[0]['source_url']
    # Un directorio puede haber encontrado antes la misma edición que su club.
    prior=[r for r in rows if r['status']=='active' and not r['organization_id'] and r['start']==start
           and estilos.norm(r['name'])==name and json.loads(r['payload']).get('city')==item.get('city')]
    from student import reviewed
    if any(reviewed(c,'event',r['id']) for r in prior):return
    if len(prior)==1 and len(rows)==1 and org and not old:
        row=prior[0]
        if json.loads(row['payload']).get('end')==item.get('end'):
            old=(row['id'],)
    same=[r for r in rows if r['organization_id']==org and estilos.norm(r['name'])==name]
    if any(r['status']=='quarantine' and (r['start']==start or single or r['start']==previous) for r in same):
        hold(c,'event',target,'pending_session_review',item)
        return
    exact=[r for r in same if r['start']==start]
    ident=old[0] if old else None
    when=item.get('startAt')
    if (single and not uid and not same and len(rows)==1 and rows[0]['organization_id']==org
            and rows[0]['start']==start and same_url(feed,target)):
        candidate=rows[0]
        if (candidate['status']!='active' or
                not equivalent(dict(item,name=candidate['name']),json.loads(candidate['payload']))):
            return hold(c,'event',target,'ambiguous_session',item)
        ident=candidate['id']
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
    if retired:
        c.execute('UPDATE session_keys SET event_id=? WHERE organization=? AND feed=? AND uid=? AND event_id=?',
                  (ident,*mapping,retired))
    if uid:
        c.execute('INSERT OR IGNORE INTO session_keys VALUES(?,?,?,?)',(*mapping,ident))
        if series and series!=uid:
            c.execute('INSERT OR IGNORE INTO calendar_instances VALUES(?,?,?,?)',(org,feed,series,uid))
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
    from student import proof,supplement
    if anchor and (item.get('registration') or {}).get('url')==anchor[0]:
        supplement(c,'event',ident,(url,anchor[1],'a[href]'),'registration.url',anchor[0],anchor[1])


def review_calendar_uid(c,src,uid,reason):
    """Una discrepancia en un UID no afecta a las demás sesiones del calendario."""
    row=c.execute("""SELECT e.id,e.source_url FROM session_keys k JOIN events e ON e.id=k.event_id
          WHERE k.organization=? AND k.feed=? AND k.uid=? AND e.status='active'
          AND e.organization_id=k.organization""",(src['organization_id'],src['url'],uid)).fetchone()
    if row:
        review_status(c,row[1],src['_raw'],ident=row[0],source=src.get('_source') or src['url'],reason=reason)


def check_calendar_index(c,src):
    """El catálogo del club puede rotar. Una ausencia solo pide revisión."""
    from student import hold
    rows=c.execute("""SELECT e.id,coalesce(r.series,k.uid) FROM session_keys k
        LEFT JOIN calendar_instances r USING(organization,feed,uid)
        JOIN events e ON e.id=k.event_id WHERE k.organization=? AND k.feed=? AND e.status='active'""",
        (src['organization_id'],src['url']))
    for ident,uid in rows:
        if uid not in src['_calendar_uids']:
            hold(c,'event',src['url'],'missing_uid',dict(id=ident))
        else:
            c.execute("""DELETE FROM review_queue WHERE kind='event' AND source=? AND reason='missing_uid'
                AND json_extract(draft,'$.id')=?""",(src['url'],ident))


def exclude_instance(c,org,feed,series,uid,raw,source):
    from student import change
    row=c.execute("""SELECT e.* FROM calendar_instances r JOIN session_keys k USING(organization,feed,uid)
        JOIN events e ON e.id=k.event_id WHERE r.organization=? AND r.feed=? AND r.series=? AND r.uid=?
        AND e.status='active' AND e.organization_id=?""",(org,feed,series,uid,org)).fetchone()
    if row:
        change(c,org,row['source_url'],dict(name=row['name']),'EventCancelled',
               (source or feed,raw,'VEVENT '+series+' EXDATE '+uid),event_id=row['id'])


def cancel_uid(c,org,feed,uid,raw,*,source=None):
    """Un UID maestro cancela sus instancias comprobadas, sin comparar prefijos de texto."""
    from student import change,hold
    if not uid:return
    rows=c.execute("""SELECT DISTINCT e.* FROM session_keys k JOIN events e ON e.id=k.event_id
         WHERE k.feed=? AND (? IS NULL OR k.organization=?) AND
          (k.uid=? OR EXISTS (SELECT 1 FROM calendar_instances r WHERE r.organization=k.organization
           AND r.feed=k.feed AND r.uid=k.uid AND r.series=?))""",(feed,org,org,uid,uid)).fetchall()
    if not rows and org is None:return
    if not rows or len({r['organization_id'] for r in rows})!=1:
        return hold(c,'event',feed,'unknown_cancelled_uid',dict(uid=uid))
    for row in rows:
        if row['status']=='active':
            change(c,row['organization_id'],row['source_url'],dict(name=row['name']),
                   'EventCancelled',(source or feed,raw,'VEVENT '+uid+' STATUS:CANCELLED'),event_id=row['id'])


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
        if row['kind']=='gdg-index':
            from descubrir import today
            d=today()
            current=any(f'sitemap-events-{d.year+(d.month-1+i)//12}-{(d.month-1+i)%12+1:02}.xml' in row['url'] for i in range(3))
        if row['kind'] in ('detail','symposium_detail','convocatoria','recheck','regional','team-profile'):
            current=bool(c.execute("SELECT datetime(?)>=datetime('now','-7 days')",(row['last_attempt'],)).fetchone()[0])
        yield dict(row,vigente=current)


def coverage(c,config):
    """Separar los canales que podemos rastrear de las altas acreditadas y sus fuentes."""
    from collections import Counter,defaultdict
    import geografia
    unknown='Sin territorio acreditado'
    channels=defaultdict(Counter)
    activity=defaultdict(Counter)
    owners=defaultdict(set)
    sources={r['url']:r for r in monitored_sources(c,config) if r['vigente']}
    from convocatorias import identity
    groups=set()
    seen=set()
    # Actividad acreditada por cada URL, incluida la fuente que remite a una ficha secundaria.
    credited=set()
    recent_activity=set()
    for kind in ('event','organization','startup'):
        for (u,) in c.execute(f"""SELECT source_url FROM {kind}s WHERE status='active'
             UNION SELECT s.url FROM source_records r JOIN sources s ON r.source_id=s.source_id
                JOIN {kind}s t ON t.id=r.{kind}_id WHERE t.status='active' AND r.missing_since IS NULL
             UNION SELECT v.source_url FROM evidence v JOIN {kind}s t ON t.id=v.{kind}_id WHERE t.status='active'"""):
            credited.add(identity(u))
    for org,url,origin in c.execute("""SELECT e.organization_id,e.source_url,s.url FROM events e
           JOIN organizations o ON o.id=e.organization_id AND o.status='active'
           LEFT JOIN source_records r ON r.event_id=e.id AND r.missing_since IS NULL
           LEFT JOIN sources s ON r.source_id=s.source_id
           WHERE e.status='active' AND date(e.start)>=date('now','-18 months')"""):
        for u in (url,origin):
            if u:recent_activity.add((org,identity(u)))
    monitors={identity(u):r for u,r in sources.items()}
    def channel(region,kind,url,consulted,failed,group=None):
        key=region or unknown,kind
        uid=identity(url)
        if uid in seen:return
        seen.add(uid)
        owners[uid].add(key[0])
        watch=monitors.get(uid)
        if watch:
            consulted=True
            failed=failed or bool(watch['failures'])
        b=channels[key]
        b['encontrados']+=1
        b['consultados']+=int(consulted)
        b['con_error']+=int(failed)
        b['sin_actividad_acreditada']+=int((group['oid'],uid) not in recent_activity if group is not None else uid not in credited)
        if group is not None and (key,group['oid']) not in groups:
            b['organizaciones']+=1
            groups.add((key,group['oid']))
    for ch in c.execute("""SELECT ch.*,o.id oid,m.region
         FROM organization_channels ch JOIN organizations o ON o.id=ch.organization_id
         LEFT JOIN municipalities m ON m.id=o.municipality_id WHERE ch.enabled AND ch.verified_at IS NOT NULL
         AND (o.status='active' OR o.status_reason='no_activity') AND ch.kind NOT IN ('github','instagram')"""):
        channel(ch['region'],ch['kind'],ch['url'],bool(ch['url'] in sources or ch['failures'] or ch['last_ok']),ch['failures']>0,ch)
    for section in ('events','startups','directories','watch'):
        for index in config.get(section,()):
            if not index.get('url'):continue
            u=index['url']
            row=c.execute('SELECT region FROM municipalities WHERE id=?',(geografia.municipality_id(index.get('city') or ''),)).fetchone()
            channel(row[0] if row else index.get('coverageRegion'),section+'/'+index.get('adapter','web'),u,u in sources,bool(u in sources and sources[u]['failures']))
    def region_of(url):
        regions=owners[identity(url)]
        return next(iter(regions)) if len(regions)==1 else unknown
    def origin(url):
        from urllib.parse import urlsplit
        return (urlsplit(url).hostname or 'sin dominio').removeprefix('www.')
    for table in ('organizations','events','startups'):
        join='LEFT JOIN municipalities m ON m.id=t.municipality_id' if table!='startups' else ''
        region='m.region'
        if table=='events':region="coalesce(m.region,json_extract(t.payload,'$.region'))"
        if table=='startups':
            region="""coalesce((SELECT m.region FROM events e JOIN municipalities m ON m.id=e.municipality_id
                         WHERE e.id=t.origin_event_id),
                  (SELECT min(m.region) FROM organizations o JOIN municipalities m ON m.id=o.municipality_id
                    WHERE o.university_id=t.university_id AND o.status='active' HAVING count(DISTINCT m.region)=1))"""
        for r in c.execute(f"""SELECT t.source_url,{region},t.status,t.status_reason,
             CAST(julianday('now')-julianday(t.verified_at) AS INTEGER) FROM {table} t {join}
             WHERE t.status IN ('active','quarantine')"""):
            area=r[1] or region_of(r[0])
            group=activity[area,origin(r[0]),table]
            if r[2]=='active':
                group['altas_unicas']+=1
                if r[4] is not None:
                    group['verificadas']+=1
                    group['max_dias_desde_verificacion']=max(group['max_dias_desde_verificacion'],r[4])
            else:
                group['cuarentena']+=1
                if r[3] in ('changed_session','status_review','rescheduled_outside_index','eligibility_changed',
                            'missing_eligibility','modality_changed'):group['conflictos']+=1
    for url,kind,reason in c.execute("SELECT source,kind,reason FROM review_queue WHERE kind IN ('event','organization','startup')"):
        group=activity[region_of(url),origin(url),kind+'s']
        group['candidatos_en_revision']+=1
        if reason in ('possible_duplicate','conflicting_platform_title','time_disagreement','ambiguous_session',
                      'approved_change','program_change','founder_change','organizer_mismatch'):
            group['conflictos']+=1
    return ([dict(territorio=a,origen=b,**v) for (a,b),v in sorted(channels.items())],
            [dict(territorio=a,origen=b,entidad=t,**v) for (a,b,t),v in sorted(activity.items())])


def metrics(c,config):
    import charlas
    from collections import Counter
    manual={e['id'] for e in config['events']}
    rows=list(c.execute("""SELECT e.id,e.source_url,e.registration_url,e.municipality_id,m.region,
         e.verified_at, e.start, json_extract(e.payload,'$.place') site,e.category
         FROM events e LEFT JOIN municipalities m ON m.id=e.municipality_id WHERE e.status='active'"""))
    origins=Counter(estilos.host(row[1]).removeprefix('www.') for row in rows if row[0] not in manual)
    auto=[row for row in rows if row[0] not in manual]
    errors=Counter((r['error'] or 'desconocido').partition(' · ')[0] for r in monitored_sources(c,config)
                   if r['vigente'] and r['failures'])
    territories,entities=coverage(c,config)
    ages={t:dict(c.execute(f"""SELECT count(*) AS activos, min(verified_at) AS verificacion_mas_antigua,
          max(verified_at) AS verificacion_mas_reciente FROM {t} WHERE status='active'""").fetchone())
          for t in ('events','organizations','startups')}
    calendars=Counter()
    for row in c.execute('''SELECT s.counts FROM calendar_stats s JOIN organization_channels ch ON s.channel=ch.id
                             JOIN organizations o ON ch.organization_id=o.id WHERE ch.enabled AND o.status='active' '''):
        calendars.update(json.loads(row[0]))
    return dict(charlas=charlas.metrics(c),ultima_lectura_calendarios=dict(calendars),canales_por_territorio=territories,entidades_por_territorio=entities,verificaciones=ages,errores_por_motivo=dict(errors.most_common()),
                canales_en_espera=c.execute("""SELECT count(*) FROM organization_channels
                    WHERE enabled AND failures>0 AND kind NOT IN ('instagram','github') AND datetime(next_check_at)>datetime('now')""").fetchone()[0],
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
    if c.execute("""SELECT 1 FROM evidence e WHERE e.method='literal'
            AND NOT EXISTS(SELECT 1 FROM quote_spans q WHERE q.evidence_id=e.id) LIMIT 1""").fetchone():
        raise ValueError('Falta posición de cita')
    if c.execute("""SELECT 1 FROM quote_spans q JOIN evidence e ON e.id=q.evidence_id
        JOIN documents d ON e.document_sha256=d.digest WHERE q.start<0 OR q.stop<=q.start OR
        substr(d.body,q.start+1,q.stop-q.start)!=e.quote LIMIT 1""").fetchone():
        raise ValueError('Posición incorrecta de cita')


def audit_records(records):
    """Bloquear duplicados de la misma sesión, sin confundir horarios ni sedes."""
    seen=set()
    days={}
    for row in records['events']:
        day=days.setdefault(row.get('start'),[])
        if any(equivalent(row,v) for v in day):raise ValueError('Sesión repetida en la agenda · '+row['name'])
        day.append(row)
        from convocatorias import identity
        if single_listing(row['url']):
            slot=(identity(row['url']),row['start'])
        else:slot=(estilos.norm(row['name']),row['city'],row.get('startAt') or row['start'],
              estilos.norm((row.get('place') or {}).get('venue') or ''),
              estilos.norm((row.get('place') or {}).get('address') or ''),identity(row['url']))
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


def revisit(c,started,limit=24):
    """Una ficha pública sigue siendo revisable al salir de su índice. No inferir bajas por ausencia."""
    from student import each
    rows=c.execute("""SELECT DISTINCT e.source_url, m.last_attempt FROM events e
        LEFT JOIN monitored m ON m.url=e.source_url||'#osix-recheck'
        WHERE e.status='active' AND (m.last_attempt IS NULL OR datetime(m.last_attempt)<datetime(?))
          AND NOT EXISTS(SELECT 1 FROM approved_sources a WHERE a.kind='event' AND a.entity_id=e.id)
          AND NOT EXISTS(SELECT 1 FROM source_records s WHERE s.event_id=e.id AND datetime(s.last_seen_at)>=datetime(?))
        ORDER BY m.last_attempt, e.source_url LIMIT ?""",(started,started,limit))
    each(c,[dict(url=r[0],adapter='recheck') for r in rows],check_status)


def check_status(c,src,doc):
    from student import change,hold
    import descubrir,panorama
    url,text,soup=doc
    if not same_url(url,src['url']):raise ValueError('Cambio de ficha')
    if estilos.host(url)=='gdg.community.dev' and '/events/details/' in url:
        node=soup.find('script',id='__NEXT_DATA__')
        try:bevy=json.loads(node.string)['props']['pageProps']['eventData'] if node else {}
        except (ValueError,TypeError,KeyError):bevy={}
        if isinstance(bevy,dict) and str(bevy.get('url')).rstrip('/')==url.rstrip('/'):
            state={'Canceled':'EventCancelled','Cancelled':'EventCancelled','Postponed':'EventPostponed'}.get(bevy.get('status'))
            if state:
                return change(c,None,url,dict(name=bevy.get('title'),startDate=bevy.get('start_date_iso')),
                              state,(url,str(node.string),'__NEXT_DATA__.props.pageProps.eventData.status'))
            if bevy.get('status')=='Published':
                from student import structured,organizer_matches,key
                import charlas
                remote=charlas.virtual_session(soup,url,bevy)
                event=remote[0] if remote else descubrir.gdg_event(str(soup),url)
                if event:
                    for current in c.execute("""SELECT ch.id,ch.organization_id,o.name,e.id eid,e.source_url
                            FROM events e JOIN organizations o ON o.id=e.organization_id
                            JOIN organization_channels ch ON ch.organization_id=o.id
                            WHERE e.status='active' AND ch.enabled AND ch.verified_at IS NOT NULL""").fetchall():
                        candidate=dict(current,url=url)
                        if (same_url(url,current['source_url']) and key(current['organization_id'],event['sourceId'])==current['eid']
                                and organizer_matches(c,candidate,event)):
                            return structured(c,candidate,doc)
    records=list(panorama.with_source(str(soup)))
    if not records:
        # Una nota en un pie o en una FAQ puede referirse a otra edición.
        import re
        from student import plain
        for heading in soup.select('h1,h2'):
            label=plain(heading)
            match=re.fullmatch(r'(.+?)\s*[-:·–—]\s*(cancelad[oa]|cancelled|aplazad[oa]|postponed)[.!]?',label,re.I)
            if not match or label not in text:continue
            state='EventCancelled' if match[2].lower().startswith('cancel') else 'EventPostponed'
            change(c,None,url,dict(name=match[1],_status_quote=label),state,(url,text,None))
        return
    from collections import Counter
    counts=Counter(estilos.norm(r['name']) for r,_ in records if isinstance(r.get('name'),str)
                   and (not r.get('url') or same_url(r['url'],url)))
    for row,raw in records:
        if not isinstance(row.get('name'),str):continue
        multiple=counts[estilos.norm(row['name'])]>1
        if row.get('url') and not same_url(row['url'],url):continue
        if estilos.host(url)=='gdg.community.dev':
            titles=[r[0] for r in c.execute("SELECT name,source_url FROM events WHERE status='active'")
                    if same_url(r[1],url) and estilos.norm(r[0].partition(' · ')[2])==estilos.norm(row['name'])]
            if len(titles)==1:row=dict(row,name=titles[0])
        status=str(row.get('eventStatus') or '').split('/')[-1]
        if status in ('EventCancelled','EventPostponed'):
            change(c,None,url,row,status,(url,raw,'Event.eventStatus'))
        elif status=='EventRescheduled':
            from student import local_date
            previous=local_date(row,'previousStartDate')
            affected=[r[0] for r in c.execute("SELECT id,name,start,source_url FROM events WHERE status='active'")
                      if same_url(r[3],url) and estilos.norm(r[1])==estilos.norm(row['name'])
                      and (not previous or previous==r[2])]
            if len(affected)==1 and (previous or not multiple):
                review_status(c,url,raw,ident=affected[0],reason='rescheduled_outside_index')
            elif affected:hold(c,'event',url,'ambiguous_reschedule',row)
        elif status in ('','EventScheduled'):
            from student import now,supplement
            from convocatorias import local_stamp
            import geografia
            try:
                day=local_stamp(row.get('startDate'),row)
                last=local_stamp(row.get('endDate'),row)
            except (TypeError,ValueError,OverflowError):
                hold(c,'event',url,'date_review',row)
                continue
            city=geografia.event_place(row)[0]
            if not day:continue
            named=[r for r in c.execute("""SELECT id,name,payload,start,end,source_url FROM events
                WHERE status='active' AND state IN ('confirmed','postponed')""")
                if same_url(r['source_url'],url) and estilos.norm(r['name'])==estilos.norm(row['name'])]
            matches=[r for r in named if r['start']==day and (not last or not r['end'] or r['end']==last)
                     and (not city or json.loads(r['payload']).get('city')==city)]
            # Una ficha que reaparece tras aplazarse exige confirmar también su ámbito y lugar.
            if not matches and named and (multiple or len(named)>1):
                # La fecha ajena puede ser otra sesión en la misma URL.
                if not multiple:hold(c,'event',url,'ambiguous_reschedule',row)
                continue
            if len(named)==1 and named[0]['start'] is None:
                review_status(c,url,raw,ident=named[0]['id'],reason='rescheduled_outside_index')
                continue
            if not matches and named:
                review_status(c,url,raw,name=row['name'],reason='rescheduled_outside_index')
                continue
            if len(matches)==1:
                from student import record_source
                ident=matches[0]['id']
                item=json.loads(matches[0]['payload'])
                if item.get('modality')=='online':
                    if 'OnlineEventAttendanceMode' not in str(row.get('eventAttendanceMode')):continue
                elif not city:continue
                if matches[0]['end'] and not last:continue
                if not matches[0]['end'] and last:
                    if last<day or (datetime.fromisoformat(last)-datetime.fromisoformat(day)).days>30:
                        hold(c,'event',url,'date_review',row)
                        continue
                    # Solo se completa el fin comprobado, sin renovar el resto de datos.
                    item.pop('endUnknown',None)
                    item['end']=last
                    supplement(c,'event',ident,(url,raw,'Event.endDate'),'end',last,raw)
                    c.execute("""UPDATE events SET end=?,payload=?,updated_at=? WHERE id=? AND status='active' AND end IS NULL""",
                              (last,json.dumps(item,ensure_ascii=False,sort_keys=True),now(),ident))
                # Revalidación limitada a lo que la ficha confirma. No renovar la elegibilidad global.
                supplement(c,'event',ident,(url,raw,'Event.startDate'),'start',day,raw)
                c.execute('UPDATE events SET checked=? WHERE id=?',(now(),ident))
                record_source(c,ident,url,url)
                # Revalidar la sesión entera solo si la fuente sigue acreditando el alcance original.
                from hashlib import sha256
                if c.execute('''SELECT 1 FROM evidence v WHERE v.event_id=? AND v.field_path='eligibility'
                        AND v.source_url=? AND v.document_sha256=?''',(ident,url,sha256(raw.encode()).hexdigest())).fetchone():
                    c.execute('UPDATE events SET verified_at=? WHERE id=?',(now(),ident))


def reconcile_series(c,org,listing,records,observed):
    """Una fecha que desaparece de una lista y se sustituye por otra no debe duplicar la serie."""
    from student import hold
    if len(records)<2 or not observed:return
    rows=list(c.execute("""SELECT DISTINCT e.id,e.name,e.source_url,e.start FROM events e
        JOIN source_records sr ON sr.event_id=e.id JOIN sources s ON sr.source_id=s.source_id
        WHERE e.organization_id=? AND e.status='active' AND e.state='confirmed'
              AND s.url=? AND sr.missing_since IS NULL""",(org,listing)))
    current=[r for r in rows if r['id'] in observed]
    for old in rows:
        if old['id'] in observed:continue
        family=[r for r in current if same_url(r['source_url'],old['source_url'])
                and estilos.norm(r['name'])==estilos.norm(old['name'])]
        if not family:continue
        if not all(observed.values()):
            hold(c,'event',listing,'listing_incomplete',dict(id=old['id']))
            continue
        if any(r['start']==old['start'] for r in family):continue
        text='\n'.join(raw for _,raw in records)
        review_status(c,old['source_url'],text,ident=old['id'],reason='missing_occurrence',source=listing)
