"""Identidad de sesiones y reconciliación por fuente."""
from datetime import date
from hashlib import sha256
import json
import re
import descubrir
import estilos
import db

def link_key(item):
    return item['url'].split('#')[0].rstrip('/')

def identity(item):
    # La URL de una sesión y un UID estable sobreviven a los cambios de fecha.
    name=re.sub(r'\b20\d\d\b','',item['name'])
    return (estilos.norm(name),estilos.norm(item.get('city') or ''),item.get('start'))

def merge(c,events,source_id,*,complete=False,put,rejected,today):
    """Solo una enumeración completa de la fuente permite contar ausencias."""
    tracked={r[0] for r in c.execute('SELECT id FROM seeds')}
    stored={r['id']:r for r in c.execute('SELECT * FROM events')}
    by_link,by_id,by_session={},{},{}
    for identifier,row in stored.items():
        prior=json.loads(row['payload'])
        if row['state']=='excluded':continue
        by_link.setdefault(link_key(prior),[]).append(identifier)
        if prior.get('sourceId'):by_id[(prior.get('source_id'),prior['sourceId'])]=identifier
        by_session[identity(prior)]=identifier
    seen=set()
    conflicts=[]
    items=list(events.values()) if isinstance(events,dict) else list(events)
    distinct={}
    for e in items:
        distinct.setdefault(e.get('sourceId') or link_key(e),set()).add(identity(e))
    for item in items:
        e=dict(item)
        if rejected(e):continue
        key=link_key(e)
        uid=e.get('sourceId')
        candidates=by_link.get(key,[])
        shared=len(distinct[uid or key])>1
        identifier=by_id.get((source_id,uid)) if uid else None
        if not identifier:
            identifier=by_session.get(identity(e))
        if not identifier and e.get('start') and e['type']=='Hackathons':
            title,city,start=identity(e)
            # Mismo día y municipio. Un título largo puede añadir la ciudad o la hora.
            aliases=[i for (n,town,day),i in by_session.items() if i in tracked and town==city and day==start
                     and len(n)>=12 and title.startswith(n+city)]
            if len(aliases)==1:identifier=aliases[0]
        # Un índice puede dar la ciudad grande y la organización el municipio real.
        if not identifier and source_id=='dev.events' and not shared and len(candidates)==1:
            prior=json.loads(stored[candidates[0]]['payload'])
            if prior.get('start')==e.get('start') and identity(prior)[0]==identity(e)[0]:
                identifier=candidates[0]
                e.update(city=prior['city'],coords=prior.get('coords'))
        if not identifier and len(candidates)==1 and not shared:
            match=candidates[0]
            prev=json.loads(stored[match]['payload'])
            if not prev.get('sharedPage') and identity(prev)[:2]==identity(e)[:2] and (not prev.get('start') or
                    (e.get('start') and prev['start'][:4]==e['start'][:4])):
                identifier=match
        if shared and (uid or source_id=='dev.events'):
            # Varias fechas incompatibles para un mismo identificador.
            draft=json.dumps(e,ensure_ascii=False,sort_keys=True)
            if identifier in stored:
                db.quarantine(c,identifier,e,'conflicting_dates')
            else:
                token=sha256(draft.encode()).hexdigest()
                c.execute("INSERT OR IGNORE INTO submissions(id,url,kind,draft_json) VALUES(?,?,'event',?)",
                          (token,e['url'],draft))
            conflicts.append(key)
            continue
        if not identifier and any(i in tracked and identity(json.loads(stored[i]['payload']))[2] in (None,e.get('start')) for i in candidates):continue
        if not identifier:
            token=uid or (key,identity(e))
            identifier=sha256(repr((source_id,token)).encode()).hexdigest()[:24]
        if identifier in seen:continue
        seen.add(identifier)
        by_session[identity(e)]=identifier
        if identifier in stored and stored[identifier]['state'] in ('cancelled','postponed','excluded'):continue
        if identifier in tracked:
            old=stored[identifier]
            prior=json.loads(old['payload'])
            direct=link_key(prior)==key
            if direct and prior.get('start')!=e.get('start') and prior.get('start'):
                db.quarantine(c,identifier,e,'conflicting_dates')
                conflicts.append(key)
                continue
            if direct:
                # El índice puede confirmar una ficha sin fecha, pero se conserva la identidad editorial.
                updates={k:v for k,v in e.items() if k not in ('id','name','type','city','url','coords','origin')}
                if prior.get('start'):updates.pop('end',None)
                merged=descubrir.combine(prior,updates)
            else:
                merged=dict(prior)
                for k in ('place','registration'):
                    if e.get(k) and not prior.get(k):merged[k]=e[k]
                merged['references']=sorted(set(prior.get('references',[])+[e['url']]))
            if merged.get('start'):merged.pop('expected',None)
            if merged!=prior:
                put(c,merged,checked=old['checked'])
                c.execute('UPDATE events SET due=?,failures=?,error=? WHERE id=?',
                          (old['due'],old['failures'],old['error'],identifier))
            continue
        old=stored.get(identifier)
        if old and old['state'] in ('excluded','cancelled'):continue
        e.update(id=identifier,source_id=source_id)
        if shared:e['sharedPage']=True
        if old:
            prior=json.loads(old['payload'])
            if prior.get('start') and not e.get('start'):continue
            if prior.get('source_id') and prior['source_id']!=source_id:
                # Dos fuentes corroboran una sesión. Conservar su enlace principal.
                e=descubrir.combine(e,{k:v for k,v in prior.items() if v not in (None,'',[],{})})
                e['references']=sorted(set(prior.get('references',[])+[item['url']]))
            else:e=descubrir.combine(prior,e)
            if e.get('start'):e.pop('expected',None)
        e.pop('missing',None)
        put(c,e,checked=old['checked'] if old else None)
        if old:
            c.execute('UPDATE events SET due=?,failures=?,error=? WHERE id=?',
                      (old['due'],old['failures'],old['error'],identifier))
        c.execute('INSERT OR REPLACE INTO source_events VALUES(?,?,NULL)',(source_id,identifier))
    if not complete or conflicts:return sorted(set(conflicts))
    for row in c.execute('SELECT * FROM source_events WHERE source_id=?',(source_id,)).fetchall():
        identifier=row['event_id']
        if identifier in seen or identifier in tracked or identifier not in stored:continue
        old=stored[identifier]
        if old['state']!='confirmed' or old['category']=='Hackathons':continue
        since=row['missing_since'] or today()
        c.execute('UPDATE source_events SET missing_since=? WHERE source_id=? AND event_id=?',
                  (since,source_id,identifier))
        if c.execute('SELECT 1 FROM source_events WHERE event_id=? AND missing_since IS NULL',(identifier,)).fetchone():continue
        # Dar de baja únicamente tras una nueva consulta correcta tres días después.
        if (date.fromisoformat(today())-date.fromisoformat(since)).days>=3:
            c.execute("UPDATE events SET state='missing' WHERE id=?",(identifier,))
    return []
