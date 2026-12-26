"""Recortes de FIB, UAB, CITIC, URJC y UPV de diciembre de 2026 y mutaciones adversas."""
import unittest
import os
from datetime import date, datetime, timezone
from unittest import TestCase
from unittest.mock import patch

import db
import descubrir
import estilos
import noticias as n
import release
import seguimiento
import student
from test_agregadores import doc

FIB = 'https://www.fib.upc.edu/es/noticias/'
CTF = FIB+'ctf-de-ciberseguridad-en-la-upc-ponte-prueba-en-un-reto-real'
PAGE = """<h1>CTF de ciberseguridad en la UPC: ponte a prueba en un reto real</h1>
<article>Retos, equipos, premios y ciberseguridad real en una experiencia práctica en el Campus Nord.
<div class="data_article">20 Mar, 2026</div>
<p>Ven los días 15 y 16 de abril de 2026 a un evento clave para los estudiantes interesados
en la tecnología y la ciberseguridad: el Capture The Flag (CTF) organizado por INCIBE Emprende by Sherpa Tribe.</p>
<p>¿Dónde? Sala Ágora, Campus Nord UPC (c/ Jordi Girona, 1-3, Barcelona)</p>
<a href="https://www.eventbrite.es/e/entradas-capture-the-flag-universidad-politecnica-de-cataluna-1984570076522">Inscripciones</a></article>"""
UAB = 'https://www.uab.cat/ca/enginyeria/'
NEWS = UAB+'noticies/20261015/uab-the-hack-2026'
HACK = 'https://uabthehack.cat/'
ARTICLE = """<main><h1>L’Escola d’Enginyeria de la UAB organitza una nova edició de la hackató UAB THE HACK!</h1>
<div class="data"><span class="dia">15</span><span class="mes">oct.</span><span class="any">2026</span></div>
<a href="https://uabthehack.cat/?utm_source=web&amp;utm_medium=noticia&amp;utm_campaign=the-hack-2026">
<strong>Llista d’espera i més informació</strong></a></main>"""
CITIC = 'https://citic.udc.es/'
API = CITIC+'wp-json/wp/v2/posts?_fields=link,date,title&per_page=100'
POST = CITIC+'retos-practicos-de-ciberseguridad-llegan-al-citic-los-dias-25-y-26-de-marzo/'
GANDIA = 'https://www.upv.es/entidades/epsg/'
TALK = GANDIA+'eventos/repensando-la-ia/'
TEXT = """<article><h1>«Repensando la IA»</h1>24 de noviembre de 2026 a 24 de noviembre de 2026
- 16:00h - Aula 16 <p>«Repensando la IA», un taller práctico dirigido a estudiantes que quieran
conocer mejor la inteligencia artificial generativa y aprender a utilizarla de forma crítica y responsable.</p>
Fecha: martes 24 de noviembre de 2026 Horario: de 16:00 a 18:00 h Lugar: Aula 16, Campus de Gandia
Inscripción gratuita: https://forms.gle/V2MM9aDdsQ2ySzT98</article>"""


def setUpModule():
    """Las fichas de ejemplo incluyen olimpiadas. Aquí se prueba su lectura, no su exclusión."""
    env = patch.dict(os.environ,OSIX_ESCOLAR='1')
    env.start()
    unittest.addModuleCleanup(env.stop)


class News(TestCase):
    def setUp(self):
        self.c = db.connect(':memory:')
        self.addCleanup(self.c.close)
        student.setup(self.c)
        n.setup(self.c)
        self.day = date(2026,3,20)
        for obj,key,fn in ((descubrir,'today',lambda:self.day),(seguimiento,'today',lambda:str(self.day)),
                           (student,'now',lambda:datetime.combine(self.day,datetime.min.time(),timezone.utc).isoformat())):
            mock = patch.object(obj,key,fn)
            mock.start()
            self.addCleanup(mock.stop)

    def visit(self,url,html,kind='article'):
        n.enqueue(self.c,url,kind)
        row = dict(self.c.execute('SELECT * FROM news_pages WHERE url=?',(url,)).fetchone())
        return n.process(self.c,row,(url,doc(url,html)[2],[]),set())

    def test_ctf_real_address_evidence_duplicate_and_cancellation(self):
        self.assertEqual(self.visit(CTF,PAGE),'verified')
        event, = release.rows(self.c)['events']
        self.assertEqual((event['start'],event['end'],event['city']),('2026-04-15','2026-04-16','Barcelona'))
        self.assertEqual(self.visit(FIB+'otra',PAGE),'duplicate')
        self.assertFalse(self.c.execute('SELECT * FROM event_series').fetchall())
        self.assertEqual({r[0] for r in self.c.execute('SELECT source_url FROM evidence')},{CTF})
        self.c.execute("UPDATE news_pages SET result='verified' WHERE url=?",(CTF,))
        self.assertEqual(self.visit(CTF,PAGE.replace('Ven los días','Evento cancelado. Ven los días')),'withdrawn')
        self.assertFalse(release.rows(self.c)['events'])

    def test_no_year_inference_no_discount_no_cronica_no_deadline(self):
        for old,new in (('abril de 2026','abril'),('para los estudiantes','con descuento para los estudiantes'),
                        ('Ven los días','Inscríbete hasta el'),('Ven los días','Europa Press. Ven los días'),
                        ('Ven los días','Se celebró el'),('CTF de ciberseguridad','Premio del CTF de ciberseguridad'),
                        ('Barcelona)','Campus Nord)'),('Ven los días','Se celebrará el 2 de mayo de 2026. Ven los días')):
            with self.subTest(new=new):
                self.assertEqual(self.visit(CTF,PAGE.replace(old,new)),'discarded')
        self.day = date(2026,3,19)
        self.assertEqual(self.visit(CTF,PAGE),'discarded')
        self.day = date(2026,4,16)
        self.assertEqual(self.visit(CTF,PAGE),'discarded')
        self.assertFalse(release.rows(self.c)['events'])

    def test_map_is_a_lead_not_a_publication_date(self):
        xml = '<urlset><url><loc>'+TALK+'</loc><lastmod>2026-11-17T19:21:19+00:00</lastmod></url></urlset>'
        row = dict(kind='map',depth=1)
        n.index(self.c,row,GANDIA+'wp-sitemap-posts-evento-1.xml',xml,None)
        self.assertEqual(tuple(self.c.execute('SELECT url,published FROM news_pages').fetchone()),(TALK,None))
        self.assertEqual(self.visit(TALK,TEXT),'verified')
        event, = release.rows(self.c)['events']
        self.assertEqual((event['city'],event['start']),('Gandia','2026-11-24'))

    def test_article_keeps_site_and_can_be_the_call(self):
        self.assertEqual(self.visit(NEWS,ARTICLE),'lead')
        self.assertEqual(tuple(self.c.execute("SELECT url,parent FROM news_pages WHERE kind='series'").fetchone()),
                         (HACK,NEWS))
        self.assertEqual(self.c.execute("SELECT published FROM news_pages WHERE url=?",(NEWS,)).fetchone()[0],
                         '2026-10-15')
        self.assertFalse(release.rows(self.c)['events'])
        # Una convocatoria completa se publica aunque enlace además su web.
        self.assertEqual(self.visit(CTF,PAGE.replace('</article>','<a href="'+HACK+'">Web oficial</a></article>')),'verified')

    def test_report_and_edition_link_do_not_publish(self):
        report = """<h1>Dos equipos de la ETSII, primero y segundo en la competición nacional de ciberseguridad Al-Zahira CTF</h1>
        <p>La Escuela Técnica Superior de Ingeniería Informática (ETSII) de la Universidad Rey Juan Carlos (URJC)
        se llevó los dos primeros premios de la final de <a href="https://www.uco.es/servicios/actualidad/noticiasactualidaddia/item/169975-cordoba-acoge-la-final-de-al-zahira-ctf-la-primera-competicion-nacional-de-ciberseguridad-de-la-universidad-de-cordoba">Al-Zahira CTF</a></p>"""
        self.assertEqual(self.visit('https://www.urjc.es/actualidad-etsii/',report),'lead')
        # Mutación de la portada para comprobar el salto, sin inventar una edición publicada.
        old = '<h1>UAB THE HACK!</h1><p>7 i 8 de novembre de 2026</p>'
        self.day = date(2026,12,24)
        self.visit(HACK,old+'<a href="/2027/">Próxima edición</a>','series')
        self.assertEqual(self.c.execute('SELECT url FROM news_pages WHERE parent=?',(HACK,)).fetchone()[0],HACK+'2027/')
        self.assertFalse(release.rows(self.c)['events'])

    def test_wp_and_alternate(self):
        html = """<link rel="alternate" type="application/rss+xml" href="https://citic.udc.es/feed/">
        <link rel="https://api.w.org/" href="https://citic.udc.es/wp-json/">"""
        self.assertEqual(n.channels(CITIC,doc(CITIC,html)[2],['https://citic.udc.es/sitemap_index.xml']),
                         dict(wp=API,rss=CITIC+'feed/',map=CITIC+'sitemap_index.xml'))
        data = '[{"date":"2026-03-18T11:59:52","link":"'+POST+'","title":{"rendered":"Retos prácticos de ciberseguridad llegan al CITIC los días 25 y 26 de marzo"}}]'
        n.index(self.c,dict(kind='wp',depth=0),API,data,None)
        self.assertEqual(tuple(self.c.execute('SELECT url,published FROM news_pages').fetchone()),(POST,'2026-03-18'))
        self.assertFalse(release.rows(self.c)['events'])

    def test_restricted_also_on_redirect(self):
        for host in ('x.com','mobile.twitter.com','demo.devpost.com','www.eventbrite.es'):
            self.assertIsNone(n.link(CTF,'https://'+host+'/evento'))
        with patch.object(estilos,'policy') as policy,patch.object(estilos,'request',return_value=('',302,'https://x.com/')):
            policy.return_value.crawl_delay.return_value = None
            with self.assertRaises(ValueError):n.read(dict(kind='article',url=CTF))
            self.assertEqual(policy.call_count,1)

    def test_budget_rotation_and_isolated_failure(self):
        for i in range(10):n.enqueue(self.c,FIB+str(i),'article')
        n.enqueue(self.c,NEWS,'article')
        cfg = {'noticias':[dict(url=CITIC)]}
        def read(row):
            if row['url']==NEWS:return NEWS,doc(NEWS,ARTICLE)[2],[]
            raise ValueError()
        with patch.object(n,'read',side_effect=read):
            stats = n.refresh(self.c,cfg)
        self.assertEqual((stats['reads'],stats['lead'],stats['failed']),(n.PER_DOMAIN+2,1,n.PER_DOMAIN+1))
        rows = list(n.select(self.c,set()))
        self.assertEqual(sum(r['url'].startswith(FIB) for r in rows),n.PER_DOMAIN)
        self.assertTrue(all(not r['last_read'] for r in rows))
        self.assertFalse(self.c.execute('PRAGMA foreign_key_check').fetchall())

    def test_real_official_event_promotes_once(self):
        from test_agregadores import OITF, EVENT, ld, DESCRIPTION
        html = '<h1>'+EVENT['name']+'</h1>'+ld(EVENT)+DESCRIPTION
        self.assertEqual(self.visit(OITF,html,'series'),'verified')
        self.assertIn(n.canales.canonical(OITF),n.blocked_urls(self.c,{}))
        self.assertEqual(n.agg.ingest(self.c,doc(OITF,html)),'verified')
        self.assertEqual(len(release.rows(self.c)['events']),1)
        self.assertEqual(self.c.execute('SELECT count(*) FROM event_series').fetchone()[0],1)

    def test_restricted_robot_redirect(self):
        with patch.object(estilos,'policies',{}),patch.object(estilos,'request',return_value=('',302,'https://x.com/robots.txt')) as req:
            with self.assertRaises(ValueError):n.read(dict(kind='article',url=CTF))
            self.assertEqual(req.call_count,1)

    def test_other_adapters_keep_their_turns(self):
        for kind in n.QUOTAS:
            for i in range(30):
                n.enqueue(self.c,f'https://{kind}{i}.example.org.es/{i}',kind)
                n.enqueue(self.c,f'https://{kind}{i}.example/{i}',kind)
        selected = list(n.select(self.c,set()))
        self.assertEqual(len(selected),sum(n.QUOTAS.values()))
        self.assertLessEqual(max(n.Counter(n.domain(row['url']) for row in selected).values()),n.PER_DOMAIN)

    def test_archive_only_from_advertised_query(self):
        self.day = date(2026,12,24)
        url = UAB+'arxiu-noticies'
        html = '<a href="'+url+'?inici=2026-11-24&amp;final=2026-12-24">Veure notícies dels darrers 30 dies</a>'
        entries = n.entries('html',url,doc(url,html)[2])
        self.assertEqual([u for kind,u,_,_ in entries if kind=='archive'],
                         [url+'?inici=2026-11-01&final=2026-11-30',url+'?inici=2026-10-01&final=2026-10-31'])

    def test_local_phase_beats_event_name_and_national_final(self):
        page = """<h1>Universidad de Cádiz</h1><h1>Universidad de Cádiz</h1>
        <meta property="og:title" content="IV edición de la Olimpiada Informática de Cádiz (2027)">
        <article><div title="Fecha de publicación">Publicada 19 noviembre, 2026</div>
        Un concurso de programación dirigido a estudiantes de Bachillerato y Ciclos Formativos de Grado Medio.
        La fase local/regional tendrá lugar el viernes 19 de febrero de 2027 en la Escuela Superior
        de Ingeniería del Campus Universitario de Puerto Real.
        La final de la Olimpiada Informática Española (OIE) se celebrará los días 9 y 11 de abril de 2027.</article>"""
        self.day = date(2026,12,24)
        self.assertEqual(self.visit('https://esingenieria.uca.es/noticia/iv-edicion-de-la-olimpiada-informatica-de-cadiz-2027/',page),'verified')
        event, = release.rows(self.c)['events']
        self.assertIn('Olimpiada Informática de Cádiz',event['name'])
        self.assertEqual((event['start'],event['city']),('2027-02-19','Puerto Real'))
        self.assertEqual(self.c.execute("SELECT selector FROM evidence WHERE field_path='name'").fetchone()[0],'og:title')

    def test_presencial_without_city_survives_publication(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        import json
        url = 'https://deiit.ugr.es/informacion/noticias/ii-encuentro-estudiantes-ingenieria-informatica-andalucia-especi'
        page = """<main><h1>II Encuentro de Estudiantes de Ingeniería Informática de Andalucía: Especial Ciberseguridad</h1>
        <article><span class="field--name-created">Sáb, 31/10/2026 - 08:19</span>
        Lugar: ETSI Informática, Universidad de Málaga (UMA) Fecha del evento: Viernes, 6 de noviembre de 2026
        Inscripción: Es gratuita y hay un número limitado de plazas. Esta actividad está pensada tanto
        para el estudiantado de Grado como de Máster.</article></main>
        <footer>Delegación de Estudiantes de Ingenierías Informática y de Telecomunicación</footer>"""
        self.day = date(2026,11,1)
        self.assertEqual(self.visit(url,page),'verified')
        with TemporaryDirectory() as folder:
            stage = Path(folder)
            release.generate(stage,release.rows(self.c),dict(asOf=str(self.day),revision='test'),{},[])
            feed = json.loads((stage/'agenda.json').read_text())
            event, = feed['events']
            self.assertEqual((event['city'],event['coords'],event['region'],event['modality']),(None,None,None,'presencial'))
            self.assertEqual(feed['headlines'][0]['source'],'deiit.ugr.es')
            self.assertIn('Sede por confirmar',(stage/'agenda/eventos'/event['id']/'index.html').read_text())
            self.assertFalse((stage/'agenda/ciudades').exists())

    def test_year_requires_publication_and_consistent_weekday(self):
        page = """<meta property="article:published_time" content="2026-11-17T10:32:33+01:00">
        <h1>Taller de programación de sensores con Raspberry Pi en la ETSISI</h1>
        La Escuela Técnica Superior de Ingeniería de Sistemas Informáticos acogerá el próximo viernes
        20 de noviembre, en el marco de la Semana UPM Conecta 2026, el taller.
        <footer>Campus Sur Calle Alan Turing s/n (Ctra. Valencia, km. 7) 28031 - Madrid
        Escuela Técnica Superior de Ingeniería de Sistemas Informáticos</footer>"""
        self.day = date(2026,11,17)
        url = 'https://www.etsisi.upm.es/taller-de-programacion-de-sensores-con-raspberry-pi-en-la-etsisi/'
        self.assertEqual(self.visit(url,page.replace('el taller.', 'el taller exclusivo para docentes.')),'discarded')
        self.assertTrue(n.notice(doc(url,page),None))  # Taller técnico en el centro que lo anuncia.
        targeted = page.replace('el taller.','el taller dirigido a estudiantes.')
        for text in (targeted.replace('viernes','jueves'),targeted.replace('published_time','modified_time'),
                     targeted.replace('acogerá','abrió las inscripciones'),targeted.replace('acogerá','actualizada')):
            self.assertEqual(self.visit(url,text),'discarded')
        self.assertEqual(self.visit(url,targeted),'verified')
        event, = release.rows(self.c)['events']
        self.assertEqual((event['start'],event['city']),('2026-11-20','Madrid'))
        quotes = dict(self.c.execute("SELECT field_path,coalesce(quote,selector) FROM evidence"))
        self.assertIn('viernes 20 de noviembre',quotes['start'])
        self.assertIn('acogerá',quotes['venue'])
        self.assertIn('28031',quotes['city'])
        self.assertIn('publicación',quotes['published'])

    def test_historical_without_editorial_date_is_not_early(self):
        self.day = date(2026,10,15)
        with patch.object(student,'now',return_value='2026-12-24T11:00:00+00:00'):
            self.assertEqual(self.visit(TALK,TEXT),'discarded')
            self.assertEqual(self.visit(TALK,TEXT.replace('<article>','<article><time class="updated">14 octubre 2026</time>')),'discarded')
            self.assertFalse(release.rows(self.c)['events'])

    def test_audience_not_sponsor_biography_or_price(self):
        for phrase in ('Sesenta estudiantes se enfrentarán a numerosos retos de programación.',
                       'Destinada a estudiantes de Bachillerato y Ciclos Formativos de grado medio.',
                       'Dirigido a centros educativos de Educación Secundaria, Bachillerato, Ciclos Formativos.'):
            self.assertTrue(n.agg.news_scope(doc(CTF,phrase)[2],phrase,{}))
        for phrase in ('Tarifa para los estudiantes','El ponente trabaja para los estudiantes',
                       'Dirigido a alumnos de Primaria','Para estudiantes de infantil',
                       'Los estudiantes participaron en el CTF','Reunión de antiguos alumnos',
                       'En la edición anterior asistieron estudiantes','Descuento para estudiantes'):
            self.assertFalse(n.agg.news_scope(doc(CTF,phrase)[2],phrase,{}),phrase)
        co = """<p>Organizada por la Facultad de Informática de Barcelona (FIB),
        <a href="https://hackersatupc.org">Hackers@UPC</a> (organizadores de HackUPC).</p>"""
        orgs = {('hackersupc','https://hackersatupc.org/'):('hackers-upc','Hackers@UPC')}
        def scope(html,organizations):
            _,text,body = doc(CTF,html)
            return n.agg.news_scope(body,text,organizations)
        self.assertFalse(scope(co,{}))
        self.assertFalse(scope(co.replace('Organizada','Patrocinada'),orgs))
        self.assertFalse(scope(co.replace('hackersatupc.org','example.org'),orgs))
        self.assertEqual(scope(co,orgs)['organizationId'][0],'hackers-upc')

    def test_filter_and_priority_before_fetch(self):
        for title in ('Diagnóstico mediante IA','Premios del Hackathon', 'Convenio de investigación en IA',
                      'Una estudiante gana un hackathon internacional en Grecia'):
            self.assertFalse(n.topic(title),title)
        n.enqueue(self.c,TALK,'article',title='Charla de programación',day='2026-03-19')
        n.enqueue(self.c,CTF,'article',title='CTF de ciberseguridad',day='2026-03-18')
        self.assertEqual(next(n.select(self.c,set()))['url'],CTF)

    def test_two_languages_brand_and_separate_venues(self):
        first = PAGE.replace('CTF de ciberseguridad en la UPC: ponte a prueba en un reto real','BitsxLaMarató 2026: hackatón solidaria')
        second = first.replace('hackatón solidaria','Hackató solidària')
        self.assertEqual(self.visit(CTF,first),'verified')
        self.assertEqual(self.visit(NEWS,second),'duplicate')
        self.assertEqual(self.visit(NEWS,second.replace('Barcelona)','Gandia)')),'verified')

    def test_official_link_in_either_order(self):
        from test_agregadores import OITF, EVENT, ld, DESCRIPTION
        html = '<h1>'+EVENT['name']+'</h1>'+ld(EVENT)+DESCRIPTION
        page = """<h1>Concurso de programación para estudiantes</h1><article>
        Se celebrará el 22 de enero de 2027. Dirigido a estudiantes de Secundaria.
        Lugar: San Cristóbal de La Laguna. <a href="%s">Web oficial</a></article>""" % OITF
        for first in (True,False):
            self.c.execute('SAVEPOINT pair')
            if first:
                self.assertEqual(self.visit(CTF,page),'verified')
                self.assertEqual(n.agg.ingest(self.c,doc(OITF,html)),'duplicate')
            else:
                self.assertEqual(n.agg.ingest(self.c,doc(OITF,html)),'verified')
                self.assertEqual(self.visit(CTF,page),'duplicate')
            self.assertEqual(len(release.rows(self.c)['events']),1)
            self.c.execute('ROLLBACK TO pair')
            self.c.execute('RELEASE pair')

    def test_conflicting_structured_date_and_update_only(self):
        for extra in ('<time itemprop="startDate" datetime="2026-04-17"></time>',
                      '<meta property="article:published_time" content="2026-03-19">'):
            self.assertEqual(self.visit(CTF,PAGE.replace('</article>',extra+'</article>')),'discarded')
        update = PAGE.replace('Ven los días','Actualizada:').replace('15 y 16 de abril','15 de abril')
        self.assertEqual(self.visit(CTF,update),'discarded')

    def test_linked_headline_selects_one_article(self):
        title = 'CTF de ciberseguridad en la UPC: ponte a prueba en un reto real'
        page = '<h1>Facultad de Informática</h1><main>'+PAGE.replace(
            '<h1>'+title+'</h1>\n<article>','<article><h1>'+title+'</h1>')+(
            '<article><h1>Noticias</h1>Se celebrará el 2 de mayo de 2026.</article></main>')
        self.assertEqual(self.visit(CTF,page),'verified')
        self.assertEqual(release.rows(self.c)['events'][0]['name'],title)

    def test_archive_current_month_during_replay(self):
        self.day = date(2026,10,15)
        url = UAB+'arxiu-noticies'
        html = '<a href="'+url+'?inici=2026-11-24&amp;final=2026-12-24">Veure notícies dels darrers 30 dies</a>'
        entries = n.entries('html',url,doc(url,html)[2])
        self.assertIn(url+'?inici=2026-10-01&final=2026-10-15',[x[1] for x in entries if x[0]=='archive'])
