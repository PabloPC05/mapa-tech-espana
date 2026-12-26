"""Recortes de las páginas oficiales consultadas el 24 de diciembre de 2026."""
from datetime import date
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
import json

from bs4 import BeautifulSoup
import db
import descubrir
import student


def page(url, html):
    soup = BeautifulSoup(html, 'html.parser')
    return url, student.plain(soup), soup


class NorteEste(TestCase):
    sources = json.loads((Path(__file__).parent/'semillas/asociaciones-norte-este.json').read_text())['directories']

    def setUp(self):
        self.c = db.connect(':memory:')
        self.addCleanup(self.c.close)
        student.setup(self.c)
        self.pages = {}
        mock = patch.object(student, 'document', side_effect=self.pages.__getitem__)
        self.fetch = mock.start()
        self.addCleanup(mock.stop)

    def parse(self, layout, html):
        src = next(s for s in self.sources if s.get('northeast') == layout)
        student.directories(self.c, src, page(src['url'], html))

    def names(self):
        return {r[0] for r in self.c.execute("SELECT name FROM organizations WHERE status='active'")}

    def links(self):
        return {r[0] for r in self.c.execute('SELECT url FROM organization_channels')}

    def test_alicante_estado_literal_no_fecha_ni_baja_por_omision(self):
        html = '''<h1>Asociaciones Registradas en el Hotel de Asociaciones</h1>
          <table summary="asociaciones"><tr><th>ORDEN</th><th>NOMBRE</th>
          <th>FECHA DE INSCRIPCIÓN</th><th>Nº DE REGISTRO</th><th>ESTADO</th></tr>
          <tr><td>22</td><td>Robótica Alicante</td><td>29/02/2024</td><td>22</td><td>Activa</td></tr>
          <tr><td>23</td><td>Club de Python</td><td>17/06/2024</td><td>23</td><td>Activa</td></tr>
          <tr><td>25</td><td>Alicante MUN</td><td>17/06/2024</td><td>25</td><td>Activa</td></tr>
          <tr><td>24</td><td>AECSUA</td><td>17/06/2024</td><td>24</td><td>SUSPENDIDA</td></tr></table>'''
        self.parse('status', html)
        self.assertEqual(self.names(), {'Robótica Alicante', 'Club de Python'})
        self.parse('status', html.replace('Activa', 'SUSPENDIDA', 1))
        self.assertEqual(self.names(), {'Club de Python'})
        self.assertFalse(self.links())
        self.assertIsNone(self.c.execute('SELECT max(last_activity_at) FROM organizations').fetchone()[0])
        with self.assertRaises(ValueError):
            self.parse('status', html.replace('ESTADO', ''))

    def test_fuera_de_tema(self):
        import directorio
        def dropped(name):return bool(directorio.OFFTOPIC.search(name) and not directorio.TECHNICAL.search(name))
        for name in ['Colla Castellera Gambirots de la UIB', 'Delegación de alumnos de Derecho', 'GBU', 'Debat Verbum',
                     "Sindicat d'Estudiants", 'LUX + Aula Fotográfica']:
            self.assertTrue(dropped(name), name)
        for name in ['CodeURV', 'Consejo de Estudiantes', 'Delegación de Informática', 'Pompeu Investment Club',
                     'Facultad de Educación, Economía y Tecnología de Ceuta', 'Supernova']:
            self.assertFalse(dropped(name), name)

    def test_uib_solo_tabla_en_activo(self):
        html = """<h1>Associacions d'estudiants</h1>
          <p>Associacions d'estudiants en actiu reconegudes per la UIB:</p>
          <table><thead><tr><th>Associació</th><th>Adreça electrònica</th></tr></thead><tbody>
          <tr><td>Associació d'Alumnes de l'EPS</td><td>alumnesepsuib@gmail.com</td></tr>
          <tr><td>Associació d’Alumnes i Exalumnes de la Universitat Oberta per a Majors</td>
          <td>auom@uib.es</td></tr></tbody></table>"""
        self.parse('recognized', html)
        self.assertEqual(self.names(), {"Associació d'Alumnes de l'EPS"})
        self.assertFalse(self.links())
        with self.assertRaises(ValueError):
            self.parse('recognized', html.replace('en actiu ', ''))

    def test_urv_curso_y_seccion(self):
        html = """<h1>Llista d'associacions i agrupacions 2026-27</h1>
          <h5><strong>Associacions d’estudiants</strong></h5><ul class="llista_fons">
          <li><a href="#codeurv">CodeURV</a></li><li><a href="#URBots">URbots</a></li></ul>
          <h5>Associacions universitàries</h5><ul class="llista_fons">
          <li><a href="#Intro-Ment">Associació Intro-Ment</a></li></ul>
          <h5><a id="codeurv"></a></h5><h5><a id="URBots"></a></h5><h5><a id="Intro-Ment"></a></h5>"""
        with patch.object(descubrir, 'today', return_value=date(2027, 2, 1)):
            self.parse('course', html)
        self.assertEqual(self.names(), {'CodeURV', 'URbots'})
        with patch.object(descubrir, 'today', return_value=date(2027, 9, 1)), self.assertRaises(ValueError):
            self.parse('course', html)

    def test_uji_perfiles_y_terceros(self):
        path = '/perfils/estudiantat/v2/dise/asso/formadesperestudiants/'
        detail = 'https://www.uji.es/'+path.lstrip('/')+'hackerspace/'
        html = f"""<h2>Associacions inscrites a l'UJI</h2>
          <p class="bellota h4-title"><a href="{path}hackerspace/">Hackerspace Castellón</a></p>
          <p class="bellota h4-title"><a href="{path}pankara/">ONG Pankara EcoGlobal</a></p>"""
        self.pages[detail] = page(detail, '''<main><h2>Hackerspace Castellón</h2><div class="uji-editor">
          <p><span>GitHub: <a href="https://github.com/Hackerspace-Castellon">HackerSpace Castellon</a></span></p>
          <p><span>Instagram: <a href="https://instagram.com/hackerspacecs/">Hackerspace Castellón</a></span></p>
          <a href="https://discord.com/invite/WVhxsn7hFc">HackCS</a></div></main>''')
        self.parse('profiles', html)
        self.assertEqual(self.names(), {'Hackerspace Castellón'})
        self.assertEqual(self.links(), {'https://github.com/Hackerspace-Castellon', 'https://instagram.com/hackerspacecs/'})
        self.assertEqual(self.fetch.call_count, 1)
        self.assertEqual(self.c.execute("SELECT count(*) FROM evidence WHERE field_path='channel' AND source_url=? AND selector IS NOT NULL", (detail,)).fetchone()[0], 2)

    def test_upf_solo_contactos_de_la_ficha_del_grupo(self):
        url = ('https://www.upf.edu/es/web/associacions-estudiants/associacions/-/asset_publisher/'
               'NAyqtNV8EM5K/content/engineering-hub/maximized')
        html = f"""<h1>Directori d'associacions</h1><div class="noticia freemarker"><a href="{url}">
          <div class="caixa_assoc"><h3 class="assoc">E-Hub. Engineering Hub</h3>
          <p class="missio">La asociación de ingeniería de la Pompeu.</p></div></a></div>"""
        contact = '''<div class="noticia-maximized"><h1>E-Hub. Engineering Hub</h1>
          <ul><li><i class="fa-solid fa-globe"></i><a href="https://engineeringhub.cat/">Sitio web</a></li>
          <li><div class="xarxes"><a href="https://www.instagram.com/upfehub/">
          <img alt="Instagram"/></a></div></li></ul></div>'''
        self.pages[url] = page(url, contact.replace('E-Hub. Engineering Hub', 'Pompeu Investment Club'))
        self.parse('missions', html)
        self.assertFalse(self.links())
        self.pages[url] = page(url, contact)
        site = 'https://engineeringhub.cat/'
        self.pages[site] = page(site, '<title>Engineering Hub (EHub) · Student engineering community in Barcelona</title>')
        self.parse('missions', html)
        self.assertEqual(self.links(), {site, 'https://www.instagram.com/upfehub/'})
        self.assertEqual(self.names(), {'E-Hub. Engineering Hub'})

    def test_upc_no_atribuir_web_de_la_competicion(self):
        url = 'https://eseiaat.upc.edu/ca/projectes-estudiants/cosmic/cosmic-research'
        site = 'https://cosmicresearch.org/'
        html = f"""<section><h3>Projectes de l'estudiantat</h3>
          <div class="card-body"><h4>Cosmic Research</h4>
          <p><a href="{url}">Coneix Cosmic Research →</a></p></div></section>"""
        self.pages[url] = page(url, f'''<main><h1>Cosmic Research</h1>
          <a href="{site}bondar/">Més informació sobre Bondar →</a>
          <a href="{site}">Web oficial</a><a href="https://www.instagram.com/cosmicresearch/">Instagram</a></main>''')
        self.pages[site] = page(site, '<h1>DESIGN, BUILD, TEST, LAUNCH. REPEAT.</h1>')
        self.parse('inspire', html)
        self.assertEqual(self.links(), {site, 'https://www.instagram.com/cosmicresearch/'})

    def test_institucional_no_atribuir_redes_de_la_universidad(self):
        src = next(s for s in self.sources if s['university'] == 'Universidad Pontificia de Salamanca')
        student.directories(self.c, src, page(src['url'], '''<h1>Cámara de Delegados</h1>
          <p>La Cámara de Delegados de la Universidad representa a todo el alumnado de la Universidad.</p>
          <footer><a href="https://www.instagram.com/upsa_salamanca/">Instagram</a></footer>'''))
        self.assertEqual(self.names(), {'Cámara de Delegados'})
        self.assertFalse(self.links())

    def test_leon_enlaces_de_la_tarjeta_y_duplicado(self):
        html = '''<article><h1>Asociaciones de Estudiantes Universitarios</h1>
          <div class="libros"><p><strong>Formula Student ULE</strong></p>
          <a href="https://www.instagram.com/formulastudentule/">Instragram: @formulastudentule</a></div>
          <div class="libros"><p><strong>ADS</strong></p><strong>Asociación de Desarrollo de Software</strong></div>
          <div class="libros"><p><strong>AEGEE-LEÓN</strong></p>
          <a href="https://www.instagram.com/GC.ULE/">Instragram: @GC.ULE</a></div></article>'''
        self.parse('students', html)
        self.parse('students', html)
        self.assertEqual(self.names(), {'Formula Student ULE', 'ADS'})
        self.assertEqual(self.links(), {'https://www.instagram.com/formulastudentule/'})
        self.assertEqual(self.c.execute('SELECT count(*) FROM organizations').fetchone()[0], 2)

    def test_vic_titulo_partido_y_ficha_de_otro_equipo(self):
        url = 'https://www.uvic.cat/node/14787'
        html = '''<main><h3>Colectivos</h3><div><h3><a class="u-link" href="/node/14787">UTRON </a>
          <a href="/node/14787">AutoSport</a></h3></div>
          <h3><a class="u-link" href="/node/13704">Garrins y Garrines, equipo de rugby</a></h3></main>'''
        self.pages[url] = page('https://www.uvic.cat/es/uhub/colectivos/utron-racing',
            '''<title>UTRON AutoSport | UVic</title><main><li>
            <a href="https://www.instagram.com/utr_team/">instagram: @utr_team</a></li></main>''')
        self.parse('teams', html)
        self.assertEqual(self.names(), {'UTRON AutoSport'})
        self.assertEqual(self.links(), {'https://www.instagram.com/utr_team/'})
        self.assertEqual(self.fetch.call_count, 1)

    def test_uoc_sin_duplicar_gdg_ni_tomar_perfiles_adyacentes(self):
        html = '''<main><h2>Associacions</h2>
          <div class="uoc-card__top"><span class="uoc-card__pretitle">Associació</span>
          <h3>Forum Estudiantil</h3><a href="https://www.instagram.com/forumuoc/">Instagram</a></div>
          <div class="uoc-card__top"><span class="uoc-card__pretitle">Associació</span>
          <h3>Google Developer Group on Campus UOC</h3>
          <a href="https://gdg.community.dev/gdg-on-campus-uoc-barcelona-spain/">Web de l'associació</a></div>
          <footer><a href="https://instagram.com/uocuniversitat">Instagram</a></footer></main>'''
        self.parse('cards', html)
        self.assertEqual(self.names(), {'Forum Estudiantil'})
        self.assertEqual(self.links(), {'https://www.instagram.com/forumuoc/'})
        self.fetch.assert_not_called()

    def test_cantabria_sin_duplicar_ceet_ni_mezclar_las_redes_de_la_uc(self):
        html = '''<form><h2>Alumnos</h2><table><tr><th>Nombre</th><th>Twitter</th>
          <th>Facebook</th><th>Instagram</th></tr>
          <tr><td>Consejo de Estudiantes</td><td></td><td></td>
          <td><a href="https://www.instagram.com/unicanceuc/">@unicanceuc</a></td></tr>
          <tr><td>Delegación de alumnos de Industriales y Telecomunicación</td><td>@ETSIIT_UC</td>
          <td><a href="https://www.facebook.com/DAETSIIT">https://www.facebook.com/DAETSIIT</a></td>
          <td></td></tr></table></form>'''
        self.parse('social', html)
        self.assertEqual(self.names(), {'Consejo de Estudiantes'})
        self.assertEqual(self.links(), {'https://www.instagram.com/unicanceuc/'})
