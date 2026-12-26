from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import json

from bs4 import BeautifulSoup
import canales
import conectores
import db
import descubrir
import estilos
import release
import student

BASE = 'https://club.example/'
GDG = 'https://gdg.community.dev/'
SLUG = 'gdg-on-campus-test-spain'
DETAIL = GDG+'events/details/google-'+SLUG+'-presents-taller/'


def ld(data):
    return '<script type="application/ld+json">'+json.dumps(data)+'</script>'


def bevy(**props):
    return '<script id="__NEXT_DATA__">'+json.dumps(dict(props=dict(pageProps=props)))+'</script>'


def event(**kw):
    return {'@type':'Event','name':'Taller','organizer':{'name':'Club'},'url':BASE+'taller',
            'startDate':'2099-01-02','location':dict(address=dict(addressLocality='Madrid',addressCountry='ES')),**kw}


def gdg(**kw):
    return dict(dict(id=9,title='Taller',status='Published',chapter_slug=SLUG,chapter_title='Campus',
                     url=DETAIL,start_date_iso='2099-01-02',end_date_iso='2099-01-02',
                     venue_name='Campus',venue_city='Madrid',is_virtual_event=True),**kw)


class Canales(TestCase):
    def setUp(self):
        self.c = db.connect(':memory:')
        self.addCleanup(self.c.close)
        student.setup(self.c)
        self.org = student.organization(self.c,(BASE,'Club de estudiantes',None),'Club','Club','Club de estudiantes')
        self.src = dict(name='Club',organization_id=self.org,kind='website',url=BASE)

    def ingest(self,html,url=BASE):
        soup = BeautifulSoup(html,'html.parser')
        student.structured(self.c,self.src,(url,student.plain(soup),soup))

    def events(self):
        return release.rows(self.c)['events']

    def crawl(self,pages,manual=()):
        def fetch(url,binary=False):
            if url not in pages:raise ValueError('HTTP 404')
            return pages[url],url
        with patch.object(estilos,'fetch',side_effect=fetch) as get,patch.object(conectores,'fetch',side_effect=fetch):
            student.channels(self.c,dict(events=manual))
        return [call.args[0] for call in get.call_args_list]

    def test_reprogramacion_url_y_clave_heredada(self):
        ident = student.key(self.org,BASE+'taller','2099-01-02')
        student.save_event(self.c,ident,dict(name='Taller',url=BASE+'taller',city='Madrid',type='Talleres',
                           start='2099-01-02',end='2099-01-02'),self.org,(BASE,'Club',None),
                           {'eligibility':('organizer','Club')})
        self.ingest(ld(event(startDate='2099-02-02',url=BASE+'taller/?utm_source=boletin',eventStatus='EventRescheduled')))
        row, = self.events()
        self.assertEqual((row['id'],row['start']),(ident,'2099-02-02'))
        self.assertFalse(self.c.execute("SELECT 1 FROM revisions WHERE status='quarantine'").fetchone())

    def test_dos_sesiones_sin_uid_misma_url(self):
        rows = [event(startDate='2099-01-02T10:00'),event(startDate='2099-01-02T13:00')]
        self.ingest(ld(rows))
        self.ingest(ld(rows[::-1]))
        self.assertEqual({r['startAt'] for r in self.events()},{r['startDate'] for r in rows})
        self.assertEqual(len(self.events()),2)

    def test_uid_reprogramacion_sin_duplicar_otra_sesion(self):
        self.ingest(ld([event(identifier='a'),event(identifier='b')]))
        before = {r['id'] for r in self.events()}
        self.ingest(ld([event(identifier='a',startDate='2099-02-06'),event(identifier='b')]))
        self.assertEqual({r['id'] for r in self.events()},before)
        self.assertEqual([r['start'] for r in self.events()],['2099-01-02','2099-02-06'])

    def test_manual_no_bloquea_web_ni_duplica(self):
        student.channel(self.c,self.org,BASE,BASE)
        manual = dict(id='publicado',url=BASE,city='Madrid',name='Taller',quote='Club',organization=self.org)
        student.event(self.c,manual,(BASE,'Club Taller Madrid',None))
        self.assertIn(BASE,self.crawl({BASE:ld(event(url=BASE))},[manual]))
        row, = self.events()
        self.assertEqual((row['id'],row['start']),('publicado','2099-01-02'))

    def test_respeta_sede_e_inscripcion_de_ficha_publicada(self):
        student.channel(self.c,self.org,BASE,BASE)
        item = dict(name='Taller',url=BASE,city='Madrid',type='Talleres',start='2099-01-02',end='2099-01-02',
                    place=dict(venue='Facultad de Ingeniería'),registration=dict(url=BASE+'signup'))
        student.save_event(self.c,'publicado',item,self.org,(BASE,'Club',None),{'eligibility':('organizer','Club')})
        self.crawl({BASE:ld(event(url=BASE))},[dict(id='publicado',url=BASE)])
        row, = self.events()
        self.assertEqual(row['registration']['url'],BASE+'signup')
        self.assertEqual(row['place']['venue'],'Facultad de Ingeniería')

    def test_reprogramacion_url_canonica(self):
        html='<link rel="canonical" href="/taller">'
        self.ingest(html+ld(event(url=None)),BASE+'detalle')
        ident=self.events()[0]['id']
        self.ingest(html+ld(event(url=None,startDate='2099-03-01')),BASE+'nuevo')
        row, = self.events()
        self.assertEqual((row['id'],row['start']),(ident,'2099-03-01'))

    def test_cancelacion_no_resucita_con_otro_identificador(self):
        self.ingest(ld(event()))
        self.ingest(ld(event(eventStatus='EventCancelled')))
        self.ingest(ld(event()))
        self.assertFalse(self.events())

    def test_eventseries_grafo_local_y_fecha_explicita(self):
        org = {'@type':'Organization','@id':'#org','name':'Club'}
        row = event(**{'@type':'EventSeries','organizer':{'@id':'#org'},'startDate':None})
        for description in ('Del 3 al 4 de enero.', 'Inscripciones del 3 al 4 de enero de 2099.'):
            self.ingest(ld({'@graph':[org,dict(row,description=description)]}))
        self.assertFalse(self.events())
        self.ingest(ld({'@graph':[org,dict(row,description='Taller. Del 3 al 4 de enero de 2099.')]}))
        self.assertEqual(self.events()[0]['end'],'2099-01-04')

    def test_gdg_slug_online_publicable_sin_ubicacion(self):
        self.src.update(url=GDG+SLUG+'/')
        self.ingest(bevy(eventData=gdg())+ld(event()),DETAIL)
        row, = self.events()
        self.assertEqual(row['modality'],'online')
        for k in ('place','city','coords','region','province','timezone'):self.assertIsNone(row.get(k))
        self.assertIn('modality',row['sources'][0]['fields'])
        student.startup(self.c,dict(name='Demo',university='Universidad',program='Programa',quote='estudiante',
                        stage='proyecto',stageQuote='proyecto',website=BASE),(BASE,'Demo Programa estudiante proyecto',None))
        with TemporaryDirectory() as temp:
            root=Path(temp)
            (root/'index.html').write_text('<a href="agenda/">Agenda</a>')
            release.publish(self.c,root,migrate=True)
            self.assertEqual(json.loads((root/'agenda.json').read_text())['events'][0]['modality'],'online')

    def test_gdg_titulo_y_rechazos_sin_fallback(self):
        self.src.update(url=GDG+SLUG+'/')
        for row in [gdg(chapter_slug='otro'),gdg(is_hidden=True),gdg(status='Draft'),
                    gdg(end_date_iso='2010-01-03',start_date_iso='2010-01-02'),
                    gdg(description='<p>Fecha: Jueves, 10 de diciembre de 2026.</p>')]:
            self.ingest(bevy(eventData=row)+ld(event()),DETAIL)
        self.assertFalse(self.events())
        self.ingest(bevy(eventData=gdg(chapter_slug=None,chapter_title='Club')),DETAIL)
        self.assertEqual(len(self.events()),1)

    def test_gdg_cohost_exige_prueba_en_la_ficha_o_capitulo(self):
        self.src.update(url=GDG+SLUG+'/')
        url = DETAIL+'cohost-'+SLUG
        row = gdg(chapter_slug='otro')
        self.ingest(bevy(eventData=row),url)
        self.assertFalse(self.events())
        self.ingest(bevy(eventData=dict(row,cohosts=[dict(slug=SLUG)])),url)
        self.assertEqual(self.events()[0]['url'],DETAIL)

    def test_gdg_una_convocatoria_dos_capitulos(self):
        self.src.update(url=GDG+SLUG+'/')
        html = bevy(eventData=gdg(cohosts=[dict(slug='otro')]))
        self.ingest(html,DETAIL)
        org = student.organization(self.c,(BASE,'Otro',None),'Otro','Club','Otro')
        self.src.update(url=GDG+'otro/',organization_id=org,name='Otro')
        self.ingest(html,DETAIL+'cohost-otro/')
        row, = self.events()
        self.assertEqual(row['organizationRoles'],[dict(organizationId=org,role='coorganizer')])

    def test_scan_descarta_bevy_oculto_aunque_haya_jsonld(self):
        html = bevy(eventData=gdg(is_hidden=True))+ld(event(name='Taller de Linux',url=DETAIL))
        with patch.object(descubrir,'fetch',return_value=(html,DETAIL)):
            self.assertEqual(descubrir.scan(DETAIL),([],[]))

    def test_cohost_desde_lista_oficial_live(self):
        url = GDG+SLUG+'/'
        student.channel(self.c,self.org,url,url)
        key = '/api/event_slim/for_chapter/7/?status=Live'
        row = dict(url=DETAIL,cohost_registration_url=DETAIL+'cohost-'+SLUG)
        chapter = bevy(chapterData=dict(id=7),chapterSlug=SLUG,customBlockData=dict(
                       prefetchedData={key:dict(data=dict(results=[row]))}))
        self.crawl({url:chapter,DETAIL:bevy(eventData=gdg(chapter_slug='otro'))})
        row, = self.events()
        self.assertEqual({s['url'] for s in row['sources']},{url,DETAIL})

    def test_sitemap_gdg_futuro_antes_del_mes_actual_y_pasados(self):
        url = GDG+SLUG+'/'
        student.channel(self.c,self.org,url,url)
        self.ingest(bevy(eventData=gdg(start_date_iso='2010-01-01',end_date_iso='2010-01-01')),DETAIL)
        future = DETAIL.replace('taller','futuro')
        other = DETAIL.replace('taller','otro')
        pages = {url:'<html></html>',GDG+'sitemap-events-2026-12.xml':f'<loc>{other}</loc>',
                 GDG+'sitemap-events-2027-01.xml':f'<loc>{future}</loc><loc>{DETAIL}</loc>',
                 future:bevy(eventData=gdg(url=future,id=8))}
        with patch.object(canales,'LIMIT',1),patch.object(descubrir,'today',return_value=datetime(2026,12,23).date()):
            self.assertEqual(self.crawl(pages),[url,future])
        self.assertEqual(self.events()[0]['url'],future)

    def test_feeds_sitemap_y_plataformas(self):
        student.channel(self.c,self.org,BASE,BASE)
        pages = {BASE:'''<link rel="alternate" type="application/rss+xml" href="/rss">
                 <link rel="alternate" type="application/atom+xml" href="/atom">
                 <a href="https://lu.ma/club">Calendario</a>
                 <a href="https://www.meetup.com/grupo/">Agenda</a>
                 <a href="https://eventbrite.es/o/club">Eventos</a>''',
                 BASE+'rss':'<rss><channel><item><link>/uno</link><pubDate>2010</pubDate></item></channel></rss>',
                 BASE+'atom':'<feed xmlns="urn:atom"><entry><link href="/dos"/></entry></feed>',
                 BASE+'sitemap.xml':'<urlset><url><loc>/eventos/tres</loc></url><url><loc>https://intruso.test/eventos/</loc></url></urlset>',
                 'https://lu.ma/club':'<a href="/abcd">Taller</a>',
                 'https://lu.ma/abcd':ld(event(organizer={'name':'Otro'})),
                 'https://www.meetup.com/grupo/':'<html/>',
                 'https://eventbrite.es/o/club':'<a href="/e/cuatro">Conferencia</a>'}
        for path in ['uno','dos','eventos/tres']:
            pages[BASE+path]=ld(event(url=BASE+path))
        ticket = 'https://eventbrite.es/e/cuatro'
        pages[ticket]=ld(event(url=ticket))
        urls = self.crawl(pages)
        self.assertIn('https://www.meetup.com/grupo/events/ical/',urls)
        self.assertNotIn('https://intruso.test/eventos/',urls)
        # Eventbrite no permite la lectura automatizada. Ni el perfil ni la ficha.
        self.assertFalse([u for u in urls if 'eventbrite' in u])
        self.assertEqual({r['url'] for r in self.events()},{BASE+'uno',BASE+'dos',BASE+'eventos/tres'})
        self.assertTrue(self.c.execute("SELECT 1 FROM review_queue WHERE reason='organizer_mismatch'").fetchone())

    def test_calendario_academico_no_es_convocatoria(self):
        notices=['Canvi horari de classe a dijous','Cambio de aula','No hi ha classe','Dia festiu','Vacances de Nadal',
                 'Exámenes finales','Inici de curs','Inicio del curso 2026/27','Final de quadrimestre','Junta de delegats',
                 'Període de matrícula','Día no lectivo','Reunió de delegació']
        acts=['Domina la terminal: uso avanzado de bash','Introdución á terminal','XII JFET','Taller sobre exámenes',
              'Inicio del curso de Python','Clase abierta de robótica','Reunión de bienvenida','Xerrada: canvi de grup']
        source=dict(url=BASE+'a.ics',kind='ical',_capture=True)
        def read(t):return canales.conectores.normalize(source,t,'',BASE+'a','2099-01-01','2099-01-01',None)
        self.assertEqual([t for t in notices if read(t)],[])
        self.assertEqual([t for t in acts if not read(t)],[])

    def test_ical_y_tribe_organizador_explicito(self):
        student.channel(self.c,self.org,BASE,BASE)
        ical = '''BEGIN:VCALENDAR
VERSION:2.0
X-WR-CALNAME:Club
BEGIN:VEVENT
UID:primera
ORGANIZER;CN=Club:mailto:club@example.org
SUMMARY:Primer encuentro
DTSTART;VALUE=DATE:20990101
LOCATION:Madrid\\, España
END:VEVENT
BEGIN:VEVENT
UID:otra
ORGANIZER;CN=Otro:mailto:otro@example.org
SUMMARY:Ajeno
DTSTART;VALUE=DATE:20990102
LOCATION:Madrid\\, España
END:VEVENT
END:VCALENDAR'''
        row = dict(id=19,url=BASE+'tribe',title='Otra',start_date='2099-01-02',venue=dict(city='Madrid'),
                   organizer=[dict(organizer='Otro'),dict(organizer='Club')])
        pages = {BASE:'''<meta name="generator" content="WordPress"><a href="webcal://club.example/agenda.ics">Suscribir</a>
                     <link rel="alternate" type="text/calendar" href="/agenda.ics">''',
                 BASE+'agenda.ics':ical, BASE.rstrip('/')+canales.TRIBE:json.dumps(dict(events=[row],total_pages=1))}
        urls = self.crawl(pages)
        self.assertEqual(urls.count(BASE+'agenda.ics'),1)
        self.assertEqual([r['name'] for r in self.events()],['Primer encuentro','Otra'])
        self.c.execute("UPDATE organization_channels SET next_check_at=NULL")
        self.assertEqual(self.crawl(pages),[BASE])  # Lo recién leído espera al ciclo siguiente.
        self.c.execute("UPDATE organization_channels SET next_check_at=NULL")
        self.c.execute("UPDATE channel_visits SET next_check_at='2020-01-01T00:00:00+00:00'")
        pages[BASE+'agenda.ics']=ical.replace('20990101','20990107')
        self.crawl(pages)
        self.assertEqual([r['start'] for r in self.events()],['2099-01-02','2099-01-07'])

    def test_planificacion_y_recuperacion(self):
        student.channel(self.c,self.org,BASE,BASE)
        t = datetime(2098,1,1,tzinfo=timezone.utc)
        self.c.execute("UPDATE organization_channels SET next_check_at='2098-01-01 01:00:00'")
        with patch.object(student,'now',return_value=t.isoformat()):self.assertFalse(self.crawl({}))
        t += timedelta(hours=1)
        for failures,hours in enumerate((1,2,4,8,16,32,64,128,168,168),1):
            with patch.object(student,'now',return_value=t.isoformat()):
                self.assertEqual(self.crawl({}),[BASE])
                self.assertFalse(self.crawl({}))
            t += timedelta(hours=hours)
            row=self.c.execute('SELECT * FROM organization_channels').fetchone()
            self.assertEqual((row['failures'],row['next_check_at']),(failures,t.isoformat()))
        with patch.object(student,'now',return_value=t.isoformat()):self.crawl({BASE:'<html/>'})
        row=self.c.execute('SELECT * FROM organization_channels').fetchone()
        self.assertEqual((row['failures'],row['last_ok'],row['next_check_at']),(0,t.isoformat(),(t+timedelta(hours=12)).isoformat()))

    def test_convocatorias_antes_que_indices(self):
        detail = [dict(organization_id='a',url=GDG+str(i),adapter='detail',priority=0) for i in range(9)]
        probes = [dict(organization_id=str(i),url=f'https://web{i}.example/feed',adapter='feed',priority=1) for i in range(30)]
        self.assertEqual([s['adapter'] for s in canales.fair(probes+detail,12)],['detail']*9+['feed']*3)

    def test_el_cupo_avanza_entre_ciclos(self):
        student.channel(self.c,self.org,BASE,BASE)
        pages = {BASE:''.join(f'<a href="/eventos/{i}">Taller {i}</a>' for i in range(6))}
        pages.update({BASE+f'eventos/{i}':'<html><body>Taller pasado</body></html>' for i in range(6)})
        read = set()
        with patch.object(canales,'LIMIT',2):
            for _ in range(4):
                self.c.execute("UPDATE organization_channels SET next_check_at=NULL")
                read.update(u for u in self.crawl(pages) if '/eventos/' in u)
        self.assertEqual(len(read),6)

    def test_cupo_y_url_compartida(self):
        urls = [dict(organization_id='a',url=BASE+str(i)) for i in range(100)]
        urls.extend([dict(organization_id='b',url=BASE),dict(organization_id='c',url='https://otro.example/')])
        self.assertEqual([s['organization_id'] for s in canales.fair(urls,3)],['a','c','b'])
        student.channel(self.c,self.org,BASE,BASE)
        student.organization(self.c,(BASE,'Otro',None),'Otro','Club','Otro',links=[BASE])
        self.assertEqual(self.crawl({BASE:ld(event())}).count(BASE),1)
        self.assertEqual(len(self.events()),1)
