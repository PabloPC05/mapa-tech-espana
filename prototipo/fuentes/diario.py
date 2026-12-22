"""Novedades verificadas por día de publicación en España. Historial privado de SQLite."""
import json
from collections import Counter
from zoneinfo import ZoneInfo
import estilos

AUTOMATICOS={'descubierto','indice_configurado','pista_x'}


def setup(c):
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


def stage(c,at,entries):
    """Retener la procedencia hasta una publicación válida, incluso si hay que reintentar."""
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
        if kind:
            detail=dict(info,id=eid,titulo=row['name'],tipo=row.get('type'),ciudad=row.get('city'),
                        ia=bool(charlas.AI.search(row['name'])),estado=kind)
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
            desglose=dict(counts),nuevos=new))
    return reports
