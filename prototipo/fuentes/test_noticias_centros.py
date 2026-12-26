"""Recortes de directorios, índices y convocatorias descargados el 24-12-2026."""
from datetime import date
from unittest import TestCase
from unittest.mock import patch

from bs4 import BeautifulSoup
import db
import descubrir
import noticias as n


def html(raw):
    return BeautifulSoup(raw,'html.parser')


class Centros(TestCase):
    def setUp(self):
        self.c = db.connect(':memory:')
        self.addCleanup(self.c.close)
        n.setup(self.c)
        clock = patch.object(descubrir,'today',return_value=date(2026,1,1))
        clock.start()
        self.addCleanup(clock.stop)

    def visit(self,url,fragment):
        row = dict(self.c.execute('SELECT * FROM news_pages WHERE url=?',(url,)).fetchone())
        n.index(self.c,row,url,html(fragment),[])

    def test_ficha_intermedia_y_dominio_alternativo_del_censo(self):
        root = 'https://www.uvigo.gal/'
        directory = root+'estudar/organizacion-academica/centros'
        school = directory+'/escola-enxenaria-industrial'
        n.enqueue(self.c,root,'home')
        self.visit(root,'<a href="/estudar/organizacion-academica/centros">Centros</a>')
        self.visit(directory,'<a href="'+school+'">Escola de Enxeñaría Industrial</a>')
        self.visit(school,'<a class="text-black" href="https://eei.uvigo.es/gl/">Ir a web do centro</a>'
                           '<a href="https://uvigo.es.example.org/">Ir a web do centro</a>')
        self.visit('https://eei.uvigo.es/gl/','<a href="https://eei.uvigo.es/es/">Español</a>')
        self.visit('https://eei.uvigo.es/es/','<a href="/es/escuela/comunicacion/agenda/">Agenda</a>')
        self.assertEqual(self.c.execute('SELECT count(*) FROM news_pages').fetchone()[0],6)
        self.assertEqual(self.c.execute("SELECT parent FROM news_pages WHERE kind='agenda'").fetchone()[0],
                         'https://eei.uvigo.es/es/')

    def test_redescubre_sin_cortar_por_posicion_ni_mezclar_estudios(self):
        base = 'https://www.upv.es/organizacion/escuelas-facultades/index-es.html'
        n.enqueue(self.c,base,'home',title='directory')
        schools = [('ETSIADI','Escuela Técnica Superior de Ingeniería Aeroespacial y Diseño Industrial'),
                   ('ETSINF','Escuela Técnica Superior de Ingeniería Informática'),
                   ('ETSII','Escuela Técnica Superior de Ingeniería Industrial'),
                   ('ETSIT','Escuela Técnica Superior de Ingeniería de Telecomunicación'),
                   ('EPSG','Escuela Politécnica Superior de Gandia'),
                   ('ADE','Facultad de Administración y Dirección de Empresas')]
        page = ''.join(f'<a href="/entidades/{slug}/index-es.html">{name}</a>' for slug,name in schools)
        self.visit(base,page)
        self.visit(base,page+'<a href="/grados/ingenieria">Ingeniería</a>'
                              '<a href="https://www.upv.es/entidades/EPSA/index-es.html">Escuela Politécnica Superior de Alcoy</a>')
        self.assertEqual(self.c.execute("SELECT count(*) FROM news_pages WHERE title='school'").fetchone()[0],7)
        self.assertFalse(self.c.execute("SELECT * FROM news_pages WHERE url LIKE '%/grados/%'").fetchall())

    def test_centro_granada_y_unidad_emprendedora(self):
        url = 'https://www.ugr.es/'
        self.assertIn(('structure',url+'universidad/organizacion/saludo-rector'),
                      n.branches(url,html('<a href="/universidad/organizacion/saludo-rector">Organización</a>')))
        self.assertIn(('site','https://fccee.ugr.es/'),n.branches(url,html(
            '<a href="http://fccee.ugr.es/"><div class="field-content icon-web">http://fccee.ugr.es/</div></a>'),'school'))
        self.assertIn('https://www.ucm.es/compluemprende',n.centres('https://www.ucm.es/',html(
            '<a href="/compluemprende">Compluemprende</a>')))
        self.assertIn('https://matematicas.ucm.es/',n.centres('https://www.ucm.es/',html(
            '<a href="https://matematicas.ucm.es/">Facultad de Ciencias Matemáticas</a>')))

    def test_wordpress_y_paginacion_acotada(self):
        root = 'https://www.upv.es/entidades/ade/'
        locs = [root+'wp-sitemap-posts-'+kind+'-1.xml' for kind in ('post','page','lana_download','consulta','tarjeta')]
        xml = '<sitemapindex>'+''.join('<sitemap><loc>'+u+'</loc></sitemap>' for u in locs)+'</sitemapindex>'
        self.assertEqual([u for _,u,_,_ in n.entries('map',root,xml)],[locs[0]])
        url = 'https://www.etsii.us.es/index.php/eventos-pasados'
        n.enqueue(self.c,url,'archive',depth=7)
        self.visit(url,'<a href="?page=8">Siguiente</a><a href="/otra?page=2">Siguiente</a>')
        self.visit(url+'?page=8','<a href="?page=9">Siguiente</a>')
        self.assertEqual(self.c.execute('SELECT count(*) FROM news_pages').fetchone()[0],2)

    def test_enlace_vacio_toma_solo_el_titular_de_su_tarjeta(self):
        page = '<article><h3>UNIE Universidad ofrece un taller en la XXVI Semana de la Ciencia y la Innovación</h3>' \
               '<a href="/noticias/unie-universidad-ofrece-un-taller"></a></article>'
        rows = list(n.entries('html','https://www.universidadunie.com/noticias',html(page)))
        self.assertTrue(rows[0][2].startswith('UNIE Universidad'))
        self.assertFalse(list(n.entries('html','https://www.universidadunie.com/noticias',
                                        html(page.replace('<h3>','<h3>Otra ficha</h3><h3>')))))

    def test_fecha_y_hora_no_son_el_plazo(self):
        stamp = 'Martes, 06 de Octubre de 2026 13:00 - 14:30'
        self.assertEqual(n.schedule('Taller '+stamp,None,None)[0],'2026-10-06')
        for prefix in ('Plazo de inscripción: ','Publicado: ','Registro: ','Hasta el '):
            self.assertIsNone(n.schedule(prefix+stamp,None,None))
        self.assertIsNone(n.schedule('Taller '+stamp.replace('Martes','Viernes'),None,None))
        self.assertIsNone(n.schedule('Taller '+stamp+'. Se celebrará el 12 de octubre de 2026.',None,None))

    def test_sede_explicita_y_publico_sin_atribuir_ciudad(self):
        text = 'Dónde Escuela Politécnica Superior (Río Vena) de la Universidad de Burgos . Cuándo 13 de febrero de 2027 .'
        place = n.local_venue('https://oicyl.es',text,[])
        self.assertIsNone(place[0])
        self.assertEqual(place[1]['country'][0],'ES')
        self.assertFalse(n.local_venue('https://oicyl.es',text+' Evento virtual.',[]))
        self.assertFalse(n.local_venue('https://oicyl.es','Universidad de Burgos',[]))
        public = 'estudiantes, docentes, profesionales y apasionados de los videojuegos se darán cita'
        self.assertIn(public,n.participants(public)['eligibility'][1])
        self.assertFalse(n.participants('Los antiguos '+public))

    def test_entradilla_con_fecha_corrobora_meta(self):
        page = '<meta name="date" content="22/10/2026"><p>Alicante, 22 de octubre de 2026. El Parque Científico de Alicante</p>'
        self.assertEqual(n.published(html(page)),'2026-10-22')
        self.assertFalse(n.published(html(page.replace('22/10','21/10'))))
        self.assertFalse(n.published(html(page.split('<p>')[0])))

    def test_directorio_con_imagenes_y_tablon_independiente(self):
        base = 'https://www.ull.es/la-universidad/facultades-escuelas/'
        school = 'https://www.ull.es/centros/escuela-politecnica-superior-de-ingenieria'
        n.enqueue(self.c,base,'home',title='directory')
        self.visit(base,'<a href="'+school+'"><img alt=""></a>'
                        '<a href="/grados/ingenieria"><img alt=""></a>')
        self.visit(school,'<a href="/portal/noticias">Noticias</a><a href="/avisos">Avisos</a>')
        channels = {r[0] for r in self.c.execute("SELECT url FROM news_pages WHERE kind='html'")}
        self.assertEqual(channels,{'https://www.ull.es/portal/noticias','https://www.ull.es/avisos'})

    def test_censo_completo_sin_semillas_de_detalle(self):
        import student
        seeds = student.load()['noticias']
        domains = {n.domain(r['url']) for r in seeds if r['kind']=='uni'}
        self.assertEqual({n.campuses()[d] for d in domains},set(n.campuses().values()))
        self.assertFalse(any('article' in r.get('channels',{}) for r in seeds))
