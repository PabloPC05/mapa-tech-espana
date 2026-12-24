"""Recortes de las páginas de las semillas, consultadas el 24-12-2026."""
from unittest import TestCase
from unittest.mock import patch

import db
import student
from test_directorio import page


class Escuelas(TestCase):
    def setUp(self):
        self.c=db.connect(':memory:')
        self.addCleanup(self.c.close)
        student.setup(self.c)
        self.sources=[s for s in student.load()['directories'] if s.get('campusIndex')]
        self.pages={}
        mock=patch.object(student,'document',side_effect=self.pages.__getitem__)
        self.fetch=mock.start()
        self.addCleanup(mock.stop)

    def parse(self,index,html):
        src=next(s for s in self.sources if index in (s.get('label'),s['campusIndex']))
        student.directories(self.c,src,page(src['url'],html))

    def names(self):
        return {r[0] for r in self.c.execute("SELECT name FROM organizations WHERE status='active'")}

    def links(self):
        return {r[0] for r in self.c.execute('SELECT url FROM organization_channels WHERE verified_at IS NOT NULL')}

    def test_ucm_web_repetida_entre_dos_grupos_y_titulo_de_actividad(self):
        self.parse('complutense','''<main><h2>Asociaciones activas por centros</h2><h3>Facultad de Informática</h3>
            <h5><strong>LibreLab UCM</strong></h5><p><span class="fa fa-info"></span>Orientada al software libre</p>
            <ul><li><a href="https://www.instagram.com/librelabucm/?hl=es">Instagram</a></li>
            <li><a href="http://www.librelabucm.org">Web</a></li></ul>
            <h5><strong>Asociación de Programación Competitiva de la UCM</strong></h5>
            <h5><span class="fa fa-info"></span>Participación y preparación en competiciones de programación.</h5>
            <ul><li><a href="http://www.librelabucm.org">Web</a></li></ul></main>''')
        self.assertEqual(self.names(),{'LibreLab UCM','Asociación de Programación Competitiva de la UCM'})
        self.assertEqual(self.links(),{'https://www.instagram.com/librelabucm/?hl=es'})
        self.fetch.assert_not_called()

    def test_eps_correo_funcional_no_es_canal_y_gdg_ya_tiene_indice(self):
        self.parse('eps','''<h2>Asociaciones de la EPS</h2><div class="contributed left"><ul>
            <li><p>Seguridad informática (SEIF): <a href="mailto:seif.asociacion.eps@uam.es">seif.asociacion.eps@uam.es</a></p></li>
            <li><p>Google Developer Group on Campus UAM (GDG UAM): <a href="mailto:gdg.asociacion@uam.es">gdg.asociacion@uam.es</a></p></li>
            </ul></div>''')
        self.assertEqual(self.names(),{'Seguridad informática (SEIF)'})
        self.assertFalse(self.links())

    def test_sevilla_solo_web_local_y_ficha_cotejada(self):
        url='https://etsi.us.es/estudiantes/asociaciones/estiem'
        site='https://estiemlgseville.org/'
        self.pages[url]=page(url,'''<main><h1>ESTIEM</h1>
            <p>¿Te gustaría aprovechar tu etapa en la ETSI para conocer a estudiantes de otros países</p>
            <p>Web Local: <a href="https://estiemlgseville.org/">https://estiemlgseville.org/</a></p>
            <p>Web Internacional: <a href="https://estiem.org/">https://estiem.org/</a></p></main>''')
        self.pages[site]=page(site,'<title>ESTIEM LG Sevilla</title><a href="/eventos">Eventos</a>')
        index='''<main><h1>Asociaciones</h1><div class="bloque-degradado-negro-contenido">
            <div class="field-name-field-titulo"><div class="field__item">ESTIEM</div></div>
            <div class="field-name-field-enlace"><a href="/estudiantes/asociaciones/estiem">/estudiantes/asociaciones/estiem</a></div>
            </div></main>'''
        for _ in range(2):self.parse('sevilla',index)
        self.assertEqual(self.names(),{'ESTIEM'})
        self.assertEqual(self.links(),{site,site+'eventos'})
        self.assertEqual(self.c.execute("SELECT source_url FROM evidence WHERE field_path='channel' AND source_url=?",(url,)).fetchone()[0],url)
        self.pages[url]=page(url,'<main><h1>ESIBot</h1></main>')
        with self.assertRaises(ValueError):self.parse('sevilla',index)

    def test_alcala_repite_la_ficha_y_el_pie_es_del_consejo(self):
        url='https://consejoestudiantes.uah.es/quienes-somos/delegacion/Delegacion-de-Informatica/'
        self.pages[url]=page(url,'''<main><h2>Delegación de Informática</h2><h5>Redes sociales</h5>
            <ul class="list-inline"><li><a href="https://www.instagram.com/deiuah"> </a></li></ul>
            <h2>RRSS #CEUAH</h2></main>''')
        card='''<article><a href="/quienes-somos/delegacion/Delegacion-de-Informatica/">
            <h3>Delegación de Informática</h3></a></article>'''
        self.parse('alcala','<main><h2>Delegaciones</h2><div class="listadodelegaciones"><ul class="main-ul">'+card*2+'</ul></div></main>')
        self.fetch.assert_called_once_with(url)
        self.assertEqual(self.links(),{'https://www.instagram.com/deiuah'})

    def test_delegaciones_no_atribuyen_redes_de_la_escuela(self):
        site='https://defc.ugr.es'
        self.pages[site]=page(site,'<h1>Delegación de Estudiantes de la Facultad de Ciencias</h1>')
        self.parse('granada','''<h1>Delegaciones de Centro</h1>
            <div class="paragraph--type--pregunta"><button>FACULTAD DE CIENCIAS</button>
            <div class="field--name-field-respuesta"><ul>
            <li><strong>WEB</strong>: <a href="http://defc.ugr.es">defc.ugr.es</a></li>
            <li><strong>INSTAGRAM</strong>: <a href="https://www.instagram.com/defcugr/?hl=es">@defcUGR</a></li>
            </ul></div></div>''')
        self.assertEqual(self.links(),{site,'https://www.instagram.com/defcugr/?hl=es'})
        self.parse('palmas','''<h1>Delegaciones de Estudiantes</h1><h2>ESCUELA DE INGENIERÍA INFORMÁTICA (EII)</h2>
            <div id="elementor-tab-title-1663">REDES SOCIALES</div>
            <div aria-labelledby="elementor-tab-title-1663" role="tabpanel" hidden="hidden">
            <p><a href="https://www.instagram.com/delegacion.eii?igsh=MjJibXc5ZndvcXZp">@delegacion.eii</a></p></div>''')
        self.assertIn('Delegación de Estudiantes · ESCUELA DE INGENIERÍA INFORMÁTICA (EII)',self.names())
        self.parse('laguna','''<h2>Organización estudiantil</h2><div class="stk-block-content">
            <h3>Delegación de Estudiantes de Ingeniería Informática</h3>
            <a href="mailto:delinfor@ull.edu.es">delinfor@ull.es</a></div>''')
        self.assertIn('Delegación de Estudiantes de Ingeniería Informática',self.names())
        self.assertEqual(len(self.links()),3)

    def test_olavide_solo_activas_y_sin_seguir_redireccion_de_seguridad(self):
        html='''<h2>Asociaciones en la UPO</h2><div class="textoBloqueContenido">
            <p><strong>ASOCIACIONES UNIVERSITARIAS INSCRITAS EN EL REGISTRO DE ASOCIACIONES DE LA UPO - ACTIVAS</strong></p>
            <p><strong>Asociación de Software Libre de la UPO</strong></p>
            <p>Instagram: <a href="https://instagram.com/esoliupo">https://instagram.com/esoliupo</a></p>
            <p><strong>Asociación Juvenil Inteligencia Artificial - IAUPO<br/></strong></p>
            <p>Instagram: <a href="https://urldefense.com/v3/">https://instagram.com/iaupo</a></p></div>'''
        self.parse('olavide',html)
        self.assertEqual(len(self.names()),2)
        self.assertEqual(self.links(),{'https://instagram.com/esoliupo'})
        with self.assertRaises(ValueError):self.parse('olavide',html.replace(' - ACTIVAS',''))

    def test_cartagena_conserva_logos_y_separa_equipos_del_pie_institucional(self):
        site='https://www.upct.es/navysails/'
        self.pages[site]=page(site,'''<title>Navy Sails. Universidad Politécnica de Cartagena</title>
            <footer><a href="https://www.instagram.com/upctoficial/">Instagram</a></footer>''')
        html='''<h1>Asociaciones Universitarias</h1><h2>ASOCIACIONES TECNOLóGICAS</h2>
            <div class="ficha"><div class="ficha-img-contenedor"><img alt="UPCT IA" class="ficha-img"/></div>
            <div class="ficha-body"><div class="ficha-titulo">UPCT IA</div>
            <p>UPCT IA es una asociación estudiantil</p><p><a href="https://nexusupct.com/">https://nexusupct.com/</a></p></div></div>
            <div class="ficha"><div class="ficha-img-contenedor"><img alt="UPCT Drone Team" class="ficha-img"/></div>
            <div class="ficha-body"><div class="ficha-titulo">UPCT Drone Team</div>
            <p><a href="https://www.etsii.upct.es/drones.htm">www.etsii.upct.es/drones.htm</a></p></div></div>
            <h2>EQUIPOS UPCT</h2>
            <div class="ficha"><img alt="NavySails UPCT Sailing Team" class="ficha-img"/>
            <div class="ficha-titulo">NavySails UPCT Sailing Team</div>
            <p>Os presentamos al equipo de competición</p>
            <p><a href="https://www.upct.es/navysails/">https://www.upct.es/navysails/</a></p></div>'''
        for _ in range(2):self.parse('cartagena',html)
        self.assertEqual(self.names(),{'NavySails UPCT Sailing Team','UPCT IA','UPCT Drone Team'})
        self.assertEqual(self.links(),{site})

    def test_malaga_y_cadiz_sin_tuna_ni_asociacion_anterior(self):
        self.parse('malaga','''<h2>Consejo y Asociaciones de Estudiantes</h2>
            <div class="card-contacto-interna"><h4>IAESTE Málaga</h4>
            <a href="https://www.instagram.com/iaestemalaga/">@iaestemalaga</a></div>
            <div class="card-contacto-interna"><h4>Tuna de Ing. Industriales</h4>
            <a href="https://www.instagram.com/tunaperitosmlg/">@tunaperitosmlg</a></div>''')
        self.parse('cadiz','''<h2>Asociaciones</h2><div id="accordion">
            <div class="panel"><h3 class="panel-title">RobotUCA – Asociación de Robótica</h3>
            <div class="row"><a href="https://www.instagram.com/robotuca/"><img/></a></div></div>
            <div class="panel"><h3 class="panel-title">LEEM Cádiz – Laboratorio para la Experimentación en Espacio y Microgravedad</h3>
            <div class="row"><a href="https://www.instagram.com/leem.cadiz/"><img/></a></div></div></div>''')
        self.assertEqual(self.names(),{'RobotUCA – Asociación de Robótica','IAESTE Málaga'})
        self.assertEqual(len(self.links()),2)

    def test_fichas_de_escuela_con_web(self):
        self.parse('teleco','''<h1>Otras asociaciones de estudiantes</h1>
            <h2>Rama de Estudiantes del IEEE</h2><h2>Radioclub</h2>
            <p>&gt; <a href="http://www.radioclub.teleco.uma.es">Acceso a la web</a></p>''')
        self.parse('navales','''<h2>No todo es estudiar</h2><div class="flex-container_asociacionesAlumnos">
            <div class="flex-item"><h3>CLUB DE INFORMÁTICA</h3>
            <div class="enlace"><a href="https://clubinformatica.etsin.upm.es/">Más información</a></div></div></div>''')
        self.assertEqual(self.names(),{'Radioclub','CLUB DE INFORMÁTICA · ETSIN'})
        self.assertFalse(self.links())  # Ninguna de las dos portadas ha respondido.
        self.assertEqual(self.fetch.call_count,2)

    def test_privadas_seccion_y_perfiles(self):
        self.parse('sociedades','''<main></main><h1>Sociedades y Clubes</h1>
            <section><h2>Innovación, empresa y tecnología</h2>
            <a href="/vida-universitaria-sociedades-de-alumnos/makers-ufv/"><p>Makers UFV</p></a></section>
            <section><h2>Arte, cultura y comunicación</h2>
            <a href="/vida-universitaria-sociedades-de-alumnos/estudios-asiaticos/"><p>Estudios Asiáticos</p></a></section>''')
        self.parse('steam','''<div class="vertical-tabs"><h2>Clubes y asociaciones</h2>
            <div class="tab-pane-vertical" role="tabpanel"><div class="mobile_tab_pane_collaps">C_INT</div>
            <p>El club de Informática y Nuevas Tecnologías (C_INT) esta formado por estudiantes</p>
            <a class="asessor__rrss-link" href="https://www.instagram.com/c_int.uem/"></a></div></div>''')
        self.parse('uax','''<h2>Conoce todos los detalles de nuestros clubes y asociaciones</h2>
            <h3>DESARROLLO PROFESIONAL</h3><p><strong>Ciberseguridad</strong><br/>Club formativo
            <a href="mailto:clubcibermakers@myuax.com">Contacto</a></p>
            <p>Anímate a formar parte de las experiencias y actividades de los clubes de estudiantes UAX.</p>''')
        self.assertEqual(self.names(),{'Makers UFV','C_INT','Ciberseguridad'})
        self.assertEqual(self.links(),{'https://www.instagram.com/c_int.uem/'})

    def test_ficha_individual_exige_enlace_y_comprueba_destino(self):
        site='https://achouex.es/'
        html='''<h1>Asociaciones de Alumnos</h1>
            <ul><li><a href="https://achouex.es/">Asociación Acho UEx</a></li></ul>'''
        self.pages[site]=page(site,'<title>ACHOUEX</title>')
        with self.assertRaises(ValueError):self.parse('Asociación Acho UEx',html.replace('Acho',''))
        self.parse('Asociación Acho UEx',html)
        self.assertEqual(self.links(),{site})
        self.parse('Delegación de Alumnos de Informática','''<h1>Clubes de estudiantes</h1>
            <p class="wp-block-paragraph"><strong><a href="https://esi.uclm.es/index.php/personal/representantes-estudiantes/">Delegación de Alumnos de Informática</a></strong> (<strong>DAI</strong>)</p>''')
        self.assertEqual(len(self.names()),2)
        self.assertEqual(self.links(),{site})

    def test_sigla_ya_presente_no_crea_otra_asociacion(self):
        src=next(s for s in self.sources if s['campusIndex']=='eps')
        student.organization(self.c,page(src['url'],'<p>SEIF</p>'),'SEIF',src['kind'],'SEIF',src['university'])
        self.parse('eps','''<h2>Asociaciones de la EPS</h2><div class="contributed left"><ul>
            <li><p>Seguridad informática (SEIF): <a href="mailto:seif.asociacion.eps@uam.es">seif.asociacion.eps@uam.es</a></p></li>
            <li><p>Club robótica-mecatrónica: <a href="mailto:crm.asociacion@uam.es">crm.asociacion@uam.es</a></p></li>
            </ul></div>''')
        self.assertEqual(self.names(),{'SEIF','Club robótica-mecatrónica'})

    def test_web_en_campus_no_atribuye_el_instagram_de_la_escuela(self):
        site='https://etsag.ugr.es/estudiantes/delegacion'
        self.pages[site]=page(site,'''<main><h1>Delegación de Estudiantes</h1></main>
            <footer><a href="https://www.instagram.com/etsagranada">Instagram</a></footer>''')
        self.parse('granada','''<h1>Delegaciones de Centro</h1><div class="paragraph--type--pregunta">
            <button>E.T.S. DE ARQUITECTURA</button><div class="field--name-field-respuesta"><ul>
            <li><strong>WEB</strong>: <a href="https://etsag.ugr.es/estudiantes/delegacion">etsag.ugr.es</a></li>
            <li><strong>INSTAGRAM</strong>: <a href="https://instagram.com/deag.etsag?igshid=izaooyxq9w7d">@deag.etsag</a></li>
            </ul></div></div>''')
        self.assertEqual(self.links(),{site,'https://instagram.com/deag.etsag?igshid=izaooyxq9w7d'})
