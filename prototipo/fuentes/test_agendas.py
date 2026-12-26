"""Recortes de Symposium y Tribe leídos el 23-12-2026 y mutaciones adversas."""
from datetime import datetime, timedelta, timezone
from unittest import TestCase
from unittest.mock import patch
import json

import agregadores as agg
import db
import descubrir
import estilos
import seguimiento
import student
from test_agregadores import doc, ld

US = 'https://eventos.us.es/'
URL = US+'161571/detail/xi-olimpiada-informatica-de-sevilla-fase-local.html'
EVENT = {
    '@type':'Event','name':'XI Olimpiada Informática de Sevilla (Fase Local)','url':URL,
    'description':'El objetivo de la Olimpiada Informática, destinada a estudiantes de Bachillerato y Ciclos Formativos de grado medio, es estimular el conocimiento de esta disciplina',
    'startDate':'2027-02-19T15:30:00+01:00','endDate':'2027-02-19T19:15:00+01:00',
    'eventAttendanceMode':'https://schema.org/OfflineEventAttendanceMode',
    'location':{'@type':'Place','name':'Escuela Técnica Superior de Ingeniería Informática, Av. de la Reina Mercedes, s/n, 41012 Sevilla, Sevilla, España',
                'address':{'@type':'PostalAddress','addressLocality':'Sevilla','addressCountry':'España'}},
    'organizer':{'@type':'Organization','name':'Universidad de Sevilla','url':False}}
PTS = 'https://ptsgranada.com/evento/hackathon-andalucia-emprende-granada-salud-2026/'
GRANADA = {'@type':'Event','url':PTS,'name':'Hackathon  Andalucía Emprende &#8211; Granada Salud 2026',
           'eventAttendanceMode':'https://schema.org/OfflineEventAttendanceMode',
           'startDate':'2026-10-29T08:00:00+01:00','endDate':'2026-10-29T15:00:00+01:00',
           'location':{'name':'Fundación PTS Granada','address':{'addressLocality':'Granada','addressCountry':'Spain'}}}
BLOCK = """<h1 class="tribe-events-single-event-title">Hackathon Andalucía Emprende – Granada Salud 2026</h1>
<div class="tribe-events-single tribe-blocks-editor"><div class="post-17170 tribe_events type-tribe_events status-publish">
<p class="wp-block-paragraph">Es un evento presencial donde <strong>100 alumnos competirán en 20 equipos</strong></p>
</div></div>"""
SHORT = 'https://eventos.uc3m.es/agenda/show_event/162334/inside-google-ciberseguridad-y-datos-desde-dentro.html'
BRIEF = """<?xml version="1.0" encoding="UTF-8"?><!DOCTYPE html><html><body>
<ul class="ag_event"><li class="ag_title"><h1>Inside Google: Ciberseguridad y datos desde dentro</h1></li>
<li class="ag_date">Inicio: Martes, 10 noviembre 14:15<br/> Fin: Martes, 10 noviembre 15:15</li>
<li class="ag_place">Universidad Carlos III de Madrid: Campus de Leganés</li>
<li class="ag_description"><p>Organiza: AI Student Collective</p>
<p><a href="https://aiscmadrid.com/events/event_registration.php?id=50">Enlace</a></p>
<p>Fecha: 10 de noviembre de 2026, de 14:15 a 15:15 horas.</p>
<p>Lugar: aula 2.3.A03. Campus de Leganés</p></li></ul></body></html>"""


def sitemap(*urls):
    return '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'+''.join(
        '<url><loc>'+u+'</loc></url>' for u in urls)+'</urlset>'


class Agendas(TestCase):
    def setUp(self):
        self.c = db.connect(':memory:')
        self.addCleanup(self.c.close)
        student.setup(self.c)
        self.clock = datetime(2026,10,1,tzinfo=timezone.utc)
        for p in (patch.object(student,'now',side_effect=lambda:self.clock.isoformat()),
                  patch.object(descubrir,'today',side_effect=lambda:self.clock.date()),
                  patch.object(seguimiento,'today',side_effect=lambda:str(self.clock.date()))):
            p.start()
            self.addCleanup(p.stop)

    def ingest(self,**change):
        return agg.ingest(self.c,doc(URL,ld(dict(EVENT,**change))),campus=True)

    def test_sitemap_rotation_isolated_failure_and_revalidation(self):
        root = US+'sitemap.xml'
        agendas = [dict(adapter='sitemap',url=url) for url in ('https://agenda.uib.es/sitemap.xml',root)]
        pages = {root:sitemap(URL,URL,URL.replace('eventos.us.es','example.org')),URL:ld(EVENT)}
        with patch.object(estilos,'fetch',side_effect=lambda u:(pages[u],u)),patch.object(agg,'AGENDA_ROOTS',1):
            self.assertEqual(agg.refresh(self.c,dict(agendas=agendas))['failed'],1)
            report = agg.refresh(self.c,dict(agendas=agendas))
            self.assertEqual((report['agenda_reads'],report['verified']),(2,1))
            self.assertEqual(agg.refresh(self.c,dict(agendas=agendas))['agenda_reads'],0)
            event, = self.c.execute("SELECT id,start,eligibility FROM events")
            self.assertEqual((event['start'],event['eligibility']),('2027-02-19','audience'))
            proof, = self.c.execute("SELECT source_url,selector FROM evidence WHERE field_path='eligibility'")
            self.assertEqual(proof['source_url'],URL)
            self.assertTrue(proof['selector'].endswith('.description'))
            self.clock += timedelta(days=1)
            pages[root] = sitemap()
            pages[URL] = ld(dict(EVENT,eventStatus='https://schema.org/EventCancelled'))
            agg.refresh(self.c,dict(agendas=agendas))
            self.assertEqual(self.c.execute("SELECT status FROM events").fetchone()[0],'quarantine')

    def test_tribe_uses_only_own_body(self):
        raw = json.dumps({'events':[dict(title=GRANADA['name'],url=PTS)]})
        source = 'https://ptsgranada.com/wp-json/tribe/events/v1/events'
        pages = {source:raw,PTS:ld(GRANADA)+BLOCK}
        with patch.object(estilos,'fetch',side_effect=lambda u:(pages[u],u)):
            report = agg.refresh(self.c,dict(agendas=[dict(adapter='tribe',url=source)]))
        self.assertEqual(report['verified'],1)
        self.assertEqual(self.c.execute("SELECT quote FROM evidence WHERE field_path='eligibility'").fetchone()[0],
                         '100 alumnos competirán')
        self.assertEqual(agg.ingest(self.c,doc(PTS,ld(GRANADA)+'<aside>'+BLOCK+'</aside>'),campus=True),'discarded')

    def test_organization_needs_accreditation_and_own_link(self):
        def read(html):
            with patch.object(estilos,'fetch',return_value=(html,SHORT)):
                return agg.ingest(self.c,agg.read_agenda(dict(adapter='campus',url=SHORT)),campus=True)
        self.assertEqual(read(BRIEF),'discarded')
        name = 'AISC (Artificial Intelligence Student Collective)'
        student.organization(self.c,('https://www.uc3m.es/',name,None),name,'club',name,ident='aisc')
        self.c.execute("""INSERT INTO organization_channels(id,organization_id,kind,url,source_url,enabled,verified_at)
            VALUES('web','aisc','website','https://aiscmadrid.com/','https://www.uc3m.es/',1,?)""",(student.now(),))
        for before,after in [('Organiza:','Patrocina:'),('aiscmadrid.com','example.org'),
                             (' de 2026',''),('Fin: Martes, 10','Fin: Miércoles, 11')]:
            self.assertEqual(read(BRIEF.replace(before,after)),'discarded')
        self.assertEqual(read(BRIEF),'verified')
        self.assertEqual(tuple(self.c.execute("SELECT organization_id,eligibility,start FROM events").fetchone()),
                         ('aisc','organizer','2026-11-10'))

    def test_reserved_for_others_or_without_date(self):
        for text in ['Tarifa para estudiantes.','No está destinada a estudiantes.',
                     'Jornada dirigida al profesorado sobre evaluación de estudiantes.',
                     'Dirigido a investigadores de la universidad.','Solo para personal de la universidad.',
                     'Actividad adecuada para público: 3-4 ESO.','Acceso por invitación.',
                     'Nueva fecha por confirmar. Dirigida a estudiantes.']:
            with self.subTest(text=text):self.assertEqual(self.ingest(description=text),'discarded')

    def test_university_agenda_counts_as_its_public(self):
        self.assertEqual(self.ingest(description='Organizado por la Universidad de Sevilla.'),'verified')
        row = self.c.execute("SELECT quote,selector FROM evidence WHERE field_path='eligibility'").fetchone()
        self.assertEqual(tuple(row),(None,'agenda de la universidad'))

    def test_open_agenda_needs_own_domain_and_technical_topic(self):
        for name,ok in [('Jornada sobre inteligencia artificial y derecho',False),('Taller de inteligencia artificial',True),
                        ('Conferencia de ciberseguridad',True),('Jornada de emprendimiento del Máster en Dirección',False),
                        ('Encuentro de robótica educativa',False)]:
            self.assertEqual(bool(agg.campus_open(URL,name,'')),ok,name)
        self.assertIsNone(agg.campus_open('https://example.org/1','Taller de robótica',''))

    def test_two_records_for_one_act(self):
        self.assertEqual(self.ingest(name='Jornada: "Robótica y diseño 3D"'),'verified')
        other = URL.replace('161571','161572')
        row = dict(EVENT,name='Ponencia "Robótica y diseño 3D"',url=other)
        self.assertEqual(agg.ingest(self.c,doc(other,ld(row)),campus=True),'duplicate')

    def test_year_typo_is_not_published(self):
        self.assertEqual(self.ingest(startDate='2028-05-02',endDate='2028-05-02'),'discarded')

    def test_primary_school_is_not_student_scene(self):
        for text,ok in [('Dirigido a estudiantes de Educación Primaria.',False),('Dirigido a estudiantes del grado.',True)]:
            scope = agg.campus_scope('Taller de robótica',text,{},agg.ediciones.Markup('',''),{})
            self.assertEqual(bool(scope),ok,text)

    def test_excluded_even_with_audience(self):
        for title in ['Tesis doctoral de informática','Seminario de investigación en IA',
                      'Jornada de puertas abiertas de informática','Taller de teatro con IA',
                      'Encuentro con empresas de informática 2026: Inscripción empresas',
                      'Curso de inteligencia artificial','Hackea tu memoria: ¿se puede provocar olvido experimentalmente?']:
            with self.subTest(title=title):self.assertEqual(self.ingest(name=title),'discarded')
        self.assertEqual(self.ingest(offers=[dict(price=15)]),'discarded')
        self.assertEqual(self.ingest(url=URL+'otra'),'discarded')
        self.assertEqual(self.ingest(startDate='2026-10-30',endDate='2026-10-01'),'discarded')

    def test_ambiguous_municipality_and_duplicates(self):
        self.assertEqual(self.ingest(location=dict(name='Aula 103, Campus de Móstoles',
            address=dict(addressLocality='Toledo',addressCountry='España'))),'verified')
        self.assertIsNone(self.c.execute("SELECT municipality_id FROM events").fetchone()[0])
        self.setUp()
        self.assertEqual(self.ingest(location=dict(name='Toledo, España',
            address=dict(addressLocality='Simultáneamente en Toledo y Albacete',addressCountry='España'))),'review')
        self.assertEqual(self.ingest(),'verified')
        other = URL.replace('161571','161572')
        self.assertEqual(agg.ingest(self.c,doc(other,ld(dict(EVENT,url=other))),campus=True),'duplicate')
        self.assertEqual(self.c.execute("SELECT count(*) FROM events").fetchone()[0],1)

    def test_campus_town(self):
        for venue,locality,town in [('Aula 103, Campus de Móstoles','Madrid','Móstoles'),
                ('Campus Rabanales, N-IV, Córdoba, España','Aula Cisco','Córdoba'),
                ('Campus de Móstoles','Toledo',None),('Rectorado','Sevilla','Sevilla')]:
            row = dict(location=dict(name=venue,address=dict(addressLocality=locality,addressCountry='España')))
            found = agg.campus_location(row,agg.ediciones.Markup('',''))
            self.assertEqual(found and found[0],town,venue)

    def test_deadline_isolates_a_slow_read(self):
        from threading import Event
        stop = Event()
        slow = US+'slow'
        def read(src):
            if src['url']==slow:stop.wait(2)
            return src['url'],sitemap(),None
        try:
            with patch.object(agg,'read_agenda',side_effect=read),patch.object(agg,'AGENDA_TIMEOUT',0.15):
                result = agg.refresh(self.c,dict(agendas=[dict(adapter='sitemap',url=u) for u in (slow,US+'sitemap.xml')]))
            self.assertEqual((result['failed'],result['index']),(1,1))
        finally:stop.set()

    def test_budget_and_series_have_priority(self):
        root = US+'sitemap.xml'
        others = [URL.replace('161571',str(n)) for n in range(7)]
        pages = {root:sitemap(URL,*others)}
        pages.update({u:ld(dict(EVENT,url=u)) for u in others})
        config = dict(agendas=[dict(url=root,adapter='sitemap')],events=[dict(url=URL)])
        with patch.object(estilos,'fetch',side_effect=lambda u:(pages[u],u)) as read:
            self.assertEqual(agg.refresh(self.c,config)['agenda_reads'],3)
            self.assertEqual(agg.refresh(self.c,config)['agenda_reads'],2)
            self.assertNotIn(URL,[call.args[0] for call in read.call_args_list])
        self.assertEqual(self.c.execute("SELECT count(*) FROM events").fetchone()[0],1)
        self.assertFalse(self.c.execute("SELECT * FROM event_series").fetchall())

    def test_title_does_not_override_a_contradictory_date(self):
        self.assertEqual(self.ingest(description='Dirigida a estudiantes. Se celebrará el 2 de febrero de 2027.'),'discarded')
        self.assertEqual(self.ingest(description='',name='Concurso de programación',
                                     audience=dict(audienceType='Estudiantes')),'verified')
