"""Regresiones de migración, trazabilidad y separación de la agenda pública."""
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import sqlite3
import unittest
from unittest.mock import patch

import actualizar
import db
import seguimiento as s
from test_support import verify


ROW=dict(id='session',name='Taller',url='https://example.org/taller',city='Madrid',
         start='2099-01-02',end='2099-01-02',type='Talleres')


def legacy(path, row=ROW):
    with closing(sqlite3.connect(path)) as c:
        c.executescript((db.ROOT/'legacy.sql').read_text())
        data=json.dumps(row)
        c.execute("""INSERT INTO events VALUES('session','Talleres','confirmed','2099-01-02',
                    '2099-01-02',?,'2026-01-01','2099-01-02',2,'Timeout')""",(data,))
        c.execute("INSERT INTO history VALUES(7,'session','2026-01-01',?)",(data,))
        c.execute("INSERT INTO sources(source_id,kind,url) VALUES('site','ical','https://example.org')")
        c.execute("INSERT INTO source_events VALUES('site','session',NULL)")
        c.commit()


class Migration(unittest.TestCase):
    def test_backup_restore_and_idempotence(self):
        with TemporaryDirectory() as folder:
            original,copy,restored=[Path(folder)/f for f in ('catalog','copy','restored')]
            legacy(original)
            with closing(sqlite3.connect(original)) as c:
                db.backup(c,copy)
                with self.assertRaises(FileExistsError):db.backup(c,copy)
            for _ in range(2):
                with closing(db.connect(original)) as c:
                    self.assertEqual(c.execute('PRAGMA user_version').fetchone()[0],2)
                    self.assertEqual(c.execute('PRAGMA foreign_keys').fetchone()[0],1)
                    self.assertEqual(c.execute('SELECT count(*) FROM revisions').fetchone()[0],1)
                    self.assertEqual(c.execute('SELECT event_id FROM source_records').fetchone()[0],'session')
                    item=c.execute('SELECT * FROM events').fetchone()
                    self.assertEqual(item['checked_at'],'2026-01-01')
                    self.assertIsNone(item['verified_at'])
                    self.assertEqual(item['status'],'quarantine')
                    self.assertEqual(item['failures'],2)
                    self.assertEqual(s.snapshot(c)['events'],[])
                    db.check(c)
            with closing(sqlite3.connect(copy)) as c:
                db.backup(c,restored)
            with closing(sqlite3.connect(restored)) as c:
                self.assertEqual(c.execute('PRAGMA user_version').fetchone()[0],0)
                self.assertEqual(c.execute('SELECT revision FROM history').fetchone()[0],7)
                self.assertEqual(c.execute('SELECT name FROM event_details').fetchone()[0],'Taller')

    def test_rollback_invalid_migration(self):
        with TemporaryDirectory() as folder:
            file=Path(folder)/'catalog'
            legacy(file,{'name':'Sin URL'})
            with self.assertRaises(sqlite3.IntegrityError):db.connect(file)
            with closing(sqlite3.connect(file)) as c:
                self.assertEqual(c.execute('PRAGMA user_version').fetchone()[0],0)
                self.assertEqual(c.execute('SELECT name FROM event_details').fetchone()[0],'Sin URL')
                self.assertFalse(c.execute("SELECT 1 FROM sqlite_master WHERE name='organizations'").fetchone())

    def test_relations_and_evidence(self):
        with closing(db.connect(':memory:')) as c:
            c.execute("""INSERT INTO organizations(id,name,kind,source_url)
                        VALUES('group','Test','club','https://example.org')""")
            c.execute("""INSERT INTO startups(id,name,source_url,status)
                        VALUES('project','Test','https://example.org','quarantine')""")
            with self.assertRaises(sqlite3.IntegrityError):
                c.execute("UPDATE startups SET stage='publicada'")
            with self.assertRaises(sqlite3.IntegrityError):
                c.execute("UPDATE organizations SET status='active',checked_at='2026',verified_at='2026'")
            with self.assertRaises(sqlite3.IntegrityError):
                c.execute("INSERT INTO startup_organizations VALUES('absent','group','mentor')")
            c.execute("INSERT INTO startup_organizations VALUES('project','group','mentor')")
            with self.assertRaises(sqlite3.IntegrityError):
                c.execute("""INSERT INTO evidence(organization_id,field_path,value_json,source_url,fetched_at,document_sha256,method)
                         VALUES('group','eligibility','true','https://example.org','2026',?,'literal')""",('a'*64,))

    def test_preserve_approved_update(self):
        with closing(db.connect(':memory:')) as c:
            s.put(c,ROW)
            self.assertEqual(s.snapshot(c)['events'],[])
            verify(c,'session')
            c.execute("INSERT INTO startups(id,name,source_url,origin_event_id) VALUES('p','Proyecto','https://example.org','session')")
            for _ in range(2):
                s.put(c,dict(ROW,name='Cambio no verificado'))
            self.assertEqual(s.snapshot(c)['events'][0]['name'],'Taller')
            self.assertEqual(c.execute("SELECT count(*) FROM revisions WHERE status='quarantine'").fetchone()[0],1)
            s.put(c,ROW)
            self.assertEqual(c.execute("SELECT status FROM events").fetchone()[0],'active')
            c.execute("UPDATE events SET state='past'")
            self.assertEqual(c.execute("SELECT status FROM events").fetchone()[0],'archived')

    def test_conflict_recorded(self):
        with closing(db.connect(':memory:')) as c:
            first=dict(ROW,sourceId='uid')
            second=dict(first,start='2099-01-03',end='2099-01-03')
            s.merge(c,[first,second],'demo')
            self.assertEqual(c.execute("SELECT count(*) FROM submissions WHERE status='quarantine'").fetchone()[0],2)
            self.assertFalse(c.execute('SELECT 1 FROM events').fetchone())

    def test_no_automatic_scope_change(self):
        with TemporaryDirectory() as tmp:
            file=Path(tmp)/'agenda.json'
            file.write_text('{"scope":"community","events":[]}')
            with self.assertRaisesRegex(ValueError,'aprobación'):
                actualizar.preflight(dict(scope='student',events=[]),file.parent)
            self.assertEqual(json.loads(file.read_text())['scope'],'community')

    def test_new_edition_at_known_venue(self):
        with closing(db.connect(':memory:')) as c:
            s.put(c,dict(ROW,city='Barcelona',place={'venue':'Fira Gran Via · Acceso Norte'}))
            s.review_locations(c)
            row=json.loads(c.execute("SELECT payload FROM events").fetchone()[0])
            self.assertEqual(row['place']['address'],'Carrer del Foc, 37')
