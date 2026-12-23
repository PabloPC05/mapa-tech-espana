"""Recortes de las webs de la muestra de prosa.md y mutaciones adversas."""
from datetime import date
from unittest import TestCase
from unittest.mock import patch

from bs4 import BeautifulSoup
import canales
import db
import descubrir
import estilos
import release
import seguimiento
import student

ROOT = 'https://sugus.eii.us.es/'
DETAIL = ROOT+'2026/10/taller-godot/'
GODOT = '''<article class="has-image main-article">
<h2 class="article-title"><a href="/2026/10/taller-godot/">Introducción a Godot</a></h2>
<footer class="article-time"><time class="article-time--published">18 oct., 2026</time></footer>
<section class="article-content"><h1 id="taller">Taller</h1>
<p>En la asociación SUGUS vamos a hacer un taller de Introducción a Godot.</p>
<h2 id="horarioaula">Horario/Aula</h2><ul>
<li>Martes <strong>27 de octubre de 2026</strong></li>
<li>Escuela Técnica Superior de Ingeniería Informática.</li>
<li><strong>Aula</strong>: A2.11</li>
<li>Taller 1 <strong>Hora</strong>: 12:30 -&gt; 14:30</li>
<li>Taller 2 <strong>Hora</strong>: 19:30 -&gt; 21:30</li></ul></section></article>'''
LINUX = '''<div class="activity-card" id="install-party-2026"><div class="info">
<h3>📌 Install Party 2026</h3><p>Et convidem a la nostra pròxima
<strong>Install Party 2026</strong>, una jornada on t'ajudarem a instal·lar Linux al teu portàtil</p>
<p>📅 <strong>Data:</strong> Dimecres 16 de Setembre, 2026</p>
<p>⌛ <strong>Durada:</strong> 1h (per sessió)</p>
<p>🕛 <strong>Hora:</strong> 9:00 - 20:00</p><p>📍 <strong>Lloc:</strong> A2204 </p></div></div>'''
RUST = '''<article><h2 class="article-title">Taller de Programación en Rust</h2>
<time class="article-time--published">09 ene., 2026</time>
<section class="article-content"><p>En este taller haremos una introducción a Rust, un lenguaje de programación moderno.</p>
<h2>Horario/Aula</h2><ul><li>Jueves <strong>29 de enero de 2026</strong></li>
<li>Escuela Técnica Superior de Ingeniería Informática.</li></ul></section></article>'''


class Prosa(TestCase):
    def setUp(self):
        self.c = db.connect(':memory:')
        self.addCleanup(self.c.close)
        student.setup(self.c)
        self.org = student.organization(self.c,(ROOT,'SUGUS',None),'SUGUS','Club','SUGUS',city='Sevilla')
        student.channel(self.c,self.org,ROOT,ROOT)
        self.src = dict(name='SUGUS',organization_id=self.org,kind='website',url=ROOT,
                        domain=estilos.host(ROOT),depth=0,adapter='website')
        for module, value in [(descubrir,date(2026,1,1)),(seguimiento,'2026-01-01')]:
            clock = patch.object(module,'today',return_value=value)
            clock.start()
            self.addCleanup(clock.stop)

    def parse(self, html, url=ROOT):
        soup = BeautifulSoup(html,'html.parser')
        list(canales.parse(self.c,self.src,(url,student.plain(soup),soup),set()))

    def events(self):
        return release.rows(self.c)['events']

    def crawl(self,pages):
        def fetch(url,binary=False):
            if url not in pages:
                raise ValueError('HTTP 404')
            return pages[url],url
        with patch.object(estilos,'fetch',side_effect=fetch) as get:
            student.channels(self.c,{'events':[]})
        return {call.args[0] for call in get.call_args_list}

    def test_archivo_y_dos_turnos_con_pruebas(self):
        pages = {ROOT:'<a href="/archives/">Archivo</a>',
                 ROOT+'archives/':'''<article><a href="/2026/10/taller-godot/">
                 <h2 class="article-title">Introducción a Godot</h2>
                 <time datetime="2026-10-18T00:00:00Z">18 oct., 2026</time></a></article>''',
                 DETAIL:GODOT}
        self.crawl(pages)
        rows = self.events()
        self.assertEqual({r['startAt'] for r in rows},{'2026-10-27T12:30','2026-10-27T19:30'})
        self.assertEqual({r['endAt'] for r in rows},{'2026-10-27T14:30','2026-10-27T21:30'})
        for row in rows:
            self.assertEqual(row['url'],DETAIL)
            for key in ('city','coords','timezone','modality'):
                self.assertIsNone(row.get(key))
        quotes = dict(self.c.execute("SELECT field_path,quote FROM evidence WHERE event_id=?",(rows[0]['id'],)))
        self.assertIn('27 de octubre de 2026',quotes['start'])
        self.assertEqual(quotes['eligibility'],'vamos a hacer un taller')
        before = self.c.execute('SELECT count(*) FROM evidence').fetchone()[0]
        self.parse(GODOT,DETAIL)
        self.assertEqual(before,self.c.execute('SELECT count(*) FROM evidence').fetchone()[0])
        self.assertEqual({r['id'] for r in rows},{r['id'] for r in self.events()})

    def test_titulo_de_edicion_exige_ano_en_la_misma_cita_y_organizador(self):
        html = '''<title>HackUPC 2026 | April 24-26 | Student hackathon in Barcelona</title>
        <div>The organization behind HackUPC</div><div>Hackers@UPC is a non-profit student organization
        at Universitat Politècnica de Catalunya.</div>'''
        self.src.update(name='Hackers@UPC')
        self.c.execute("UPDATE organizations SET name='Hackers@UPC'")
        self.parse(html.replace(' 2026','')+'<time itemprop="datePublished">2026</time>')
        self.parse(html.replace('Hackers@UPC','Otro club'))
        self.assertFalse(self.events())
        self.parse(html)
        row, = self.events()
        self.assertEqual((row['start'],row['end'],row['city']),('2026-04-24','2026-04-26','Barcelona'))
        self.assertEqual(self.c.execute("SELECT quote FROM evidence WHERE field_path='start'").fetchone()[0],
                         'HackUPC 2026 | April 24-26 | Student hackathon in Barcelona')

    def test_cronica_con_publicacion_distinta(self):
        html = '''<time class="published">16 de noviembre de 2026</time>
        <article><div class="entry-content">El viernes 13 de noviembre de 2026 se celebró la asamblea
        general de UVigo Motorsport, en la que se presentó el equipo a los nuevos miembros.</div></article>'''
        self.src.update(name='Asociación Estudiantil UVigo Motorsport')
        self.parse(html)
        self.assertFalse(self.events())
        self.assertIsNone(self.c.execute('SELECT last_activity_at FROM organizations').fetchone()[0])
        with patch.object(descubrir,'today',return_value=date(2026,12,23)):
            self.parse(html)
        self.assertEqual(self.c.execute('SELECT last_activity_at FROM organizations').fetchone()[0],'2026-11-13')
        self.assertFalse(self.events())

    def test_invitacion_propia_en_ficha_sin_ciudad(self):
        self.c.execute("UPDATE organizations SET name='VOLUNFAIR'")
        self.crawl({ROOT:'<a href="/volunfair-2027/">VOLUNFAIR 2027</a>',
                    ROOT+'volunfair-2027/':'''<article><div class="entry-content">
                    <h1>VOLUNFAIR 2027</h1><p>17 y 18 de febrero de 2027</p>
                    <h2>¿Listo para servir?</h2><p>VOLUNFAIR 2027 se pone el delantal y te invita a su
                    festín los próximos 17 y 18 de febrero de 2027 en la ETSII.</p></div></article>'''})
        row, = self.events()
        self.assertEqual((row['name'],row['start'],row['end']),('VOLUNFAIR 2027','2027-02-17','2027-02-18'))
        self.assertIsNone(row.get('city'))

    def test_una_tarjeta_ambigua_no_contamina_a_las_demas(self):
        self.parse(RUST+RUST.replace('29 de enero','5 de febrero')+LINUX)
        row, = self.events()
        self.assertEqual(row['name'],'Install Party 2026')

    def test_fecha_y_hora_en_frase(self):
        self.parse('''<article><h2>Taller de programación</h2>
        <p>Organizamos un taller de programación el 29 de enero de 2026 a las 19:30.</p>
        <p>Inscripción hasta el 20 de enero de 2026 a las 14:30.</p></article>''')
        row, = self.events()
        self.assertEqual(row['startAt'],'2026-01-29T19:30')

    def test_rss_sitemap_y_tarjetas(self):
        calls = self.crawl({ROOT:'<link rel="alternate" type="application/rss+xml" href="/feed">',
            ROOT+'feed':'<rss><channel><item><link>/rust</link><pubDate>2019</pubDate></item></channel></rss>',
            ROOT+'rust':RUST,ROOT+'sitemap.xml':'<urlset><url><loc>/activities.html</loc></url></urlset>',
            ROOT+'activities.html':LINUX+LINUX.replace('2026','2025').replace('16 de','17 de')})
        self.assertIn(ROOT+'activities.html',calls)
        self.assertEqual([x['start'] for x in self.events()],['2026-01-29','2026-09-16'])
        self.assertEqual(self.events()[1]['startAt'],'2026-09-16T09:00')
        self.assertEqual(self.c.execute('SELECT last_activity_at FROM organizations').fetchone()[0],'2025-09-17')

    def test_ajenos_fechas_y_ambiguedad(self):
        for html in [
            GODOT.replace('Martes','Miércoles'), GODOT.replace(' de 2026',''),
            GODOT.replace('Horario/Aula','Inscripción'),GODOT.replace('Horario/Aula','Publicado el'),
            GODOT.replace('Horario/Aula','Horario/Aula provisional'),
            GODOT.replace('Horario/Aula','Fecha: 24 de octubre de 2026. Horario/Aula'),
            GODOT.replace('vamos a hacer','difundimos'),GODOT.replace('vamos a hacer','compartimos'),
            GODOT.replace('vamos a hacer','la universidad organiza'),
            GODOT.replace('</section>','Organizado por la Universidad de Sevilla.</section>'),
            GODOT.replace('Horario/Aula','Crónica: así fue. Horario/Aula'),
            RUST.replace('Horario/Aula','Plazo de inscripción'),
            RUST.replace('Jueves','Martes'),
            RUST.replace('Horario/Aula','').replace('<strong>','<time datetime="2026-01-29">').replace('</strong>','</time>'),
            LINUX.replace('Data:', 'Data de publicació:'), LINUX.replace('Data:', 'Inscripció:'),
            LINUX.replace('Et convidem a la nostra pròxima','El passat'),
        ]:
            with self.subTest(html=html):
                self.parse(html)
                self.assertFalse(self.events())

    def test_rol_expreso_en_dominio_compartido(self):
        other = student.organization(self.c,(ROOT,'Otro club',None),'Otro club','Club','Otro club')
        student.channel(self.c,other,ROOT,ROOT)
        self.parse(RUST)
        self.assertFalse(self.events())
        self.parse(RUST.replace('En este taller haremos','Organiza: SUGUS. En este taller haremos')
                   .replace('</section>','Ciudad: Madrid.</section>'))
        row, = self.events()
        self.assertEqual(row['city'],'Madrid')

    def test_time_tipado_y_modalidad(self):
        html = RUST.replace('Jueves <strong>29 de enero de 2026</strong>',
            '<time itemprop="startDate" datetime="2026-01-29T11:00">Jueves</time> Modalidad: online.')
        self.parse(html.replace('startDate','datePublished'))
        self.assertFalse(self.events())
        self.parse(html)
        row, = self.events()
        self.assertEqual((row['modality'],row['startAt']),('online','2026-01-29T11:00'))
        self.assertIsNotNone(self.c.execute("SELECT selector FROM evidence WHERE field_path='start'").fetchone()[0])

    def test_cambios_y_desaparicion_parcial(self):
        self.parse(RUST)
        ident = self.events()[0]['id']
        self.parse('<article>Error</article>')
        self.assertEqual(self.events()[0]['id'],ident)
        self.parse(RUST.replace('</section>','Taller aplazado.</section>'))
        self.assertEqual(self.events()[0]['eventState'],'postponed')
        moved = RUST.replace('29 de enero','5 de febrero')
        self.parse(moved)
        self.assertEqual((self.events()[0]['id'],self.events()[0]['start']),(ident,'2026-02-05'))
        self.parse(moved.replace('</section>','Taller cancelado.</section>'))
        self.assertFalse(self.events())
        self.assertEqual(tuple(self.c.execute('SELECT state,status FROM events WHERE id=?',(ident,)).fetchone()),
                         ('cancelled','archived'))
        self.assertFalse(self.c.execute('SELECT * FROM activity').fetchall())

    def test_correccion_de_titulo_en_ficha_individual(self):
        self.src.update(depth=1,adapter='detail')
        self.parse(RUST,ROOT+'rust/')
        ident = self.events()[0]['id']
        self.parse(RUST.replace('Programación en Rust','introducción a Rust'),ROOT+'rust/')
        row, = self.events()
        self.assertEqual((row['id'],row['name']),(ident,'Taller de introducción a Rust'))

    def test_solo_actividad_y_no_retrocede(self):
        with patch.object(descubrir,'today',return_value=date(2026,12,23)):
            self.parse(GODOT,DETAIL)
            self.parse(RUST)
            self.assertFalse(self.events())
            day = self.c.execute('SELECT last_activity_at FROM organizations').fetchone()[0]
            self.assertEqual(day,'2026-10-27')
            self.assertTrue(self.c.execute("""SELECT 1 FROM evidence WHERE field_path='lastActivityAt'
                                 AND source_url=? AND quote LIKE '%27 de octubre%'""",(DETAIL,)).fetchone())

    def test_estructurado_y_serie_prevalecen(self):
        data = '''<script type="application/ld+json">{"@type":"Event","name":"Taller de Programación en Rust",
         "organizer":{"name":"SUGUS"},"startDate":"2026-01-29","location":{"address":
         {"addressLocality":"Madrid","addressCountry":"ES"}}}</script>'''
        self.parse(data+RUST)
        self.assertEqual(self.events()[0]['city'],'Madrid')
        self.c.execute("UPDATE events SET series_id='rust'")
        self.parse(RUST.replace('Programación en Rust','Rust 2026'))
        self.assertEqual(len(self.events()),1)
        self.assertEqual(self.events()[0]['seriesId'],'rust')

    def test_ical_llega_despues(self):
        self.crawl({ROOT:RUST+'<a href="/agenda.ics">Calendario</a>', ROOT+'agenda.ics':'''BEGIN:VCALENDAR
VERSION:2.0
BEGIN:VEVENT
UID:primera
ORGANIZER;CN=SUGUS:mailto:club@example.org
SUMMARY:Taller de Programación en Rust
URL:https://sugus.eii.us.es/otra
DTSTART;VALUE=DATE:20260129
LOCATION:Madrid\\, España
END:VEVENT
END:VCALENDAR'''})
        row, = self.events()
        self.assertEqual(row['city'],'Madrid')
