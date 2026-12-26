"""Recortes de índices consultados el 26-12-2026. Sin red ni datos de miembros."""
from unittest import TestCase
from unittest.mock import patch

import db
import student
from test_directorio import page


class Registros(TestCase):
    def setUp(self):
        self.c = db.connect(':memory:')
        self.addCleanup(self.c.close)
        student.setup(self.c)
        self.sources = student.load()['directories']
        mock = patch.object(student, 'document', side_effect=ValueError('sin red'))
        self.fetch = mock.start()
        self.addCleanup(mock.stop)

    def parse(self, fragment, html):
        src = next(s for s in self.sources if fragment in s['url'] and s['adapter']=='directory')
        student.directories(self.c, src, page(src['url'], html))

    def names(self):
        return {r[0] for r in self.c.execute("SELECT name FROM organizations WHERE status='active'")}

    def test_salamanca_consejo_sin_web_y_pie(self):
        html = """<h2>Asociaciones</h2><div class="contenido-texto">
          <p><a href="/node/101846">ASPER</a><br/>Asociación Progresista de Estudiantes Renovadores</p>
          <p><a href="/node/101847">FdE</a><br/>Frente de Estudiantes</p>
          <p><a href="/node/101848">CEA</a><br/>Colectivo Estudiantil Alternativo</p>
          <h2>Contacto</h2><p><a href="/">Inicio</a><br/>Asociación de Estudiantes</p></div>"""
        for _ in range(2):
            self.parse('usal.es/asociaciones', html)
        self.assertEqual(self.names(), {'ASPER Asociación Progresista de Estudiantes Renovadores',
                                        'FdE Frente de Estudiantes','CEA Colectivo Estudiantil Alternativo'})
        self.assertEqual(self.c.execute("SELECT count(*) FROM evidence WHERE field_path='name'").fetchone()[0],3)
        self.fetch.assert_not_called()

    def test_lista_incompleta_de_ie_y_eventos_administrativos(self):
        def card(name, label, events):
            return f"""<li class="list-group-item"><div class="media-body">
              <h2 class="media-heading"><a href="/">{name}</a></h2>
              <p class="h5 media-heading grey-element">{label}</p>
              <div>{events}</div></div></li>"""
        html = '<h1>Groups</h1><a href="club_signup">IE Student Clubs 7</a><form id="form_clubs"><ul class="list-group">'
        html += card('IE Debate Club MIX','IE Student Clubs - Professional','Event organized - x271')
        html += card('IE Debate Club SC','IE Student Clubs - Professional','Event organized - x3')
        html += card('IE Romanian Club MIX','IE Student Clubs - Diversity & Inclusion','Event organized - x12')
        html += card('Graduaciones Grado 2026','IE Student Clubs','')
        html += card('IE Global Alumni Relations','IE Student Clubs - Community','Event organized - x1')
        html += card('IE Basketball Club SC','IE Student Clubs - Sports & Wellbeing','Event organized - x2')
        html += card('IE Quantum Club','IE Student Clubs - Tech & Innovation','Membership Benefits')
        html += '</ul></form>'
        with self.assertRaises(ValueError):
            self.parse('ieconnects.ie.edu', html.replace('Clubs 7','Clubs 162'))
        self.parse('ieconnects.ie.edu', html)
        self.assertEqual(self.names(), {'IE Debate Club','IE Romanian Club'})
        self.assertIn(('Event organized - x271',),[tuple(r) for r in self.c.execute(
            "SELECT quote FROM evidence WHERE field_path='directory_status'")])

    def test_uam_buzon_funcional_sin_guardar_correos(self):
        self.parse('/uam/asociaciones', """<main><h2>Listado de asociaciones</h2>
          <div class="accordion-item"><div class="accordion-header">Interfacultativas</div>
          <div class="accordion-body-contents"><dl>
          <dt>DiversUAM</dt><dd><a href="mailto:diversuam.asociacion@uam.es">diversuam.asociacion@uam.es</a></dd>
          <dt>Contacto</dt><dd><a href="mailto:asociaciones.estudiantes@uam.es">Contacto</a></dd>
          <dt>Club de Robótica y Mecatrónica (CRM)</dt><dt><a href="mailto:crm.asociacion@uam.es">CRM</a></dt>
          </dl><p>Psicoart</p><p><a href="mailto:psicoart.asociacion.psicologia@uam.es">Psicoart</a></p>
          <h2>Dudas frecuentes</h2><p>Noam Chomsky</p><p><a href="mailto:noamchomsky.asociacion.psicologia@uam.es"></a></p>
          </div></div></main>""")
        self.assertEqual(self.names(), {'DiversUAM','Psicoart'})
        self.assertFalse(self.c.execute('SELECT 1 FROM organization_channels').fetchone())
        self.assertFalse(self.c.execute("SELECT 1 FROM documents WHERE body LIKE '%@%'").fetchone())

    def test_granada_codigo_siglas_y_seccion_alumni(self):
        html = '<h1>Asociaciones Estudiantiles Registradas</h1><article>'
        for name, data in [('Asociación de Estudiantes de Biociencias','Siglas: AEBI Código en el registro de asociaciones : 0002'),
                           ('Asociación Estudio Milno','Código en el registro de asociaciones: 0005'),
                           ('Asociación ALUMNI','Código en el registro de asociaciones: 0003'),
                           ('Asociación Antropología en Red (ASANRED)','Código en el registro de asociaciones: 0022'),
                           ('Asociación de Estudiantes Ramón y Cajal','Enlace Más Información')]:
            html += f'<div><h2 class="topmenu">📚. {name}</h2><ul><li>{data}</li></ul></div>'
        self.parse('ve.ugr.es', html+'</article>')
        self.assertEqual(self.names(), {'Asociación Estudio Milno','Asociación Antropología en Red (ASANRED)'})

    def test_malaga_dos_formatos_y_menu(self):
        self.parse('listado-asociaciones', """<h1>Listado Asociaciones estudiantiles</h1>
          <ul class="itemList"><li><h3><a href="/cms/base/redireccion_publica/base/basecontent/4824/">ASOCIACIÓN IAESTE-IDML</a></h3></li>
          <li><h3><a href="/cms/base/redireccion_publica/base/basecontent/4883/">ASOCIACIÓN ESN-ERASMUS STUDENT NETWORK MÁLAGA</a></h3></li>
          <li><span><strong><a href="/asociaciones-de-estudiantes/info/144784/asociacion-synthmind-lab/">ASOCIACIÓN SYNTHMIND LAB</a></strong></span></li>
          <li><a href="/">Subvenciones y ayudas</a></li></ul>
          <aside><ul class="itemList"><li><a href="/">ASOCIACIÓN MART</a></li></ul></aside>""")
        self.assertEqual(self.names(), {'ASOCIACIÓN ESN-ERASMUS STUDENT NETWORK MÁLAGA','ASOCIACIÓN SYNTHMIND LAB'})

    def test_upm_panel_centro_actividad_y_deporte(self):
        def panel(key, name, category, desc):
            return f"""<div role="tab"><li><a aria-controls="collapse{key}" href="#collapse{key}">{name}</a></li></div>
              <div role="tabpanel" id="collapse{key}"><p>Actividad: {category}</p>
              <p>Presentación: {desc}</p><p>Centro: ETS ARQUITECTURA</p></div>"""
        html = '<div id="central"><div class="panel"><h1>ETS ARQUITECTURA</h1><ol>'
        html += panel(1,'BECUADRO','Musica','Fomentar espacios de intercambio cultural y musical')
        html += panel(2,'CLUB DEPORTIVO DE LA ETS ARQUITECTURA','Club Deportivo','Actividades deportivas')
        html += panel(3,'ESTUDIANTIL DE TEATRO CAIN','Teatro','Representaciones teatrales')
        html += panel(4,'Ecominas','Ecologia','')
        html += '</ol></div><h1>ETS DE INGENIERIA Y DISEÑO INDUSTRIAL</h1></div>'
        self.parse('RelacionAsociaciones', html)
        self.assertEqual(self.names(), {'BECUADRO','ESTUDIANTIL DE TEATRO CAIN'})

    def test_campus_sin_web_no_hereda_leganes(self):
        def tab(key, campus, name):
            return f"""<li id="{key}" class="pestana"><a href="#{key}">{campus}</a>
              <div class="contenidoPestana"><div class="marcoLiso"><div class="desplegable">
              <div class="marcoParrafo"><h2>{name}</h2></div></div><p>Los fines de la asociación son:</p></div></div></li>"""
        html = '<h1>Nuestras asociaciones</h1><ul id="pestanas">'
        html += tab('getafe','Getafe','ACMEY') + tab('leganes','Leganés','PHOTOFOLKS')
        html += tab('otros','Contacta','RECONOCIMIENTO DE CRÉDITOS PARA ACTIVIDADES DE ASOCIACIONES')
        self.parse('Nuestras_asociaciones', html+'</ul>')
        self.assertEqual(self.names(), {'ACMEY','PHOTOFOLKS'})
        self.assertEqual(dict(self.c.execute("SELECT o.name,e.quote FROM organizations o JOIN evidence e ON e.organization_id=o.id WHERE e.field_path='scope'")),
                         {'ACMEY':'Getafe','PHOTOFOLKS':'Leganés'})

    def test_ucm_inactivas_titulo_partido_y_duplicado(self):
        html = """<h2>Asociaciones activas por centros</h2><h3>Facultad de Bellas Artes</h3>
          <h5><strong>Cinefilia</strong></h5><p><span class="fa-info"></span>Debates cinematográficos.</p>
          <ul><li>Instagram</li></ul><h5><strong>No figuran asociaciones activas</strong></h5>
          <p><strong>Fr</strong><strong>ente de Estudiantes- Filología</strong></p><ul><li>Correo electrónico</li></ul>
          <h5><strong>AECUCM (Asociación de Estudiantes Chinos)</strong></h5><ul><li>Instagram</li></ul>
          <h5><strong>AECUCM (Asociación de Estudiantes Chinos de la UCM)</strong></h5><ul><li>Web</li></ul>
          <h2>Asociaciones inactivas</h2><h3>Facultad de Derecho</h3>
          <h5><strong>La Arenga</strong></h5><ul><li>Instagram</li></ul>"""
        self.parse('asociaciones-de-estudiantes-ucm', html)
        self.assertEqual(self.names(), {'Cinefilia','AECUCM (Asociación de Estudiantes Chinos)'})

    def test_extremadura_sin_datos_de_contacto(self):
        self.parse('vrestudiantes.unex.es', """<article><h1>Asociaciones de Alumnos</h1>
          <div class="single_content"><ul><li><div>ACAEX: Asociación de Ciencias Ambientales – 000 000 000</div></li>
          <li>Al Campus – <a href="mailto:contacto@example.org">correo electrónico</a></li>
          <li>Reglamento del Registro de Asociaciones de la UEx</li></ul></div></article>""")
        self.assertEqual(self.names(), {'ACAEX: Asociación de Ciencias Ambientales','Al Campus'})
        self.assertFalse(self.c.execute("SELECT 1 FROM documents WHERE body LIKE '%000%'").fetchone())

    def test_upct_iniciativa_estudiantil_y_actividades_institucionales(self):
        html = """<h1>Asociaciones Universitarias</h1><h2>ASOCIACIONES TECNOLóGICAS</h2>"""
        for name, body in [('BioMed’s','BioMed’s UPCT es una asociación estudiantil'),
                           ('UPCT Makers','UPCT Makers es una comunidad formada por estudiantes'),
                           ('Vela Latina UPCT','El equipo está formado por estudiantes y personal universitario'),
                           ('Coral UPCT','El Coro de la UPCT es una asociación formada por miembros de la comunidad universitaria'),
                           ('Equipo de puentes UPCT','El Concurso Nacional de Puentes para alumnos de Grado')]:
            html += f"""<div class="ficha"><img alt="{name}" class="ficha-img"/>
                    <div class="ficha-titulo">{name}</div><p>{body}</p></div>"""
        self.parse('asociacionismo.php', html)
        self.assertEqual(self.names(), {'BioMed’s','UPCT Makers'})

    def test_valladolid_externas_y_logo_sin_enlace(self):
        html = """<h1>Delegaciones de Alumnos y Asociaciones</h1><table>
          <tr><td><img alt="AMUVa"/></td><td><img alt="AEIIVA"/></td><td><img alt="ASHRAE"/></td></tr>
          <tr><td>AMUVA</td><td>AEIIVA</td><td>ASHRAE (externa)</td></tr></table>"""
        self.parse('eii.uva.es', html)
        self.assertEqual(self.names(), {'AMUVA','AEIIVA'})

    def test_melilla_delegacion_sin_datos_de_representantes(self):
        html = """<h1>Delegaciones de Centro</h1>
          <div class="paragraph--type--pregunta"><button>FACULTAD DE CIENCIAS SOCIALES Y JURÍDICAS DE MELILLA</button>
          <div class="field--name-field-respuesta"><ul>
          <li><strong>INSTAGRAM</strong>: <a href="https://www.instagram.com/dge.facisoj_melilla/">@dge.facisoj_melilla</a></li>
          </ul></div></div>"""
        self.parse('dge.ugr.es', html)
        self.assertEqual(self.names(), {'Delegación de Estudiantes · FACULTAD DE CIENCIAS SOCIALES Y JURÍDICAS DE MELILLA'})
