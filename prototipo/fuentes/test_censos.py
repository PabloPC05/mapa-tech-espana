"""Recortes de las consultas públicas del 26-12-2026. Sin red ni contactos."""
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import censos
import ciudades
import db
import directorio
import descubrir
import release
import student
from test_directorio import page


class Censos(TestCase):
    def setUp(self):
        self.c=db.connect(':memory:')
        self.addCleanup(self.c.close)
        student.setup(self.c)
        self.sources={s['census']:s for s in student.load()['directories'] if 'census' in s}

    def parse(self,key,html):
        src=self.sources[key]
        student.directories(self.c,src,page(src['url'],src['scope']+html))

    def test_ie_dos_fichas_un_club_y_cambio_de_campus(self):
        src=next(s for s in student.load()['directories'] if s.get('registry')=='clubs')
        def read(titles):
            body='<h1>Groups</h1><a href="/">IE Student Clubs 4</a><form id="form_clubs"><ul class="list-group">'
            for name in titles+['IE Book Club Mix','IE Coding Club']:
                body+=f"""<li class="list-group-item"><div class="media-body">
                <h2 class="media-heading"><a href="/">{name}</a></h2>
                <p>IE Student Clubs - Professional</p><div>Event organized - x9</div></div></li>"""
            student.directories(self.c,src,page(src['url'],body+'</ul></form>'))
            return {r['name']:r for r in release.rows(self.c)['organizations']}
        before=read(['IE SDGs Club SC','IE SDGs Club'])
        self.assertEqual(before['IE SDGs Club']['city'],'Segovia')
        self.assertEqual(before['IE Coding Club']['cityBasis'],'university')
        for _ in range(2):
            rows=read(['IE SDGs Club MC','IE SDGs Club SC'])
            self.assertEqual(len(rows),3)
            for name in ('IE SDGs Club','IE Book Club'):
                self.assertEqual(rows[name]['cities'],['Madrid','Segovia'])
                self.assertIsNone(rows[name]['city'])
                self.assertIsNone(rows[name]['region'])
                self.assertIsNone(rows[name]['province'])
        with TemporaryDirectory() as tmp:
            release.directory(Path(tmp),'organizations',list(rows.values()),[])
            html=(Path(tmp)/'organizaciones'/rows['IE SDGs Club']['id']/'index.html').read_text()
            directory=(Path(tmp)/'organizaciones'/'index.html').read_text()
            self.assertIn('data-city="Madrid|Segovia"',directory)
            for city in ('Madrid','Segovia'):
                self.assertIn(f'<option>{city}</option>',directory)
            self.assertIn('Madrid, Segovia',html)
            self.assertNotIn('Ciudad de la universidad',html)
        after=read(['IE SDGs Club MC','IE SDGs Club'])
        self.assertEqual(after['IE SDGs Club']['id'],before['IE SDGs Club']['id'])
        self.assertEqual(after['IE SDGs Club']['city'],'Madrid')
        self.assertNotIn('cities',after['IE SDGs Club'])

    def test_ehu_columnas_multilinea_y_alumni(self):
        header=[(70,430,'ASOCIACIONES DE ESTUDIANTES'),(98,401,'Nº'),
                (154,401,'Nombre de asociación'),(524,401,'Domicilio Social')]
        rows=[(74,389,'EHU/048/2026'),(173,400,'Euskal Herriko'),(160,389,'Matematika Ikasleen'),
              (166,379,'Elkartea (EHULER)'),(508,384,'Barrio Sarriena, s/n, 48940'),(549,373,'Leioa'),
              (74,318,'EHU/049/2026 EHU Robotiks Ikasle Elkartea (EHU Robotiks)'),
              (534,297,'48013 Bilbao'),(670,318,'contacto@example.org')]
        end=[(71,454,'ASOCIACIONES DE ANTIGUO ESTUDIANTADO'),(65,380,'EHU/AAA/002/2013')]
        self.assertEqual(list(censos.ehu_rows([header+rows,end])),[
            ('EHU/048/2026','Euskal Herriko Matematika Ikasleen Elkartea (EHULER)','Leioa'),
            ('EHU/049/2026','EHU Robotiks Ikasle Elkartea (EHU Robotiks)','Bilbao')])
        with self.assertRaises(ValueError):list(censos.ehu_rows([header[:-1]+rows]))
        with self.assertRaises(ValueError):list(censos.ehu_rows([header+rows+rows]))

    def test_pdf_descubierto_en_indice_sin_aceptar_otro_host(self):
        html='<a href="/documents/d/graduak/2026-10-28_cast_fines">Registro de Asociaciones de la EHU ( pdf , 130,24 Kb )</a>'
        with patch.object(censos.estilos,'fetch',return_value=(b'HTML','https://www.ehu.eus/')) as fetch:
            with self.assertRaises(ValueError):self.parse('ehu',html.replace('/documents','https://otro.example/documents'))
            fetch.assert_not_called()
            with self.assertRaises(ValueError):self.parse('ehu',html)
            self.assertEqual(fetch.call_args.args[0],'https://www.ehu.eus/documents/d/graduak/2026-10-28_cast_fines')
            self.assertTrue(fetch.call_args.kwargs['volatile'])
            self.assertFalse(fetch.call_args.kwargs['allow']('https://otro.example/documents/d/registro'))

    def test_alicante_estado_curso_y_colectivo_estudiantil(self):
        html="""<table><tr><th>Núm. de Registro</th><th>Denominación de la asociación según sus estatutos</th>
        <th>Fecha de inscripción</th><th>Situación</th></tr>"""
        headings=''
        for n,name,state in [(34,'Comunidad de Estudiantes MultitecUA','Activa (2026)'),
                (53,'Estudiantes de Geografía y Jóvenes Geógrafos Alicante - EGEA','Activa (2026)'),
                (43,'TURIUA, Asociación de estudiantes de Turismo','Suspendida (24/02/2026)'),
                (39,'Artegalia','Activa (2026)'),(9,'Asociación del alumnado y alumni','Activa (2026)'),
                (51,'Asociación Juvenil Estudiantes por la Libertad Alicante','Activa (2025)')]:
            html+=f'<tr><td>{n}</td><td><a href="#asoc_num_{n}">{name}</a></td><td></td><td>{state}</td></tr>'
            headings+=f'<h2>{name}</h2><p>Información no facilitada.</p>'
        with patch.object(descubrir,'today',return_value=date(2026,12,26)):
            self.parse('ua',html+'</table>'+headings)
        self.assertEqual(len(release.rows(self.c)['organizations']),2)

    def test_elsa_antes_de_la_universidad_sin_equivalencia_por_ciudad(self):
        html="""<script>const locations=[{city:"Bilbao / Deusto",chapters:[{name:"ELSA Deusto"}]},
            {city:"Madrid",chapters:[{name:"ELSA IE University"}]},
            {city:"Alicante",chapters:[{name:"ELSA Alicante"}]}];const popupEl=document.getElementById('elsaPopup');</script>"""
        self.parse('elsa',html)
        ident=student.organization(self.c,('https://ieconnects.ie.edu/','ELSA IE',None),
                                  'ELSA IE','Club estudiantil','ELSA IE','IE University')
        self.parse('elsa',html)
        groups=release.rows(self.c)['organizations']
        self.assertEqual(len(groups),2)
        self.assertEqual({g['city'] for g in groups},{'Bilbao','Madrid'})
        self.assertEqual(next(g['name'] for g in groups if g['id']==ident),'ELSA IE University')

    def test_consejos_con_nombre_compartido_y_total(self):
        html='<h2>Miembros asociados (2)</h2>'
        for u,code in [('Universidad de Almería','CEUAL'),('Universidad de La Rioja','CEUR')]:
            html+=f'<div popover id="miembro-{code}"><p>{u}</p><h2>Consejo de Estudiantes</h2><dl><dt>Siglas</dt><dd>{code}</dd></dl></div>'
        with self.assertRaises(ValueError):self.parse('creup',html.replace('(2)','(40)'))
        for _ in range(2):self.parse('creup',html)
        self.assertEqual({o['university']['name'] for o in release.rows(self.c)['organizations']},
                         {'Universidad de Almería','Universidad de La Rioja'})

    def test_ficha_de_malaga_sin_pie_ni_direccion_personal(self):
        url='https://www.uma.es/asociaciones-de-estudiantes/info/158135/asociacion-itera/'
        name='ASOCIACIÓN ITERA'
        ident=student.organization(self.c,(url,name,None),name,'Asociación estudiantil',name,'Universidad de Málaga')
        body=f'<h1>{name}</h1><p>Dirección: BULEVAR 29010 MÁLAGA</p><footer><p>Dirección: 29071 Málaga</p></footer>'
        for html in (body.replace('ITERA','MART'),body.replace('29010 MÁLAGA',''),body):
            with patch.object(student,'document',return_value=page(url,html)):
                ciudades.detail(self.c,ident,name,url,'uma')
            self.assertEqual(release.rows(self.c)['organizations'][0]['cityBasis'],'evidence' if html==body else 'university')
        self.assertFalse(self.c.execute("SELECT 1 FROM documents WHERE body LIKE '%BULEVAR%'").fetchone())

    def test_uv_varios_municipios_no_bastan(self):
        name='Improvisional, grupo de teatro'
        url='https://www.uv.es/uvweb/'
        ident=student.organization(self.c,(url,name,None),name,'Asociación estudiantil',name,'Universitat de València')
        for campus in ('Todos los campus','Burjassot-Paterna','Blasco Ibáñez'):
            html=f"""<div id="menu-cuatro-nivel"><h2 class="titulo-alternatiu">{name}</h2></div>
            <div class="info-convocatoria-inves"><span>Campus de la UV con presencia de la organización</span>
            <span class="info2-convocatoria-inves">{campus}</span></div>"""
            with patch.object(student,'document',return_value=page(url,html)):
                ciudades.detail(self.c,ident,name,url,'uv')
            self.assertEqual(release.rows(self.c)['organizations'][0]['cityBasis'],
                             'evidence' if campus=='Blasco Ibáñez' else 'university')

    def test_traslado_exige_titulo_dominio_y_nombre(self):
        old='https://aess-estudiants.vercel.app/'
        final='https://www.aessestudiants.org/'
        name='AESS Estudiants'
        soup=page(final,'<title>AESS Estudiants</title><h1>AESS Estudiants</h1>')[2]
        self.assertTrue(directorio.moved_site(old,final,name,soup))
        self.assertFalse(directorio.moved_site(old,'https://expireddomains.com/',name,soup))
        self.assertFalse(directorio.moved_site(old,final,'Otra asociación',soup))
        self.assertFalse(directorio.moved_site('https://rqtr.blogspot.com.es/','https://otro.blogspot.com/',name,soup))

    def test_formula_no_confundir_pais_campus_y_universidad(self):
        src=next(s for s in student.load()['directories'] if s.get('electric'))
        html="""<h1>All Formula Student Electric Teams</h1><table class="overview">
        <tr><th><a name="c-Spain"></a> Spain</th><th>2 Teams</th></tr>
        <tr><td>Arrasate</td><td>Mondragon Unibertsitatea</td>
        <td><a href="/teams/fse/details/tid/1114">eMUF</a></td><td></td></tr>
        <tr><td>Oviedo</td><td>Universidad de Oviedo</td>
        <td><a href="/teams/fse/details/tid/342">Equipo</a></td><td></td></tr>
        <tr><th>Sweden</th></tr></table>"""
        with self.assertRaises(ValueError):
            student.directories(self.c,src,page(src['url'],html.replace('2 Teams','26 Teams')))
        for _ in range(2):student.directories(self.c,src,page(src['url'],html))
        rows=release.rows(self.c)['organizations']
        self.assertEqual(len(rows),2)
        self.assertTrue(all(o['activityStatus']!='confirmed' for o in rows))
        self.assertEqual(next(o for o in rows if o['name']=='eMUF')['city'],'Arrasate')
        self.assertEqual(next(o for o in rows if o['name']=='Equipo')['cityBasis'],'university')
