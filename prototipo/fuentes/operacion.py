"""Estado privado del rastreo estudiantil. Las observaciones viven solo una pasada."""
from datetime import datetime,timedelta
import json
import student

STALE_DAYS=30
DROUGHT='30 días sin descubrir eventos'
# Con decenas de webs ajenas siempre falla alguna. Sus fallos se siguen en «monitored».
FAILED_SHARE=.2


def setup(c):
    # Tablas auxiliares de v2 creadas por student.setup, también en bases ya instaladas.
    c.execute('SAVEPOINT operation_schema')
    try:
        pk=[r[1] for r in c.execute('PRAGMA table_info(monitored)') if r[5]]
        if pk==['url']:c.execute('ALTER TABLE monitored RENAME TO monitored_v1')
        c.execute('''CREATE TABLE IF NOT EXISTS monitored(url TEXT NOT NULL,kind TEXT NOT NULL,
            last_attempt TEXT,last_ok TEXT,error TEXT,failures INTEGER DEFAULT 0,PRIMARY KEY(url,kind))''')
        if pk==['url']:
            c.execute("""INSERT INTO monitored SELECT url,coalesce(kind,''),last_attempt,last_ok,error,failures
                         FROM monitored_v1""")
            c.execute('DROP TABLE monitored_v1')
        c.execute('CREATE TABLE IF NOT EXISTS operation(key TEXT PRIMARY KEY,data TEXT NOT NULL)')
        c.execute('''CREATE TABLE IF NOT EXISTS origins(collection TEXT,id TEXT,origin TEXT,
                     PRIMARY KEY(collection,id))''')
        c.execute('''CREATE TABLE IF NOT EXISTS directory_presence(
            organization_id TEXT PRIMARY KEY REFERENCES organizations,url TEXT NOT NULL,seen TEXT NOT NULL)''')
        c.execute('CREATE TEMP TABLE IF NOT EXISTS unresolved(url TEXT PRIMARY KEY,body TEXT)')
        c.execute('CREATE TEMP TABLE IF NOT EXISTS attempts(url,adapter,error)')
        c.execute('CREATE TEMP TABLE IF NOT EXISTS observations(collection,id,url,adapter)')
        # Incluye reverificaciones idénticas, sin contar lo que revierte el SAVEPOINT de la fuente.
        for table in student.TABLE.values():
            c.execute(f"""CREATE TEMP TRIGGER IF NOT EXISTS observed_{table} AFTER UPDATE OF verified_at ON {table}
                WHEN NEW.status='active' BEGIN
                INSERT INTO observations(collection,id) VALUES('{table}',NEW.id); END""")
    except Exception:
        c.execute('ROLLBACK TO operation_schema')
        raise
    finally:c.execute('RELEASE operation_schema')


def get(c,key):
    row=c.execute('SELECT data FROM operation WHERE key=?',(key,)).fetchone()
    return json.loads(row[0]) if row else {}


def store(c,key,value):
    c.execute('INSERT OR REPLACE INTO operation VALUES(?,?)',(key,json.dumps(value,ensure_ascii=False)))


def classify(c,config):
    import ediciones
    sources=[*config.get('events',[]),*ediciones.seeds(c)]
    manual={'organizations':{i.get('id') for i in config['directories']},
            'events':{i.get('id') for i in sources}|{ident for i in sources
                      for group in i.get('published',{}).values() for ident in group},
            'startups':{student.key('startup',i.get('name'),i.get('university')) for i in config['startups']}}
    known={i['series'] for i in sources if i.get('series')}
    known.difference_update(r[0] for r in c.execute("SELECT id FROM event_series WHERE origin='discovered'"))
    series={r[0] for r in c.execute('SELECT id,series_id FROM events') if r[1] in known}
    new={table:0 for table in manual}
    for table,ids in manual.items():
        for r in c.execute(f"""SELECT id FROM {table} WHERE verified_at IS NOT NULL AND NOT EXISTS
                (SELECT 1 FROM origins WHERE collection=? AND id={table}.id)""",(table,)).fetchall():
            origin='manual' if r[0] in ids else 'series' if table=='events' and r[0] in series else 'discovered'
            c.execute('INSERT INTO origins VALUES(?,?,?)',(table,r[0],origin))
            if origin=='discovered':new[table]+=1
    return new


def begin(c):
    c.execute('DELETE FROM unresolved')
    c.execute('DELETE FROM attempts')
    c.execute('DELETE FROM observations')


def suggestions(c):
    """Una fuente sin fecha puede haber quedado resuelta por otro adaptador."""
    import evidencia
    for url,text in c.execute("""SELECT url,body FROM unresolved u WHERE NOT EXISTS(
        SELECT 1 FROM observations o JOIN events e ON o.id=e.id AND o.collection='events'
        WHERE (e.source_url=u.url OR o.url=u.url) AND e.status='active' AND e.start IS NOT NULL)""").fetchall():
        result=evidencia.analyze(c,text,'event')
        if result:student.hold(c,'event',url,'model_review',result)
        c.commit()
    c.execute('DELETE FROM unresolved')


def result(c,errors):
    sources=[dict(r) for r in c.execute("""WITH reads AS (
        SELECT url,adapter,count(*) intentos,count(error) fallos FROM attempts GROUP BY url,adapter)
        SELECT reads.*,count(DISTINCT collection||':'||id) verificadas
        FROM reads LEFT JOIN observations USING(url,adapter) GROUP BY url,adapter ORDER BY url,adapter""")]
    # Probar si una web tiene feed o sitemap y recibir un 404 no es una incidencia.
    from canales import SPECULATIVE
    established=set(map(tuple,c.execute('''SELECT DISTINCT a.url,a.adapter FROM attempts a
        JOIN monitored m ON a.url=m.url AND a.adapter=m.kind WHERE m.last_ok IS NOT NULL''')))
    firm=[s for s in sources if s['adapter'] not in SPECULATIVE or (s['url'],s['adapter']) in established]
    failed=sum(bool(s['fallos']) for s in firm)
    return dict(completo=bool(firm) and not errors and failed<=len(firm)*FAILED_SHARE,fuentesFallidas=failed,
                gruposFallidos=errors,rendimiento=sources)


def stalled(c,run,stamp):
    """No confundir la rotación de URL o una caída HTTP con un extractor vacío."""
    history=get(c,'rendimientoPrevio')
    by_adapter={}
    for source in run.get('rendimiento',[]):
        by_adapter.setdefault(source['adapter'],[]).append(source)
    for adapter,sources in by_adapter.items():
        productive=[s['url'] for s in sources if s['verificadas']]
        if productive:
            history[adapter]=dict(urls=productive,vacios=0,ultimo=stamp.isoformat())
        elif adapter in history and run['completo'] and not any(s['fallos'] for s in sources):
            previous=history[adapter]
            if set(previous['urls']).intersection(s['url'] for s in sources):
                previous['vacios']+=1
                previous['ultimo']=stamp.isoformat()
    history={k:v for k,v in history.items()
             if timedelta()<=stamp-datetime.fromisoformat(v['ultimo'])<timedelta(days=30)}
    store(c,'rendimientoPrevio',history)
    return sorted(k for k,v in history.items() if v['vacios']>=3)


def record(c,stamp,run,new):
    # Una organización observada y verificada por el adaptador del directorio.
    # Nunca tomar el éxito HTTP de su propio canal como actividad.
    c.execute('''INSERT OR REPLACE INTO directory_presence SELECT id,url,? FROM observations
        WHERE collection='organizations' AND adapter IN ('directory','ieee','upm','gdg','ritsi','ceet','ceune','best','euroavia')
        AND url IS NOT NULL''',(stamp.isoformat(),))
    old=get(c,'rastreo')
    since=old.get('sinEventosDesde')
    if new['events'] or not since or datetime.fromisoformat(since)>stamp:since=stamp.isoformat()
    run.update(sinEventosDesde=since,adaptadoresVacios=stalled(c,run,stamp))
    if run['completo']:
        c.execute("INSERT OR REPLACE INTO jobs VALUES('student_full',?)",(stamp.isoformat(),))
        failures=0
        empty=0 if new['events'] else old.get('sinEventosNuevos',0)+1
    else:
        failures=old.get('incompletos',0)+1
        empty=old.get('sinEventosNuevos',0)
    # Una caída global de DNS no es un fallo persistente de cada web. No
    # dejar sus raíces sin consultar durante una semana al volver la red.
    if not run['completo'] and c.execute("SELECT count(*)=count(error) AND max(error='gaierror') FROM attempts").fetchone()[0]:
        deadline=(stamp+timedelta(hours=12)).isoformat()
        c.execute('''UPDATE organization_channels SET next_check_at=?
            WHERE next_check_at>? AND url IN (SELECT url FROM attempts WHERE error='gaierror')''',(deadline,deadline))
    # El temporizador añade hasta 60 s de dispersión. Evitar saltarse el tick
    # de las cuatro horas si el anterior arrancó unos segundos más tarde.
    normal=run.get('intervaloHoras',12)*60
    if 'intervaloHoras' in run:normal-=2
    minutes=min(normal,360,30*2**min(4,failures-1)) if failures else normal
    run.update(intento=stamp.isoformat(),proximo=(stamp+timedelta(minutes=minutes)).isoformat(),
               descubrimientos=new,incompletos=failures,sinEventosNuevos=empty)
    store(c,'rastreo',run)


def health(c,stamp,report):
    import revision
    run=get(c,'rastreo')
    report['rastreo']=run
    report['monitorizacion']=[dict(x) for x in c.execute('''SELECT kind,count(*) fuentes,
        sum(failures>0) conFallos,sum(last_ok IS NOT NULL) comprobadas
        FROM monitored GROUP BY kind ORDER BY kind''')]
    report['colas']=revision.sizes(c)
    report['origen']={}
    report['diasSinVerificar']=STALE_DAYS
    stale=report['sinVerificar']={}
    for table in student.TABLE.values():
        stale[table]=[r[0] for r in c.execute(f"""SELECT id FROM {table} WHERE status='active' AND status_reason IS NOT 'date_unconfirmed'
            AND julianday(verified_at)<=julianday(?) ORDER BY id""",((stamp-timedelta(days=STALE_DAYS)).isoformat(),))]
        report['origen'][table]=dict(manual=0,discovered=0)
        report['origen'][table].update(c.execute(f"""SELECT coalesce(origin,'unknown'),count(*) FROM {table}
            LEFT JOIN origins ON origins.id={table}.id AND collection=? WHERE status='active' AND status_reason IS NOT 'date_unconfirmed'
            GROUP BY 1""",(table,)))
    alerts=report.setdefault('alertas',[])
    # Una web caída se reintenta y se cierra sola. No es trabajo del revisor.
    waiting=c.execute(f"SELECT count(*) FROM ({revision.OPEN}) WHERE reason='channel_unavailable'").fetchone()[0]
    queue=sum(report['colas'].values())-waiting
    report['reintentosWeb']=waiting
    previous=get(c,'colaGrande').get('active',False)
    crowded=queue>=50 or previous and queue>25
    if crowded!=previous:store(c,'colaGrande',{'active':crowded})
    if crowded:alerts.append('Cola de revisión acumulada')
    import cobertura
    campus=cobertura.report(c,student.load(),stamp)
    report['cobertura']=cobertura.summary(campus)
    if run or any(v['horasMax'] is not None for r in campus for v in r['frescura'].values()):
        report['universidades']=campus
    issues,unread=cobertura.incidents(campus,stamp,get(c,'sinLectura'))
    store(c,'sinLectura',unread)
    report['incidenciasUniversidades']=issues
    if run.get('incompletos',0)>=3:alerts.append('Tres o más rastreos incompletos')
    # Identidad estable aunque cambien las horas o la lista de centros.
    once=['Universidades: '+key+' (ver incidenciasUniversidades)'
          for key in sorted(report['incidenciasUniversidades'])]
    if run.get('sinEventosDesde') and stamp-datetime.fromisoformat(run['sinEventosDesde'])>=timedelta(days=30):
        once.append(DROUGHT)
    for adapter in run.get('adaptadoresVacios',[]):
        once.append(adapter+': tres rastreos sin verificar fichas en fuentes antes productivas')
    report['avisosUnicos']=once
    alerts.extend(once)
    for table,ids in stale.items():
        if ids:alerts.append(f'{table}: fichas sin verificar en {STALE_DAYS} días')
    from canales import SPECULATIVE
    placeholders=','.join('?' for _ in SPECULATIVE)
    affected=set()
    for url,kind in c.execute(f'''SELECT url,kind FROM monitored WHERE failures>=3
            AND (last_ok IS NOT NULL OR kind NOT IN ({placeholders}))
            AND julianday(?)-julianday(last_attempt)>=0 AND julianday(?)-julianday(last_attempt)<7
            ORDER BY url,kind''',(*SPECULATIVE,stamp.isoformat(),stamp.isoformat())):
        university=cobertura.institution(None,url)
        if university:affected.add(university)
        else:alerts.append(kind+' '+url+': fallo persistente')
    if affected:
        issues['fallos persistentes']=sorted(affected)
        message='Universidades: fallos persistentes (ver incidenciasUniversidades)'
        once.append(message)
        alerts.append(message)
    if c.execute("SELECT 1 FROM organizations WHERE status='active' AND status_reason='activity_unverified'").fetchone():
        alerts.append('Organizaciones sin actividad ni presencia en directorio durante 18 meses')
