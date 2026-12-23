"""Seguimiento de convocatorias con red y reloj sustituidos."""
from datetime import date, datetime, timezone
from unittest import TestCase
from unittest.mock import patch
import json
from bs4 import BeautifulSoup
import db, descubrir, ediciones, hygiene, operacion, release, student

ROOT='https://hackdemo.example/'
SOURCE=dict(series='demo',name='HackDemo',url=ROOT,city='Madrid',adapter='event')
INTRO='<h1>HackDemo</h1>Hackathon para estudiantes. Se celebra en Madrid. '


def page(html,url=ROOT):
    soup=BeautifulSoup(html,'html.parser')
    return url,student.plain(soup),soup


class Tracking(TestCase):
    def setUp(self):
        self.c=db.connect(':memory:')
        self.addCleanup(self.c.close)
        student.setup(self.c)
        self.day=date(2026,12,23)
        for p in (patch.object(descubrir,'today',lambda:self.day),
                  patch('seguimiento.today',lambda:str(self.day)),
                  patch.object(student,'now',lambda:self.stamp().isoformat())):
            p.start()
            self.addCleanup(p.stop)

    def stamp(self):
        return datetime.combine(self.day,datetime.min.time(),timezone.utc)

    def events(self):
        db.check(self.c)
        return release.rows(self.c)['events']

    def test_reviewed_cancelled(self):
        src=dict(id='manual',reviewed=True,name='HackDemo',city='Madrid',type='Hackathons',
                 quote='alumnado de grado',dates='14 de marzo de 2027')
        html='HackDemo. Madrid. Convocatoria destinada al alumnado de grado. '+src['dates']+'.'
        student.event(self.c,src,page(html))
        self.assertEqual(len(self.events()),1)
        for status in ('Evento cancelado','Evento aplazado'):
            student.event(self.c,src,page(html+' '+status))
            self.assertFalse(self.events())
            student.event(self.c,src,page(html))
            self.assertEqual(len(self.events()),1)

    def test_reviewed_date_conflict(self):
        src=dict(id='manual',reviewed=True,name='HackDemo',city='Madrid',type='Hackathons',
                 quote='alumnado de grado',dates='14 de marzo de 2027')
        html='HackDemo. Madrid. Encuentro del alumnado de grado. Presentación 2 de marzo de 2027. '+src['dates']+'.'
        for _ in range(2):
            student.event(self.c,src,page(html))
            self.assertEqual(self.events()[0]['start'],'2027-03-14')
        student.event(self.c,src,page(html+' Se celebrará el 20 de marzo de 2027.'))
        self.assertFalse(self.events())

    def test_two_valid_reads_without_date(self):
        original=page(INTRO+'Fecha: 8 de mayo de 2027.')
        for doc in (original,page(INTRO),original,page(INTRO)):
            student.event(self.c,dict(SOURCE),doc)
            self.assertEqual(self.events()[0]['start'],'2027-05-08')
        student.event(self.c,dict(SOURCE),page(INTRO))
        self.assertFalse(self.events())
        self.assertEqual(self.c.execute('SELECT status_reason FROM events').fetchone()[0],'dates_removed')
        student.event(self.c,dict(SOURCE),original)
        self.assertEqual(self.events()[0]['start'],'2027-05-08')

    def test_discount_is_not_an_audience(self):
        for text in ('Abierto a todo el mundo. Descuento para asistentes estudiantes',
                     'Beca para participantes universitarios','Free tickets for attendees students'):
            with self.subTest(text=text):self.assertIsNone(ediciones.audience(text))
        self.assertTrue(ediciones.audience('Abierto a todos. El ambiente será mayoritariamente universitario.'))

    def test_past_without_year(self):
        for text in ('La edición de 2025 se celebró el 15 de marzo','El hackathon tuvo lugar el 15 de marzo'):
            with self.subTest(text=text):self.assertFalse(list(ediciones.expected(text)))

    def test_announcement_not_policy(self):
        html=INTRO+'Fecha: 25 de mayo de 2027. '
        for notice in ('Si el evento se cancela, te avisaremos.', 'La edición anterior se canceló.',
                       'En caso de que el evento se cancele, se devolverá el importe.'):
            student.event(self.c,dict(SOURCE),page(html+notice))
            self.assertTrue(self.events())
        for notice in ('El evento se cancela','HackDemo 2027 queda aplazado'):
            with self.subTest(notice=notice):
                student.event(self.c,dict(SOURCE),page(html))
                student.event(self.c,dict(SOURCE),page(html+notice))
                self.assertFalse(self.events())

    def test_prose_rescheduled_across_new_year(self):
        student.event(self.c,dict(SOURCE),page(INTRO+'Fecha: 30 de diciembre de 2026.'))
        first,=self.events()
        student.event(self.c,dict(SOURCE),page(INTRO+'El evento cambia de fecha del 30 de diciembre de 2026 al 8 de enero de 2027.'))
        second,=self.events()
        self.assertEqual((second['id'],second['start'],second['end']),(first['id'],'2027-01-08','2027-01-08'))
        student.event(self.c,dict(SOURCE),page(INTRO+'Nueva fecha: 2 de febrero de 2028.'))
        third,=self.events()
        self.assertEqual((third['id'],third['start']),(first['id'],'2028-02-02'))

    def discover(self,ident='old',url=ROOT,name='III Edición HackDemo 2027',kind='Hackathons'):
        data=dict(name=name,type=kind,url=url,city='Madrid',start='2027-03-14',end='2027-03-15')
        raw=json.dumps(dict(data,audience='Students'))
        student.save_event(self.c,ident,data,None,('https://club.example/calendar',raw,'Event'),
                           {k:(v,raw) for k,v in dict(data,eligibility='audience').items()})

    def run_day(self,day,pages,seeds=()):
        self.day=date.fromisoformat(day)
        hygiene.maintain(self.c,self.stamp())
        config=dict(directories=[],events=list(seeds),watch=[],startups=[])
        def document(url):
            html=pages[url]
            if isinstance(html,Exception):raise html
            if isinstance(html,tuple):return html
            return page(html,url)
        with patch.object(student,'load',return_value=config),patch.object(student,'document',side_effect=document) as read:
            result=student.refresh(self.c)
        self.assertFalse(result['gruposFallidos'])
        self.assertEqual(set(x.args[0] for x in read.call_args_list),set(pages))
        operacion.classify(self.c,dict(events=[],directories=[],startups=[]))
        return self.events()

    def series(self):
        row,=self.c.execute('SELECT * FROM event_series').fetchall()
        return row

    def test_two_years_without_config(self):
        self.discover(url=ROOT+'2027/')
        self.assertEqual((self.series()['root_url'],self.series()['name']),(ROOT,'HackDemo'))
        self.assertEqual(self.series()['origin'],'discovered')
        original=INTRO+'Fecha: 14 y 15 de marzo de 2027.'
        first,=self.run_day('2027-03-01',{ROOT:original})
        self.assertEqual(first['id'],'old')
        silent='<h1>HackDemo</h1>Pronto tendremos más novedades.'
        self.assertFalse(self.run_day('2027-03-16',{ROOT:silent}))
        self.assertEqual(self.series()['next_check_at'],'2027-03-23')
        self.run_day('2027-03-17',{})
        self.run_day('2027-06-01',{ROOT:silent})
        self.assertEqual(self.series()['next_check_at'],'2027-07-13')
        self.run_day('2028-01-02',{ROOT:silent})
        self.assertEqual(self.series()['next_check_at'],'2028-01-09')
        self.assertFalse(self.run_day('2028-02-20',{ROOT:silent}))
        self.assertEqual(self.series()['next_check_at'],'2028-02-22')
        linked=ROOT+'ediciones/2028'
        announce=original+' <a href="/ediciones/2028">HackDemo 2028</a>'
        html=INTRO+'Se celebrará del 12 al 14 de marzo de 2028.'
        second,=self.run_day('2028-02-22',{ROOT:announce,linked:html})
        self.assertEqual((second['start'],second['url']),('2028-03-12',linked))
        self.assertNotEqual(first['id'],second['id'])
        changed,=self.run_day('2028-02-24',{ROOT:silent,linked:html.replace('12 al 14','19 al 21')})
        self.assertEqual((changed['id'],changed['start']),(second['id'],'2028-03-19'))
        self.assertFalse(self.run_day('2028-03-22',{ROOT:silent}))
        self.assertFalse(self.run_day('2028-09-10',{ROOT:silent}))
        moved='https://nueva.example/hackdemo'
        announcement=silent+f'<a href="{moved}">Próxima edición</a>'
        new=INTRO.replace('Madrid','Sevilla')+'Fecha: 16 de marzo de 2029.'
        third,=self.run_day('2029-01-15',{ROOT:announcement,moved:new})
        self.assertEqual((third['url'],third['city']),(moved,'Sevilla'))
        self.assertEqual(self.series()['root_url'],moved)
        self.assertEqual(len({first['id'],second['id'],third['id']}),3)
        self.assertEqual({x['seriesId'] for x in (first,second,third)},{self.series()['id']})
        self.assertEqual(dict(self.c.execute("SELECT id,origin FROM origins WHERE collection='events'")),
                         {event['id']:'discovered' for event in (first,second,third)})
        self.assertEqual(self.c.execute("""SELECT count(*) FROM evidence JOIN documents ON digest=document_sha256
            WHERE field_path='editionLink' AND source_url=? AND instr(body,'href=')>0""",(ROOT,)).fetchone()[0],2)
        self.assertFalse(self.run_day('2029-02-01',{moved:new+' Evento cancelado.'}))
        self.assertEqual(self.c.execute('SELECT state FROM events WHERE id=?',(third['id'],)).fetchone()[0],'cancelled')
        self.assertFalse(self.run_day('2029-03-17',{moved:OSError('DNS')}))
        self.assertEqual(self.series()['status'],'failed')
        self.assertFalse(self.run_day('2029-04-15',{moved:new.replace('2029','2030')+' Domain for sale'}))
        self.assertEqual(self.series()['status'],'untrusted')

    def test_official_link_required(self):
        self.discover()
        other='https://other.example/'
        fake=INTRO+'Fecha: 12 de marzo de 2028.'
        self.assertFalse(self.run_day('2027-04-01',{ROOT:page(fake,other)}))
        self.assertFalse(self.run_day('2027-05-01',{ROOT:'<h1>Otra feria</h1>Alumni HackDemo para estudiantes. Se celebra en Madrid el 12 de marzo de 2028.'}))
        self.assertFalse(self.run_day('2027-06-01',{ROOT:'<h1>HackDemo</h1><a href="'+other+'">Patrocinador 2028</a>'}))
        self.assertFalse(self.run_day('2027-09-01',{ROOT:'<h1>HackDemo</h1><a href="'+other+'">Nueva edición</a>',
                                                    other:fake.replace('HackDemo','Otro hackathon')}))

    def test_move_during_same_edition(self):
        self.discover()
        other='https://other.example/'
        moved='<h1>HackDemo</h1><a href="'+other+'">Nueva web de la edición 2027</a>'
        event,=self.run_day('2027-02-01',{ROOT:moved,other:INTRO+'Fecha: 18 de marzo de 2027.'})
        self.assertEqual((event['id'],event['start'],event['url']),('old','2027-03-18',other))
        self.assertFalse(self.run_day('2027-02-05',{other:'<title>HackDemo</title>This domain has expired.'}))

    def test_platforms_and_one_offs(self):
        for domain in ('meetup.com','www.meetup.com','luma.com','lu.ma','gdg.community.dev','www.eventbrite.es','eventbrite.co.uk'):
            self.discover(domain,'https://'+domain+'/events/2027')
        self.discover('taller',name='Taller de IA en el Hackathon')
        self.discover('agenda',ROOT+'agenda/')
        self.assertFalse(self.c.execute('SELECT * FROM event_series').fetchall())

    def test_seed_import_and_classification(self):
        src=dict(SOURCE,published={'2027':['demo27']})
        html=INTRO+'Fecha: 5 de marzo de 2027.'
        first,=self.run_day('2027-01-01',{ROOT:html},[src])
        for _ in range(2):student.setup(self.c)
        self.run_day('2027-01-02',{ROOT:html},[dict(src,url='https://unused.example/')])
        second,=self.run_day('2028-01-01',{ROOT:html.replace('2027','2028')})
        self.assertEqual(self.series()['origin'],'seed')
        self.assertEqual(first['id'],'demo27')
        self.assertEqual(dict(self.c.execute("SELECT id,origin FROM origins WHERE collection='events'")),
                         {'demo27':'manual',second['id']:'series'})

    def test_existing_database_and_bad_read(self):
        self.discover()
        self.c.execute('UPDATE events SET series_id=NULL')
        self.c.execute('DROP TABLE event_series')
        for _ in range(2):student.setup(self.c)
        first,=self.run_day('2027-01-01',{ROOT:INTRO})
        self.assertEqual(first['seriesId'],self.series()['id'])
        self.assertEqual(self.series()['origin'],'discovered')
        self.run_day('2027-01-02',{ROOT:TimeoutError()})
        self.assertEqual(len(self.events()),1)
        self.assertFalse(self.run_day('2027-01-03',{ROOT:INTRO}))
        self.assertEqual(self.c.execute("SELECT status_reason FROM events").fetchone()[0],'dates_removed')

    def test_verified_channel_and_later_organizer(self):
        url='https://club.example/'
        org=student.organization(self.c,page('Club de estudiantes',url),'Club','Grupo','Club de estudiantes')
        data={'@type':'Event','name':'HackDemo 2027','organizer':{'name':'Club'},'url':ROOT,
              'startDate':'2027-03-14','location':dict(address=dict(addressLocality='Madrid',addressCountry='ES'))}
        student.structured(self.c,dict(organization_id=org,name='Club',url=url,kind='website'),
                           page('<script type="application/ld+json">'+json.dumps(data)+'</script>',url))
        first,=self.events()
        self.assertEqual((self.series()['organization_id'],self.series()['city']),(org,'Madrid'))
        html='<h1>HackDemo 2028</h1>Se celebra en Sevilla el 14 de marzo de 2028. '
        self.assertFalse(self.run_day('2028-01-02',{ROOT:html+'Patrocina Club.'}))
        second,=self.run_day('2028-02-02',{ROOT:html+'Organiza Club.'})
        self.assertEqual(second['eligibility'],'organizer')
        self.assertNotEqual(first['id'],second['id'])
        self.assertEqual(self.c.execute("""SELECT quote FROM evidence WHERE field_path='eligibility'
            AND event_id=?""",(second['id'],)).fetchone()[0],'Organiza Club')

    def test_cancelled_structured_event(self):
        self.discover()
        row={'@type':'Event','name':'HackDemo 2027','startDate':'2027-03-14','eventStatus':'EventCancelled'}
        html='<script type="application/ld+json">'+json.dumps(row)+'</script>'
        self.assertFalse(self.run_day('2027-01-01',{ROOT:html}))
        self.assertEqual(self.series()['status'],'cancelled')
        self.assertTrue(self.c.execute("SELECT 1 FROM evidence WHERE field_path='eventState' AND method='structured'").fetchone())

    def test_real_pages(self):
        self.day=date(2026,1,1)
        # EURIChallenge, IndesIAhack, UAB, More Than a Hack y Talent Garden / SIKA.
        for text,first,last in (
            ('FECHA 13, 14, 15 Noviembre 2026 EQUIPOS 3 Personas','2026-11-13','2026-11-15'),
            ('25, 26 y 27 de noviembre de 2026 Madrid — ETSIT UPM','2026-11-25','2026-11-27'),
            ('Inicio: 07 noviembre 2026 09:00 Final: 08 noviembre 2026 14:00','2026-11-07','2026-11-08')):
            d,=ediciones.prose(text)
            self.assertEqual((d.start,d.end),(first,last))
            self.assertIn(d.citation,text)
        for text in ('4. FINAL PITCH: March 2 2027 (on-site at Talent Arena)','1, 5 y 6 de marzo de 2027',
                     'Inscripción 13, 14, 15 Noviembre 2026','30, 31 y 32 de enero de 2027'):
            self.assertFalse(list(ediciones.prose(text)))
        for text,city in (('Presencial · Madrid Hackathon, de 9:00 a 21:30 h','Madrid'),
                          ('Lugar: The Terminal Hub, Valencia. Participantes: 60 estudiantes','Valencia'),
                          ('Hosted in Alicante by Miguel','Alicante')):
            _,_,soup=page(text)
            self.assertEqual(ediciones.location({},text,soup,None)[0],city)
