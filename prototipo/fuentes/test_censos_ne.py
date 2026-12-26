"""Recortes de directorios públicos del 26-12-2026. Sin consultas de red."""
from unittest import TestCase
from unittest.mock import patch

from bs4 import BeautifulSoup
import db
import student


class Censos(TestCase):
    def setUp(self):
        self.c = db.connect(':memory:')
        self.addCleanup(self.c.close)
        student.setup(self.c)
        self.sources = student.load()['directories']
        mock = patch.object(student, 'document', side_effect=AssertionError('Descarga inesperada'))
        self.fetch = mock.start()
        self.addCleanup(mock.stop)

    def parse(self, path, html, redirect=None):
        src = next(s for s in self.sources if path in s['url'] and s.get('northeast'))
        soup = BeautifulSoup(html, 'html.parser')
        student.directories(self.c, src, (redirect or src['url'], student.plain(soup), soup))

    def names(self):
        return {r[0] for r in self.c.execute("SELECT name FROM organizations WHERE status='active'")}

    def tearDown(self):
        self.fetch.assert_not_called()

    def test_usc_titulo_fuera_de_main_y_fichas_sin_canal(self):
        html = """<h1>Listaxe de asociacións de estudantes</h1><main>
          <p>Relación de asociacións de estudantes da USC</p>
          <article class="ml-banner is-entity"><a class="banner-link" href="/gl/servizos/area/bolsas-axudas/luzada">
          <h2>LUZADA</h2></a></article>
          <article class="ml-banner is-entity"><a class="banner-link" href="/gl/servizos/area/bolsas-axudas/asociacion-estudantes-medicina-aem">
          <h2>Asociación de Estudantes de Medicina (AEM)</h2></a></article>
          <article class="ml-banner is-entity"><a class="banner-link" href="/gl/servizos/area/bolsas-axudas/asociacion-iv-ciclo-universitario">
          <h2>Asociación IV Ciclo Universitario</h2></a></article>
          <article class="ml-banner is-entity"><a class="banner-link" href="/gl/directorio">Directorio</a></article></main>"""
        self.parse('listaxe-asociacions', html)
        self.assertEqual(self.names(), {'LUZADA', 'Asociación de Estudantes de Medicina (AEM)'})
        self.assertFalse(self.c.execute('SELECT 1 FROM organization_channels').fetchone())
        with self.assertRaises(ValueError):
            self.parse('listaxe-asociacions', html.replace('Relación de asociacións', 'Relación'))

    def test_upna_enlace_repetido_sin_seguir_http(self):
        html = """<h2 class="seccion">Asociaciones Estudiantiles</h2><ul class="listadoActualidad">
          <li><a href="http://www.unavarra.es/asociacionismo/asociaciones-estudiantiles?contentId=216696&amp;fecha=No">APERNA - Asociación Estudiantil para la Promoción de las Energías Renovables en Navarra</a></li>
          <li><a href="http://www.unavarra.es/asociacionismo/asociaciones-estudiantiles?contentId=247392&amp;fecha=No">Aske Izateko</a></li>
          <li><a href="http://www.unavarra.es/asociacionismo/asociaciones-estudiantiles?contentId=216696&amp;fecha=No">APERNA - Asociación Estudiantil para la Promoción de las Energías Renovables en Navarra</a></li>
          </ul>"""
        for _ in range(2):
            self.parse('unavarra.es/asociacionismo', html)
        self.assertEqual(len(self.names()), 2)
        self.assertEqual(self.c.execute("SELECT count(*) FROM revisions WHERE organization_id IS NOT NULL").fetchone()[0], 2)

    def test_uab_solo_columna_del_colectivo(self):
        html = """<main><h2>La Coordinadora d'elDirectori</h2>
          <p>COL·LECTIUS ESCOLLITS PER LA COORDINADORA</p><table>
          <thead><tr><th>Col·lectiu</th><th>Representant</th></tr></thead><tbody>
          <tr><td data-th="Col·lectiu">Club Alpí Universitari - CAU</td><td data-th="Representant">Persona A</td></tr>
          <tr><td data-th="Col·lectiu">Club Alpí Universitari - CAU</td><td data-th="Representant">Persona B</td></tr>
          <tr><td data-th="Col·lectiu">Ganàpies de la UAB</td><td data-th="Representant">Persona C</td></tr>
          </tbody></table></main>"""
        self.parse('coordinadora-d-eldirectori', html)
        self.assertEqual(self.names(), {'Ganàpies de la UAB', 'Club Alpí Universitari - CAU'})
        self.assertFalse(self.c.execute("SELECT 1 FROM documents WHERE body LIKE '%Persona%'").fetchone())

    def test_uv_requiere_consulta_y_ficha_interna(self):
        src = next(s for s in self.sources if 'consulta-censo-' in s['url'])
        def row(name, dest):
            return f'<li class="item-menu-nivel-2"><div class="title"><a href="{dest}">{name}</a></div></li>'
        def link(slug, ident):
            return 'https://www.uv.es'+src['path']+slug+'-1286255695818/AssociacioEstu.html?id='+ident
        html = ('<h2>Consulta el Censo</h2><div class="row listado-fi"><ul>'+
                row('BioSuelo Vivo', link('biosuelo-vivo', '1286475861931'))+
                row('Club de debate', link('club-debate', '1286475916173'))+
                row('Cor Calenda', link('cor-calenda', '1286475862802'))+
                row('Valencià', 'https://www.uv.es/ca/AssociacioEstu.html?id=1')+
                row('Asociación Amigos de la Nau Gran', link('asociacion-amigos-nau-gran', '1286475766165'))+
                '</ul></div>')
        self.parse('consulta-censo-', html)
        self.assertEqual(self.names(), {'BioSuelo Vivo', 'Club de debate'})
        with self.assertRaises(ValueError):
            self.parse('consulta-censo-', html, src['url'].split('?')[0])

    def test_alicante_consejo_incluye_no_tecnicas_y_retira_suspendidas(self):
        html = """<h1>Asociaciones Registradas en el Hotel de Asociaciones</h1>
          <p>En el Registro de Asociaciones Universitarias del Consejo de Estudiantes de la Universidad de Alicante,
          constan inscritas las siguientes asociaciones:</p>
          <table summary="asociaciones"><tr><th>ORDEN</th><th>NOMBRE</th>
          <th>FECHA DE INSCRIPCIÓN</th><th>Nº DE REGISTRO</th><th>ESTADO</th></tr>
          <tr><td>22</td><td>Alicante MUN</td><td>29/02/2024</td><td>22</td><td>Activa</td></tr>
          <tr><td>23</td><td>GBU</td><td>17/06/2024</td><td>23</td><td>Activa</td></tr>
          <tr><td>24</td><td>AECSUA</td><td>17/06/2024</td><td>24</td><td>SUSPENDIDA</td></tr></table>"""
        self.parse('ceua.ua.es', html)
        self.assertEqual(self.names(), {'Alicante MUN', 'GBU'})
        self.parse('ceua.ua.es', html.replace('Activa', 'SUSPENDIDA', 1))
        self.assertEqual(self.names(), {'GBU'})
        self.parse('ceua.ua.es', html.replace('Activa', 'Inactiva'))
        self.assertFalse(self.names())

    def test_esade_seccion_mba_y_tarjeta_inactiva(self):
        def card(name, body):
            return f'<div class="accordion-item"><div role="button" aria-expanded="false">{name}</div><p>{body}</p></div>'
        html = ('<h2>Asociaciones de Grados y Masters Universitarios</h2>'+
                card('EsTalent', 'EsTalent es una asociación integrada por estudiantes becados')+
                card('The Studio', 'Somos la asociación de arte de Esade')+
                card('Esade Motor', 'Estado: inactiva')+
                '<h2>Asociaciones de MBA</h2>'+card('Clubs y asociaciones', 'Consulting Club'))
        self.parse('www.esade.edu', html)
        self.assertEqual(self.names(), {'EsTalent', 'The Studio'})

    def test_upf_actividad_y_vinculo_frente_a_juventudes_externas(self):
        def mission(name, text):
            return ('<div class="noticia"><a href="/es/web/associacions-estudiants/associacions/">'+
                    f'<div class="caixa_assoc"><h3 class="assoc">{name}</h3><p class="missio">{text}</p></div></a></div>')
        html = ("<h1>Directori d'associacions</h1>"+
                mission('EUSTT. Eutopia Student Think Tank', 'Damos voz a los estudiantes a lo largo del continente.')+
                mission('Equipo Europa', 'Una juventud que aspira a más.')+
                mission('Col·lectius de Joves Comunistes', 'Somos la juventud del Partido Comunista de los Trabajadores de Catalunya.'))
        self.parse('www.upf.edu/es/web/associacions', html)
        self.assertEqual(self.names(), {'EUSTT. Eutopia Student Think Tank'})

    def test_upv_secciones_comparten_indice_sin_ampliar_visitas(self):
        def card(name, slug):
            return (f'<div class="upv-tarjeta con-imagen"><a href="https://www.upv.es/entidades/adge/{slug}/" '
                    f'title="{name}"><h3>{name}</h3></a></div>')
        html = ('<main><h2>Motor y aviación</h2>'+card('Volt X UPV', 'volt-x')+
                '<h2>Ciencia y tecnología</h2><h2>Asociaciones</h2>'+card('Debat UPV', 'debat-upv')+
                card('EUROAVIA Valencia', 'euroavia-valencia')+
                '<h2>Cultural</h2>'+card('Ensamble Musical Contemporáneo', 'ensamble-musical-contemporaneo')+
                card('Club del Cómic', 'club-del-comic')+'</main>')
        self.parse('adge/grupo-de-generacion', html)
        self.assertEqual(self.names(), {'Volt X UPV', 'Debat UPV', 'Club del Cómic'})
        self.assertEqual(self.c.execute("SELECT kind FROM organizations WHERE name='Debat UPV'").fetchone()[0],
                         'Asociación estudiantil')
        self.assertEqual({r[0] for r in self.c.execute("SELECT quote FROM evidence WHERE field_path='scope'")},
                         {'Motor y aviación', 'Asociaciones', 'Cultural'})

    def test_telecos_logo_sin_texto_no_es_un_segundo_titulo(self):
        html = """<main><h2>Les Associacions d'estudiants de l'ETSETB</h2>
          <div class="card-body"><h4 class="card-text"><a href="http://www.telecogresca.com"><picture></picture></a></h4>
          <h4 class="card-text">Telecogresca</h4></div>
          <div class="card-body"><h4 class="card-text">Fòrum Telecos</h4></div>
          <div class="card-body"><h4 class="card-text">IEEE Barcelona</h4></div>
          <div class="card-body"><h4 class="card-text">Club Rugby UPC</h4></div>
          <div class="card-body"><h4 class="card-text">BEST Barcelona</h4></div></main>"""
        self.parse('telecos.upc.edu', html)
        self.assertEqual(self.names(), {'Telecogresca', 'Fòrum Telecos'})

    def test_cantabria_seccion_de_adscritos_y_programa_senior(self):
        def item(name, slug):
            return ('<article class="elementor-post"><h3 class="elementor-post__title">'+
                    f'<a href="https://www.ceuc.unican.es/delegaciones/{slug}/">{name}</a></h3></article>')
        html = ('<main><h2>Delegaciones</h2>'+item('Delegación de Ciencias', 'ciencias')+
                item('Delegación de Derecho', 'derecho')+item('Programa Senior', 'programa-senior')+
                '<h2>Centros Adscritos</h2>'+item('Turismo Altamira', 'turismo-altamira')+'</main>')
        self.parse('ceuc.unican.es/delegaciones', html)
        self.assertEqual(self.names(), {'Delegación de Ciencias', 'Delegación de Derecho'})
