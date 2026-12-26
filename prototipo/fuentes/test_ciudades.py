"""Cruce del censo SIIU y recortes de los directorios de la séptima ronda."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import ciudades
import db
import redes_estudiantiles as rs
import release
import student
from test_directorio import page


class Ciudades(TestCase):
    def setUp(self):
        self.c=db.connect(':memory:')
        self.addCleanup(self.c.close)
        student.setup(self.c)

    def group(self,name,university=None,city=None):
        return student.organization(self.c,('https://example.org/',name,None),name,
                                    'Asociación estudiantil',name,university,city)

    def test_municipios_del_censo_y_centros(self):
        universities=ciudades.universities()
        self.assertFalse(set(ciudades.centres())-{u['siiu'] for u in universities.values()})
        for u in universities.values():
            self.assertTrue(student.town(self.c,u['mainCity']),u['name'])
            self.assertFalse(u.get('singleCity') and u.get('otherCampuses'))
            for row in ciudades.centres().get(u['siiu'],[]):
                self.assertTrue(student.town(self.c,row['city']),row)
                self.assertEqual(ciudades.school(u,row.get('label',row['unit'])),row)

    def test_aproximacion_solo_publica_cede_ante_el_centro(self):
        name='A.C.M. CAPITULO DE ESTUDIANTES'
        uni='Universidad Politécnica de Madrid'
        ident=self.group(name,uni)
        for _ in range(2):
            student.setup(self.c)
            records=release.rows(self.c)['organizations']
            o=records[0]
            self.assertEqual((o['city'],o['cityBasis']),('Madrid','university'))
            self.assertIsNone(self.c.execute('SELECT municipality_id FROM organizations').fetchone()[0])
            self.assertFalse(self.c.execute("SELECT 1 FROM evidence WHERE field_path='city'").fetchone())
        with TemporaryDirectory() as tmp:
            release.directory(Path(tmp),'organizations',records,[])
            html=(Path(tmp)/'organizaciones'/ident/'index.html').read_text()
            self.assertIn('Ciudad de la universidad',html)
        scope='ETS DE INGENIEROS INFORMATICOS'
        student.proof(self.c,'organization',ident,('https://example.org/',scope,None),'scope',scope,scope)
        for _ in range(2):student.setup(self.c)
        o=release.rows(self.c)['organizations'][0]
        self.assertEqual((o['city'],o['cityBasis']),('Boadilla del Monte','evidence'))
        self.assertEqual(self.c.execute("SELECT count(*) FROM evidence WHERE field_path='city'").fetchone()[0],1)
        self.assertIn(ciudades.SIIU,[s['url'] for s in o['sources']])

    def test_sin_sede_y_sin_inferencia_desde_nombre_de_universidad(self):
        self.group('RITSI')
        self.group('IEEE · Universidad de Granada','Universidad de Granada')
        self.group('Asociación de estudiantes en Ferrol','Universidade da Coruña')
        self.group('Facultad de Veterinaria','Universidad de Las Palmas de Gran Canaria')
        self.group('Delegación de Estudiantes','Universidad desconocida')
        places={o['name']:(o['city'],o['cityBasis']) for o in release.rows(self.c)['organizations']}
        self.assertEqual(places['RITSI'],(None,None))
        self.assertEqual(places['Delegación de Estudiantes'],(None,None))
        self.assertEqual(places['IEEE · Universidad de Granada'],('Granada','university'))
        self.assertEqual(places['Asociación de estudiantes en Ferrol'],('Ferrol','evidence'))
        self.assertEqual(places['Facultad de Veterinaria'],('Arucas','evidence'))

    def test_enderezo_solo_en_ficha_coincidente_y_sin_domicilio_publicado(self):
        url='https://www.usc.gal/gl/servizos/area/bolsas-axudas/asociacion-investigadores-agromar'
        name='Asociación Investigadores AgroMar'
        ident=self.group(name,'Universidade de Santiago de Compostela')
        body=f'<h1>{name}</h1><template><usc-tabs-body-item><p><strong>Enderezo: </strong>Facultade de Veterinaria. 27002 Lugo</p></usc-tabs-body-item></template>'
        for html in (body.replace(name,'Otra'),body.replace('Enderezo:','Enderezo web:'),body):
            with patch.object(student,'document',return_value=page(url,html)):
                ciudades.declared(self.c,ident,name,url)
            self.assertEqual(release.rows(self.c)['organizations'][0]['city'],'Lugo' if html==body else 'Santiago de Compostela')
        self.assertFalse(self.c.execute("SELECT 1 FROM documents WHERE body LIKE '%27002%'").fetchone())

    def test_siglas_explicitas_en_ambos_ordenes_y_ambiguedad(self):
        uni='Universidade de Santiago de Compostela'
        label='Medicina Intercambios Galicia (ME.I.GA)'
        self.assertFalse(rs.same_section('ifmsa','ME.I.GA','ME.I.GALICIA',None,uni))
        self.assertFalse(rs.same_section('ifmsa','AIEME UAM','AIEME',None,uni))
        ident=self.group('ME.I.GA',uni)
        student.proof(self.c,'organization',ident,('https://ifmsaspain.org/','IFMSA',None),'network','ifmsa','IFMSA')
        self.assertEqual(self.group(label,uni),ident)
        self.assertNotEqual(self.group(label,'Universidade de Vigo'),ident)
        self.assertNotEqual(self.group(label+' Lugo',uni),ident)
        self.assertFalse(rs.same_section('eurobot','Garrins Metàl·lics','Garrins Juvenil',None,uni))
        self.assertTrue(rs.same_section('formula','MART','ASOCIACIÓN MART',None,'Universidad de Málaga'))
        self.assertTrue(rs.same_section('ifmsa','AVEM',"Associació Valenciana d'Estudiants de Medicina - AVEM / IMFSA",None,'Universitat de València'))

    def test_red_sin_universidad_exige_identidad_y_municipio_unicos(self):
        name='180 Degrees Consulting Valencia'
        uni='Universitat Politècnica de València'
        ident=self.group(name,uni,'València')
        self.assertEqual(rs.existing(self.c,'180dc',name,None,'València'),ident)
        self.assertIsNone(rs.existing(self.c,'180dc',name,None,'Madrid'))
        self.group(name,'Universitat de València','València')
        with self.assertRaises(ValueError):rs.existing(self.c,'180dc',name,None,'València')

    def test_somosaguas_y_doble_adscripcion(self):
        uni='Universidad Complutense de Madrid'
        url='https://example.org/'
        one=self.group('Complutense Finance Society',uni,'Madrid')
        two=self.group('Frente de estudiantes',uni)
        for _ in range(2):
            ciudades.faculties(self.c,one,url,uni,{'Facultad de Ciencias Económicas y Empresariales'})
            ciudades.faculties(self.c,two,url,uni,{'Facultad de Ciencias Políticas y Sociología',
                'Facultad de Educación - Centro de Formación del Profesorado'})
        a,b=release.rows(self.c)['organizations']
        self.assertEqual((a['city'],a['cityBasis']),('Pozuelo de Alarcón','evidence'))
        self.assertEqual((b['city'],b['cityBasis']),('Madrid','university'))
        self.assertIsNone(self.c.execute('SELECT municipality_id FROM organizations WHERE id=?',(two,)).fetchone()[0])

    def test_dominio_de_equipo_exacto_sin_guardar_el_correo(self):
        name='ASSOCIACIÓ UdG RACING TEAM'
        uni='Universitat de Girona'
        ident=self.group(name,uni)
        text='Formula Student <a href="mailto:info@udgracingdivision.cat">Contacto</a>'
        url='https://www.udg.edu/ca/viu/participacio/associacions'
        domain=rs.team_domain(page(url,text)[2])
        self.assertIsNone(rs.team_domain(page(url,text.replace('Formula Student','Formula 1'))[2]))
        rs.prove_domain(self.c,ident,url,domain)
        self.assertEqual(rs.existing(self.c,'formula','UdG Racing Division',uni,None),ident)
        with self.assertRaises(ValueError):rs.existing(self.c,'formula','UdG Racing',uni,None)
        self.assertFalse(self.c.execute("SELECT 1 FROM documents WHERE body LIKE '%@%'").fetchone())

    def test_direccion_del_bloque_sin_tomar_la_siguiente(self):
        uni='Universitat de Girona'
        url='https://www.udg.edu/ca/viu/participacio/associacions'
        src=next(s for s in student.load()['directories'] if s['url']==url)
        html="""<h2>Llistat d'associacions UdG</h2><div class="wysiwyg"><strong>Associació Agroecologia UdG</strong>
        <address>Carrer Maria Aurèlia Capmany, 65</address></div>
        <div class="wysiwyg"><strong>Associació Jovent Global Catalunya</strong>
        <p>Som una associació d’estudiants de la UdG.</p><address>Campus Montilivi 17003 Girona</address></div>"""
        student.directories(self.c,src,page(url,html))
        rows=release.rows(self.c)['organizations']
        self.assertEqual([o['cityBasis'] for o in rows],['university','evidence'])
        self.assertEqual(rows[1]['university']['name'],uni)
