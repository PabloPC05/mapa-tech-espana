"""Ensaya el nuevo ámbito sobre una copia y conmuta solo tras auditarla."""
from argparse import ArgumentParser
from contextlib import closing
from datetime import datetime,timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import json,sqlite3,shutil
import actualizar,db,student,release,hygiene
from seguimiento import ROOT,DATA


def migrate(apply=False):
    live=DATA/'agenda.sqlite3'
    with actualizar.lock(),TemporaryDirectory(dir=DATA) as directory:
        work=Path(directory)
        if json.loads((ROOT/'agenda.json').read_text()).get('schemaVersion')==2:
            raise SystemExit('El catálogo ya es v2. Usa actualizar.py --tick o --full.')
        with closing(db.connect(live)) as src:
            db.backup(src,work/'catalog.sqlite3')
            if apply:db.backup(src,DATA/('before-student-'+datetime.now().strftime('%Y%m%d-%H%M%S')+'.sqlite3'))
        for filename in ['agenda.json','index.html','historia.html','marcas.json','paletas.json']:
            shutil.copy2(ROOT/filename,work/filename)
        with closing(db.connect(work/'catalog.sqlite3')) as c:
            student.setup(c)
            attempt=student.refresh(c)
            if not attempt['completo']:print('Rastreo incompleto',attempt['gruposFallidos'])
            hygiene.maintain(c,datetime.now(timezone.utc))
            c.commit()
            db.check(c)
            counts=release.publish(c,work,migrate=True)
            print('Antes',len(json.loads((ROOT/'agenda.json').read_text())['events']),'Después',counts)
            if not apply:return
            c.execute("INSERT OR REPLACE INTO jobs VALUES('student_enabled',?)",(student.now(),))
            if attempt['completo']:c.execute("INSERT OR REPLACE INTO jobs VALUES('student_full',?)",(student.now(),))
            c.commit()
            with closing(sqlite3.connect(live)) as dest:
                c.backup(dest)
                db.check(dest)
            release.publish(c,ROOT,migrate=True)


if __name__=='__main__':
    parser=ArgumentParser()
    parser.add_argument('--apply',action='store_true')
    migrate(parser.parse_args().apply)
