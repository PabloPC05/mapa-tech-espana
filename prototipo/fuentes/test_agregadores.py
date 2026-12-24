"""Recortes de las convocatorias (23-12-2026) y variaciones adversas, sin red."""
import unittest
import os
from datetime import date, datetime, timedelta, timezone
from unittest import TestCase
from unittest.mock import patch
import json

from bs4 import BeautifulSoup
import agregadores as agg
import db
import descubrir
import estilos
import release
import revision
import seguimiento
import student

ULL = 'https://www.ull.es/portal/agenda/'
OITF = ULL+'evento/v-olimpiada-informatica-de-santa-cruz-de-tenerife-oitf/'
FP = 'https://www.caixabankdualiza.es/hackathon-fp-up-iv-edicion/'
TITLE = 'V Olimpiada Informática de Santa Cruz de Tenerife (OITF)'
EVENT = {'@type':'Event','name':TITLE,'url':OITF,'startDate':'2027-01-22T16:30:00+00:00',
         'endDate':'2027-01-22T18:30:00+00:00',
         'location':{'@type':'Place','address':{'addressLocality':'San Cristóbal de La Laguna',
                     'postalCode':'38200','addressCountry':'España'}}}
DESCRIPTION = 'La Olimpiada está dirigida a estudiantes de Secundaria, Bachillerato o Formación Profesional de Grado Medio'
DUALIZA = """<section class="titularnoticia"><div><p>Evento</p><h1>Hackathon FP UP IV edición</h1></div>
<div><p>19 de enero de 2027</p><a href="https://maps.app.goo.gl/AaUL3JtAoW83kJgk6"><p>Madison Arena Valladolid</p></a>
<p>Fundación Empresa Familiar CyL y CaixaBank Dualiza, con la colaboración de la Junta de Castilla y León e Imagin,
organizan este hackathon que estudiantes de FP ideen, diseñen, prototipen y defiendan ideas innovadoras</p></div></section>"""


def ld(data):
    return '<script type="application/ld+json">'+json.dumps(data)+'</script>'


def doc(url,html):
    soup = BeautifulSoup(html,'html.parser')
    return url,student.plain(soup),soup


def setUpModule():
    """Las fichas de ejemplo incluyen olimpiadas. Aquí se prueba su lectura, no su exclusión."""
    env = patch.dict(os.environ,OSIX_ESCOLAR='1')
    env.start()
    unittest.addModuleCleanup(env.stop)


class Indexes(TestCase):
    def setUp(self):
        self.c = db.connect(':memory:')
        self.addCleanup(self.c.close)
        student.setup(self.c)
        self.clock = datetime(2026,12,23,tzinfo=timezone.utc)
        for p in (patch.object(student,'now',side_effect=lambda:self.clock.isoformat()),
                  patch.object(descubrir,'today',side_effect=lambda:self.clock.date()),
                  patch.object(seguimiento,'today',side_effect=lambda:str(self.clock.date()))):
            p.start()
            self.addCleanup(p.stop)

    def events(self):
        return release.rows(self.c)['events']

    def crawl(self,pages,**extra):
        def read(url,binary=False):
            if url not in pages:raise ValueError('HTTP 503')
            return pages[url],url
        cfg = dict(agregadores=[dict(adapter='jsonld',url=ULL)],**extra)
        with patch.object(estilos,'fetch',side_effect=read) as get:
            agg.refresh(self.c,cfg)
        return [call.args[0] for call in get.call_args_list]

    def test_listing_never_proves_even_one_field(self):
        index = ld(dict(EVENT,audience='students'))
        self.assertEqual(self.crawl({ULL:index,OITF:'<h1>'+TITLE+'</h1>'}),[ULL,OITF])
        self.assertEqual(self.events(),[])
        self.assertEqual(revision.sizes(self.c)['cola'],0)
        self.assertEqual(self.crawl({}),[])

    def test_tribe_calendar_next_to_own_event(self):
        surrounding = dict(EVENT,url=ULL+'evento/otro/',startDate='2026-10-25',audience='students')
        html = (ld({'@graph':[EVENT]})+ld([surrounding])+'<h1 class="tribe-events-single-event-title">'+
                TITLE+'</h1><div class="tribe-events-single-event-description">'+DESCRIPTION+'</div>')
        self.crawl({ULL:ld(EVENT),OITF:html})
        row, = self.events()
        self.assertEqual((row['city'],row['start']),('San Cristóbal de La Laguna','2027-01-22'))
        self.assertIsNone(row['organizationId'])
        self.assertEqual({s['url'] for s in row['sources']},{OITF})
        self.assertEqual(self.c.execute("SELECT quote FROM evidence WHERE field_path='eligibility'").fetchone()[0],
                         'dirigida a estudiantes')
        self.assertEqual(agg.ingest(self.c,doc(OITF,html.replace(DESCRIPTION,''))),'discarded')

    def test_tracking_reschedule_absence_and_same_session(self):
        aliases = [dict(EVENT,name='Hackathon FP UP',url=url) for url in (FP,FP+'?utm_source=news')]
        self.assertEqual(self.crawl({ULL:ld(aliases),FP:DUALIZA}),[ULL,FP])
        before, = self.events()
        self.clock += timedelta(days=1)
        self.crawl({ULL:ld([]),FP:DUALIZA.replace('19 de enero','26 de enero')})
        after, = self.events()
        self.assertEqual((after['id'],after['start']),(before['id'],'2027-01-26'))
        self.assertEqual(agg.ingest(self.c,doc(ULL+'otra',DUALIZA.replace('19 de enero','26 de enero'))),'duplicate')
        self.assertEqual(len(self.events()),1)
        self.assertFalse(self.c.execute('PRAGMA foreign_key_check').fetchall())

    def test_official_page_withdraws_and_recovers(self):
        index = ld(dict(EVENT,name='Hackathon FP UP',url=FP))
        def read(page):
            self.clock += timedelta(days=1)
            self.crawl({ULL:index,FP:page})
            return self.c.execute('SELECT id,status,status_reason FROM events').fetchone()
        first = read(DUALIZA)
        self.assertEqual(first['status'],'active')
        self.assertEqual(read(DUALIZA+'<p>El evento se cancela.</p>')['status_reason'],'aggregate_cancelled')
        self.assertFalse(self.events())
        back = read(DUALIZA)
        self.assertEqual((back['id'],back['status']),(first['id'],'active'))
        # Una lectura sin fecha puede ser un fallo puntual. Dos seguidas retiran la ficha.
        undated = DUALIZA.replace('19 de enero de 2027','Próximamente nuevas fechas')
        self.assertEqual(read(undated)['status'],'active')
        self.assertEqual(read(DUALIZA)['status'],'active')
        self.assertEqual(read(undated)['status'],'active')
        self.assertEqual(read(undated)['status_reason'],'aggregate_unsupported')
        self.assertFalse(self.events())
        self.assertEqual(len(self.c.execute('SELECT 1 FROM events').fetchall()),1)

    def test_learned_series_defers_to_the_adapter_that_reads_it(self):
        import ediciones
        self.crawl({ULL:ld(dict(EVENT,name='Hackathon FP UP',url=FP)),FP:DUALIZA})
        def track(page):
            self.clock += timedelta(days=1)
            for src in ediciones.sources(self.c,{'events':[]}):ediciones.follow(self.c,src,doc(FP,page))
            return self.c.execute('SELECT status,state,start FROM events').fetchone()
        # El extractor de series no entiende el municipio de esta ficha. No la retira.
        self.assertEqual(tuple(track(DUALIZA)),('active','confirmed','2027-01-19'))
        self.assertEqual(self.c.execute('SELECT origin FROM event_series').fetchone()[0],'discovered')
        self.assertEqual(track(DUALIZA.replace('<p>19','<p>El evento ha sido cancelado.</p><p>19'))['state'],'cancelled')

    def test_series_and_channels(self):
        self.assertEqual(self.crawl({ULL:ld(EVENT)},events=[{'url':OITF}]),[ULL])
        agg.ingest(self.c,doc(FP,DUALIZA))
        self.c.execute("UPDATE events SET series_id='fpup',payload=json_set(payload,'$.seriesId','fpup')")
        self.assertEqual(agg.ingest(self.c,doc(FP,DUALIZA.replace('19 de enero','26 de enero'))),'duplicate')
        self.assertEqual(self.events()[0]['start'],'2027-01-19')
        org = student.organization(self.c,(ULL,'Club de estudiantes',None),'Club','Club','Club de estudiantes')
        self.c.execute('UPDATE events SET series_id=NULL,organization_id=?,payload=json_remove(payload,"$.seriesId")',(org,))
        self.assertEqual(agg.ingest(self.c,doc(ULL+'otra',DUALIZA)),'duplicate')
        self.assertEqual(self.events()[0]['organizationId'],org)

    def test_review_only_one_missing_and_recovery(self):
        for _ in range(2):
            self.assertEqual(agg.ingest(self.c,doc(FP,DUALIZA.replace(' de 2027',''))),'review')
        row, = self.c.execute(revision.OPEN).fetchall()
        self.assertEqual(row['reason'],'aggregate_missing_date')
        self.assertFalse(self.events())
        agg.ingest(self.c,doc(FP,DUALIZA))
        self.assertEqual(revision.sizes(self.c)['cola'],0)

    def test_reject_stale_foreign_cancelled_and_irrelevant(self):
        for data in [dict(EVENT,eventStatus='EventCancelled'),dict(EVENT,endDate='2026-12-20'),
                     dict(EVENT,startDate='2026-11-30',endDate='2026-11-30'),
                     dict(EVENT,location=dict(address=dict(addressLocality='Madrid',addressCountry='US'))),
                     dict(EVENT,url=ULL+'otra/')]:
            with self.subTest(data=data):
                self.assertEqual(agg.ingest(self.c,doc(OITF,ld(data)+DESCRIPTION)),'discarded')
        for label in ('Organizado por la Universidad de La Laguna','Descuento para estudiantes',
                      'Abierto a todos, también para estudiantes','<aside>Para estudiantes</aside>'):
            self.assertEqual(agg.ingest(self.c,doc(OITF,ld(EVENT)+label)),'discarded')
        self.assertFalse(self.events())
        self.assertEqual(revision.sizes(self.c)['cola'],0)

    def test_online_spain_and_contradiction(self):
        data = dict(EVENT,location={'@type':'VirtualLocation'},eventAttendanceMode='OnlineEventAttendanceMode')
        self.assertEqual(agg.ingest(self.c,doc(OITF,ld(data)+DESCRIPTION+'<footer>España</footer>')),'review')
        self.assertFalse(self.events())
        html = ld(data)+'Ambiente universitario. Participantes de España.'
        self.assertEqual(agg.ingest(self.c,doc(OITF,html)),'verified')
        row, = self.events()
        self.assertEqual((row['city'],row['modality'],row['coords']),(None,'online',None))
        self.assertEqual(agg.ingest(self.c,doc(OITF,html+' Se celebrará el 23 de enero de 2027.')),'discarded')

    def test_news_and_hackathonspain_are_intermediate(self):
        index = doc(ULL,'<article><a href="https://luma.com/zbw4niq0">INSCRÍBETE</a></article>')
        self.assertEqual(list(agg.candidates(dict(adapter='news'),index)),[('https://luma.com/zbw4niq0','official')])
        html = ld(dict(EVENT,offers={'url':'https://datathon.cat'}))
        self.assertEqual(list(agg.candidates(dict(adapter='mirror'),doc(ULL,html))),[('https://datathon.cat','official')])

    def test_mlh_tribe_rss_ical_sitemap(self):
        mlh = {'props':{'pastEvents':[{'websiteUrl':'https://hackeps.dev/','venueAddress':{'country':'ES'}},
                                     {'websiteUrl':'https://example.com','venueAddress':{'country':'US'}}]}}
        html = '<script type="application/json" data-page="app">'+json.dumps(mlh)+'</script>'
        self.assertEqual(list(agg.links(dict(adapter='mlh'),doc(ULL,html))),['https://hackeps.dev/'])
        for kind,raw in [('tribe',json.dumps({'events':[dict(title=TITLE,url=OITF)]})),
                         ('rss',f'<rss><channel><item><title>{TITLE}</title><link>{OITF}</link></item></channel></rss>'),
                         ('sitemap',f'<urlset><url><loc>{OITF}</loc></url></urlset>'),
                         ('ical',f'BEGIN:VCALENDAR\nBEGIN:VEVENT\nSUMMARY:{TITLE}\nURL:{OITF}\nEND:VEVENT\nEND:VCALENDAR')]:
            with self.subTest(kind=kind):
                self.assertEqual(list(agg.candidates(dict(adapter=kind),(ULL,raw,None))),[(OITF,'official')])

    def test_failure_wait_and_budget(self):
        with patch.object(agg,'LIMIT',1):
            first = self.crawl({ULL:ld([EVENT,dict(EVENT,url=FP)])})
            second = self.crawl({})
        self.assertEqual(len(first),2)
        self.assertEqual(len(second),1)
        self.assertNotEqual(first[-1],second[0])
        self.clock += timedelta(hours=11)
        self.assertEqual(self.crawl({}),[])
        self.clock += timedelta(hours=1)
        self.assertEqual(set(self.crawl({})),{ULL,OITF,FP})
        self.clock += timedelta(hours=12)
        self.assertEqual(self.crawl({}),[ULL])

    def test_refresh_mlh_once_after_channels(self):
        mlh = 'https://www.mlh.com/seasons/2027/events'
        config = dict(directories=[],events=[],startups=[],watch=[dict(adapter='program',url=mlh)],
                      agregadores=[dict(adapter='mlh',url=mlh.replace('2027','{season}'))])
        calls = []
        def read(url,binary=False):
            calls.append(url)
            return '<script data-page="app" type="application/json">{"props":{"upcomingEvents":[]}}</script>',url
        with patch.object(student,'load',return_value=config),patch.object(estilos,'fetch',side_effect=read), \
             patch.object(student,'channels',side_effect=lambda *_:calls.append('channels')):
            self.assertTrue(student.refresh(self.c)['completo'])
        self.assertEqual(calls,['channels',mlh])

    def test_deepbridge_question_and_answer_and_open_audience(self):
        url = 'https://luma.com/zbw4niq0'
        event = dict(EVENT,url=url,name='Hackathon DeepBridge',startDate='2026-10-28T09:00:00.000+01:00',
                     endDate='2026-10-29T20:00:00.000+01:00',
                     location={'address':{'addressCountry':'ES','addressLocality':'Valencia'}})
        html = ld(event)+'<main><h1>Hackathon DeepBridge</h1>¿A quién va dirigido? \u200b Estudiantes de grado y máster'
        self.clock = datetime(2026,10,1,tzinfo=timezone.utc)
        self.assertEqual(agg.ingest(self.c,doc(url,html+'. Abierto a todos.</main>')),'discarded')
        self.assertEqual(agg.ingest(self.c,doc(url,html+'</main>')),'verified')
        self.assertEqual(self.events()[0]['end'],'2026-10-29')

    def test_deadline_and_news_date_are_not_event_dates(self):
        for date_label in ('Publicado el 21 de febrero de 2027','Cierre de inscripción el 21 de febrero de 2027',
                           '<time datetime="2027-02-21">21 de febrero de 2027</time>'):
            html = '<h1>Hackathon universitario</h1>'+date_label+' Taller para estudiantes. Ciudad: Sevilla.'
            with self.subTest(date_label=date_label):
                self.assertEqual(agg.ingest(self.c,doc(FP,html)),'review')
        self.assertEqual(revision.sizes(self.c)['cola'],1)
        self.assertFalse(self.events())
