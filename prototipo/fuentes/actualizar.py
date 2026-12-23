"""Orquesta las fuentes del prototipo. Todas las rutas de entrada usan el mismo bloqueo."""
import argparse, os, subprocess, sqlite3
import agenda_html
from contextlib import contextmanager,closing
import fcntl
import json
import re


import estilos, marcas, publicacion
import seguimiento as tracker

REPORT=tracker.ROOT/'fuentes/informe.json'

@contextmanager
def lock():
    tracker.DATA.mkdir(exist_ok=True)
    with (tracker.DATA/'agenda.lock').open('a') as handle:
        fcntl.flock(handle,fcntl.LOCK_EX)
        yield

def error_text(exc):
    return type(exc).__name__+(': '+str(exc)[:120] if isinstance(exc,(ValueError,RuntimeError)) else '')

def ingest(c,report,source_id,kind,url,items,error=None,complete=False):
    alerts=report.setdefault('alertas',[])
    observed=len(items)
    c.execute('SAVEPOINT batch')
    try:
        empty_calendar=complete and kind in ('ical','tribe','wordpress') and not error and not items
        if empty_calendar:
            previous=c.execute('SELECT last_count FROM sources WHERE source_id=?',(source_id,)).fetchone()
            empty_calendar=not previous or previous[0]<=5
        if items or empty_calendar:
            conflicts=tracker.merge(c,items,source_id,complete=complete and not error)
            if conflicts:
                report.setdefault('conflictos',[]).extend(conflicts)
        if complete and not observed and kind=='catalog':error=error or 'Sin eventos verificables'
    except Exception as exc:
        c.execute('ROLLBACK TO batch')
        error=error_text(exc)
    finally:
        c.execute('RELEASE batch')
    alerts.extend(tracker.record_source(c,source_id,kind,url,observed,error,
                  getattr(estilos,'etags',{}).get(url)))
    c.commit()
    print(source_id,observed,error or 'OK',flush=True)
    return error is None

def import_connector(c,report,sid,kind,url,items,error):
    partial=bool(error and error.startswith('Parcial:'))
    if partial:
        report.setdefault('parciales',{})[sid]=error
        c.execute('INSERT INTO partial_runs VALUES(?,1) ON CONFLICT(source_id) DO UPDATE SET runs=runs+1',(sid,))
        error=None
    else:
        c.execute('DELETE FROM partial_runs WHERE source_id=?',(sid,))
    complete=kind in ('ical','tribe','wordpress') and not error and not partial
    success=ingest(c,report,sid,kind,url,items,error,complete)
    return success and not partial

def full(c,report,batches=()):
    """Los lotes vendrán del directorio estudiantil. Sin canales no hay ciclo completo."""
    healthy=True
    count=0
    try:
        for batch in batches:
            count+=1
            if not import_connector(c,report,*batch):
                healthy=False
    except Exception as exc:
        healthy=False
        ingest(c,report,'connectors','directory','',[],error_text(exc))
    if healthy and count:
        c.execute("INSERT OR REPLACE INTO jobs VALUES('full',?)",(tracker.now().isoformat(),))
    c.execute("INSERT OR REPLACE INTO jobs VALUES('attempt',?)",(tracker.now().isoformat(),))
    c.commit()

def read_report():
    try:
        data=json.loads(REPORT.read_text())
        return data if isinstance(data,dict) else {}
    except (OSError,ValueError):return {}

def preflight(feed,root):
    import auditar, tempfile
    from pathlib import Path
    if (root/'agenda.json').exists():
        old=json.loads((root/'agenda.json').read_text())
        baseline=old['events']
        if feed.get('scope')=='student' and old.get('scope')!='student':
            raise ValueError('Primera publicación estudiantil pendiente de aprobación')
        if len(feed['events'])*10 < len(baseline)*7:
            raise ValueError('Publicación bloqueada por caída superior al 30 % del catálogo')
    with tempfile.TemporaryDirectory() as tmp:
        stage=Path(tmp)
        (stage/'index.html').write_bytes((root/'index.html').read_bytes())
        (stage/'agenda.json').write_text(json.dumps(feed))
        agenda_html.generate(feed,stage)
        errors=auditar.audit(root=stage)['errores']
        if errors:raise ValueError('Auditoría de agenda fallida. '+str(errors[0]))

def update(c,mode):
    report={'fecha':tracker.today(),'alertas':[]}
    try:
        if c.execute("SELECT 1 FROM jobs WHERE name='student_enabled'").fetchone() or (
                tracker.FEED.exists() and tracker.read_feed().get('schemaVersion')==2):
            import worker,student
            report['scope']='student'
            report['estudiantil']={}
            started=student.now()
            complete_before=c.execute("SELECT last_success FROM jobs WHERE name='student_full'").fetchone()
            success=False
            report['estudiantil']=worker.cycle(c,mode,tracker.ROOT,report['alertas'])
            success=True
            return
        if not c.execute('SELECT 1 FROM events').fetchone():
            tracker.seed(c)
            c.execute("""UPDATE events SET status='quarantine',status_reason='student_review'
                         WHERE status='pending'""")
        c.commit()
        full_run=mode=='full' or (mode=='tick' and tracker.due_full(c))
        if mode!='seed':
            tracker.poll(c)
            if full_run:
                full(c,report)
        feed=tracker.snapshot(c,geocode=full_run)
        c.commit()
        report['estudiantil']=dict(c.execute('SELECT status,count(*) FROM events GROUP BY status'))
        if tracker.FEED.exists() and tracker.read_feed().get('scope')!='student':
            report['publicacion']='Pendiente de revisar la primera versión estudiantil. Se conserva la agenda previa.'
            return
        if feed:preflight(feed,tracker.ROOT)
        staged={}
        def visuals(rows):
            return {r['id']:(r['url'],r['name'],r.get('start'),r.get('art')) for r in rows}
        refresh=feed and (not tracker.FEED.exists() or visuals(feed['events'])!=visuals(tracker.read_feed()['events']))
        if full_run or (mode=='tick' and refresh):
            rows=(feed or tracker.read_feed())['events']
            try:staged['paletas']=estilos.update(events=rows,write=False)
            except Exception as exc:report['alertas'].append('paletas '+error_text(exc))
            try:staged['marcas']=marcas.update(rows=rows,palettes=staged.get('paletas'),write=False)
            except Exception as exc:report['alertas'].append('marcas '+error_text(exc))
        if feed:
            ids={r['id'] for r in feed['events']}
            for key in ('paletas','marcas'):
                existing=tracker.ROOT/(key+'.json')
                if key not in staged and existing.exists():
                    stored=json.loads(existing.read_text())
                    if stored.keys()-ids:staged[key]={k:v for k,v in stored.items() if k in ids}
        # Resolver toda la red antes de iniciar la sustitución de los tres JSON.
        for name,value in staged.items():
            publicacion.atomic(tracker.ROOT/(name+'.json'),json.dumps(value,ensure_ascii=False).encode())
        if feed:tracker.publish(c,feed)
        root=tracker.ROOT
        config=json.dumps([os.getenv('OSIX_PUBLIC_URL'),os.getenv('OSIX_GPTBOT')])
        old=c.execute("SELECT * FROM jobs WHERE name='html'").fetchone()
        if feed or mode!='tick' or not (root/'agenda/index.html').is_file() or not old or old[1]!=config:
            agenda_html.generate(feed or tracker.read_feed(),root)
            c.execute("INSERT OR REPLACE INTO jobs VALUES('html',?)",(config,))
            c.commit()
        publicacion.manifest()
        if tracker.FEED.exists():
            published=tracker.read_feed()
            events=published['events']
            report['alcance']=dict(eventos=len(events),noticias=len(published.get('headlines',[])),
                municipios=len({i.get('city') for i in events if i.get('city')}),
                provincias=len({i.get('province') for i in events if i.get('province')}),
                territorios=sorted({i.get('region') for i in events if i.get('region')}))
        if tracker.ROOT==marcas.ROOT and (feed or full_run):marcas.prune()
        if full_run and tracker.ROOT==estilos.ROOT:report['cachePodada']=estilos.prune_cache()
    except Exception as exc:
        report['alertas'].append(error_text(exc))
        raise
    finally:
        if 'estudiantil' not in report and 'exploradas' not in report and REPORT.exists():
            previous=read_report()
            for key in ('exploradas','errores','pendientes','publicables','conflictos','brave','conectores','parciales','panorama','directorio'):
                if key in previous:report.setdefault(key,previous[key])
        report['ultimaEjecucion']=tracker.now().isoformat()
        try:
            if report.get('scope')=='student':
                import rastreo
                config={}
                if not success:c.rollback()
                try:
                    report.update(student.discovery_counts(c))
                    config=student.configuration(c)
                    report['calidad']=rastreo.metrics(c,config)
                    complete=c.execute("SELECT last_success FROM jobs WHERE name='student_full'").fetchone()
                    effective='full' if complete and complete!=complete_before else mode
                    report['ultimas_72h']=rastreo.history(c,started,effective,success)
                    stale=report['calidad']['sin_verificar_72h']
                    if stale:report['alertas'].append(f'Fichas sin verificar en 72 horas · {len(stale)}')
                except (OSError,ValueError,TypeError,KeyError) as exc:
                    report['alertas'].append('Medición incompleta · '+error_text(exc))
                report['monitorizacion']=list(rastreo.monitored_sources(c,config))
                report['alertas'].extend(r['url']+': '+r['error'] for r in report['monitorizacion']
                                         if r['vigente'] and r['failures']>=3)
                report['catalogo']={t:dict(c.execute(f'SELECT status,count(*) FROM {t} GROUP BY status')) for t in student.TABLE.values()}
                report['review_queue']=dict(c.execute('SELECT kind,count(*) FROM review_queue GROUP BY kind'))
                report['submissions']=dict(c.execute('SELECT status,count(*) FROM submissions GROUP BY status'))
                report['conflictos']=[r[0] for r in c.execute("""SELECT DISTINCT event_id FROM revisions r
                    WHERE status='quarantine' AND actor='ingest'
                    AND EXISTS(SELECT 1 FROM events e WHERE e.id=r.event_id AND e.status='quarantine')
                    AND NOT EXISTS(
                    SELECT 1 FROM revisions v WHERE v.event_id=r.event_id AND v.id>r.id AND v.status='active')
                    ORDER BY event_id""")]
                for reason,count in [('En revisión',sum(report['review_queue'].values())),
                        ('Propuestas pendientes',sum(report['submissions'].get(s,0) for s in ('queued','quarantine'))),
                        ('Eventos en cuarentena',report['catalogo']['events'].get('quarantine',0))]:
                    if count:report['alertas'].append(f'{reason} · {count}')
                report['alertas'].extend('Cambio de sesión pendiente · '+i for i in report['conflictos'])
            else:
                report['revisiones']=tracker.REVIEWS
                report['catalogo']={r[0]:r[1] for r in c.execute('''SELECT CASE
                    WHEN id IN (SELECT id FROM seeds) THEN 'editorial'
                    ELSE COALESCE(json_extract(payload,'$.source_id'),
                      CASE WHEN json_extract(payload,'$.url') LIKE 'https://dev.events/%' THEN 'dev.events' ELSE 'discovery' END)
                    END,COUNT(*) FROM events WHERE state IN ('confirmed','pending') GROUP BY 1''')}
                report['fuentes']=[dict(r) for r in c.execute('SELECT * FROM sources ORDER BY source_id')]
                report['alertas']+= [r['source_id']+': '+r['error'] for r in report['fuentes'] if r['consecutive_failures']>=3]
                report['alertas']+= [r['id']+': '+r['error'] for r in c.execute('SELECT id,error FROM events WHERE failures>=3 AND error IS NOT NULL')]
                report['ciclosParciales']=dict(c.execute('SELECT source_id,runs FROM partial_runs'))
                report['alertas']+=[sid+': lecturas parciales consecutivas' for sid,runs in report['ciclosParciales'].items() if runs>=3]
        except sqlite3.Error as exc:
            report['alertas'].append('Lectura incompleta de SQLite · '+type(exc).__name__)
        hook=os.getenv('OSIX_ALERT_HOOK')
        if hook and report['alertas']:
            previous_alerts=read_report().get('notificadas',[])
            stable=sorted({re.sub(r'\d+ fallos consecutivos','fallos consecutivos',v) for v in report['alertas']})
            if stable!=previous_alerts:
                try:
                    subprocess.run([hook],input=json.dumps(report['alertas']).encode(),timeout=10,check=True)
                except (OSError,subprocess.SubprocessError) as exc:report['errorAviso']=type(exc).__name__
                else:report['notificadas']=stable
            else:report['notificadas']=stable
        publicacion.atomic(REPORT,json.dumps(report,indent=2,ensure_ascii=False).encode())

def main():
    parser=argparse.ArgumentParser()
    modes=parser.add_mutually_exclusive_group()
    for mode in ('full','tick','seed'):
        modes.add_argument('--'+mode,dest='mode',action='store_const',const=mode)
    options=parser.parse_args()
    with lock(),closing(tracker.db()) as c:update(c,options.mode or 'full')

if __name__=='__main__':main()
