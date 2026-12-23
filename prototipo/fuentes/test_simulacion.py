"""Pruebas con el reloj parado, sin conectividad ni cambios en el árbol público."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import timedelta
from pathlib import Path
from threading import Event
from unittest import TestCase, expectedFailure
from unittest.mock import patch
import errno
import json
import os
import signal
import sqlite3

import actualizar
import auditar
import db
import hygiene
import operacion
import release
import simulacion as sim
import student
import worker


class Scenarios(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.feeds, _ = sim.adapters()
        _, cls.unread = sim.adapters(stress=True)
        assert len(cls.feeds[0]['events']) == 2
        assert any(e['eventState']=='postponed' for e in cls.feeds[2]['events'])

    def test_short(self):
        result = sim.run(12)
        self.assertEqual(result['ciclos'],24)
        self.assertEqual(result['eventos'],3)
        self.assertEqual(result['incidencias']['Tres o más rastreos incompletos'],1)

    @expectedFailure
    def test_removed_date(self):
        # ediciones.ingest devuelve sin suspender la fecha anterior si no hay fechas.
        self.assertFalse(any(e['start'] for e in self.feeds[-1]['events'] if e['name']=='Encuentro'))

    @expectedFailure
    def test_postponed_then_cancelled(self):
        # canales.change busca por start, que el aplazamiento puso a NULL.
        self.assertEqual([e['name'] for e in self.feeds[-1]['cancelled']],['Taller Linux'])

    @expectedFailure
    def test_rotation(self):
        # canales.fair relega los canales de una plataforma detrás de 60 dominios.
        self.assertFalse(self.unread, 'Raíces vivas sin leer al cabo de 48 horas')


class Restart(TestCase):
    def setUp(self):
        tmp = sim.temporary()
        self.addCleanup(tmp.cleanup)
        self.web = sim.Web()
        env = sim.sandbox(Path(tmp.name),self.web)
        self.root = env.__enter__()
        self.addCleanup(env.__exit__,None,None,None)
        self.path = self.root.parent/'datos/agenda.sqlite3'
        self.step()

    def step(self):
        with actualizar.lock(), closing(db.connect(self.path)) as c:
            worker.cycle(c,'tick',self.root)
            db.check(c)
        self.assertFalse(auditar.audit(root=self.root)['errores'])
        return sim.published(self.root)

    def test_repairs_without_new_crawl(self):
        old = sim.published(self.root)
        html = self.root/'agenda/eventos'/old['events'][0]['id']/'index.html'
        note = self.root/'agenda/nota.txt'
        note.write_text('Conservar')
        html.unlink()
        (self.root/'agenda.json').write_text('{"schemaVersion":2,"events":[]}')
        (self.root/'organizaciones.json').write_text('{')
        (self.root/'sitemap.xml').write_text('<urlset/>')
        with patch.object(student,'refresh') as refresh:
            self.assertEqual(self.step(),old)
            refresh.assert_not_called()
        self.assertIn(old['events'][0]['id'],(self.root/'sitemap.xml').read_text())
        self.assertEqual(note.read_text(),'Conservar')
        self.assertFalse(any(f.is_symlink() for f in self.root.rglob('*')))

    def test_process_death(self):
        # SIGKILL sin conexiones heredadas. Se comprueba lo que lee campus.js
        # antes del reinicio y también todos los espejos planos tras el tick.
        points = [(db,'backup',True,''),(student,'monitored',False,''),(release,'generate',True,'')]
        points += [(release.publicacion,'atomic',after,path) for path,after in [
            ('versiones/',True),('agenda.json',True),('agenda/index.html',True),
            ('sitemap.xml',True),('manifest.json',False),('manifest.json',True)]]
        for day,(module,name,after,path) in enumerate(points,10):
            with self.subTest(point=name,after=after,path=path):
                previous = sim.published(self.root)['revision']
                self.web.stamp = sim.START+timedelta(days=day)
                pid = os.fork()
                if not pid:
                    original = getattr(module,name)
                    def die(*args,**kwargs):
                        if path:
                            file = Path(args[0])
                            if not file.is_relative_to(self.root) or not file.relative_to(self.root).as_posix().startswith(path):
                                return original(*args,**kwargs)
                        if after:original(*args,**kwargs)
                        os.kill(os.getpid(),signal.SIGKILL)
                    try:
                        with patch.object(module,name,die):
                            self.step()
                    finally:
                        os._exit(1)
                self.assertEqual(os.waitstatus_to_exitcode(os.waitpid(pid,0)[1]),-signal.SIGKILL)
                self.assertEqual(sim.published(self.root,mirrors=False)['revision']!=previous,
                                 path=='manifest.json' and after)
                self.web.stamp += timedelta(minutes=5)
                if name in ('generate','atomic'):
                    with patch.object(student,'refresh') as refresh:
                        recovered = self.step()
                        refresh.assert_not_called()
                else:
                    recovered = self.step()
                self.assertNotEqual(recovered['revision'],previous)
                self.assertFalse(list((self.path.parent/'backups').glob('*.tmp')))
                self.assertEqual(len(list((self.root/'versiones').iterdir())),2)
                self.assertTrue((self.root/'versiones'/previous/'agenda.json').is_file())

    def test_disk_full_and_exclusive_writer(self):
        previous = sim.published(self.root)
        self.web.stamp += timedelta(days=1)
        with closing(db.connect(self.path)) as c, closing(db.connect(self.path)) as other:
            c.execute('PRAGMA busy_timeout=1')
            other.execute('BEGIN EXCLUSIVE')
            with self.assertRaises(sqlite3.OperationalError):
                worker.cycle(c,'tick',self.root)
            other.rollback()
            self.assertEqual(sim.published(self.root),previous)
            # SQLITE_FULL real durante la escritura, sin llenar el disco del equipo.
            pages = c.execute('PRAGMA page_count').fetchone()[0]
            c.execute(f'PRAGMA max_page_count={pages}')
            def overflow(conn, stamp):
                conn.execute("INSERT INTO documents VALUES('overflow',zeroblob(4000000))")
            with patch.object(hygiene,'retain',overflow),self.assertRaisesRegex(sqlite3.OperationalError,'full'):
                worker.cycle(c,'tick',self.root)
            db.check(c)
        atomic = release.publicacion.atomic
        def fail(path,data):
            if path==self.root/'manifest.json':raise OSError(errno.ENOSPC,'lleno')
            atomic(path,data)
        with patch.object(release.publicacion,'atomic',fail),self.assertRaises(OSError):
            self.step()
        self.assertEqual(sim.published(self.root,mirrors=False),previous)
        self.assertNotEqual(self.step()['revision'],previous['revision'])

    def test_lock(self):
        self.web.stamp += timedelta(hours=12)
        entered, resume = Event(), Event()
        refresh = student.refresh
        def wait(c):
            entered.set()
            self.assertTrue(resume.wait(5))
            return refresh(c)
        with patch.object(student,'refresh',side_effect=wait) as calls, ThreadPoolExecutor(2) as pool:
            first = pool.submit(self.step)
            self.assertTrue(entered.wait(5))
            second = pool.submit(self.step)
            resume.set()
            self.assertEqual(first.result(),second.result())
            self.assertEqual(calls.call_count,1)

    def test_silent_extractor_then_drought_overlapping_http_incident(self):
        # El HTML responde con 200 pero ya no hay convocatorias reconocibles.
        # Una segunda incidencia durante la sequía no debe volver a notificarla.
        original = self.web.response
        def response(url):
            if url == sim.CLUB and self.web.day<34:
                return 200,'','<main>Estamos renovando nuestra web</main>'
            if url == sim.PROGRAM and 31<=self.web.day<33:
                return 503,'','Mantenimiento'
            if url == sim.LAB:
                return 200,'','<h1>Seminarios de IA</h1>'
            return original(url)
        self.web.response = response
        with closing(db.connect(self.path)) as c:
            for day in (1,1.5,2,29.5,30,31,31.5,32,33,34):
                self.web.stamp = sim.START+timedelta(days=day)
                actualizar.update(c,'tick')
                active = actualizar.read_report()['alertas']
                self.assertEqual(any('website: tres rastreos' in s for s in active),2<=day<34)
                self.assertEqual(operacion.DROUGHT in active,30<=day<34)
        notices = [notice for batch in self.web.sent for notice in batch]
        self.assertEqual(notices.count(operacion.DROUGHT),1)
        self.assertEqual(sum('website: tres rastreos' in s for s in notices),1)
        self.assertIn('program '+sim.PROGRAM+': fallo persistente',notices)

    def test_clock_jump(self):
        self.web.stamp += timedelta(days=45)
        for event in self.step()['events']:
            self.assertGreaterEqual(event['end'],str(self.web.stamp.date()))
        self.web.stamp -= timedelta(days=4)
        self.web.reads.clear()
        self.step()
        self.assertIn(sim.CLUB,self.web.reads)


class Maintenance(TestCase):
    def setUp(self):
        self.c = db.connect(':memory:')
        self.addCleanup(self.c.close)
        student.setup(self.c)
        self.c.create_function('current_timestamp',0,lambda:sim.START.isoformat())

    def organization(self,ident,text='Club de estudiantes'):
        with patch.object(student,'now',lambda:sim.START.isoformat()):
            return student.organization(self.c,(sim.CLUB,text,None),'Club','Club','Club de estudiantes',ident=ident)

    def test_audit_and_retention(self):
        c = self.c
        for ident in ('live','archived'):
            for i in range(3):
                self.organization(ident,'Club de estudiantes. Novedad '+str(i))
        c.execute("UPDATE organizations SET status='archived' WHERE id='archived'")
        c.execute("INSERT INTO documents VALUES('unused','sin uso')")
        c.execute("INSERT INTO documents VALUES('open','privado')")
        c.execute("""INSERT INTO submissions(id,url,draft_json) VALUES('open','https://alta.example/',
                   '{"sha256":"open"}')""")
        c.execute("INSERT INTO extraction_cache VALUES('digest','event','[1]',NULL,'1',?)",(sim.START.isoformat(),))
        c.commit()
        later = sim.START+timedelta(days=200)
        hygiene.retain(c,later)
        c.rollback()
        self.assertEqual(c.execute('SELECT count(*) FROM evidence').fetchone()[0],12)
        for _ in range(2):
            hygiene.retain(c,later)
            c.commit()
        self.assertEqual(dict(c.execute('SELECT organization_id,count(*) FROM evidence GROUP BY 1')),
                         {'live':6,'archived':2})
        self.assertEqual(c.execute('SELECT count(*) FROM revision_evidence').fetchone()[0],8)
        self.assertEqual(c.execute('SELECT count(*) FROM documents').fetchone()[0],4)
        self.assertEqual(c.execute('SELECT result_json FROM extraction_cache').fetchone()[0],'{}')
        self.assertFalse(c.execute("SELECT 1 FROM documents WHERE digest='unused'").fetchone())
        for sql in ("DELETE FROM revisions","UPDATE revisions SET payload='{}'",
                    "UPDATE evidence SET quote='otro'","DELETE FROM evidence WHERE organization_id='live'"):
            with self.assertRaises(sqlite3.IntegrityError):c.execute(sql)
        db.check(c)

    def test_directory_presence_and_missing_activity(self):
        c = self.c
        for ident in ('absent','listed','known'):
            self.organization(ident)
        later = sim.START+timedelta(days=560)
        c.execute("UPDATE organizations SET last_activity_at='2026-01-10' WHERE id='known'")
        c.execute("UPDATE organizations SET verified_at=?",(later.isoformat(),))
        student.monitored(c,dict(url=sim.DIRECTORY,adapter='directory'),None)
        c.execute("DELETE FROM observations WHERE id!='listed'")
        operacion.record(c,later,dict(completo=True),dict(events=0))
        hygiene.maintain(c,later)
        self.assertEqual(dict(c.execute('SELECT id,status_reason FROM organizations')),
                         {'absent':'activity_unverified','listed':None,'known':'no_activity'})
        self.assertEqual(len(release.rows(c)['organizations']),2)
        c.execute("UPDATE organizations SET last_activity_at=? WHERE id='absent'",(str(later.date()),))
        hygiene.maintain(c,later)
        self.assertIsNone(c.execute("SELECT status_reason FROM organizations WHERE id='absent'").fetchone()[0])

    def test_undated(self):
        c = self.c
        ident = self.organization('org')
        for key,expected in [('month','abril de 2027'),('unknown','Año por confirmar')]:
            item = dict(name='Taller',type='Talleres',city='Madrid',url=sim.CLUB,expected=expected)
            student.save_event(c,key,item,ident,(sim.CLUB,'Club',None),dict(eligibility=('organizer','Club')))
        old = release.rows(c)['events']
        self.assertEqual(len(old),2)
        for days,count in [(119,2),(120,1),(181,0)]:
            stamp = sim.START+timedelta(days=days)
            hygiene.maintain(c,stamp)
            rows = release.rows(c)['events']
            self.assertEqual(len(rows),count)
            release.guard(c,'events',old,rows,stamp)

    def test_established_feed_only_and_bounded_summary(self):
        c = self.c
        stamp = sim.START.isoformat()
        c.executemany("INSERT INTO monitored VALUES(?,'sitemap',?,NULL,'HTTP 404',4)",
                      [(sim.CLUB+str(n),stamp) for n in range(500)])
        c.execute("INSERT INTO monitored VALUES(?,'feed',?,?,'HTTP 404',3)",(sim.CLUB,stamp,stamp))
        report = {}
        operacion.health(c,sim.START,report)
        self.assertEqual(report['alertas'],['feed '+sim.CLUB+': fallo persistente'])
        self.assertLess(len(json.dumps(report)),1000)
