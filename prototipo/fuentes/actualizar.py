"""Orquesta las fuentes del prototipo. Todas las rutas de entrada usan el mismo bloqueo."""
import argparse, os, subprocess
import agenda_html, organizaciones, capitulos
from contextlib import contextmanager,closing
import fcntl
import json
import re
from urllib.parse import urlsplit

import descubrir, estilos, marcas, publicacion
import seguimiento as tracker

REPORT=tracker.ROOT/'fuentes/informe.json'
DEV='https://dev.events/EU/ES'

@contextmanager
def lock():
    tracker.DATA.mkdir(exist_ok=True)
    with (tracker.DATA/'agenda.lock').open('a') as handle:
        fcntl.flock(handle,fcntl.LOCK_EX)
        yield

def category(name):
    for word,label in [('hackathon','Hackathons'),('workshop','Talleres'),('bootcamp','Talleres'),('talks','Charlas'),('meetup','Meetups')]:
        if word in name.lower():return label
    return 'Conferencias'

def dev_events():
    records=[]
    for page in range(1,21):
        url=DEV+(f'?page={page}' if page>1 else '')
        html=estilos.fetch(url)[0]
        parsed=0
        for raw in re.findall(r'<script[^>]*ld\+json[^>]*>(.*?)</script>',html,re.S|re.I):
            try:items=list(descubrir.events(json.loads(raw)))
            except (TypeError,ValueError):continue
            for data in items:
                try:
                    parsed+=1
                    if str(data.get('eventStatus') or 'EventScheduled').split('/')[-1] not in ('EventScheduled','EventRescheduled'):continue
                    city,place=descubrir.event_place(data)
                    start,end=descubrir.dated(data)
                    name=data['name'].strip()
                    target=descubrir.public_url(data.get('url'),url)
                    if not city or not name or end<descubrir.today() or end<start or not target or urlsplit(target).hostname!='dev.events':continue
                    records.append(dict(name=name,type=category(name),city=city,coords=descubrir.coords(city,place),
                                        url=target,start=str(start),end=str(end),**descubrir.fields(data,target)))
                except (TypeError,ValueError,KeyError,AttributeError):continue
        if not parsed:raise ValueError(f'Página {page} sin eventos estructurados')
        if 'moreButton' not in html:return records
    raise ValueError('Paginación incompleta')

def error_text(exc):
    return type(exc).__name__+(': '+str(exc)[:120] if isinstance(exc,(ValueError,RuntimeError)) else '')

def ingest(c,report,source_id,kind,url,items,error=None,complete=False):
    alerts=report.setdefault('alertas',[])
    observed=len(items)
    c.execute('SAVEPOINT batch')
    try:
        empty_calendar=complete and kind in ('ical','tribe') and not error and not items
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
    complete=kind in ('ical','tribe') and not error and not partial
    success=ingest(c,report,sid,kind,url,items,error,complete)
    return success and not partial

def full(c,report):
    # Cada catálogo publica incluso si los demás están caídos.
    try:items=dev_events()
    except Exception as exc:ok=ingest(c,report,'dev.events','catalog',DEV,[],error_text(exc))
    else:ok=ingest(c,report,'dev.events','catalog',DEV,items,complete=True)
    try:items=descubrir.run(report)
    except Exception as exc:found=ingest(c,report,'discovery','web','',[],error_text(exc))
    else:found=ingest(c,report,'discovery','web','',items)
    healthy=False
    report['conectores']={}
    try:
        import conectores
        past=[row[0] for row in c.execute("SELECT json_extract(payload,'$.url') FROM events WHERE state='past'")]
        for batch in conectores.run(past_urls=past):
            if import_connector(c,report,*batch):healthy=True
        report['conectores'].update(conectores.stats)
        if not healthy:raise ValueError('Ningún conector completó la lectura')
        if c.execute("SELECT 1 FROM sources WHERE source_id='connectors'").fetchone():
            tracker.record_source(c,'connectors','directory','',len(conectores.stats))
    except Exception as exc:
        healthy=False
        ingest(c,report,'connectors','directory','',[],error_text(exc))
    try:
        import wordpress_es
        for batch in wordpress_es.run():
            import_connector(c,report,*batch)
        report['conectores'].update(wordpress_es.stats)
    except Exception as exc:
        ingest(c,report,'wordpress-es','wordpress','',[],error_text(exc))
    if ok and found and healthy:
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
        if len(feed['events'])*10 < len(old['events'])*7:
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
        tracker.seed(c)
        c.commit()
        full_run=mode=='full' or (mode=='tick' and tracker.due_full(c))
        if mode!='seed':
            tracker.poll(c)
            if full_run:
                full(c,report)
                if (tracker.ROOT/'fuentes/canales.json').exists():
                    try:report['capitulos']=len(capitulos.actualizar())
                    except Exception as exc:report['alertas'].append('GDG directorio '+error_text(exc))
        feed=tracker.snapshot(c,geocode=full_run)
        c.commit()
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
        if (root/'fuentes/canales.json').exists() and (feed or full_run or mode=='seed' or not (root/'organizaciones.json').is_file()):
            try:
                directory=organizaciones.generar(feed or tracker.read_feed(),root)
                publicacion.atomic(root/'organizaciones.json',(json.dumps(directory,ensure_ascii=False,indent=2)+'\n').encode())
                report['organizaciones']=len(directory['organizations'])
            except Exception as exc:report['alertas'].append('Directorio '+error_text(exc))
        publicacion.manifest()
        if tracker.ROOT==marcas.ROOT and (feed or full_run):marcas.prune()
        if full_run and tracker.ROOT==estilos.ROOT:report['cachePodada']=estilos.prune_cache()
    except Exception as exc:
        report['alertas'].append(error_text(exc))
        raise
    finally:
        if 'exploradas' not in report and REPORT.exists():
            previous=read_report()
            for key in ('exploradas','errores','pendientes','publicables','conflictos','brave','conectores','parciales','capitulos','organizaciones'):
                if key in previous:report.setdefault(key,previous[key])
        report['revisiones']=tracker.REVIEWS
        report['catalogo']={r[0]:r[1] for r in c.execute('''SELECT CASE
            WHEN id IN (SELECT id FROM seeds) THEN 'editorial'
            ELSE COALESCE(json_extract(payload,'$.source_id'),
              CASE WHEN json_extract(payload,'$.url') LIKE 'https://dev.events/%' THEN 'dev.events' ELSE 'discovery' END)
            END,COUNT(*) FROM events WHERE state IN ('confirmed','pending') GROUP BY 1''')}
        report['fuentes']=[dict(r) for r in c.execute('SELECT * FROM sources ORDER BY source_id')]
        report['ultimaEjecucion']=tracker.now().isoformat()
        report['alertas']+= [r['source_id']+': '+r['error'] for r in report['fuentes'] if r['consecutive_failures']>=3]
        report['alertas']+= [r['id']+': '+r['error'] for r in c.execute('SELECT id,error FROM events WHERE failures>=3 AND error IS NOT NULL')]
        report['ciclosParciales']=dict(c.execute('SELECT source_id,runs FROM partial_runs'))
        report['alertas']+=[sid+': lecturas parciales consecutivas' for sid,runs in report['ciclosParciales'].items() if runs>=3]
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
