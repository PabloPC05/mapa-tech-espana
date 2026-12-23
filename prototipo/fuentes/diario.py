"""Novedades verificadas por día de publicación en España. Historial privado de SQLite."""
import json
from datetime import datetime,timezone
from collections import Counter
from zoneinfo import ZoneInfo
import estilos

AUTOMATICOS={'descubierto','indice_configurado','pista_x'}


def setup(c):
    c.execute("""CREATE TABLE IF NOT EXISTS discovery_sightings(
        event TEXT,channel TEXT,source TEXT,first_seen TEXT NOT NULL,first_published TEXT,
        PRIMARY KEY(event,channel,source))""")
    c.execute("""CREATE TABLE IF NOT EXISTS discovery_days(
        day TEXT PRIMARY KEY,first_run TEXT,last_run TEXT,runs INTEGER NOT NULL)""")
    c.execute("""CREATE TABLE IF NOT EXISTS discovery_history(
        event TEXT PRIMARY KEY,title TEXT,category TEXT,session TEXT,active INTEGER)""")
    c.execute("""CREATE TABLE IF NOT EXISTS discovery_keys(
        kind TEXT,value TEXT,PRIMARY KEY(kind,value))""")
    c.execute("""CREATE TABLE IF NOT EXISTS discovery_ready(
        event TEXT PRIMARY KEY,at TEXT,details TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS discovery_log(
        day TEXT,event TEXT,kind TEXT,origin TEXT,at TEXT,details TEXT,
        PRIMARY KEY(day,event,kind))""")


def session(row):
    from convocatorias import identity
    return json.dumps([identity(row.get('url') or row.get('sourceUrl') or ''),row.get('city'),
                       row.get('start'),row.get('end') or row.get('start')])


def remember(c,row):
    title=estilos.norm(row['name'])
    signature=session(row)
    c.execute("INSERT OR REPLACE INTO discovery_history VALUES(?,?,?,?,1)",
              (row['id'],title,row.get('type'),signature))
    c.executemany("INSERT OR IGNORE INTO discovery_keys VALUES(?,?)",
                  [('title',title),('session',signature)])


def baseline(c,root):
    """Una base nueva no convierte todo el JSON de referencia en altas del día."""
    if c.execute('SELECT 1 FROM discovery_history LIMIT 1').fetchone():return
    if c.execute('SELECT 1 FROM discovery_days LIMIT 1').fetchone():return
    file=root/'agenda.json'
    if file.exists():
        feed=json.loads(file.read_bytes())
        if feed.get('schemaVersion')==2:
            for row in feed['events']:remember(c,row)
    for eid,name,category,raw in c.execute("SELECT id,name,category,payload FROM events"):
        if not c.execute("SELECT 1 FROM discovery_history WHERE event=?",(eid,)).fetchone():
            remember(c,dict(json.loads(raw),id=eid,name=name,type=category))


def announcement(c,eid,url,row,raw):
    """Guardar el anuncio de la propia ficha, nunca startDate, dateModified ni fecha de rastreo."""
    from student import supplement,now,json_quote
    value=row.get('datePublished')
    if not isinstance(value,str) or not value:return
    try:
        posted=datetime.fromisoformat(value.replace('Z','+00:00'))
        if not posted.tzinfo or posted>datetime.fromisoformat(now()):return
        literal=json_quote(raw,value)
    except (ValueError,OverflowError):return
    supplement(c,'event',eid,(url,raw,None),'datePublished',posted.astimezone(timezone.utc).isoformat(),literal)


def timing(c,eid,channel,url,at):
    """Diferenciar la primera lectura acreditada de esta ruta y su primera publicación."""
    sighting=c.execute("""SELECT first_seen,first_published FROM discovery_sightings
                 WHERE event=? AND channel=? AND source=?""",(eid,channel,url)).fetchone()
    if not sighting:return {}
    first,published=sighting
    if not published:
        published=at
        c.execute("""UPDATE discovery_sightings SET first_published=?
                    WHERE event=? AND channel=? AND source=?""",(published,eid,channel,url))
    result=dict(primera_lectura=first,primera_publicacion=published)
    announcements=c.execute("""SELECT DISTINCT value_json FROM evidence
        WHERE event_id=? AND source_url=? AND field_path='datePublished'""",(eid,url)).fetchall()
    if len(announcements)!=1:return result
    posted=json.loads(announcements[0][0])
    try:
        elapsed=(datetime.fromisoformat(first)-datetime.fromisoformat(posted)).total_seconds()
    except (ValueError,TypeError):return result
    if elapsed>=0:result.update(anuncio=posted,retraso_segundos=int(elapsed))
    return result


def stage(c,at,entries):
    """Retener la procedencia hasta una publicación válida, incluso si hay que reintentar."""
    from student import now
    entries=list(entries)
    for row in entries:
        channel,url=row.get('canal'),row.get('ficha')
        if not channel or not url:continue
        # Primer instante acreditado al verificar la ruta. El inicio de un barrido puede
        # preceder en minutos a la descarga de la propia ficha.
        c.execute("INSERT OR IGNORE INTO discovery_sightings VALUES(?,?,?,?,NULL)",
                  (row['id'],channel,url,now()))
    c.executemany("INSERT OR IGNORE INTO discovery_ready VALUES(?,?,?)",
        [(row['id'],at,json.dumps(row,ensure_ascii=False)) for row in entries])


def published(c,events,stamp):
    import charlas
    day=stamp.astimezone(ZoneInfo('Europe/Madrid')).date().isoformat()
    at=stamp.isoformat()
    prior={r[0]:r[1:] for r in c.execute("SELECT * FROM discovery_history")}
    cold=not prior and not c.execute('SELECT 1 FROM discovery_days').fetchone()
    ready={eid:json.loads(data) for eid,data in c.execute("SELECT event,details FROM discovery_ready")}
    c.execute("""INSERT INTO discovery_days VALUES(?,?,?,1)
      ON CONFLICT(day) DO UPDATE SET last_run=excluded.last_run,runs=runs+1""",(day,at,at))
    missing={eid for eid,v in prior.items() if v[3]}
    def known(kind,value):
        return c.execute('SELECT 1 FROM discovery_keys WHERE kind=? AND value=?',(kind,value)).fetchone()
    for row in sorted(events,key=lambda e:(e.get('start') or '9999',e['id'])):
        eid=row['id']
        title=estilos.norm(row['name'])
        code=session(row)
        before=prior.get(eid)
        missing.discard(eid)
        info=ready.get(eid,{})
        origin=info.get('origen','sin clasificar')
        if before:
            if title!=before[0]:kind='titulo_modificado'
            elif before[1]!=row.get('type'):kind='reclasificada'
            elif before[2]!=code:kind='datos_modificados'
            elif not before[3]:kind='reactivada'
            elif info and origin!='manual':kind='redescubierta'
            else:kind=None
        elif cold:kind='carga_inicial'
        elif row.get('eventState')!='confirmed' or not row.get('start'):kind='pendiente'
        elif known('session',code):kind='redescubierta'
        elif origin not in AUTOMATICOS:kind=origin
        elif not row.get('verifiedAt') or not info.get('recorrido') or not info.get('canal'):
            kind='sin_traza'
        elif known('title',title):kind='repeticion'
        else:kind='nueva'
        observed=timing(c,eid,info.get('canal'),info.get('ficha'),at) if info else {}
        if kind:
            detail=dict(info,id=eid,titulo=row['name'],tipo=row.get('type'),ciudad=row.get('city'),
                        ia=bool(charlas.AI.search(row['name'])),estado=kind)
            detail.update(observed)
            c.execute("INSERT OR IGNORE INTO discovery_log VALUES(?,?,?,?,?,?)",
                      (day,eid,kind,origin,at,json.dumps(detail,ensure_ascii=False)))
        if not before or before!=(title,row.get('type'),code,1):remember(c,row)
    c.executemany('UPDATE discovery_history SET active=0 WHERE event=?',[(eid,) for eid in missing])
    c.execute('DELETE FROM discovery_ready')
    # El resumen diario conserva una sola clasificación por sesión. Un segundo
    # barrido no convierte en redescubrimiento una alta del mismo día.
    c.execute("""DELETE FROM discovery_log WHERE day=? AND kind='redescubierta' AND event IN
        (SELECT event FROM discovery_log WHERE day=? AND kind<>'redescubierta')""",(day,day))
    c.execute("DELETE FROM discovery_log WHERE kind<>'nueva' AND day<date(?,'-90 days')",(day,))


def metrics(c,limit=14):
    reports=[]
    for day,first,last,runs in c.execute('SELECT * FROM discovery_days ORDER BY day DESC LIMIT ?',(limit,)):
        counts=Counter()
        new=[]
        for kind,details in c.execute('SELECT kind,details FROM discovery_log WHERE day=?',(day,)):
            counts[kind]+=1
            if kind=='nueva':new.append(json.loads(details))
        talks=[r for r in new if r['tipo']=='Charlas']
        reports.append(dict(dia=day,primera=first,ultima=last,ciclos_publicados=runs,
            eventos_desconocidos=len(new),charlas=len(talks),charlas_ia=sum(r['ia'] for r in talks),
            ciudades=sorted({r['ciudad'] for r in new if r.get('ciudad')}),
            por_origen=dict(Counter(r['origen'] for r in new)),por_canal=dict(Counter(r['canal'] for r in new)),
            con_retraso_medido=sum('retraso_segundos' in r for r in new),
            desglose=dict(counts),nuevos=new))
    return reports
