"""Ciclo estudiantil. Se ejecuta dentro del bloqueo de actualizar.py."""
from datetime import datetime,timezone,timedelta
from pathlib import Path
import json,os,subprocess
import db,student,submit,hygiene,release,publicacion,estilos


def backup(c,directory,when):
    directory.mkdir(exist_ok=True,parents=True,mode=0o700)
    path=directory/(when.date().isoformat()+'.sqlite3')
    if not path.exists():
        temporary=directory/(path.name+'.tmp')
        temporary.unlink(missing_ok=True)
        db.backup(c,temporary)
        temporary.replace(path)
        for old in sorted(directory.glob('????-??-??.sqlite3'))[:-14]:old.unlink()


def cycle(c,mode,root):
    student.setup(c)
    c.commit()
    stamp=datetime.now(timezone.utc)
    backup(c,root.parent/'datos/backups',stamp)
    submit.process(c)
    last=c.execute("SELECT last_success FROM jobs WHERE name='student_full'").fetchone()
    if mode=='full' or mode=='tick' and (not last or datetime.fromisoformat(last[0])<stamp-timedelta(hours=12)):
        student.refresh(c)
        c.execute("INSERT OR REPLACE INTO jobs VALUES('student_full',?)",(student.now(),))
        c.commit()
        estilos.prune_cache()
    hygiene.maintain(c,stamp,hygiene.send if os.getenv('OSIX_SEND_CONFIRMATIONS')=='1' else None)
    c.commit()
    db.check(c)
    counts=release.publish(c,root)
    heartbeat=os.getenv('OSIX_HEARTBEAT_URL')
    if heartbeat:
        estilos.host(heartbeat)
        subprocess.run(['curl','-q','--proto','=https','--max-time','8','-fs','-o',os.devnull,'--',heartbeat],check=True)
    return counts
