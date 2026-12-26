"""Recortes de calendarios oficiales del 24/12/2026. Variaciones adversas sin red."""
import unittest
from collections import Counter
from datetime import date, datetime, timezone
import os
from unittest import TestCase
from unittest.mock import patch

import agregadores
import competiciones as cp
import db
import descubrir
import estilos
import release
import seguimiento
import student
from test_agregadores import doc

FLL = 'https://firstlegoleague.soy/'
URL = FLL+'eventos-locales-2026-27-bioglow/'
HOME = f"""<li><a href="#">Temporada 26/27 BIOGLOW™</a><ul><li><a href="{URL}">Eventos Locales</a></li></ul></li>
<li><a>Temporadas anteriores</a><a href="/eventos-locales-2025-26-unearthed/">Eventos</a></li>
<p>FIRST ® LEGO ® League es el programa educativo internacional de referencia que despierta el ingenio
y fomenta vocaciones científico-tecnológicas entre los jóvenes de 5 a 16 años.</p>"""
MARKER = 'EVENTOS LOCALES FIRST ® LEGO ® League 2026/27 #BIOGLOW™'
ALICANTE = """<div class="elementor-accordion-item"><div id="elementor-tab-title-1271" class="elementor-tab-title">
<a class="elementor-accordion-title">FLL Alicante – 06 marzo</a></div>
<div class="elementor-tab-content"><p><span>SOCIO:</span> Universidad de Alicante</p>
<table><tr><td>FIRST LEGO League Challenge</td><td>06 marzo 2027</td></tr>
<tr><td>FIRST LEGO League Explore</td><td>06 marzo 2027</td></tr></table>
<p>DIRECCION DE CELEBRACION : Campus de la Universidad de Alicante,<br/>Ctra. de San Vicente s/n,
<br/>03690 San Vicente del Raspeig<br/>Alicante</p></div></div>"""
PREVIOUS = """EVENTOS LOCALES FIRST ® LEGO ® League 2025/26 #UNEARTHED™
<div class="elementor-accordion-item"><a class="elementor-accordion-title">FLL Alicante – 14 febrero</a>
<div class="elementor-tab-content"><p>SOCIO: Universidad de Alicante</p>
<table><tr><td>FIRST LEGO League Challenge</td><td>14 Febrero 2026</td></tr>
<tr><td>FIRST LEGO League Explore</td><td>14 Febrero 2026</td></tr>
<tr><td>FIRST LEGO League Discover</td><td>14 Febrero 2026</td></tr></table>
<p>DIRECCION DE CELEBRACION : Campus de la Universidad de Alicante, Ctra. de San Vicente s/n,
03690 San Vicente del Raspeig Alicante</p></div></div>"""
MURCIA = """<div class="elementor-accordion-item"><a class="elementor-accordion-title">FLL Murcia – 27 febrero</a>
<div class="elementor-tab-content">SOCIO: Integra Murcia FECHA DEL EVENTO:
<table><tr><td>FIRST LEGO League Challenge</td><td>27 de febrero 2027</td></tr>
<tr><td>FIRST LEGO League Explore</td><td>27 de febrero 2027</td></tr></table>
DIRECCION DE CELEBRACION: UPCT Escuela Industriales, Campus Muralla del Mar,
Calle Doctor Fleming, s/n, 30202 Cartagena, Murcia</div></div>"""
WRO = 'https://www.wroboto.es/torneos/'
TOURNAMENTS = """<h2>Torneos oficiales World Robot Olympiad Spain 2026</h2>
<h3>Final Internacional</h3><table><tr><td>Torneo</td><td>Fecha</td><td>Población</td><td>Reto – Categoría</td></tr>
<tr><td>WRO Final internacional</td><td>8-10/dic</td><td>Puerto Rico</td>
<td>RoboMission – Elementary</td><td>2*</td><td>+ info</td></tr></table>
<h3>Torneos oficiales ya celebrados</h3>WRO Almería – Organizador: Conectados Huércal-Overa
<table><tr><td>RoboBasic</td><td>Primer clasificado: EQUIPOCHO</td></tr></table>"""
PM = 'https://programame.com/'
MADRID = PM+'2026/reg/madrid/'
REGIONAL = """<h1>ProgramaMe: Concurso de Programación para Ciclos Formativos</h1>
<div class="subheaderCenter"><h1>Regional de Madrid</h1><h3>Organizado en el <a>IES El Lago</a></h3></div>
<div class="subheaderRight"><h3>25 de marzo de 2026</h3></div>
<a href="localizacion.php">Localización</a>"""
ADDRESS = '<address>IES El Lago<br/>Paseo de la Puerta del Ángel, s/n<br/>28011, Madrid<br/>(Casa de Campo)<br/>España</address>'
ESA = 'https://esero.es/desafios/cansat/'
CANSAT = """<p>El desafío CanSat es una iniciativa educativa de la Agencia Espacial Europea.
Reta a estudiantes entre los 14 y 19 años de toda Europa a construir un mini satélite.</p>
<p>Estas finales, que se celebrarán entre los meses de marzo y abril de 2027, podrán consistir en lanzamientos de CanSats</p>
<p>La Final Nacional CanSat 2027 tendrá lugar en Granada los días 12 y 13 de mayo de 2027 , reuniendo a los equipos seleccionados.</p>"""
EU = 'https://www.eurobot.es/'
EUROBOT = """<a href="/inscripcion-de-equipo/">Inscribirse</a><a href="/eurobot-spain/sede/">Sede</a>
<a href="/eurobot-spain/que-es-eurobot/">¿Qué es Eurobot?</a><div class="tp-slide-caption">
<span>EUROBOT SPAIN 2027</span><div class="tp-slide-cap-desc">
<p><strong>Eurobot Spain Senior y Eurobot Comunidad de Madrid</strong><br/>15 a 17 de Abril de 2027</p>
<strong>Eurobot Spain Junior y Profes</strong><br/>13 a 15 de Mayo de 2027<p></p></div></div>
Puedes inscribirte hasta el 15 de enero de 2027<div class="tp-footer">Organiza<a href="http://www.uah.es"></a>Contacto Universidad de Alcalá</div>"""
ENTRIES = """Elige tu sede regional e inscríbete:
<article class="eurobot-regional-card"><h4>Eurobot Cantabria</h4>
<p>Organiza: Asociación 94 Rob</p><p>Lugar: Centro Cultural "Ramón Pelayo"</p>
<p>Dirección: Barrio El Ferial. Solares (Medio Cudeyo, Cantabria)</p>
<p>Fecha: 15/04/2027 – 16/04/2027</p><span>Junior</span></article>
<article class="eurobot-regional-card"><h4>Eurobot País Vasco</h4><p>Organiza: Camp Tecnológico</p>
<p>Dirección: Bilbao (Vizcaya - País Vasco)</p><span>Junior</span></article>
Los equipos Junior que consigan clasificarse en las fases regionales tendrán la oportunidad de participar en la Final Nacional Junior ."""
INFO = 'Eurobot es una competición internacional de robótica para jóvenes de todos los niveles (primaria, secundaria, bachillerato, formación profesional y universidad)'
SEDE = 'Eurobot Spain se organiza en la Escuela Politécnica Superior de la Universidad de Alcalá (Alcalá de Henares – Madrid).'


def setUpModule():
    """Las fichas de ejemplo incluyen olimpiadas. Aquí se prueba su lectura, no su exclusión."""
    env = patch.dict(os.environ,OSIX_ESCOLAR='1')
    env.start()
    unittest.addModuleCleanup(env.stop)


class Competitions(TestCase):
    def setUp(self):
        self.c = db.connect(':memory:')
        self.addCleanup(self.c.close)
        student.setup(self.c)
        self.day = date(2026,12,24)
        for obj,value in [(descubrir,lambda:self.day),(seguimiento,lambda:str(self.day))]:
            clock = patch.object(obj,'today',side_effect=value)
            clock.start()
            self.addCleanup(clock.stop)

    def events(self):
        return release.rows(self.c)['events']

    def fll(self,body,home=HOME,url=URL):
        with patch.object(student,'document',return_value=doc(url,body)):
            return cp.ingest(self.c,cp.fll(doc(FLL,home)),Counter())

    def test_calendar_queue_reuses_read_and_evidence(self):
        config = dict(agregadores=[dict(adapter='competicion',url=FLL)])
        pages = {FLL:HOME,URL:MARKER+ALICANTE+MURCIA}
        with patch.object(estilos,'fetch',side_effect=lambda u,binary:(pages[u],u)) as fetch:
            self.assertEqual(agregadores.refresh(self.c,config)['verified'],2)
            agregadores.refresh(self.c,config)
            self.assertEqual(fetch.call_count,2)
            self.c.execute('UPDATE aggregate_pages SET next_read=NULL')
            agregadores.refresh(self.c,config)
        a,b = self.events()
        self.assertEqual((a['city'],b['city']),('Cartagena','San Vicente del Raspeig'))
        self.assertEqual((b['url'],b['nivel'],b['organizer']),(URL+'#elementor-tab-title-1271','escolar','Universidad de Alicante'))
        self.assertEqual(self.c.execute('SELECT count(*) FROM events WHERE municipality_id IS NOT NULL').fetchone()[0],2)
        self.assertFalse(self.c.execute('SELECT * FROM event_series').fetchall())
        self.assertEqual(self.c.execute("SELECT count(*) FROM revisions WHERE actor='student'").fetchone()[0],2)
        with patch.dict(os.environ,OSIX_ESCOLAR='0'):
            self.assertEqual(self.events(),[])
            release.guard(self.c,'events',[a,b],[],datetime.now(timezone.utc))

    def test_season_switch_and_change_of_theme_and_date(self):
        previous = URL.replace('2026-27-bioglow','2025-26-unearthed')
        self.day = date(2026,1,1)
        self.fll(PREVIOUS,HOME.replace(URL,previous).replace('26/27','25/26'),previous)
        old, = self.events()
        self.assertEqual(old['start'],'2026-02-14')
        self.c.execute("UPDATE events SET status='archived',state='past'")
        self.day = date(2026,12,24)
        self.fll(MARKER+ALICANTE)
        current, = self.events()
        self.assertNotEqual(current['id'],old['id'])
        changed = URL.replace('bioglow','nuevo-reto')
        self.fll(MARKER.replace('BIOGLOW','NUEVO')+ALICANTE.replace('06 marzo','08 marzo'),
                 HOME.replace(URL,changed),changed)
        moved, = self.events()
        self.assertEqual((moved['id'],moved['start']),(current['id'],'2027-03-08'))
        self.assertEqual(self.c.execute('SELECT count(*) FROM events').fetchone()[0],2)

    def test_partial_and_withdrawal_are_scoped_to_one_site(self):
        self.fll(MARKER+ALICANTE+MURCIA)
        ids = {x['id'] for x in self.events()}
        for bad in ('',PREVIOUS,MARKER,MARKER+ALICANTE.replace('06 marzo 2027','07 marzo 2027',1)):
            for _ in range(2):self.fll(bad)
            self.assertEqual({x['id'] for x in self.events()},ids)
        self.fll(MARKER+MURCIA)
        self.assertEqual(len(self.events()),2)
        self.fll(MARKER+MURCIA)
        self.assertEqual([x['city'] for x in self.events()],['Cartagena'])
        self.fll(MARKER+ALICANTE+MURCIA.replace('27 febrero','Aplazado'))
        self.assertEqual([x['city'] for x in self.events()],['San Vicente del Raspeig'])
        self.assertEqual(self.c.execute("SELECT state FROM events WHERE status='quarantine'").fetchone()[0],'postponed')
        self.fll(MARKER+ALICANTE+MURCIA)
        self.assertEqual({x['id'] for x in self.events()},ids)

    def test_ambiguous_offshore_and_stale(self):
        for bad in (ALICANTE.replace('FLL Alicante','FLL Andorra'),ALICANTE.replace('FLL Alicante','FLL Internacional'),
                    ALICANTE.replace('Universidad de Alicante','Pendiente'),ALICANTE.replace('2027','2026'),
                    ALICANTE.replace('06 marzo','31 febrero'),ALICANTE.replace('06 marzo 2027','07 marzo 2027',1)):
            self.assertFalse(self.fll(MARKER+bad))
        self.assertIsNone(cp.city('09001'))
        self.assertIsNone(cp.city('28001 Madrid y 08028 Barcelona'))
        self.assertIsNone(cp.campus('FLL Euskadi – Bilbao Deusto','Pendiente'))
        self.assertEqual(cp.city('C/ Castilla n19, Ibiza 07800 Baleares'),'Eivissa')

    def test_wro_results_and_international_do_not_roll_forward(self):
        for day in [date(2026,1,1),date(2026,12,24),date(2027,1,1)]:
            self.day = day
            self.assertFalse(cp.ingest(self.c,cp.wro(doc(WRO,TOURNAMENTS)),Counter()))
        self.assertEqual(self.events(),[])

    def test_programame_does_not_follow_previous_contests_or_christmas(self):
        holiday = doc(PM+'2027/reg/navidad/desarrollo.php','''<a href="/2027/reg/navidad">Calentamiento de Navidad</a>
            <a href="/2026/">ProgramaMe 2026</a><a href="/2027/reg/">Regionales 2027</a>
            Calentamiento pre-navideño Organizado desde la Facultad de Informática de la UCM 21 de diciembre de 2026''')
        with patch.object(student,'document') as read:
            self.assertFalse(cp.programame(holiday).entries)
            self.assertFalse(cp.programame(doc(MADRID,REGIONAL)).entries)
            read.assert_not_called()
        self.day = date(2026,3,1)
        with patch.object(student,'document',return_value=doc(MADRID+'localizacion.php',REGIONAL+ADDRESS)):
            cp.ingest(self.c,cp.programame(doc(MADRID,REGIONAL)),Counter())
        item, = self.events()
        self.assertEqual((item['nivel'],item['city'],item['start']),('fp','Madrid','2026-03-25'))

    def test_teleco_no_seat_and_cansat_no_regional_deadline(self):
        web = doc('https://olimpiadasteleco.com/',"""Antes del 24 abr 2027 Fases clasificatorias
            <article class="tg-mode"><p class="tg-eyebrow">Competición por equipos</p>
            <li>ESO, Bachillerato y Ciclos Formativos de Grado Medio y Superior</li>
            <li>Final Nacional del 10 al 21 de mayo de 2027</li></article> Organiza el COITT""")
        stats = Counter()
        cp.ingest(self.c,cp.teleco(web),stats)
        self.assertEqual(stats['review'],1)
        cp.ingest(self.c,cp.cansat(doc(ESA,CANSAT)),stats)
        item, = self.events()
        self.assertEqual((item['city'],item['start'],item['end']),('Granada','2027-05-12','2027-05-13'))
        cp.ingest(self.c,cp.cansat(doc(ESA,CANSAT.replace('tendrá lugar en Granada','se aplaza'))),stats)
        self.assertFalse(self.events())

    def test_eurobot_registration_is_not_a_tournament(self):
        pages = {EU+'inscripcion-de-equipo/':ENTRIES,EU+'eurobot-spain/sede/':SEDE,EU+'eurobot-spain/que-es-eurobot/':INFO}
        with patch.object(student,'document',side_effect=lambda u:doc(u,pages[u])):
            cp.ingest(self.c,cp.eurobot(doc(EU,EUROBOT)),Counter())
        self.assertEqual([(x['city'],x['nivel'],x['end']) for x in self.events()],
            [('Medio Cudeyo','escolar','2027-04-16'),('Alcalá de Henares','universitario','2027-04-17'),
             ('Alcalá de Henares','escolar','2027-05-15')])

    def test_postponed_then_cancelled_filtered_from_release(self):
        self.fll(MARKER+MURCIA)
        self.fll(MARKER+MURCIA.replace('27 febrero','Aplazado'))
        self.fll(MARKER+MURCIA.replace('27 febrero','Cancelado'))
        self.assertFalse(self.events())
        self.assertEqual(len(release.cancellations(self.c)),1)
        with patch.dict(os.environ,OSIX_ESCOLAR='0'):
            self.assertFalse(release.cancellations(self.c))

    def test_two_barcelona_tournaments_and_exact_section_links(self):
        import auditar
        body = """<div class="elementor-accordion-item"><div id="elementor-tab-title-1276" class="elementor-tab-title">
            <a class="elementor-accordion-title">FLL Barcelona I – 30 enero</a></div>
            <div class="elementor-tab-content">SOCIO: Asociación Ingeniera Soy FECHA DEL EVENTO:
            <table><tr><td>FIRST LEGO League Challenge</td><td>30 de enero 2027</td></tr></table>
            DIRECCION DE CELEBRACION: Centro cívico Joan Oliver Pere Quart Carrer del Comandant Benítez, 6, Les Corts, 08028 Barcelona</div></div>"""
        tarde = body.replace('Barcelona I','Barcelona II').replace('1276','1277').replace('2027','2027 (Tarde)')
        self.fll(MARKER+body+tarde)
        first,second = self.events()
        self.assertEqual(first['start'],second['start'])
        page = auditar.Page(f'<a href="{first["url"]}">Fuente</a>',FLL)
        self.assertIn(first['url'],page.targets)
        self.assertNotIn(second['url'],page.targets)

    def test_eurobot_alcoi_is_a_regional_in_the_upv_article(self):
        import noticias
        noticias.setup(self.c)
        url = 'https://www.upv.es/entidades/epsa/2026/12/08/abiertas-las-inscripciones-para-el-concurso-de-robotica-movil-del-campus-de-alcoy-de-la-upv-del-5-de-marzo-de-2027/'
        title = 'Abiertas las inscripciones para el Concurso de Robótica Móvil del Campus de Alcoy de la UPV del 5 de marzo de 2027'
        news = doc(url,title+' consolida la presencia de EUROBOT JUNIOR como prueba regional oficial por segundo año consecutivo. El concurso —dirigido a centros educativos de Educación Secundaria')
        noticias.enqueue(self.c,url,'article')
        upv = dict(name=title,url=url,start='2027-03-05',end='2027-03-05',city='Alcoi',type='Talleres',occurrence=url)
        event = dict(upv,name='Eurobot Comunidad Valenciana',url=EU+'inscripcion-de-equipo/',occurrence='competicion:eurobot:2027:eurobotcomunidadvalenciana')
        official = doc(event['url'],'Eurobot Comunidad Valenciana Organiza: Universitat Politècnica de València')
        for first,second,a,b in [(upv,event,news,official),(event,upv,official,news)]:
            old = dict(first,id='test',source_url=first['url'])
            if first is upv:
                student.save_event(self.c,'test',first,None,a,dict(eligibility=('audience','dirigido a centros educativos de Educación Secundaria')))
            self.assertTrue(agregadores.news_duplicate(self.c,second,old,b))
            self.assertFalse(agregadores.news_duplicate(self.c,dict(second,city='Valencia'),old,b))

    def test_complementary_modalities_in_different_sections_only_join_on_same_day(self):
        challenge = """<div class="elementor-accordion-item"><a class="elementor-accordion-title">FLL Granada CH– 21 febrero</a>
        <div class="elementor-tab-content">SOCIO: Escuela Magisterio Fundación San Juan de Ávila (UGR) FECHA DEL EVENTO:
        <table><tr><td>FIRST LEGO League Challenge</td><td>21 de febrero 2027</td></tr></table>
        DIRECCION DE CELEBRACION: Centro de Magisterio La Inmaculada C/ Joaquina Eguaras, 114, 18013 Granada</div></div>"""
        explore = """<div class="elementor-accordion-item"><a class="elementor-accordion-title">FLL Granada EX y FUTURE EDITION – 20 febrero</a>
        <div class="elementor-tab-content">SOCIO: Escuela Magisterio Fundación San Juan de Ávila (UGR) FECHA DEL EVENTO:
        <table><tr><td>FIRST LEGO League Explore</td><td>20 de febrero 2027</td></tr>
        <tr><td>FIRST LEGO League FUTURE EDITION K8</td><td>20 de febrero 2027</td></tr></table>
        DIRECCION DE CELEBRACION: Centro de Magisterio La Inmaculada C/ Joaquina Eguaras, 114, 18013 Granada</div></div>"""
        self.assertEqual(self.fll(MARKER+explore+challenge.replace('21','20')),1)
        self.assertEqual(self.fll(MARKER+challenge+explore),2)
        self.assertEqual([x['start'] for x in self.events()],['2027-02-20','2027-02-21'])
