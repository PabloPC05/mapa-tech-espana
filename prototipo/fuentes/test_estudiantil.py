from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import json, os
import db, estilos, evidencia, hygiene, release, student, submit


class Catalog(TestCase):
    def setUp(self):
        self.c=db.connect(':memory:')
        self.addCleanup(self.c.close)
        student.setup(self.c)
        self.url='https://example.org/'
        self.doc=(self.url,'Club de estudiantes, Madrid. Demo del programa Aula. Proyecto Aula.',None)
        self.group=student.organization(self.c,self.doc,'Club','Club','Club de estudiantes')
        student.startup(self.c,dict(name='Demo',university='Universidad',program='Aula',quote='estudiantes',
            stage='proyecto',stageQuote='Proyecto',website=self.url),self.doc)
        self.project=self.c.execute('SELECT id FROM startups').fetchone()[0]
        self.time=datetime(2027,1,1,tzinfo=timezone.utc)

    def test_literal_and_cache(self):
        with self.assertRaises(ValueError):
            student.proof(self.c,'organization',self.group,self.doc,'city','Toledo','Toledo')
        result={'eligibility':dict(value='student',quote='estudiantes'),'category':dict(value='CTF',quote='Falso')}
        with patch.dict(os.environ,OSIX_LLM_URL=self.url),patch.object(evidencia,'_request',return_value=result) as api:
            for _ in range(2):
                self.assertEqual(list(evidencia.analyze(self.c,self.doc[1],'scope')),['eligibility'])
            api.assert_called_once()

    def test_only_draft(self):
        for url in ('http://example.org','https://127.0.0.1/','https://foo.local/','https://a:b@example.org/'):
            with self.assertRaises(ValueError):submit.enqueue(self.c,url,'event')
        submit.enqueue(self.c,self.url,'organization')
        with patch.object(estilos,'fetch',return_value=('<h1>Club de estudiantes</h1>',self.url)):
            submit.process(self.c)
        status,draft=self.c.execute('SELECT status,draft_json FROM submissions').fetchone()
        self.assertEqual(status,'quarantine')
        self.assertEqual(json.loads(draft)['fields']['name']['value'],'Club de estudiantes')
        self.assertEqual(self.c.execute('SELECT count(*) FROM organizations').fetchone()[0],1)

    def invite(self):
        self.c.execute("UPDATE startups SET reconfirm_due_at='2026-01-01'")
        self.c.execute("INSERT INTO startup_contacts VALUES(?,'test@example.org','2026-01-01')",(self.project,))
        tokens=[]
        with patch.object(estilos,'fetch',side_effect=ValueError('HTTP 503')):
            for day in range(3):
                hygiene.maintain(self.c,self.time+timedelta(days=day),lambda a,b,t:tokens.append(t))
        self.assertEqual(len(tokens),1)
        self.assertEqual(self.c.execute('SELECT status FROM startups').fetchone()[0],'active')
        return tokens[0]

    def test_confirmation_single_use(self):
        token=self.invite()
        self.assertTrue(hygiene.confirm(self.c,token,self.time.isoformat()))
        self.assertFalse(hygiene.confirm(self.c,token,self.time.isoformat()))

    def test_aging(self):
        token=self.invite()
        self.c.execute("UPDATE organizations SET last_activity_at='2023-02-01'")
        later=self.time+timedelta(days=31)
        self.assertFalse(hygiene.confirm(self.c,token,later.isoformat()))
        with patch.object(estilos,'fetch',side_effect=ValueError('HTTP 503')):
            hygiene.maintain(self.c,later)
        self.assertFalse(release.rows(self.c)['startups'])
        self.assertFalse(release.rows(self.c)['organizations'])

    def test_preflight(self):
        student.event(self.c,dict(id='demo',name='Demo',city='Madrid',quote='estudiantes',organization=self.group),self.doc)
        with TemporaryDirectory() as temp:
            root=Path(temp)
            (root/'index.html').write_text('<a href="agenda/">Agenda</a>')
            release.publish(self.c,root,migrate=True)
            before=(root/'manifest.json').read_bytes()
            for name,info in json.loads(before)['files'].items():
                self.assertEqual((root/info['path']).read_bytes(),(root/name).read_bytes())
            self.c.execute("UPDATE startups SET status='archived'")
            with self.assertRaisesRegex(ValueError,'30 %'):release.publish(self.c,root)
            self.assertEqual(before,(root/'manifest.json').read_bytes())

    def test_from_directory_and_cancellation(self):
        from bs4 import BeautifulSoup
        row={'@type':'Event','name':'Taller de Linux','startDate':'2099-06-11','endDate':'2099-06-11',
             'organizer':{'@type':'Organization','name':'Club'},'url':self.url,
             'location':{'address':{'addressLocality':'Madrid','addressCountry':'ES'}}}
        source=dict(name='Club',organization_id=self.group,kind='website')
        def ingest():
            raw=json.dumps(row)
            soup=BeautifulSoup('<script type="application/ld+json">'+raw+'</script>','html.parser')
            student.structured(self.c,source,(self.url,'',soup))
        ingest()
        ingest()
        self.assertEqual(len(release.rows(self.c)['events']),1)
        self.assertEqual(self.c.execute("SELECT count(*) FROM evidence WHERE method='structured' AND field_path='eligibility'").fetchone()[0],1)
        row['eventStatus']='https://schema.org/EventCancelled'
        ingest()
        self.assertFalse(release.rows(self.c)['events'])
        self.assertEqual(len(release.cancellations(self.c)),1)

    def test_backup_restores_identifiers(self):
        import worker
        with TemporaryDirectory() as temp:
            root=Path(temp)
            self.c.commit()
            worker.backup(self.c,root,self.time)
            restored=db.connect(next(root.glob('*.sqlite3')))
            self.addCleanup(restored.close)
            db.check(restored)
            self.assertEqual(release.rows(restored),release.rows(self.c))

    def test_no_archive_without_email(self):
        self.c.execute("UPDATE startups SET reconfirm_due_at='2026-01-01'")
        with patch.object(estilos,'fetch',side_effect=ValueError('HTTP 503')):
            for day in (0,1,2,40):hygiene.maintain(self.c,self.time+timedelta(days=day))
        self.assertEqual(len(release.rows(self.c)['startups']),1)

    def test_submit_http(self):
        import intake
        from io import BytesIO
        from email.message import Message
        from unittest.mock import Mock
        handler=Mock()
        handler.path='/api/submit'
        handler.server.server_port=8753
        handler.client_address=('127.0.0.1',1)
        handler.headers=Message()
        handler.headers['Content-Type']='application/json'
        handler.wfile=BytesIO()
        data=json.dumps(dict(url=self.url,kind='startup')).encode()
        handler.rfile=BytesIO(data)
        handler.headers['Content-Length']=str(len(data))
        self.assertEqual(intake.receive(handler),403)
        handler.headers['Origin']='http://127.0.0.1:8753'
        with TemporaryDirectory() as temp:
            path=Path(temp)/'test.sqlite3'
            c=db.connect(path)
            self.addCleanup(c.close)
            with patch.object(submit,'DATABASE',path),patch.object(estilos,'fetch') as fetch:
                self.assertIsNone(intake.receive(handler))
                handler.send_response.assert_called_once_with(202)
                fetch.assert_not_called()
            self.assertEqual(c.execute('SELECT status FROM submissions').fetchone()[0],'queued')
            self.assertFalse(c.execute('SELECT * FROM startups').fetchall())

    def test_verified_date_without_duplicate(self):
        from bs4 import BeautifulSoup
        # Mencionar al club no demuestra a quién se dirige la convocatoria.
        self.doc=(self.url,'Demo para estudiantes, Madrid.',None)
        config=dict(id='demo',name='Demo',city='Madrid',quote='estudiantes')
        student.event(self.c,config,self.doc)
        raw=json.dumps({'@type':'Event','name':'Demo','startDate':'2099-06-11','endDate':'2099-06-12',
             'location':{'address':{'addressLocality':'Madrid','addressCountry':'ES'}}})
        soup=BeautifulSoup('<script type="application/ld+json">'+raw+'</script>','html.parser')
        student.event(self.c,config,(*self.doc[:2],soup))
        self.assertEqual([x['start'] for x in release.rows(self.c)['events']],['2099-06-11'])
        student.event(self.c,config,self.doc)
        self.assertEqual([x['start'] for x in release.rows(self.c)['events']],['2099-06-11'])
