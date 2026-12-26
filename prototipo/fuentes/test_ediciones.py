"""Muestras pequeñas y reproducibles de las páginas de serie."""
from datetime import date, datetime, timezone
import json
from unittest import TestCase
from unittest.mock import patch
from bs4 import BeautifulSoup
import db, descubrir, ediciones, evidencia, hygiene, release, student


URL='https://example.org/demo'
SRC=dict(series='demo',name='Demo',url=URL,city='Madrid',published={'2027':['demo27']})
INTRO='<h1>Demo</h1><p>Hackathon dirigido a estudiantes. Madrid.</p>'


def doc(html,url=URL):
    soup=BeautifulSoup(html,'html.parser')
    return url,student.plain(soup),soup


def script(**kw):
    event={'@type':'Event','name':'Demo','startDate':'2027-03-30','endDate':'2027-04-02',
           'location':{'name':'Aula Magna','address':{'addressCountry':'ES','addressLocality':'Madrid'}},
           'audience':{'audienceType':'Students'},
           'offers':{'url':'/tickets','availability':'https://schema.org/InStock'},**kw}
    return '<script type="application/ld+json">'+json.dumps({'@graph':[event]})+'</script>'


class Dates(TestCase):
    def setUp(self):
        today=patch.object(descubrir,'today',return_value=date(2026,12,23))
        today.start()
        self.addCleanup(today.stop)

    def test_languages(self):
        for label in ('del 30 de marzo al 2 de abril de 2027','do 30 de marzo ao 2 de abril de 2027',
                      'del 30 de març al 2 d’abril del 2027','March 30th – April 2nd, 2027',
                      '30 March to 2 April 2027','30/3/2027 - 2/4/2027','2027-03-30 a 2027-04-02'):
            with self.subTest(label=label):
                a,b=evidencia.interval(label)
                self.assertEqual((str(a),str(b)),('2027-03-30','2027-04-02'))
                self.assertTrue(evidencia.supported('Demo '+label,a,b))
                self.assertFalse(evidencia.supported(label+'. 3 de abril de 2027',a,b))
        for month in ('febrero','febreiro','febrer','February'):
            self.assertEqual(evidencia.interval('26–28 '+month+' 2027'),(date(2027,2,26),date(2027,2,28)))
        for bad in ('30 de marzo al 2 de abril','31 de febrero al 2 de marzo de 2027',
                    '31 de diciembre al 1 de enero de 2028','31-30 mayo 2027','2 y 28 de mayo de 2027'):
            with self.subTest(label=bad),self.assertRaises(ValueError):evidencia.interval(bad)

    def test_eligibility(self):
        for text in ('Hackathon para estudiantes','Solo estudiantes','dirigida al alumnado',
                     'Students only','For university students','Para participar es obligatorio ser estudiante',
                     'adreçat a estudiants','dirixido a estudantes','Open to all students',
                     'Abierto a todos los estudiantes',
                     'El ambiente será mayoritariamente universitario, pero el evento está abierto a cualquier persona'):
            with self.subTest(text=text):self.assertTrue(ediciones.audience(text))
        for text in ('Club de estudiantes. Universidad de Madrid','Descuento para estudiantes',
                     'Abierto a todos, también para estudiantes','No es obligatorio ser estudiante',
                     'Student discount','Students only. Open to everyone.'):
            with self.subTest(text=text):self.assertFalse(ediciones.audience(text))

    def test_evidence_priority(self):
        times='<time itemprop="startDate" datetime="2027-03-30">inicio</time> <time itemprop="endDate" datetime="2027-04-02">fin</time>'
        meta='<meta property="event:start_time" content="2027-03-30T09:00"><meta property="event:end_time" content="2027-04-02">'
        prose='<p>Se celebrará del 30 de marzo al 2 de abril de 2027.</p>'
        for html,selector in ((script()+times+meta+prose,'Event'),(times+meta+prose,'time'),(meta+prose,'meta'),(prose,None)):
            with self.subTest(priority=selector):
                _,_,dates=ediciones.extract(SRC,doc(INTRO+html))
                self.assertEqual([(d.start,d.end) for d in dates],[('2027-03-30','2027-04-02')])
                proof=dates[0].citation
                if selector:self.assertTrue(proof.selector.startswith(selector))
                else:self.assertIn(proof,prose)

    def test_noise(self):
        for text in ('Inscripciones del 3 al 4 de marzo de 2027.',
                     'Edición anterior celebrada el 8 de marzo de 2027.',
                     'Publicado el 3 de marzo de 2027.',
                     'Registration deadline March 10, 2027.',
                     '3 de marzo de 2027: cierre de inscripciones.',
                     'Reto 3 Enero 2027 Online.',
                     '<time itemprop="datePublished" datetime="2027-03-01">1 de marzo de 2027</time>',
                     '<p>Inscripción <time datetime="2027-03-01">1 de marzo de 2027</time></p>',
                     '<meta property="article:published_time" content="2027-03-01">',
                     '<section class="news">2 de febrero de 2027</section>',
                     'Se celebró el 2 de enero de 2026.'):
            with self.subTest(text=text):
                _,_,dates=ediciones.extract(SRC,doc(INTRO+text+' Se celebrará el 2 de abril de 2027.'))
                self.assertEqual([d.start for d in dates],['2027-04-02'])

    def test_tentative_and_missing_year(self):
        for text in ('Demo 2027. Fecha: 4 de febrero. © 2027','Fecha prevista del 5 al 7 de marzo de 2027',
                     'March 5–7, 2027 (tentative)','Próximamente · Abril 2027'):
            with self.subTest(text=text):
                _,_,dates=ediciones.extract(SRC,doc(INTRO+text))
                self.assertIsNone(dates[0].start)
                self.assertTrue(dates[0].expected)

    def test_conflict(self):
        for html in (script()+' El 18 de marzo de 2027.',
                     'Fecha: 5 de marzo de 2027 o 19 de marzo de 2027.',
                     script(eventStatus='https://schema.org/EventPostponed'),
                     script(location={'address':{'addressCountry':'US','addressLocality':'Madrid'}})):
            with self.subTest(html=html),self.assertRaises(ediciones.Conflict):ediciones.extract(SRC,doc(INTRO+html))


class Editions(TestCase):
    def setUp(self):
        self.c=db.connect(':memory:')
        self.addCleanup(self.c.close)
        student.setup(self.c)
        today=patch.object(descubrir,'today',return_value=date(2026,12,23))
        today.start()
        self.addCleanup(today.stop)
        tracker=patch('seguimiento.today',return_value='2026-12-23')
        tracker.start()
        self.addCleanup(tracker.stop)

    def ingest(self,html,src=SRC,url=URL):
        student.event(self.c,src,doc(html,url))
        db.check(self.c)
        return release.rows(self.c)['events']

    def test_rewording_and_correction(self):
        src=dict(SRC,dates='dato obsoleto',quote='dato obsoleto')
        html=INTRO+'Se celebra del 26 al 28 de febrero de 2027. Sede: Aula Magna.'
        first=self.ingest(html,src)[0]
        self.assertEqual(first['place']['venue'],'Aula Magna')
        count=self.c.execute('SELECT count(*) FROM revisions').fetchone()[0]
        self.ingest(html.replace('Se celebra del 26 al 28','Los días 26–28'),src)
        self.assertEqual(self.c.execute('SELECT count(*) FROM revisions').fetchone()[0],count)
        db.quarantine(self.c,'demo27',dict(start='2027-03-05'),'changed_session')
        page=INTRO+'Tendrá lugar del 5 al 7 de marzo de 2027. Sede: Auditorio Central.'
        updated,=self.ingest(page,src,URL+'/nueva')
        self.assertEqual((updated['id'],updated['start'],updated['end']),('demo27','2027-03-05','2027-03-07'))
        self.assertEqual(updated['url'],URL+'/nueva')
        self.assertEqual(updated['place']['venue'],'Auditorio Central')
        self.assertEqual(self.c.execute("SELECT status FROM revisions ORDER BY id DESC LIMIT 1").fetchone()[0],'active')
        fields=dict(self.c.execute("""SELECT field_path,quote FROM evidence JOIN revision_evidence ON evidence.id=evidence_id
            WHERE revision_id=(SELECT max(id) FROM revisions WHERE actor='student')"""))
        self.assertIn('5 al 7 de marzo de 2027',fields['start'])
        self.assertIn('url',fields)
        self.assertEqual(fields['place.venue'],'Auditorio Central')

    def test_rescheduled_and_edition_rollover(self):
        first,=self.ingest(script())
        self.assertEqual(first['registration']['status'],'open')
        self.assertEqual(first['registration']['url'],'https://example.org/tickets')
        second,=self.ingest(script(eventStatus='https://schema.org/EventRescheduled',previousStartDate='2027-03-30',
                                  startDate='2027-05-01',endDate='2027-05-02',url='/nuevo',
                                  location={'name':'Palacio Norte','address':{'addressCountry':'ES','addressLocality':'Sevilla'}}))
        self.assertEqual((second['id'],second['city'],second['place']['venue']),('demo27','Sevilla','Palacio Norte'))
        self.assertEqual(second['url'],'https://example.org/nuevo')
        self.assertTrue(self.c.execute("SELECT 1 FROM evidence WHERE field_path='start' AND method='structured'").fetchone())
        rows=self.ingest(INTRO+'Fecha: 5 de mayo de 2028.')
        self.assertEqual(len(rows),2)
        self.assertNotEqual(rows[1]['id'],first['id'])
        self.assertEqual(rows[1]['seriesId'],first['seriesId'])
        hygiene.maintain(self.c,datetime(2027,5,3,tzinfo=timezone.utc))
        self.assertEqual(self.c.execute("SELECT status FROM events WHERE id='demo27'").fetchone()[0],'archived')
        new,=self.ingest(INTRO+'Fecha: 6 de mayo de 2028.')
        self.assertEqual(new['id'],rows[1]['id'])

    def test_contradiction_hides_then_recovers(self):
        page=INTRO+'Fecha: 5 de mayo de 2027.'
        self.ingest(page)
        self.assertFalse(self.ingest(page+' Otra fecha: 18 de junio de 2027.'))
        self.assertEqual(self.ingest(page)[0]['id'],'demo27')
        self.assertFalse(self.ingest(page+' Abierto a todos.'))
        self.assertEqual(self.ingest(page)[0]['id'],'demo27')
        self.assertFalse(self.ingest(INTRO+'Evento aplazado. Nueva fecha por confirmar.'))
        self.assertEqual(self.ingest(page)[0]['id'],'demo27')
        self.assertIsNone(self.ingest(INTRO+'Fecha prevista: 18 de junio de 2027.')[0]['start'])

    def test_removed_year_and_foreign_source(self):
        self.ingest(INTRO+'Fecha: 5 de mayo de 2027.')
        same,=self.ingest(INTRO+'Fecha: 6 de mayo de 2027.',url='https://other.example/demo')
        self.assertEqual(same['start'],'2027-05-05')
        expected,=self.ingest(INTRO+'Fecha: 7 de mayo.')
        self.assertEqual(expected['id'],'demo27')
        self.assertIsNone(expected['start'])
        self.assertEqual(self.ingest(INTRO+'Fecha: 7 de mayo de 2027.')[0]['start'],'2027-05-07')

    def test_organizer_and_open_audience(self):
        src=next(s for s in json.loads(student.CONFIG.read_text())['events'] if s['series']=='hackudc')
        student.organization(self.c,doc('GPUL, club universitario'),'GPUL','Grupo','GPUL',ident='gpul')
        html='<h1>HackUDC</h1>A Coruña. Abierto a todos. '
        with patch.object(evidencia,'analyze',side_effect=AssertionError):
            self.ingest(html+'26–28 de febrero de 2027',src,src['url'])
            event,=self.ingest(html+'Se celebra del 5 al 7 de marzo de 2027',src,src['url'])
        self.assertEqual((event['id'],event['start'],event['end']),('hackudc2027acoruna','2027-03-05','2027-03-07'))
        self.assertEqual(event['eligibility'],'organizer')

    def test_yearless_then_confirmed(self):
        src=dict(SRC,published={'undated':['demo']})
        first,=self.ingest(INTRO+'El evento tendrá lugar el 4 de febrero.',src)
        self.assertIsNone(first['start'])
        confirmed,=self.ingest(INTRO+'Fecha: 4 de febrero de 2027.',src)
        self.assertEqual(confirmed['id'],'demo')
        self.assertEqual(len(self.ingest(INTRO+'Fecha: 5 de febrero de 2028.',src)),2)

    def test_separate_sessions(self):
        src=next(s for s in json.loads(student.CONFIG.read_text())['events'] if s['series']=='urjchackathon')
        html='<h1>'+src['name']+'</h1>En Móstoles. Diseñado para que los estudiantes participen. <p>Fechas:</p>' \
             '<table><tr><td>4 de marzo de 2027</td><td>LIBRE</td></tr>' \
             '<tr><td>22 de abril de 2027</td><td>LIBRE</td></tr></table>'
        rows=self.ingest(html,src)
        self.assertEqual([(r['id'],r['start']) for r in rows],[('urjchackathon2027marzo','2027-03-04'),
                                                              ('urjchackathon2027abril','2027-04-22')])
        self.assertEqual(self.ingest(html.replace('4 de marzo','6 de marzo'),src)[0]['id'],rows[0]['id'])
        # Base anterior a las series, sin número de sesión.
        self.c.execute("UPDATE events SET payload=json_remove(payload,'$.session')")
        self.assertEqual([r['id'] for r in self.ingest(html.replace('4 de marzo','6 de marzo'),src)],[r['id'] for r in rows])
        partial=html.replace('<tr><td>4 de marzo de 2027</td><td>LIBRE</td></tr>','')
        self.assertEqual([x['start'] for x in self.ingest(partial,src)],['2027-03-06','2027-04-22'])

    def test_registration(self):
        item,=self.ingest(INTRO+'Fecha: 5 de mayo de 2027. Inscripciones cerradas. <a href="/registro">Registro</a>')
        self.assertEqual(item['registration'],dict(status='closed',url='https://example.org/registro',source=URL))
        fields=dict(self.c.execute("SELECT field_path,method FROM evidence"))
        self.assertEqual(fields['registration.url'],'structured')
        self.assertEqual(fields['registration.status'],'literal')

    def test_online_channel(self):
        org=student.organization(self.c,doc('Club de estudiantes'),'Club','Grupo','Club de estudiantes')
        item=dict(name='Taller',type='Talleres',modality='online',url=URL,start='2027-04-01',end='2027-04-01')
        raw=json.dumps(item)
        student.save_event(self.c,'online',item,org,(URL,raw,'Event'),dict(eligibility=('organizer',raw),session=(item,raw)))
        event,=release.rows(self.c)['events']
        self.assertEqual(event['modality'],'online')
        self.assertIsNone(event.get('city'))
        self.assertIsNone(event.get('coords'))
        self.assertIsNone(event['timezone'])
