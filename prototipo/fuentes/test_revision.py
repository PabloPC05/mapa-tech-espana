"""Incidencias con varias lecturas, altas de terceros y propuestas sin publicar."""
from datetime import date, datetime, timedelta, timezone
from email.message import Message
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch
import json, os, shlex
import db, descubrir, estilos, evidencia, intake, operacion, revision, student, submit, worker
from test_ediciones import SRC, INTRO, URL, doc

PAGE=INTRO+'Fecha: 5 de mayo de 2027.'
CONFLICT=PAGE+' Otra fecha: 18 de junio de 2027.'


class Review(TestCase):
    def setUp(self):
        self.c=c=db.connect(':memory:')
        self.addCleanup(c.close)
        student.setup(c)
        for p in (patch.dict(os.environ,{},clear=True),patch.object(descubrir,'today',return_value=date(2026,12,23)),
                  patch('seguimiento.today',return_value='2026-12-23')):
            p.start()
            self.addCleanup(p.stop)

    def change(self):
        student.event(self.c,SRC,doc(PAGE))
        db.quarantine(self.c,'demo27',dict(url='https://other.example/demo',start='2027-05-12'),'changed_session')
        return self.c.execute(revision.OPEN).fetchone()['ticket']

    def test_change_needs_a_later_verification(self):
        c=self.c
        ticket=self.change()
        revision.revisit(c,{})
        self.assertEqual(revision.view(c,ticket)['reason'],'changed_session')
        student.event(c,SRC,doc(PAGE))
        revision.revisit(c,{})
        self.assertEqual(revision.sizes(c)['revision'],0)
        self.assertEqual(c.execute('SELECT entity FROM decisions WHERE ticket=?',(ticket,)).fetchone()[0],'demo27')
        self.assertEqual(c.execute("SELECT count(*) FROM revisions WHERE reason='changed_session'").fetchone()[0],1)

    def test_change_followed_by_correction(self):
        self.change()
        student.event(self.c,SRC,doc(PAGE.replace('5 de mayo','12 de mayo')))
        operacion.begin(self.c)  # La decisión debe sobrevivir incluso a un reinicio entre las dos fases.
        revision.revisit(self.c,{})
        self.assertEqual(revision.sizes(self.c)['revision'],0)

    def test_change_then_archive(self):
        self.change()
        self.c.execute("UPDATE events SET state='cancelled' WHERE id='demo27'")
        revision.revisit(self.c,{})
        self.assertEqual(revision.sizes(self.c)['revision'],0)

    def test_change_reject_but_no_unverified_approval(self):
        ticket=self.change()
        for decision,reason in [('approved','correcto'),('rejected','  ')]:
            with self.assertRaises(ValueError):revision.close(self.c,ticket,decision,'equipo',reason)
        with self.assertRaises(ValueError):revision.approve(self.c,ticket,'equipo','correcto',{})
        revision.close(self.c,ticket,'rejected','equipo','Otra sesión')
        self.assertEqual(self.c.execute('SELECT reason FROM decisions').fetchone()[0],'Otra sesión')
        self.assertEqual(self.c.execute('SELECT start FROM events').fetchone()[0],'2027-05-05')

    def test_change_expires(self):
        self.change()
        revision.clean(self.c,datetime.now(timezone.utc)+timedelta(days=91))
        self.assertEqual(revision.sizes(self.c)['revision'],0)
        self.assertEqual(self.c.execute('SELECT decision FROM decisions').fetchone()[0],'expired')

    def test_suspension_counts_once(self):
        c=self.c
        student.event(c,SRC,doc(PAGE))
        student.event(c,SRC,doc(CONFLICT))
        revision.revisit(c,{})
        self.assertEqual(sum(revision.sizes(c).values()),1)
        ticket=c.execute(revision.OPEN).fetchone()['ticket']
        revision.close(c,ticket,'rejected','equipo','Fechas sin confirmar')
        self.assertEqual(c.execute('SELECT count(*) FROM decisions').fetchone()[0],2)
        self.assertEqual(c.execute('SELECT status FROM events').fetchone()[0],'quarantine')

    def test_recovery_closes_both_tickets_and_allows_relapse(self):
        c=self.c
        student.event(c,SRC,doc(PAGE))
        for count in (2,4):
            student.event(c,SRC,doc(CONFLICT))
            operacion.begin(c)
            student.event(c,SRC,doc(PAGE))
            revision.revisit(c,{})
            self.assertEqual(sum(revision.sizes(c).values()),0)
            self.assertEqual(c.execute('SELECT count(*) FROM decisions').fetchone()[0],count)

    def test_suspension_before_first_publication(self):
        student.event(self.c,SRC,doc(CONFLICT))
        student.event(self.c,SRC,doc(PAGE))
        revision.revisit(self.c,{})
        self.assertEqual(sum(revision.sizes(self.c).values()),0)

    def test_suspension_uses_evidence_url_when_public_link_differs(self):
        src=dict(id='demo',name='Demo',url=URL,city='Madrid',public=URL+'/registro')
        student.event(self.c,src,doc(PAGE))
        student.event(self.c,src,doc(CONFLICT))
        self.assertEqual(sum(revision.sizes(self.c).values()),1)
        student.event(self.c,src,doc(PAGE))
        revision.revisit(self.c,{})
        self.assertEqual(sum(revision.sizes(self.c).values()),0)

    def test_partial_recovery_and_redirect(self):
        c=self.c
        student.event(c,SRC,doc(PAGE))
        student.event(c,SRC,doc(PAGE.replace('2027','2028')))
        student.event(c,SRC,doc(CONFLICT))
        student.event(c,SRC,doc(CONFLICT,URL+'/nueva'))
        student.event(c,SRC,doc(PAGE))
        revision.revisit(c,{})
        self.assertEqual(sum(revision.sizes(c).values()),1)
        student.event(c,SRC,doc(PAGE.replace('2027','2028')))
        revision.revisit(c,{})
        self.assertEqual(sum(revision.sizes(c).values()),0)

    def test_external_budget_after_crawl(self):
        c=self.c
        for i in range(6):submit.enqueue(c,f'https://example{i}.org/event','event')
        os.environ.update(OSIX_OLLAMA_MODEL='test',OSIX_LLM_DAILY_LIMIT='4')
        def crawl(c):
            evidencia.analyze(c,'Convocatoria de confianza','event')
            return operacion.result(c,{})
        with TemporaryDirectory() as root, patch.object(student,'refresh',crawl), \
             patch.object(worker.release,'publish'),patch.object(estilos,'prune_cache'), \
             patch.object(estilos,'fetch',side_effect=lambda u:('<h1>Taller '+u+'</h1>',u)), \
             patch.object(evidencia,'_request',return_value={}) as request:
            report={}
            worker.cycle(c,'full',Path(root)/'site',report)
            self.assertEqual(request.call_args_list[0].args,('event','Convocatoria de confianza'))
            self.assertEqual(report['llamadasLLM'],2)
            for i in range(3):
                submit.enqueue(c,f'https://another{i}.org/event','event')
                submit.process(c)
            self.assertEqual(request.call_count,3)
            evidencia.analyze(c,'Otro canal','event')
            self.assertEqual(request.call_count,4)
        self.assertEqual(revision.sizes(c)['alta'],9)

    def test_domain_limit_includes_quarantine(self):
        c=self.c
        for i in range(5):submit.enqueue(c,f'https://example.org/{i}','auto')
        with patch.object(estilos,'fetch',side_effect=TimeoutError()):submit.process(c)
        ident=submit.enqueue(c,'https://example.org/1','auto')
        with self.assertRaises(ValueError):submit.enqueue(c,'https://WWW.Example.org/other','event')
        revision.close(c,'alta:'+ident,'rejected','equipo','inaccesible')
        submit.enqueue(c,'https://example.org/other','event')

    def test_bounded_text(self):
        submit.enqueue(self.c,URL,'event')
        with patch.object(estilos,'fetch',return_value=('<h1>Encuentro</h1>'+'página '*9000,URL)):
            submit.process(self.c)
        from hashlib import sha256
        draft=json.loads(self.c.execute('SELECT draft_json FROM submissions').fetchone()[0])
        body=self.c.execute('SELECT body FROM documents WHERE digest=?',(draft['sha256'],)).fetchone()[0]
        self.assertLessEqual(len(body),18000)
        self.assertEqual(sha256(body.encode()).hexdigest(),draft['sha256'])

    def test_pair_single_day_and_deadlines(self):
        os.environ.update(OSIX_OLLAMA_MODEL='test')
        for label,start,end,expected in [
            ('Del 26 al 28 de febrero de 2027','26','28',{'start','end'}),
            ('26 de febrero de 2027','26',None,{'start'}),
            ('Registro del 26 al 28 de febrero de 2027','26','28',set()),
            ('Inscripciones hasta el 26 de febrero de 2027','26',None,set()),
            ('Se celebra del 26 al 28 de febrero de 2027','26','27',set()),
            ('Sesiones el 26 de febrero de 2027 y el 28 de febrero de 2027','26','28',set())]:
            answer={k:dict(value='2027-02-'+d,quote=label) for k,d in [('start',start),('end',end)] if d}
            with self.subTest(label=label),patch.object(evidencia,'_request',return_value=answer):
                self.assertEqual(set(evidencia.analyze(self.c,label,'event')),expected)
        self.assertIsNone(self.c.execute('SELECT id FROM events').fetchone())

    def test_quote_omitting_registration_label(self):
        os.environ.update(OSIX_OLLAMA_MODEL='test')
        q='del 26 al 28 de febrero de 2027'
        answer=dict(start=dict(value='2027-02-26',quote=q),end=dict(value='2027-02-28',quote=q))
        with patch.object(evidencia,'_request',return_value=answer):
            self.assertEqual(evidencia.analyze(self.c,'Inscripciones '+q,'event'),{})

    def test_approval_command_quotes_only_extracted_literals(self):
        name="Club d'Estudiants $(id)"
        submit.enqueue(self.c,URL,'organization')
        with patch.object(estilos,'fetch',return_value=(f'<h1>{name}</h1> Asociación de estudiantes.',URL)):
            submit.process(self.c)
        row,=revision.listing(self.c)
        command=shlex.split(row['aprobar'])
        self.assertIn('--nombre='+name,command)
        self.assertIn('--clase=$CLASE',command)
        self.assertEqual(revision.sizes(self.c)['alta'],1)

    def test_review_order_and_quoted_command(self):
        student.hold(self.c,'source',URL,'TimeoutError',dict(adapter='event'))
        student.hold(self.c,'event',URL,'gdg_date_conflict',dict(quote="Fecha: 2 de abril de 2027",start='2027-04-03'))
        first,last=revision.listing(self.c)
        self.assertEqual(first['reason'],'gdg_date_conflict')
        self.assertIn('2027-04-03',first['motivo'])
        self.assertEqual(first['citas'][0]['texto'],'Fecha: 2 de abril de 2027')
        for row in (first,last):
            self.assertIn(row['ticket'],shlex.split(row['rechazar']))
            self.assertIn('--responsable',row['rechazar'])
            self.assertIn('--motivo',row['rechazar'])

    def test_unmatched_raw_event_does_not_break_listing(self):
        student.hold(self.c,'event',URL,'change_without_match',
                     dict(name='Taller',organization={'name':'Club'},fields=['horario']))
        row,=revision.listing(self.c)
        self.assertIn('sesión',row['motivo'])


class Intake(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/'alta #1.sqlite3'
        for p in (patch.object(submit,'DATABASE',self.path),patch.dict(intake.limits,{},clear=True),
                  patch.dict(os.environ,{},clear=True)):
            p.start()
            self.addCleanup(p.stop)

    def post(self,forwarded=None):
        body=json.dumps(dict(url=URL)).encode()
        h=Mock(path='/api/submit',client_address=('127.0.0.1',1),headers=Message(),rfile=BytesIO(body))
        h.server.server_port=8753
        h.headers['Content-Type']='application/json'
        h.headers['Origin']='http://127.0.0.1:8753'
        h.headers['Content-Length']=str(len(body))
        if forwarded:h.headers['X-Forwarded-For']=forwarded
        return intake.receive(h)

    def test_missing_database(self):
        self.assertEqual(self.post(),503)
        self.assertFalse(self.path.exists())

    def test_only_declared_proxy_can_separate_clients(self):
        db.connect(self.path).close()
        for i in range(8):self.assertIsNone(self.post(f'192.0.2.{i}'))
        self.assertEqual(self.post('192.0.2.10'),429)
        os.environ['OSIX_TRUSTED_PROXIES']='127.0.0.1,::1'
        for i in range(8):self.assertIsNone(self.post('192.0.2.10'))
        self.assertEqual(self.post('192.0.2.10'),429)
        self.assertIsNone(self.post('192.0.2.11'))
        self.assertEqual(self.post('192.0.2.12, 192.0.2.10'),400)
