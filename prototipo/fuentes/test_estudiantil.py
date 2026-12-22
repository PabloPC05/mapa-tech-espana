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

    def test_interrupted_request_recovers_without_automatic_billing(self):
        self.c.execute("INSERT INTO extraction_cache VALUES('d','event',NULL,NULL,'3','2000-01-01')")
        evidencia.begin_cycle(self.c)
        self.assertEqual(self.c.execute('SELECT error FROM extraction_cache').fetchone()[0],'Interrupted')
        evidencia.forget_error(self.c,'d','event')
        self.assertFalse(self.c.execute('SELECT * FROM extraction_cache').fetchone())

    def test_cycle_budget_and_cold_backup(self):
        from contextlib import closing
        with TemporaryDirectory() as tmp,patch.dict(os.environ,OSIX_LLM_URL=self.url,OSIX_LLM_CYCLE_LIMIT='1'),patch.object(
                evidencia,'_request',return_value={}) as api:
            path=Path(tmp)/'test.sqlite3'
            with closing(db.connect(path)) as c:
                evidencia.begin_cycle(c)
                c.commit()
                evidencia.analyze(c,'Prueba 1','scope')
                c.rollback()
                evidencia.analyze(c,'Prueba 2','scope')
                api.assert_called_once()
                evidencia.begin_cycle(c)
                c.commit()
                db.backup(c,Path(tmp)/'respaldo')
            with closing(db.connect(Path(tmp)/'respaldo')) as copy:
                evidencia.begin_cycle(copy)
                evidencia.analyze(copy,'Prueba 1','scope')
                api.assert_called_once()
                evidencia.analyze(copy,'Prueba 2','scope')
                self.assertEqual(api.call_count,2)

    def test_deadline_is_not_an_editorial_event_date(self):
        doc=(self.url,self.doc[1]+' Fin de inscripción el 18 de marzo de 2099.',None)
        student.event(self.c,dict(id='futuro',city='Madrid',name='Demo',quote='estudiantes',
                      dates='18 de marzo de 2099'),doc)
        self.assertFalse(release.rows(self.c)['events'])
        self.assertIsNotNone(self.c.execute("SELECT id FROM review_queue WHERE reason='date_review'").fetchone())

    def test_model_cache_survives_source_rollback(self):
        from contextlib import closing
        with TemporaryDirectory() as tmp,patch.dict(os.environ,OSIX_LLM_URL=self.url),patch.object(
                evidencia,'_request',side_effect=TimeoutError) as api:
            path=Path(tmp)/'test.sqlite3'
            for _ in range(2):
                with closing(db.connect(path)) as c:
                    c.execute('SAVEPOINT page')
                    self.assertFalse(evidencia.analyze(c,'Club estudiantil','scope'))
                    c.rollback()
            api.assert_called_once()

    def test_model_private_phone_and_non_event_date(self):
        q='5 de febrero de 2027'
        text='Teléfono +34 (91) 123 45 67. Cierre del registro el '+q
        reply=dict(start=dict(quote=q,value='2027-02-05'),status=dict(quote='registro',value='registro'))
        with patch.dict(os.environ,OSIX_LLM_URL=self.url),patch.object(evidencia,'_request',return_value=reply) as api:
            self.assertFalse(evidencia.analyze(self.c,text,'event'))
            self.assertNotIn('(91)',api.call_args.args[1])
            self.assertIn(q,api.call_args.args[1])

    def test_one_check_per_madrid_day(self):
        stamp=self.time-timedelta(minutes=55)
        with patch.object(estilos,'fetch',side_effect=ValueError('HTTP 503')) as fetch:
            for delta in [0,20,45,75]:
                hygiene.maintain(self.c,stamp+timedelta(minutes=delta))
            self.assertEqual(fetch.call_count,1)
        self.assertEqual(self.c.execute('SELECT http_strikes FROM startups').fetchone()[0],1)

    def test_bad_redirect_rejected_before_fetch(self):
        class Rules:
            def crawl_delay(self,*a):return 0
            def can_fetch(self,*a):return True
        with patch.object(estilos,'policy',return_value=Rules()),patch.object(
                estilos,'request',return_value=('',302,'https://other.example.org/?t%6fken=internal')) as send:
            with self.assertRaises(ValueError):submit.draft('https://host.example.org/','auto')
            send.assert_called_once()

    def test_strict_html_mime(self):
        with patch.object(estilos.socket,'gethostbyname',return_value='8.8.8.8'),patch.object(
                estilos,'limited_output',return_value=b'<title>T</title>\ntext/plain\n200\n\n\n\n'):
            with self.assertRaisesRegex(ValueError,'HTML'):estilos.request(self.url,html=True)

    def test_redact_preserves_iso_and_ticket_ids(self):
        stamp='2027-03-10 10:00'
        ticket='https://www.eventbrite.es/e/test-123456789012'
        self.assertEqual(evidencia.redact(stamp+' '+ticket),stamp+' '+ticket)
        from bs4 import BeautifulSoup
        content='<script>no publicar</script><style>body{}</style><p>Texto</p>'
        self.assertEqual(student.plain(BeautifulSoup(content,'html.parser')),'Texto')

    def test_unknown_health_does_not_consume_expired_invitation(self):
        self.invite()
        with patch.object(estilos,'fetch',side_effect=TimeoutError()):
            hygiene.maintain(self.c,self.time+timedelta(days=31))
        self.assertEqual(len(release.rows(self.c)['startups']),1)
        with patch.object(estilos,'fetch',side_effect=ValueError('HTTP 503')):
            hygiene.maintain(self.c,self.time+timedelta(days=33))
        self.assertFalse(release.rows(self.c)['startups'])

    def test_project_aged_out_without_a_new_read(self):
        student.proof(self.c,'startup',self.project,(self.url,'01/01/2022',None),'datePublished','2022-01-01','01/01/2022')
        hygiene.maintain(self.c,self.time)
        self.assertEqual(self.c.execute("SELECT status_reason FROM startups").fetchone()[0],'historical_source')

    def test_own_poster_does_not_grant_student_eligibility(self):
        from bs4 import BeautifulSoup
        src=dict(id='my-project',scope='osix',organizer='OSIX',organizerQuote='Organiza OSIX',
                 quote='Abierto',name='Jornada',city='Madrid')
        body='Jornada. Organiza OSIX. Abierto a todos. Madrid.'
        student.event(self.c,src,(self.url,body,BeautifulSoup(body,'html.parser')))
        self.assertFalse(release.rows(self.c)['events'])
        self.assertEqual(release.featured(self.c)[0]['name'],'Jornada')

    def test_healthy_after_expiry_starts_new_reconfirmation_period(self):
        self.invite()
        tokens=[]
        with patch.object(estilos,'fetch',return_value='OK'):
            hygiene.maintain(self.c,self.time+timedelta(days=31))
        with patch.object(estilos,'fetch',side_effect=ValueError('HTTP 503')):
            for day in [32,33,34,220,221]:
                hygiene.maintain(self.c,self.time+timedelta(days=day),lambda a,b,t:tokens.append(t))
        self.assertEqual(len(tokens),1)
        self.assertEqual(self.c.execute('SELECT status FROM startups').fetchone()[0],'active')

    def test_before_and_after_date_and_wa(self):
        for text in ['Cierre de solicitudes el 5 de febrero de 2027','5 de febrero de 2027: fin de inscripción',
                     'Publicado el 5 de febrero de 2027','Deadline: 5 de febrero de 2027']:
            a=text.index('5')
            self.assertTrue(evidencia.non_event_date(text,a,a+len('5 de febrero de 2027')))
        for contact in ('https://wa.me/34612345678','https://t.me/+34612345678',
                        'https://sitio.es/persona@uni.es','https://sitio.es/persona%40uni.es'):
            self.assertEqual(evidencia.redact(contact),'[omitido]')

    def test_single_submission(self):
        first=submit.enqueue(self.c,self.url,'event')
        self.assertEqual(first,submit.enqueue(self.c,self.url+'#top','auto'))
        self.assertEqual(self.c.execute('SELECT count(*) FROM submissions').fetchone()[0],1)

    def test_documented_retirement_not_network_disappearance(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/'index.html').write_bytes((student.ROOT.parent/'index.html').read_bytes())
            (root/'historia.html').write_bytes((student.ROOT.parent/'historia.html').read_bytes())
            for name in ['Uno','Dos']:
                body=f'El proyecto {name} recibe premio Aula para estudiantes'
                student.startup(self.c,dict(name=name,university='Universidad',program='Aula',quote='estudiantes',
                    stage='proyecto',stageQuote='proyecto'),(self.url,body,None))
            student.save_event(self.c,'demo',dict(name='Demo',type='Charlas',city='Madrid',url=self.url,
                start='2099-01-10',end='2099-01-10'),None,self.doc,dict(eligibility=('audience','estudiantes')))
            self.assertEqual(release.publish(self.c,root,migrate=True)['startups'],3)
            self.c.execute("UPDATE startups SET status='archived' WHERE id=?",(self.project,))
            with self.assertRaisesRegex(ValueError,'30 %'):release.publish(self.c,root)
            self.c.execute("UPDATE startups SET status_reason='historical_source' WHERE id=?",(self.project,))
            self.assertEqual(release.publish(self.c,root)['startups'],2)

    def test_activity_review_independent_of_directory(self):
        with patch.object(estilos,'fetch'):
            hygiene.maintain(self.c,self.time)
        self.assertEqual(self.c.execute("SELECT status FROM activity_reviews").fetchone()[0],'pending')
        self.assertIsNone(self.c.execute('SELECT last_activity_at FROM organizations').fetchone()[0])

    def test_literal_position_and_revision(self):
        item=dict(name='Demo',type='Charlas',city='Madrid',url=self.url,start='2099-01-10',end='2099-01-10')
        student.save_event(self.c,'session',item,None,self.doc,dict(eligibility=('audience','estudiantes')))
        ident=student.supplement(self.c,'event','session',self.doc,'city','Madrid','Madrid')
        pos=self.c.execute("""SELECT start,stop FROM quote_spans l JOIN revision_evidence r
                ON l.evidence_id=r.evidence_id WHERE r.evidence_id=?""",(ident,)).fetchone()
        self.assertEqual(self.doc[1][slice(*pos)],'Madrid')

    def test_sponsors_removed_from_offer(self):
        item=dict(name='Demo',type='Charlas',city='Madrid',url=self.url,start='2099-01-10',end='2099-01-10')
        for change in [dict(sponsors=['Aula']),{}]:
            student.save_event(self.c,'session',dict(item,**change),None,self.doc,dict(eligibility=('audience','estudiantes')))
        self.assertEqual(json.loads(self.c.execute("SELECT payload FROM events").fetchone()[0])['sponsors'],[])
        self.assertFalse(self.c.execute("SELECT id FROM revisions WHERE status='quarantine'").fetchall())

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

    def test_token_cannot_confirm_archived_project(self):
        token=self.invite()
        self.c.execute("UPDATE startups SET status='archived'")
        self.assertFalse(hygiene.confirm(self.c,token,self.time.isoformat()))
        self.assertIsNone(self.c.execute('SELECT consumed_at FROM confirmations').fetchone()[0])

    def test_repeated_directory_cannot_clear_quarantine(self):
        self.c.execute("UPDATE organizations SET status='quarantine'")
        self.c.execute("UPDATE startups SET status='quarantine'")
        student.organization(self.c,self.doc,'Club','Club','Club de estudiantes')
        student.startup(self.c,dict(name='Demo',university='Universidad',program='Aula',quote='estudiantes',
            stage='proyecto',stageQuote='Proyecto',website=self.url),self.doc)
        for table in ('organizations','startups'):
            self.assertEqual([r[0] for r in self.c.execute('SELECT status FROM '+table)],['quarantine'])

    def test_redact_url_contacts(self):
        for url in ('https://t.me/+34612345678','https://sitio.es/persona@uni.es',
                    'https://sitio.es/persona%40uni.es','https://wa.me/34612345678'):
            with self.subTest(url=url):
                self.assertEqual(evidencia.redact('Ver '+url),'Ver [omitido]')

    def test_partial_meetup_keeps_failure_on_original_channel(self):
        url='https://www.meetup.com/test/'
        student.channel(self.c,self.group,url,self.url)
        def partial(source):
            source['_issues']=['timeout']
            return []
        with patch('conectores.calendar',side_effect=partial):
            student.channels(self.c,dict(events=[]))
        for table in ('organization_channels','monitored'):
            failures=self.c.execute('SELECT failures FROM '+table+' WHERE url=?',(url,)).fetchone()
            self.assertEqual(failures[0],1)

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
        config=dict(id='demo',name='Demo',city='Madrid',quote='estudiantes')
        student.event(self.c,config,self.doc)
        raw=json.dumps({'@type':'Event','name':'Demo','startDate':'2099-06-11','endDate':'2099-06-12',
             'location':{'address':{'addressLocality':'Madrid','addressCountry':'ES'}}})
        soup=BeautifulSoup('<script type="application/ld+json">'+raw+'</script>','html.parser')
        student.event(self.c,config,(*self.doc[:2],soup))
        self.assertEqual([x['start'] for x in release.rows(self.c)['events']],['2099-06-11'])
        student.event(self.c,config,self.doc)
        self.assertEqual([x['start'] for x in release.rows(self.c)['events']],['2099-06-11'])

    def test_multi_day_and_button_evidence(self):
        from bs4 import BeautifulSoup
        quote='Del 26 al 28 de febrero de 2027'
        soup=BeautifulSoup(quote+' <a href="/registro">Inscribirse</a>','html.parser')
        links=evidencia.registration_links(soup,self.url)
        result=dict(start=dict(value='2027-02-26',quote=quote),end=dict(value='2027-02-28',quote=quote),
                    registration=dict(value=self.url+'registro',quote='Inscribirse'))
        with patch.dict(os.environ,OSIX_LLM_URL=self.url),patch.object(evidencia,'_request',return_value=result):
            text=student.plain(soup)
            self.assertEqual(evidencia.analyze(self.c,text,'event',links),result)
            self.assertNotIn('registration',evidencia.analyze(self.c,text,'event'))
            result['end']['value']='2027-02-27'
            self.assertNotIn('start',evidencia.analyze(self.c,text+' otra edición','event'))

    def test_general(self):
        text='Jornada para directores financieros'
        answer=dict(eligibility=dict(value='general',quote=text))
        with patch.dict(os.environ,OSIX_LLM_URL=self.url),patch.object(evidencia,'_request',return_value=answer):
            self.assertEqual(evidencia.analyze(self.c,text,'scope'),answer)

    def test_municipalities(self):
        for name,alias in [('Valencia','València'),('Alicante','Alacant'),('San Sebastián','Donostia'),('Vitoria','Vitoria-Gasteiz')]:
            code=student.town(self.c,name)
            self.assertTrue(code)
            self.assertEqual(code,student.town(self.c,alias))
        self.assertIsNone(student.town(self.c,'Municipio inventado'))

    def test_verified_channel(self):
        src=dict(name='Club',organization_id=self.group,id=student.key(self.group,self.url))
        item={'url':self.url+'evento'}
        self.assertFalse(student.organizer_matches(self.c,src,item))
        student.channel(self.c,self.group,self.url,self.url)
        self.assertTrue(student.organizer_matches(self.c,src,item))
        self.assertFalse(student.organizer_matches(self.c,src,dict(item,organizer='Otra asociación')))
        self.assertFalse(student.organizer_matches(self.c,src,dict(url='https://luma.com/otro')))

    def test_calendar_single_fetch(self):
        import conectores
        url='https://www.meetup.com/test/'
        student.channel(self.c,self.group,url,self.url)
        with patch.object(conectores,'fetch',return_value=('BEGIN:VCALENDAR\nVERSION:2.0\nEND:VCALENDAR',url)) as fetch,patch.object(student,'document') as html:
            student.channels(self.c,dict(events=[]))
            html.assert_not_called()
            fetch.assert_called_once_with(url+'events/ical/')

    def test_expired_without_website(self):
        self.c.execute('UPDATE startups SET website=NULL')
        self.invite()
        hygiene.maintain(self.c,self.time+timedelta(days=31))
        self.assertEqual(self.c.execute('SELECT status_reason FROM startups').fetchone()[0],'expired_no_website')

    def test_nonfatal_heartbeat(self):
        import worker
        with TemporaryDirectory() as temp,patch.dict(os.environ,OSIX_HEARTBEAT_URL=self.url),patch.object(
                worker.subprocess,'run',side_effect=OSError),patch.object(release,'publish',return_value={'events':1}),patch.object(estilos,'fetch'):
            warnings=[]
            self.assertEqual(worker.cycle(self.c,'seed',Path(temp)/'public',warnings),{'events':1})
            self.assertIn('Heartbeat',warnings[0])

    def test_candidate_queued_once(self):
        student.hold(self.c,'startup',self.url+'new','candidate',{'quote':'Startups premiadas'})
        for _ in range(2):student.prepare_candidates(self.c)
        self.assertEqual(self.c.execute('SELECT count(*) FROM submissions').fetchone()[0],1)

    def test_dynamic_ranges_and_conflict_report(self):
        import actualizar, seguimiento, worker
        src=dict(id='demo',name='Demo',city='Madrid',quote='estudiantes',dateMode='range')
        for dates in ['26–28 de febrero de 2099. 26 al 28 de febrero de 2099','12 al 13 de abril de 2099']:
            student.event(self.c,src,(self.url,self.doc[1]+dates,None))
        self.assertFalse(release.rows(self.c)['events'])
        self.assertEqual(tuple(self.c.execute("SELECT status,start FROM events WHERE id='demo'").fetchone()),
                         ('quarantine','2099-02-26'))
        self.c.execute("INSERT INTO jobs VALUES('student_enabled','1')")
        with TemporaryDirectory() as temp,patch.object(actualizar,'REPORT',Path(temp)/'report.json'),patch.object(
                worker,'cycle',return_value={}),patch.dict(os.environ,OSIX_ALERT_HOOK=''):
            actualizar.update(self.c,'tick')
            report=json.loads(actualizar.REPORT.read_text())
            self.assertEqual(report['conflictos'],['demo'])
            self.assertNotIn('fuentes',report)
            self.assertTrue(any('demo' in alert for alert in report['alertas']))

    def test_empty_directory_not_success(self):
        from bs4 import BeautifulSoup
        soup=BeautifulSoup('Asociaciones de estudiantes','html.parser')
        with self.assertRaisesRegex(ValueError,'sin organizaciones'):
            student.directories(self.c,{'adapter':'upm'},(self.url,student.plain(soup),soup))

    def test_news_and_candidate_dates_do_not_become_events(self):
        for label in ('Fecha límite de entrega','Cierre de candidaturas','Submissions close','Última actualización'):
            src=dict(id='demo',name='Demo',city='Madrid',quote='estudiantes',dateMode='day')
            student.event(self.c,src,(self.url,self.doc[1]+' '+label+': 3 de abril de 2099.',None))
            self.assertFalse(release.rows(self.c)['events'])

    def test_overlapping_registration_and_public_event(self):
        import rastreo
        src=dict(id='demo',name='Demo',city='Madrid',quote='estudiantes',dateMode='day')
        q='3 de abril de 2099'
        body=self.doc[1]+' Cierre de candidaturas: '+q+'. Se celebra el '+q+'.'
        student.event(self.c,src,(self.url,body,None))
        spans=self.c.execute("SELECT q.start FROM quote_spans q JOIN evidence e ON e.id=q.evidence_id WHERE e.field_path='start'").fetchall()
        self.assertEqual([r[0] for r in spans],[body.rindex(q)])
        self.c.execute("UPDATE quote_spans SET stop=1")
        with self.assertRaisesRegex(ValueError,'Posición incorrecta'):rastreo.verify_documents(self.c)

    def test_filter_upm(self):
        from bs4 import BeautifulSoup
        html='Asociaciones de estudiantes'+''.join(
            f'<div class="jet-listing-grid__item"><h3 class="jet-listing-dynamic-field__content">{title}</h3></div>'
            for title in ('Club de lectura','Equipo de robótica'))
        soup=BeautifulSoup(html,'html.parser')
        student.directories(self.c,{'adapter':'upm'},(self.url,student.plain(soup),soup))
        names=[r['name'] for r in release.rows(self.c)['organizations']]
        self.assertIn('Equipo de robótica',names)
        self.assertNotIn('Club de lectura',names)

    def test_aliases_one_city_and_literal_evidence(self):
        import campus_sources
        from bs4 import BeautifulSoup
        student.event(self.c,dict(id='demo',name='Demo',city='Valencia',quote='estudiantes',organization=self.group),
                      (self.url,'Demo para estudiantes en Valencia',None))
        url=self.url+'regional/'
        text='Final regional. Se celebrará del 5 al 6 de febrero de 2099 en València.'
        src=dict(name='Final regional',url=url,index=url,audience=(url,'Estudiantes','Estudiantes'))
        campus_sources.regional(self.c,src,(url,text,BeautifulSoup(text,'html.parser')))
        row=self.c.execute("SELECT value_json,quote FROM evidence WHERE field_path='city' AND source_url=?",(url,)).fetchone()
        self.assertEqual((json.loads(row[0]),row[1]),('Valencia','València'))
        with TemporaryDirectory() as temp:
            root=Path(temp)
            (root/'index.html').write_text('<a href="agenda/">Agenda</a>')
            counts=release.publish(self.c,root,migrate=True)
            self.assertEqual(counts['events'],2)
            self.assertEqual([x.name for x in (root/'agenda/ciudades').iterdir()],['valencia'])
            manifest=root/'manifest.json'
            before=manifest.read_bytes()
            for name,info in json.loads(before)['files'].items():self.assertEqual(name,info['path'])
            release.publish(self.c,root)
            self.assertEqual(manifest.read_bytes(),before)
