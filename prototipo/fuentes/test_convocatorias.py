"""Regresiones de canales acreditados. Recortes Bevy del 23 de diciembre de 2026."""
from datetime import date
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from bs4 import BeautifulSoup
import agenda_html, canales, db, descubrir, estilos, release, revision, student
from event_schema import when, schema
from test_canales import BASE, GDG, SLUG, DETAIL, bevy, event, gdg, ld


class Convocatorias(TestCase):
    def setUp(self):
        self.c=db.connect(':memory:')
        self.addCleanup(self.c.close)
        student.setup(self.c)
        self.org=student.organization(self.c,(BASE,'Club de estudiantes',None),'Club','Club','Club de estudiantes')
        self.src=dict(name='Club',organization_id=self.org,kind='website',url=BASE,depth=0,domain='club.example')
        clock=patch.object(descubrir,'today',return_value=date(2026,10,1))
        clock.start()
        self.addCleanup(clock.stop)

    def ingest(self,html,url=BASE):
        soup=BeautifulSoup(html,'html.parser')
        canales.structured(self.c,self.src,(url,student.plain(soup),soup))

    def rows(self):
        return release.rows(self.c)['events']

    def test_ucam_modalidad_acreditada_y_sede_desconocida(self):
        slug='gdg-on-campus-ucam-murcia-spain'
        self.src.update(url=GDG+slug+'/',city='Murcia')
        url=GDG+'events/details/google-'+slug+'-presents-taller-arquitectura-de-los-computadores-1/'
        item=dict(id=138101,title='Taller Arquitectura de los computadores',url=url,
                  chapter_slug=slug,chapter_title='GDG on Campus UCAM - Murcia, Spain',status='Published',
                  start_date_iso='2026-12-28T10:00:00+01:00',end_date_iso='2026-12-28T11:00:00+01:00',
                  venue_name=None,venue_city=None,is_virtual_event=False,audience_type='VIRTUAL',
                  event_timezone='Europe/Madrid')
        self.ingest(bevy(eventData=item),url)
        row,=self.rows()
        self.assertEqual((row['modality'],row['name']),('online',item['title']))
        self.assertEqual(row['startAt'],'2026-12-28T09:00:00+00:00')
        self.assertIn('10:00–11:00',when(row))
        self.assertIn('modality',row['sources'][0]['fields'])
        self.ingest(bevy(eventData=dict(item,audience_type=None,event_timezone=None)),url)
        pending,=self.rows()
        self.assertEqual(row['id'],pending['id'])
        self.assertIsNone(pending['modality'])
        for check in (row,pending):
            for field in ('city','coords','region','province','place'):self.assertIsNone(check.get(field))
            self.assertIsNone(schema(check,url))
        with TemporaryDirectory() as tmp:
            for check,label in ((row,'Online'),(pending,'Sede por confirmar')):
                agenda_html.generate(dict(events=[check]),Path(tmp))
                for path in ('agenda/','agenda/eventos/'+row['id']+'/'):
                    html=(Path(tmp)/path/'index.html').read_text()
                    self.assertIn(label,html)
                    self.assertNotIn('application/ld+json',html)
                    self.assertNotIn('ciudades/',html)

    def test_gdg_conflicto_recurrente_y_recuperacion(self):
        self.src.update(url=GDG+SLUG+'/')
        item=gdg(title='Taller de Telecomunicaciones con el COITT',start_date_iso='2027-03-30T15:00:43+02:00',
                 end_date_iso='2027-03-30T17:00:43+02:00',audience_type='IN_PERSON',is_virtual_event=True,
                 venue_city='Barcelona',venue_zip_code='08193',venue_address='Carrer de les Sitges')
        self.ingest(bevy(eventData=item),DETAIL)
        row,=self.rows()
        self.assertEqual(row['city'],'Cerdanyola del Vallès')
        self.assertNotEqual(row['modality'],'online')
        for _ in range(2):
            self.ingest(bevy(eventData=dict(item,description='Fecha: Jueves, 10 de diciembre de 2026. Hora: 15-17h.')),DETAIL)
            self.assertFalse(self.rows())
            self.assertEqual(revision.sizes(self.c)['cola'],1)
        self.ingest(bevy(eventData=dict(item,description='Fecha: 30/03/2027.')),DETAIL)
        self.assertEqual(self.rows()[0]['id'],row['id'])
        self.assertEqual(revision.sizes(self.c)['cola'],0)

    def test_organizador_dominio_propio_y_plataformas(self):
        root='https://ieeesb-uniovi.es/'
        name='IEEE · Universidad de Oviedo'
        org=student.organization(self.c,(root,name,None),name,'IEEE',name)
        university='https://www.uniovi.es/asociaciones/ieee/'
        platform='https://lu.ma/ieee'
        for url in (root,university,platform):student.channel(self.c,org,url,root)
        def page(url,binary=False):
            if url not in (root,university,platform):raise ValueError('404')
            return ld([event(name='Taller '+str(i),organizer=party,url=url+'taller'+str(i))
                       for i,party in enumerate([None,{'name':'IEEE Student Branch Uniovi'},
                              {'name':'IEEE SB Uniovi'},{'name':'IEEE Student Branch Madrid'},
                              {'@id':'#desconocido'}])]),url
        with patch.object(estilos,'fetch',side_effect=page):
            canales.channels(self.c,{})
        self.assertEqual({e['url'] for e in self.rows()},{root+'taller0',root+'taller1',root+'taller2'})

    def test_dominio_compartido_no_acredita_organizador(self):
        student.channel(self.c,self.org,BASE,BASE)
        other=student.organization(self.c,(BASE,'Lectura',None),'Lectura','Club','Lectura')
        student.channel(self.c,other,BASE,BASE)
        with patch.object(estilos,'fetch',return_value=(ld(event(organizer=None)),BASE)):
            canales.channels(self.c,{})
        self.assertFalse(self.rows())

    def test_aplazado_cancelado_sin_duplicar_incidencias(self):
        self.ingest(ld(event()))
        ident=self.rows()[0]['id']
        self.ingest(ld(event(eventStatus='EventPostponed')))
        self.assertIsNone(self.rows()[0]['start'])
        for _ in range(2):self.ingest(ld(event(eventStatus='EventCancelled')))
        self.assertFalse(self.rows())
        cancelled,=release.cancellations(self.c)
        self.assertEqual((cancelled['id'],cancelled['start']),(ident,'2099-01-02'))
        self.assertEqual(revision.sizes(self.c)['cola'],0)

    def test_reprogramado_tras_aplazamiento(self):
        self.ingest(ld(event()))
        ident=self.rows()[0]['id']
        self.ingest(ld(event(eventStatus='EventPostponed')))
        self.ingest(ld(event(name='Taller 2099',eventStatus='EventRescheduled',startDate='2099-02-02')))
        row,=self.rows()
        self.assertEqual((row['id'],row['start'],row['eventState']),(ident,'2099-02-02','confirmed'))

    def test_serie_anade_ano_y_respeta_sesiones_distintas(self):
        self.ingest(ld(event(name='HackUDC',startDate='2027-02-26')))
        ident=self.rows()[0]['id']
        self.ingest(ld(event(name='HackUDC 2027',startDate='2027-02-26')))
        self.assertEqual([r['id'] for r in self.rows()],[ident])
        self.ingest(ld([event(name='HackUDC 2027',startDate='2027-02-26'),
                        event(name='HackUDC 2027',startDate='2027-02-27')]))
        self.assertEqual(len(self.rows()),2)

    def test_raices_vencidas_y_capitulos_fuera_del_cupo(self):
        websites=[dict(organization_id=str(i),url=f'https://web{i}.example/',next_check_at='2026-10-01') for i in range(60)]
        chapters=[dict(organization_id='g'+str(i),url=GDG+str(i),next_check_at='2026-09-01') for i in range(9)]
        selected=list(canales.fair(websites+chapters,60))
        self.assertTrue(all(s in selected for s in chapters))
        for s in websites+chapters:student.channel(self.c,self.org,s['url'],BASE)
        self.c.execute("UPDATE organization_channels SET next_check_at='2020-01-01' WHERE url NOT LIKE '%gdg.community.dev%'")
        with patch.object(canales,'crawl',return_value=[]) as crawl,patch.object(canales,'gdg_links',return_value=[]) as links:
            canales.channels(self.c,{})
        self.assertGreater(len(crawl.call_args_list[0].args[1]),60)
        self.assertEqual(len(links.call_args.args[0]),9)

    def test_enlaces_de_navegacion(self):
        html='''<header><a href="/events/antiguo">Hackathon 2021</a></header>
        <nav><a href="/programa">Eventos</a><a href="/inscripcion/newsletter">Inscripción</a></nav>
        <main><a href="/taller">Taller</a></main>
        <footer><a href="https://lu.ma/otro">Socios</a></footer>'''
        doc=(BASE,'',BeautifulSoup(html,'html.parser'))
        urls=[s['url'] for s in canales.html_links(self.src,doc) if s]
        self.assertEqual(urls,[BASE+'programa',BASE+'taller',BASE+'sitemap.xml'])

    def test_online_jsonld_sin_tema_y_pais_extranjero(self):
        virtual={'@type':'VirtualLocation','url':'https://example.org/reunion'}
        self.ingest(ld([event(name='Teatro online',location=virtual,startDate='2099-06-02T22:30Z',
                              endDate='2099-06-03T00:30Z',eventAttendanceMode='https://schema.org/OnlineEventAttendanceMode'),
                        event(name='Otro',location=None,organizer={'name':'Otro'}),
                        event(name='Viaje',location=dict(address=dict(addressLocality='Lisboa',addressCountry='PT'))),
                        event(name='Cancelado',location=None),event(name='Feria',location=None,startDate='2099-06-31')]))
        row,=self.rows()
        self.assertEqual((row['modality'],row['start'],row['city']),('online','2099-06-03',None))
        self.assertIn('00:30–02:30',when(row))

    def test_ical_canarias_dias_enteros_y_ubicacion_desconocida(self):
        raw=r"""BEGIN:VCALENDAR
VERSION:2.0
BEGIN:VEVENT
UID:escena
SUMMARY:Teatro
ORGANIZER;CN=Club:mailto:club@example.org
DTSTART:20990601T223000Z
DTEND:20990602T010000Z
LOCATION:Las Palmas de Gran Canaria\, España
END:VEVENT
BEGIN:VEVENT
UID:lectura
SUMMARY:Lectura
ORGANIZER;CN=Club:mailto:club@example.org
DTSTART;VALUE=DATE:20990603
DTEND;VALUE=DATE:20990606
END:VEVENT
BEGIN:VEVENT
UID:curso
SUMMARY:Taller
ORGANIZER;CN=Club:mailto:club@example.org
LOCATION:Online
DTSTART;TZID=Atlantic/Canary:20990604T113000
DURATION:PT90M
END:VEVENT
END:VCALENDAR"""
        list(canales.parse(self.c,dict(self.src,adapter='ical'),(BASE,raw,None),set()))
        a,b,c=self.rows()
        self.assertEqual((a['timezone'],a['start'],a['end']),('Atlantic/Canary','2099-06-01','2099-06-02'))
        self.assertIn('23:30',when(a))
        self.assertEqual((b['city'],b['modality'],b['end'],b.get('startAt')),(None,None,'2099-06-05',None))
        self.assertEqual((c['modality'],c['timezone']),('online','Atlantic/Canary'))
        self.assertIn('11:30–13:00',when(c))

    def test_tribe_modalidad_privacidad_y_fecha(self):
        row=dict(id=1,title='Taller de teatro',url=BASE+'taller',start_date='2099-05-04 10:00:00',
                 organizer=[dict(organizer='Club')],timezone='Europe/Madrid',venue=[])
        raw=json.dumps(dict(events=[row,dict(row,id=2,is_virtual=True,title='Webinar'),
                    dict(row,id=3,hide_from_listings=True),dict(row,id=4,status='draft'),
                    dict(row,id=5,event_status='postponed'),dict(row,id=6,end_date='2099-05-04 09:00:00')]))
        list(canales.parse(self.c,dict(self.src,adapter='tribe'),(BASE,raw,None),set()))
        self.assertEqual({(e['name'],e['modality'],e['city']) for e in self.rows()},
                         {('Taller de teatro',None,None),('Webinar','online',None)})

    def test_uid_distingue_cancelacion_y_conflicto(self):
        a,b=event(identifier='a'),event(identifier='b')
        self.ingest(ld([a,b]))
        self.ingest(ld(dict(a,eventStatus='EventPostponed')))
        self.ingest(ld(dict(a,eventStatus='EventCancelled',startDate=None)))
        self.assertEqual(len(self.rows()),1)
        self.assertEqual(len(release.cancellations(self.c)),1)
        self.assertEqual(revision.sizes(self.c)['cola'],0)
        self.ingest(ld([b,dict(b,startDate='2099-06-11')]))
        self.assertEqual(self.rows()[0]['start'],'2099-01-02')
        self.assertEqual(revision.sizes(self.c)['cola'],1)

    def test_ical_recurrencia_sin_sede(self):
        raw="""BEGIN:VCALENDAR
VERSION:2.0
BEGIN:VEVENT
UID:semanal
SUMMARY:Taller de lectura
ORGANIZER;CN=Club:mailto:club@example.org
DTSTART;TZID=Europe/Madrid:20261020T183000
DTEND;TZID=Europe/Madrid:20261020T193000
RRULE:FREQ=WEEKLY;COUNT=3
EXDATE;TZID=Europe/Madrid:20261027T183000
END:VEVENT
END:VCALENDAR"""
        for _ in range(2):
            list(canales.parse(self.c,dict(self.src,adapter='ical'),(BASE,raw,None),set()))
            rows=self.rows()
            self.assertEqual([r['start'] for r in rows],['2026-10-20','2026-11-03'])
            self.assertEqual([r['startAt'][11:16] for r in rows],['16:30','17:30'])
            for row in rows:self.assertIn('18:30–19:30',when(row))

    def test_sin_sede_no_hereda_la_ciudad_del_canal(self):
        self.src.update(city='Madrid')
        self.ingest(ld(event(location=None)))
        first,=self.rows()
        self.assertIsNone(first['city'])
        self.assertIsNone(first['timezone'])
        self.ingest(ld(event(location={'address':{'addressCountry':'ES','addressLocality':'Vigo'}})))
        second,=self.rows()
        self.assertEqual((second['id'],second['city']),(first['id'],'Vigo'))
        self.assertTrue(second['coords'])
