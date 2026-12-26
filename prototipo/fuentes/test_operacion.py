"""Simulaciones aisladas. Sin red, SMTP ni escrituras en el catálogo del repositorio."""
from contextlib import redirect_stdout
from datetime import datetime,timedelta,timezone
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from bs4 import BeautifulSoup
import json,os
import actualizar,auditar,db,estilos,evidencia,hygiene,operacion,release,revision,seguimiento,student,submit,worker

URL='https://example.org/'
BASE=datetime(2026,12,23,12,tzinfo=timezone.utc)


def doc(html,url=URL):
    soup=BeautifulSoup(html,'html.parser')
    return url,student.plain(soup),soup


class Operation(TestCase):
    def setUp(self):
        self.c=c=db.connect(':memory:')
        self.addCleanup(c.close)
        student.setup(c)
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)/'site'
        self.root.mkdir()
        (self.root/'index.html').write_text('<a href="agenda/">Agenda</a>')
        self.config=self.root/'sources'
        self.config.write_text(json.dumps(dict(directories=[],events=[],startups=[],watch=[
            dict(url=URL,adapter='program')])))
        for p in (patch.object(student,'CONFIG',self.config),patch.dict(os.environ,{},clear=True),
                  patch.object(estilos,'HTTP_CACHE',self.root/'cache'),
                  patch.object(estilos,'fetch',side_effect=AssertionError('Red no permitida'))):
            p.start()
            self.addCleanup(p.stop)
        self.doc=doc('Club de estudiantes, Madrid. Demo del programa Aula. Proyecto Aula.')
        self.org=student.organization(c,self.doc,'Club','Club','Club de estudiantes')
        student.startup(c,dict(name='Demo',university='Universidad',program='Aula',quote='estudiantes',
            stage='proyecto',stageQuote='Proyecto'),self.doc)
        self.event('e','2027-01-19')
        c.commit()

    def event(self,ident,day):
        item=dict(id=ident,name='Taller '+ident,city='Madrid',url=URL+ident,type='Talleres',start=day,end=day)
        with patch.object(seguimiento,'today',return_value='2026-12-23'):
            seguimiento.put(self.c,item)
        self.c.execute("UPDATE events SET timezone='Europe/Madrid',eligibility='audience' WHERE id=?",(ident,))
        raw=json.dumps(item)+' estudiantes'
        student.verify(self.c,'event',ident,(item['url'],raw,None),
                       dict(eligibility=('audience','estudiantes'),end=(day,day)))

    def publish(self):
        return release.publish(self.c,self.root,migrate=True,stamp=BASE)

    def test_school_filter_only_affects_publication(self):
        self.c.execute("UPDATE events SET payload=json_set(payload,'$.nivel','escolar') WHERE id='e'")
        self.event('fp','2027-01-20')
        self.c.execute("UPDATE events SET payload=json_set(payload,'$.nivel','fp') WHERE id='fp'")
        self.assertEqual(self.publish()['events'],1)
        self.assertEqual(release.rows(self.c)['events'][0]['nivel'],'fp')
        self.assertEqual(self.c.execute("SELECT count(*) FROM events WHERE status='active'").fetchone()[0],2)
        with patch.dict(os.environ,{'OSIX_ESCOLAR':'1'}):
            self.assertEqual(self.publish()['events'],2)
        # Una publicación anterior con fichas escolares no bloquea su retirada.
        self.assertEqual(self.publish()['events'],1)

    def test_preuniversity_is_recognised_without_level(self):
        def hidden(name,quote=None):
            self.c.execute('SAVEPOINT q')
            try:
                if quote:self.c.execute("""INSERT INTO evidence(event_id,field_path,value_json,source_url,fetched_at,document_sha256,method,quote)
                    VALUES('e','eligibility','"audience"','https://example.org/','2026-12-24',?,'literal',?)""",('0'*64,quote))
                return release.excluded(self.c,'e',dict(name=name))
            finally:
                self.c.execute('ROLLBACK TO q')
                self.c.execute('RELEASE q')
        self.assertTrue(hidden('IV Olimpiada Informática de Granada'))
        self.assertTrue(hidden('Olimpíada Informàtica de les Illes Balears'))
        self.assertTrue(hidden('Concurso de Robótica','dirigido a centros educativos de Educación Secundaria'))
        self.assertFalse(hidden('Olimpiada Universitaria de Programación'))
        self.assertFalse(hidden('Hackathon','para bachillerato, FP y universidad'))
        self.assertFalse(hidden('Hackathon','dirigido a estudiantes'))
        self.assertFalse(hidden('HackUDC'))

    def test_calendar_until_june_2027(self):
        days=['01-30','02-12','02-28','03-04','04-18','04-22','05-20','06-01']
        for n,day in enumerate(days):self.event('demo'+str(n),'2027-'+day)
        self.assertEqual(self.publish()['events'],9)
        counts=[]
        for day in ['01-19',*days,'06-29']:
            stamp=datetime.fromisoformat('2027-'+day+'T23:30:00+00:00')
            hygiene.maintain(self.c,stamp)
            counts.append(release.publish(self.c,self.root,stamp=stamp)['events'])
            self.assertFalse(auditar.audit(root=self.root)['errores'])
        self.assertEqual(counts,[8,7,6,5,4,3,2,1,0,0])

    def test_canaries_and_unexplained_losses(self):
        self.c.execute("UPDATE events SET timezone='Atlantic/Canary'")
        self.publish()
        stamp=datetime(2027,1,19,23,30,tzinfo=timezone.utc)
        hygiene.maintain(self.c,stamp)
        self.assertEqual(len(release.rows(self.c)['events']),1)
        self.c.execute("UPDATE events SET status='archived',status_reason='past'")
        with self.assertRaisesRegex(ValueError,'30 %'):release.publish(self.c,self.root,stamp=stamp)
        self.assertEqual(release.publish(self.c,self.root,stamp=stamp+timedelta(hours=1))['events'],0)

    def test_drop_does_not_hide_behind_new_ids_or_expirations(self):
        old=[dict(id=str(n)) for n in range(10)]
        release.guard(self.c,'events',old,old[3:],BASE)
        with self.assertRaisesRegex(ValueError,'30 %'):
            release.guard(self.c,'events',old,old[4:]+[dict(id='new')],BASE)
        old[9].update(end='2026-01-01',timezone='Europe/Madrid',verifiedAt='2025-01-01')
        with self.assertRaisesRegex(ValueError,'3/9'):
            release.guard(self.c,'events',old,old[3:9],BASE)

    def test_catalog_inherited_from_another_base_does_not_block_forever(self):
        old=[dict(id='heredada%d'%n) for n in range(10)]
        self.c.execute('DELETE FROM student_runs')
        operacion.store(self.c,'instalacion',dict(fecha=BASE.isoformat()))
        with self.assertRaisesRegex(ValueError,'30 %'):
            release.guard(self.c,'organizations',old,[],BASE+timedelta(days=7))
        release.guard(self.c,'organizations',old,[],BASE+timedelta(days=8))
        release.guard(self.c,'startups',old[:3],old[:2],BASE)
        grown=[dict(id='nueva%d'%n) for n in range(10)]
        release.guard(self.c,'organizations',old,grown,BASE)
        with self.assertRaisesRegex(ValueError,'30 %'):
            release.guard(self.c,'organizations',old,grown[1:],BASE)
        # Con una publicación propia la pérdida vuelve a ser sospechosa.
        self.c.execute("INSERT INTO student_runs VALUES('r','2027-01-01','{}')")
        with self.assertRaisesRegex(ValueError,'30 %'):
            release.guard(self.c,'organizations',old,grown,BASE+timedelta(days=8))

    def test_drop_requires_matching_evidence_and_recovers(self):
        self.publish()
        self.c.execute("UPDATE events SET state='cancelled'")
        before=(self.root/'manifest.json').read_bytes()
        with self.assertRaisesRegex(ValueError,'30 %'):self.publish()
        self.assertEqual(before,(self.root/'manifest.json').read_bytes())
        student.proof(self.c,'event','e',(URL,'EventCancelled','Event.status'),'eventState','EventCancelled','EventCancelled')
        self.assertEqual(self.publish()['events'],0)
        self.c.execute("UPDATE organizations SET status='archived',status_reason='closed'")
        with self.assertRaisesRegex(ValueError,'30 %'):self.publish()
        student.proof(self.c,'organization',self.org,(URL,'Cierre del club',None),'status_reason','closed','Cierre')
        self.assertEqual(self.publish()['organizations'],0)

    def test_migration_separates_adapters(self):
        c=self.c
        c.execute('DROP TABLE monitored')
        c.execute('CREATE TABLE monitored(url TEXT PRIMARY KEY,kind,last_attempt,last_ok,error,failures)')
        c.execute("INSERT INTO monitored VALUES(?,'event','2026','2025','error',7)",(URL,))
        for _ in range(2):student.setup(c)
        student.monitored(c,dict(url=URL,adapter='directory'),self.doc)
        self.assertEqual(tuple(c.execute("SELECT * FROM monitored WHERE kind='event'").fetchone()),
                         (URL,'event','2026','2025','error',7))
        student.monitored(c,dict(url=URL,adapter='event'),TimeoutError())
        self.assertEqual(dict(c.execute('SELECT kind,failures FROM monitored')),{'event':8,'directory':0})
        db.check(c)

    def test_outage_and_delayed_retry_still_publish(self):
        self.publish()
        t=BASE+timedelta(days=40)
        report={}
        with patch.object(student,'document',side_effect=OSError()) as read,redirect_stdout(StringIO()):
            self.assertEqual(worker.cycle(self.c,'full',self.root,report,t)['events'],0)
            self.assertFalse(report['rastreo']['completo'])
            self.assertEqual(report['llamadasLLM'],0)
            self.assertFalse(self.c.execute("SELECT 1 FROM jobs WHERE name='student_full'").fetchone())
            worker.cycle(self.c,'tick',self.root,{},t+timedelta(minutes=29))
            self.assertEqual(read.call_count,1)
            worker.cycle(self.c,'tick',self.root,report,t+timedelta(minutes=30))
            self.assertEqual(read.call_count,2)
            self.assertFalse(worker.due(self.c,t+timedelta(minutes=89)))
            self.assertTrue(worker.due(self.c,t+timedelta(minutes=90)))
        with patch.object(student,'document',return_value=self.doc):
            worker.cycle(self.c,'tick',self.root,report,t+timedelta(minutes=90))
        self.assertTrue(report['rastreo']['completo'])
        self.assertFalse(worker.due(self.c,t+timedelta(hours=12)))

    def test_failed_group_keeps_other_sources(self):
        self.publish()
        report={}
        with patch.object(student,'document',return_value=self.doc),patch.object(student,'channels',side_effect=RuntimeError()):
            worker.cycle(self.c,'full',self.root,report,BASE)
        self.assertEqual(report['rastreo']['gruposFallidos'],dict(channels='RuntimeError'))
        self.assertEqual(report['rastreo']['rendimiento'][0]['fallos'],0)
        self.assertFalse(report['rastreo']['completo'])

    def test_optional_services_cannot_break_publication(self):
        self.publish()
        self.c.execute("UPDATE startups SET reconfirm_due_at='2024-01-01'")
        self.c.execute("INSERT INTO startup_contacts SELECT id,'person@example.org','2024-01-01' FROM startups")
        path=self.root/'informe.json'
        with patch.dict(os.environ,OSIX_ALERT_HOOK='/hook',OSIX_HEARTBEAT_URL=URL,OSIX_SEND_CONFIRMATIONS='1'), \
             patch.object(hygiene,'send',side_effect=OSError('private')),patch.object(student,'document',return_value=self.doc), \
             patch.object(worker.subprocess,'run',side_effect=OSError()),patch.object(actualizar,'REPORT',path), \
             patch.object(seguimiento,'ROOT',self.root),patch.object(seguimiento,'FEED',self.root/'agenda.json'):
            actualizar.update(self.c,'full')
        report=json.loads(path.read_text())
        self.assertEqual(report['publicacion'],'Correcta')
        self.assertIn('SMTP OSError',report['alertas'])
        self.assertIn('Heartbeat OSError',report['alertas'])
        self.assertEqual(report['errorAviso'],'OSError')
        self.assertNotIn('private',path.read_text())
        self.assertFalse(self.c.execute('SELECT 1 FROM confirmations').fetchone())

    def test_watch_dedup_and_rejection(self):
        html="""<nav><a href="/menu">Hackathon Escuela</a></nav>
            <a href="/#top">Hackathon en portada</a><a href="/p">Premios a la Calidad</a>
            <a href="/2023">Hackathon anterior 2023</a><a href="/result">Ganadores del hackathon</a>
            <a href="/gpul">HackUDC celebrouse a cuarta edición</a>
            <a href="/one">Hackathon de estudiantes</a>"""
        for suffix in ('',' 2029'):
            student.watch(self.c,{},doc(html.replace('estudiantes','estudiantes'+suffix)))
        self.assertEqual(revision.sizes(self.c)['cola'],1)
        ticket=self.c.execute(revision.OPEN).fetchone()['ticket']
        revision.close(self.c,ticket,'rejected','equipo','sin convocatoria')
        student.watch(self.c,{},doc(html.replace('estudiantes','estudiantes 2029')))
        self.assertEqual(revision.sizes(self.c)['cola'],0)
        self.assertEqual(self.c.execute('SELECT actor FROM decisions').fetchone()[0],'equipo')

    def test_revisit_trusted_channel_requires_evidence(self):
        c=self.c
        student.channel(c,self.org,URL,URL)
        src=dict(organization_id=self.org)
        student.watch(c,src,doc('<a href="/activity">Hackathon de estudiantes</a>'))
        target=URL+'activity'
        data=dict(name='Hackathon de estudiantes',startDate='2099-06-11',endDate='2099-06-11',
                  organizer={'@type':'Organization','name':'Club'},url=target,
                  location={'address':{'addressLocality':'Madrid','addressCountry':'ES'}})
        data['@type']='Event'
        good=doc('<script type="application/ld+json">'+json.dumps(data)+'</script>',target)
        for page,expected in [(doc('Sin detalles',target),1),(good,0)]:
            operacion.begin(c)
            with patch.object(student,'document',return_value=page):
                revision.revisit(c,{})
            self.assertEqual(revision.sizes(c)['cola'],expected)
        self.assertTrue(c.execute("SELECT 1 FROM evidence WHERE field_path='eligibility' AND source_url=?",(target,)).fetchone())
        self.assertEqual(len(release.rows(c)['events']),2)

    def test_external_and_model_are_never_auto_approved(self):
        c=self.c
        ident=submit.enqueue(c,URL+'club','organization')
        self.assertEqual(ident,submit.enqueue(c,URL+'club','organization'))
        page='<h1>Grupo de estudiantes</h1>'
        with patch.object(estilos,'fetch',return_value=(page,URL+'club')):submit.process(c)
        student.hold(c,'event',URL+'e','model_review',dict(start=dict(value='2099-01-01')))
        db.quarantine(c,'e',dict(url=URL+'e'),'changed_session')
        revision.revisit(c,{})
        self.assertEqual(revision.sizes(c),dict(cola=1,alta=1,revision=1,descarga=0))
        ticket=c.execute(revision.OPEN+" AND reason='changed_session'").fetchone()['ticket']
        with self.assertRaises(ValueError):revision.close(c,ticket,'approved','persona','duplicado')
        with self.assertRaises(ValueError):revision.approve(c,ticket,'persona','duplicado',{})
        fields=dict(nombre='Grupo de estudiantes',clase='Club',cita='Grupo de estudiantes')
        with patch.object(student,'document',return_value=doc(page,URL+'club')):
            with self.assertRaises(ValueError):revision.approve(c,'alta:'+ident,'equipo','prueba',dict(fields,cita='inventada'))
            revision.approve(c,'alta:'+ident,'equipo','prueba',fields)
        self.assertEqual(c.execute('SELECT status FROM submissions').fetchone()[0],'approved')
        self.assertEqual(len(release.rows(c)['organizations']),2)
        revision.clean(c,datetime.now(timezone.utc)+timedelta(days=91))
        self.assertEqual(revision.sizes(c)['cola'],0)
        self.assertEqual(revision.sizes(c)['revision'],0)
        self.assertEqual(c.execute('SELECT decision FROM decisions WHERE ticket=?',(ticket,)).fetchone()[0],'expired')

    def test_llm_last_resort_budget_and_cache(self):
        self.publish()
        c=self.c
        report={}
        for path in ('one','two','three'):submit.enqueue(c,URL+path,'event')
        full='<h1>Evento de estudiantes</h1><script type="application/ld+json">{"@type":"Event","startDate":"2099-01-01"}</script>'
        pages=[(full,URL+'one'),('<h1>Taller sin fecha</h1>',URL+'two'),('<h1>Otra fecha</h1>',URL+'three')]
        with patch.dict(os.environ,OSIX_OLLAMA_MODEL='mock',OSIX_LLM_CYCLE_LIMIT='1'), \
             patch.object(evidencia,'_request',side_effect=TimeoutError()) as request, \
             patch.object(estilos,'fetch',side_effect=pages),patch.object(student,'document',return_value=self.doc):
            worker.cycle(c,'full',self.root,report,BASE)
            request.assert_called_once_with('scope','Taller sin fecha')
            self.assertEqual(report['llamadasLLM'],1)
            self.assertEqual(evidencia.analyze(c,'Taller sin fecha','scope'),{})
            self.assertEqual(request.call_count,1)
            worker.cycle(c,'full',self.root,report,BASE)
            self.assertEqual(report['llamadasLLM'],0)
        self.assertEqual(revision.sizes(c)['alta'],3)

    def test_health_discovery_and_staleness(self):
        c=self.c
        self.publish()
        c.execute("UPDATE events SET verified_at='2026-10-01'")
        report={}
        with patch.object(student,'document',return_value=self.doc):
            for hours in (0,12,24,36,48,60,719,720):
                report={}
                worker.cycle(c,'full',self.root,report,BASE-timedelta(hours=720-hours))
                self.assertEqual(operacion.DROUGHT in report['alertas'],hours==720)
        self.assertEqual(report['sinVerificar']['events'],['e'])
        self.assertEqual(release.rows(c)['events'][0]['verification'],'stale')
        self.assertEqual(report['origen']['events']['discovered'],1)
        def new(c,src,page):self.event('nuevo','2027-05-01')
        with patch.object(student,'watch',new),patch.object(student,'document',return_value=self.doc):
            report={}
            worker.cycle(c,'full',self.root,report,BASE)
        self.assertEqual(report['rastreo']['rendimiento'][0]['verificadas'],1)
        self.assertEqual(report['rastreo']['descubrimientos']['events'],1)
        self.assertEqual(report['rastreo']['sinEventosNuevos'],0)
        self.assertNotIn(operacion.DROUGHT,report['alertas'])

    def test_rules_from_later_adapter_precede_model(self):
        self.publish()
        def missing(c,src,page):evidencia.analyze(c,'Taller sin fecha','event')
        def later(c,config):
            student.each(c,[dict(url=URL,adapter='detail')],lambda *_:self.event('other','2027-01-30'))
        with patch.dict(os.environ,OSIX_OLLAMA_MODEL='mock'),patch.object(evidencia,'_request',return_value={}) as request, \
             patch.object(student,'document',return_value=self.doc),patch.object(student,'watch',missing):
            with patch.object(student,'channels',later):
                worker.cycle(self.c,'full',self.root,{},BASE)
                request.assert_not_called()
            for calls in (1,0):
                report={}
                worker.cycle(self.c,'full',self.root,report,BASE)
                self.assertEqual(report['llamadasLLM'],calls)
            request.assert_called_once()

    def test_queue_migration_recovery_and_hysteresis(self):
        c=self.c
        c.execute('DROP TABLE review_queue')
        c.execute('CREATE TABLE review_queue(id TEXT PRIMARY KEY,kind,source,reason,draft,created)')
        for i in range(2):
            c.execute("INSERT INTO review_queue VALUES(?,'event',?,'candidate',?,?)",
                      (str(i),URL,json.dumps(dict(quote='Hackathon de estudiantes '+str(i))),BASE.isoformat()))
        for _ in range(2):student.setup(c)
        self.assertEqual(revision.sizes(c)['cola'],1)
        self.assertEqual(c.execute("SELECT reason FROM decisions").fetchone()[0],'duplicado')
        src=dict(url=URL,adapter='program')
        with patch.object(student,'document',return_value=self.doc),redirect_stdout(StringIO()):
            student.each(c,[src],lambda *_:1/0)
            self.assertEqual(revision.sizes(c)['cola'],2)
            student.each(c,[src],lambda *_:None)
            self.assertEqual(revision.sizes(c)['cola'],1)
        for n in range(60):student.hold(c,'organization',f'https://caida{n}.example/','channel_unavailable',{})
        report={}
        operacion.health(c,BASE,report)
        self.assertEqual(report['reintentosWeb'],60)
        self.assertNotIn('Cola de revisión acumulada',report['alertas'])
        c.execute("DELETE FROM review_queue WHERE reason='channel_unavailable'")
        for size,expected in [(49,False),(50,True),(30,True),(25,False)]:
            report={}
            with patch.object(revision,'sizes',return_value=dict(cola=size)):
                operacion.health(c,BASE,report)
            self.assertEqual('Cola de revisión acumulada' in report['alertas'],expected)

    def test_report_and_hook_on_block_then_recovery(self):
        self.publish()
        self.c.execute("UPDATE startups SET status='archived'")
        path=self.root/'report.json'
        with patch.dict(os.environ,OSIX_ALERT_HOOK='/hook'),patch.object(actualizar,'REPORT',path), \
             patch.object(seguimiento,'ROOT',self.root),patch.object(seguimiento,'FEED',self.root/'agenda.json'), \
             patch.object(worker.subprocess,'run') as hook:
            for _ in range(2):
                with self.assertRaisesRegex(ValueError,'30 %'):actualizar.update(self.c,'seed')
                self.assertIn('Bloqueada',json.loads(path.read_text())['publicacion'])
            hook.assert_called_once()
            self.c.execute("UPDATE startups SET status='active'")
            actualizar.update(self.c,'seed')
            self.assertEqual(json.loads(path.read_text())['publicacion'],'Correcta')

    def test_cli_lists_views_and_rejects_with_actor(self):
        database=self.root/'reviews.sqlite3'
        c=db.connect(database)
        student.setup(c)
        student.hold(c,'event',URL,'model_review',{'quote':'una cita'})
        c.commit()
        c.close()
        def cli(*args):
            out=StringIO()
            with patch.object(submit,'DATABASE',database),patch.object(seguimiento,'DATA',self.root), \
                 patch('sys.argv',['revision.py',*args]),redirect_stdout(out):
                revision.main()
            return json.loads(out.getvalue())
        ticket=cli('listar')[0]['ticket']
        self.assertEqual(cli('ver',ticket)['draft']['quote'],'una cita')
        cli('rechazar',ticket,'--responsable','equipo','--motivo','no hay convocatoria')
        self.assertEqual(cli('listar'),[])
        self.assertEqual(cli('ver',ticket)['actor'],'equipo')

    def test_strikes_count_local_days_and_archive_with_evidence(self):
        c=self.c
        c.execute("UPDATE startups SET website=?,reconfirm_due_at='2024-01-01'",(URL,))
        c.execute("INSERT INTO startup_contacts SELECT id,'person@example.org','2024-01-01' FROM startups")
        self.publish()
        t=BASE.replace(hour=23,minute=15)
        with patch.object(estilos,'fetch',side_effect=ValueError('HTTP 503')) as fetch:
            for n in (0,1,24,48,31*24):
                hygiene.maintain(c,t+timedelta(hours=n),lambda *_:None)
            self.assertEqual(fetch.call_count,4)
        counts=release.publish(c,self.root,stamp=t+timedelta(days=31))
        self.assertEqual(counts['startups'],0)
