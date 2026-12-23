"""Recortes de FIB, UAB, CITIC, URJC y UPV de diciembre de 2026 y mutaciones adversas."""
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
