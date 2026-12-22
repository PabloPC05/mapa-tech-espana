"""Ciclo estudiantil. Se ejecuta dentro del bloqueo de actualizar.py."""
from datetime import datetime,timezone,timedelta
from pathlib import Path
import json,os,subprocess
import db,student,submit,hygiene,release,estilos,marcas,portales


def backup(c,directory,when):
    directory.mkdir(exist_ok=True,parents=True,mode=0o700)
    path=directory/(when.date().isoformat()+'.sqlite3')
    if not path.exists():
        temporary=directory/(path.name+'.tmp')
        temporary.unlink(missing_ok=True)
        db.backup(c,temporary)
        temporary.replace(path)
        for old in sorted(directory.glob('????-??-??.sqlite3'))[:-14]:old.unlink()


def enrich(c,events):
    # Una página de programa puede reunir decenas de sedes. Compartir solo su identidad visual.
    by_url={}
    for event in events:
        by_url.setdefault(event['url'],event)
    representatives=list(by_url.values())
    palettes=estilos.update(representatives,write=False)
    logos=marcas.update(rows=representatives,palettes=palettes,write=False)
    for event in events:
        first=by_url[event['url']]['id']
        if first==event['id']:continue
        if first in palettes:palettes[event['id']]=palettes[first]
        if first in logos:
            logos[event['id']]={k:v for k,v in logos[first].items() if k not in ('point','address','venue','geo')}
    for event in events:
        if event.get('modality')=='online':continue
        brand=logos.get(event['id'],{})
        place=event.get('place') or {}
        if brand.get('point') and not place.get('point') and brand.get('geo') and brand.get('source')==event['url']:
            place=dict(place,point=brand['point'],geo=brand['geo'])
        elif brand.get('geo') and not place.get('point') and brand.get('source')==event['url']:
            # Las versiones anteriores de marcas omitían el punto de una sede comprobada.
            try:
                location=marcas.locate(event,estilos.fetch(event['url'])[0])
                if location.get('point') and location.get('geo')==brand['geo']:
                    place=dict(place,point=location['point'],geo=brand['geo'])
            except (OSError,ValueError,subprocess.SubprocessError):pass
        place=portales.enriquecer(dict(event,place=place)).get('place')
        if place and place.get('point') and place.get('geo'):
            estilos.host(place['geo'])
            original=json.loads(c.execute('SELECT payload FROM events WHERE id=?',(event['id'],)).fetchone()[0])
            c.execute('INSERT OR REPLACE INTO venue_points VALUES(?,?,?)',
                      (event['id'],release.location_key(original),json.dumps(place)))
    c.commit()
    return {'marcas.json':logos,'paletas.json':palettes}


def cycle(c,mode,root,warnings=None):
    student.setup(c)
    c.commit()
    stamp=datetime.now(timezone.utc)
    backup(c,root.parent/'datos/backups',stamp)
    submit.process(c)
    last=c.execute("SELECT last_success FROM jobs WHERE name='student_full'").fetchone()
    full=mode=='full' or mode=='tick' and (not last or datetime.fromisoformat(last[0])<stamp-timedelta(hours=12))
    # Si el rastreo terminó y la publicación falló, reintentar publicar sin descargar todo otra vez.
    retry=c.execute("SELECT last_success FROM jobs WHERE name='student_scanned'").fetchone()
    resumed=bool(mode=='tick' and retry and datetime.fromisoformat(retry[0])>stamp-timedelta(minutes=30))
    if resumed:full=False
    partial=False
    if mode=='tick' and not full and not resumed:
        import rastreo
        sources=list(rastreo.due(c,student.configuration(),stamp))
        for group,handler in [('events',student.event),('watch',student.watch)]:
            selected=[src for kind,src in sources if kind==group]
            if selected:
                student.each(c,selected,handler)
                partial=True
    if full:
        student.refresh(c,scheduled=mode=='tick')
        c.execute("INSERT OR REPLACE INTO jobs VALUES('student_scanned',?)",(student.now(),))
        c.commit()
        estilos.prune_cache()
    hygiene.maintain(c,stamp,hygiene.send if os.getenv('OSIX_SEND_CONFIRMATIONS')=='1' else None)
    c.commit()
    db.check(c)
    assets=enrich(c,release.rows(c)['events']) if full or resumed or partial else None
    counts=release.publish(c,root,assets_override=assets)
    if full or resumed:
        c.execute("DELETE FROM jobs WHERE name='student_scanned'")
        c.execute("INSERT OR REPLACE INTO jobs VALUES('student_full',?)",(student.now(),))
        c.commit()
    heartbeat=os.getenv('OSIX_HEARTBEAT_URL')
    if heartbeat:
        try:
            estilos.host(heartbeat)
            subprocess.run(['curl','-q','--proto','=https','--max-time','8','-fs','-o',os.devnull,'--',heartbeat],check=True,timeout=10)
        except (ValueError,OSError,subprocess.SubprocessError) as error:
            message='Heartbeat no disponible · '+type(error).__name__
            if warnings is not None:warnings.append(message)
            else:print(message)
    return counts
