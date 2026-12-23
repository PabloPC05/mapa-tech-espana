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
        if event.get('scope')=='osix':continue
        if event.get('modality')=='online':continue
        # Una localización estimada a partir del logo nunca acredita una sede.
        if (event.get('place') or {}).get('point'):continue
        documents=[]
        try:
            place=portales.enriquecer(event,capture=documents).get('place')
            if not documents or not place or not place.get('point'):continue
            final,body,selector=documents[0]
            estilos.host(final)
            place=dict(place,geo=final)
            original=json.loads(c.execute('SELECT payload FROM events WHERE id=?',(event['id'],)).fetchone()[0])
            student.supplement(c,'event',event['id'],(final,body,selector),'place.point',place['point'],body)
            c.execute('INSERT OR REPLACE INTO venue_points VALUES(?,?,?)',
                      (event['id'],release.location_key(original),json.dumps(place)))
        except (ValueError,OSError,TypeError,KeyError,subprocess.SubprocessError) as exc:
            student.hold(c,'event',event['url'],'geocoding_failed',dict(id=event['id'],error=type(exc).__name__))
    c.commit()
    return {'marcas.json':logos,'paletas.json':palettes}


def cycle(c,mode,root,warnings=None):
    import evidencia,diario,recuperacion
    student.setup(c)
    diario.baseline(c,root)
    evidencia.begin_cycle(c)
    c.commit()
    stamp=datetime.now(timezone.utc)
    import intake
    intake.flush(c)
    backup(c,root.parent/'datos/backups',stamp)
    submit.process(c)
    last=c.execute("SELECT last_success FROM jobs WHERE name='student_full'").fetchone()
    full=mode=='full' or mode=='tick' and (not last or datetime.fromisoformat(last[0])<stamp-timedelta(hours=12))
    incomplete=c.execute("SELECT last_success FROM jobs WHERE name='student_incomplete'").fetchone()
    if mode=='tick' and incomplete and datetime.fromisoformat(incomplete[0])>stamp-timedelta(hours=2):
        full=False
    # Si el rastreo terminó y la publicación falló, reintentar publicar sin descargar todo otra vez.
    retry=c.execute("SELECT last_success FROM jobs WHERE name='student_scanned'").fetchone()
    resumed=bool(mode=='tick' and retry and datetime.fromisoformat(retry[0])>stamp-timedelta(minutes=30))
    if resumed:full=False
    partial=False
    if mode=='tick' and not full and not resumed:
        import rastreo
        import agendas,charlas
        config=student.configuration(c)
        sources=list(rastreo.due(c,config,stamp))
        channels=agendas.due_feeds(c)
        retry_urls=recuperacion.due(c,config,stamp)
        if sources or channels or retry_urls:
            previous=charlas.initial(c)
            started=student.now()
        for group,handler in [('events',student.event),('watch',student.watch)]:
            selected=[src for kind,src in sources if kind==group]
            if selected:
                student.each(c,selected,handler)
                partial=True
        if retry_urls:
            recuperacion.run(c,config,retry_urls)
            partial=True
        if channels:
            student.channels(c,config,scheduled=True,due=channels)
            partial=True
        if partial:
            charlas.observe_results(c,previous,started,config,periodic=True)
    if full:
        student.refresh(c,scheduled=mode=='tick')
        c.execute("INSERT OR REPLACE INTO jobs VALUES('student_scanned',?)",(student.now(),))
        c.commit()
        estilos.prune_cache()
    c.commit()
    intake.flush(c)
    hygiene.maintain(c,stamp,hygiene.send if os.getenv('OSIX_SEND_CONFIRMATIONS')=='1' else None)
    c.commit()
    db.check(c)
    assets=None
    if full or resumed or partial:
        try:assets=enrich(c,release.rows(c)['events']+release.featured(c))
        except (ValueError,OSError,TypeError,KeyError,subprocess.SubprocessError) as exc:
            c.rollback()
            if warnings is not None:warnings.append('Enriquecimiento incompleto · '+type(exc).__name__)
    counts=release.publish(c,root,assets_override=assets)
    if (full or resumed or partial) and (root/'agenda.json').exists():
        diario.published(c,json.loads((root/'agenda.json').read_bytes())['events'],datetime.now(timezone.utc))
        c.commit()
    if (full or resumed) and root.resolve()==marcas.ROOT.resolve():
        try:marcas.prune()
        except (OSError,ValueError,KeyError) as error:
            if warnings is not None:warnings.append('Poda de imágenes · '+type(error).__name__)
    if full or resumed:
        c.execute("DELETE FROM jobs WHERE name='student_scanned'")
        recuperacion.finish(c,student.configuration(c),student.now(),warnings)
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
