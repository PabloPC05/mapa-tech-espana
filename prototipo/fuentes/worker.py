"""Ciclo estudiantil. Se ejecuta dentro del bloqueo de actualizar.py."""
from datetime import datetime,timezone,timedelta
import os,subprocess
import db,student,submit,hygiene,release,estilos,evidencia,operacion,revision


def backup(c,directory,when):
    directory.mkdir(exist_ok=True,parents=True,mode=0o700)
    path=directory/(when.date().isoformat()+'.sqlite3')
    for stale in directory.glob('????-??-??.sqlite3.tmp'):
        stale.unlink()
    if not path.exists():
        temporary=directory/(path.name+'.tmp')
        db.backup(c,temporary)
        temporary.replace(path)
    copies=sorted(p for p in directory.glob('????-??-??.sqlite3') if p!=path)
    for old in copies[:-13]:old.unlink()


def due(c,stamp):
    run=operacion.get(c,'rastreo')
    if run:
        return datetime.fromisoformat(run['intento'])>stamp or datetime.fromisoformat(run['proximo'])<=stamp
    last=c.execute("SELECT last_success FROM jobs WHERE name='student_full'").fetchone()
    return not last or not stamp-timedelta(hours=12)<datetime.fromisoformat(last[0])<=stamp


def cycle(c,mode,root,report=None,stamp=None):
    if report is None:report={}
    stamp=stamp or datetime.now(timezone.utc)
    report['llamadasLLM']=0
    token=evidencia.budget.set(report)
    try:return run(c,mode,root,report,stamp)
    except Exception:
        c.rollback()
        raise
    finally:evidencia.budget.reset(token)


def run(c,mode,root,report,stamp):
    started=datetime.now(timezone.utc)
    c.commit()
    backup(c,root.parent/'datos/backups',stamp)
    student.setup(c)
    c.commit()
    previous=operacion.get(c,'rastreo').get('intento')
    if previous and datetime.fromisoformat(previous)>stamp:
        # El reloj ha retrocedido. Las esperas calculadas en el futuro no son válidas.
        estilos.last.clear()
        estilos.policies.clear()
        estilos.cache.clear()
        c.execute("DELETE FROM source_state WHERE last_ok>?",(stamp.isoformat(),))
        for table in ("aggregate_pages","news_pages"):
            if c.execute("SELECT 1 FROM sqlite_master WHERE name=?",(table,)).fetchone():
                c.execute(f"UPDATE {table} SET next_read=NULL WHERE last_read>?",(stamp.isoformat(),))
        c.execute("UPDATE organization_channels SET next_check_at=? WHERE next_check_at>?",
                  (stamp.isoformat(),stamp.isoformat()))
        if c.execute("SELECT 1 FROM sqlite_master WHERE name='channel_visits'").fetchone():
            c.execute('DELETE FROM channel_visits WHERE last_read>?',(stamp.isoformat(),))
    hygiene.retain(c,stamp)
    revision.clean(c,stamp)
    c.commit()
    try:
        config=revision.approved(c,student.load())
        operacion.classify(c,config)
        c.commit()
    except (OSError,ValueError,TypeError,KeyError):
        config=None
    if mode=='full' or mode=='tick' and due(c,stamp):
        try:
            if config is None:raise ValueError('Configuración ilegible')
            attempt=student.refresh(c)
        except Exception as exc:
            c.rollback()
            attempt=operacion.result(c,{'refresh':type(exc).__name__})
        new=operacion.classify(c,config) if config else dict.fromkeys(student.TABLE.values(),0)
        attempt['llamadasLLM']=report['llamadasLLM']
        operacion.record(c,stamp,attempt,new)
        c.commit()
        estilos.prune_cache()
    submit.process(c)
    errors=hygiene.maintain(c,stamp,hygiene.send if os.getenv('OSIX_SEND_CONFIRMATIONS')=='1' else None)
    revision.resolve_events(c)
    c.commit()
    operacion.health(c,stamp+(datetime.now(timezone.utc)-started),report)
    c.commit()
    report['alertas'].extend(sorted(set(errors)))
    db.check(c)
    try:counts=release.publish(c,root,stamp=stamp)
    except Exception:
        report['publicacion']='Bloqueada. Se reevalúa en el próximo tick.'
        raise
    report['publicacion']='Correcta'
    heartbeat=os.getenv('OSIX_HEARTBEAT_URL')
    if heartbeat and report['rastreo'].get('completo'):
        try:
            estilos.host(heartbeat)
            subprocess.run(['curl','-q','--proto','=https','--max-time','8','-fs','-o',os.devnull,'--',heartbeat],
                           timeout=10,check=True)
        except Exception as exc:report['alertas'].append('Heartbeat '+type(exc).__name__)
    return counts
