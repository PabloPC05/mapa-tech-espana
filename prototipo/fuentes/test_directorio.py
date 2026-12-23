"""P3. Muestras reducidas de índices, fichas y canales. Sin tráfico externo."""
from pathlib import Path
from subprocess import CalledProcessError, TimeoutExpired
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from bs4 import BeautifulSoup
import db, directorio, estilos, student


def page(url,html):
    soup=BeautifulSoup(html,'html.parser')
    return url,student.plain(soup),soup


class Directorio(TestCase):
    url='https://uni.example/asociaciones/'
    src=dict(adapter='directory',url=url,university='Universidad de Ejemplo',
             kind='Asociación estudiantil',scope='Colectivos de estudiantes',city='Madrid')

    def setUp(self):
        self.c=db.connect(':memory:')
        self.addCleanup(self.c.close)
        student.setup(self.c)
        self.pages={}
        mock=patch.object(student,'document',side_effect=self.pages.__getitem__)
        self.fetch=mock.start()
        self.addCleanup(mock.stop)

    def parse(self,html,src=None):
        student.directories(self.c,src or self.src,page(self.url,html))

    def channels(self):
        return {r['url']:(r['kind'],r['source_url']) for r in self.c.execute('SELECT * FROM organization_channels')}

    def names(self):
        return {r[0] for r in self.c.execute('SELECT name FROM organizations')}

    def test_tarjetas_ficha_web_canales_y_evidencia(self):
        detail='https://uni.example/colectivos/robot'
        site='https://robot.example/'
        self.pages[detail]=page(detail,'''<main><h1>Robot Club</h1>
            <p>En colaboración con <a href="https://tercero.example/">tercero.example</a>.</p>
            <p><a href="https://robot.example/">Página web</a></p>
            <p>Colabora <a href="https://otros.example/">Fundación X</a></p>
            <aside><a href="https://ruido.example/">Web</a></aside></main>
            <footer><a href="https://instagram.com/universidad">Instagram</a></footer>''')
        self.pages[site]=page(site,'''<title>Robot Club</title>
            <link rel="alternate" type="text/calendar" href="/club.ics">
            <nav><a href="/agenda">Agenda</a></nav>
            <p><a href="https://www.meetup.com/robot-club/">Meetup</a></p>
            <p><a href="https://lu.ma/robotclub">Calendario</a></p>
            <p><a href="https://www.eventbrite.es/o/robot-club-123">Eventbrite</a></p>
            <footer><a href="https://github.com/robotclub">GitHub</a>
            <a href="https://instagram.com/robotclub/">Instagram</a></footer>
            <a href="https://github.com/robotclub/proyecto">Código</a>
            <a href="https://instagram.com/p/robotclub">Instagram</a>
            <a href="https://instagram.com/ana">Presidente</a>
            <a href="https://linkedin.com/in/ana">Web</a>
            <a href="https://www.meetup.com/share">Compartir</a>
            <section class="sponsors"><a href="/otro">Actividades</a></section>
            <a href="https://otro.example/eventos">Eventos</a>
            <a href="/services/">Eventos</a><a href="/contact/">Talleres</a>
            <a href="https://github.com/robot-ana">Ana</a>''')
        html='''<main><h1>Colectivos de estudiantes</h1>
            <nav><ul><li><a href="/a">Ayuda</a></li><li><a href="/b">Inicio</a></li></ul></nav>
            <div class="grid">
            <div><h3>Robot Club</h3><a href="/colectivos/robot">Conoce más</a></div>
            <div><h3>Club Solar</h3><a href="https://instagram.com/clubsolar/">Instagram</a></div>
            <div><h3>Departamento de Ingeniería</h3><a href="/depto">Web</a></div>
            <div><h3>Servicio de deportes</h3><a href="/sports">Web</a></div>
            </div><h2>Patrocinadores</h2><ul><li><a href="/acme">Acme</a></li>
            <li><a href="/banco">Banco</a></li></ul></main>'''
        self.parse(html)
        self.assertEqual(self.names(),{'Robot Club','Club Solar'})
        self.assertEqual(self.channels(),{
            site:('website',detail),site+'agenda':('website',site),site+'club.ics':('ical',site),
            'https://www.meetup.com/robot-club/':('meetup',site),'https://lu.ma/robotclub':('luma',site),
            'https://www.eventbrite.es/o/robot-club-123':('eventbrite',site),
            'https://github.com/robotclub':('github',site),'https://instagram.com/robotclub/':('instagram',site),
            'https://instagram.com/clubsolar/':('instagram',self.url)})
        self.assertEqual(len(self.channels()),self.c.execute("""SELECT count(*) FROM evidence
            WHERE field_path='channel' AND selector IS NOT NULL""").fetchone()[0])
        self.assertEqual(self.fetch.call_count,2)
        self.parse(html)
        self.assertEqual(len(self.channels()),9)

    def test_tabla_lista_identidad_y_caida_visible(self):
        self.pages['https://solar.example/']=page('https://solar.example/','Club Solar')
        self.parse('''<h1>Colectivos de estudiantes</h1><table>
            <tr><td><a href="https://solar.example/">Club Solar</a></td></tr>
            <tr><td><a href="https://github.com/clubcero">Club Cero</a></td></tr></table>''')
        self.parse('''<h1>Colectivos de estudiantes</h1><dl>
            <dd><a href="https://github.com/clubsolar">Club Solar</a></dd>
            <dd><a href="https://github.com/clubcero">Club Cero</a></dd></dl>''',
            dict(self.src,kind='Equipo',city=None))
        self.assertEqual(self.c.execute('SELECT count(*) FROM organizations').fetchone()[0],2)
        for adapter,title in [('directory','Colectivos de estudiantes'),('ieee','Ramas de Estudiantes'),
                              ('upm','Asociaciones de estudiantes')]:
            with self.assertRaises(ValueError):self.parse('<h1>'+title+'</h1>',dict(self.src,adapter=adapter))
        self.assertEqual(self.names(),{'Club Solar','Club Cero'})
        row=self.c.execute("SELECT * FROM organizations WHERE name='Club Solar'").fetchone()
        self.assertEqual(row['website'],'https://solar.example/')
        self.assertEqual(row['municipality_id'],student.town(self.c,'Madrid'))

    def test_no_fusiona_por_dominio_ni_pierde_id(self):
        doc=page(self.url,'''Hackers@UPC Hackersatupc Club A Club B
            <a href="https://grupo.example/">Web</a><a href="https://www.grupo.example">Web</a>''')
        def org(name,link,**kwargs):
            return student.organization(self.c,doc,name,'Club',name,'Universitat',links=[link],**kwargs)
        org('Hackers@UPC','https://grupo.example/',ident='existente',city='Madrid')
        self.assertEqual(org('Hackersatupc','https://www.grupo.example'),'existente')
        student.organization(self.c,doc,'Hackers@UPC','Club','Hackers@UPC',ident='existente')
        row=self.c.execute("SELECT * FROM organizations WHERE id='existente'").fetchone()
        self.assertTrue(row['university_id'] and row['municipality_id'] and row['website'])
        self.assertEqual(len(self.channels()),1)
        self.assertNotEqual(org('Club A',self.url),org('Club B',self.url))

    def test_no_inventa_enlaces_ni_mezcla_campus(self):
        doc=page(self.url,'Club Solar')
        ids={student.organization(self.c,doc,'Club Solar','Club','Club Solar','Universidad',city,
             ['https://sitio-sin-enlace.example/']) for city in ('Sevilla','Madrid','Sevilla')}
        self.assertEqual(len(ids),2)
        self.assertFalse(self.channels())

    def test_upm_enlace_oficial_sin_texto_y_robots(self):
        self.parse('''Asociaciones de estudiantes<div class="jet-listing-grid__item">
            <h3 class="jet-listing-dynamic-field__content">Club de Lectura</h3>
            <a href="https://instagram.com/revista/"><svg class="e-fab-instagram"></svg></a>
            <a href="http://revista.example/"><svg class="e-fas-link"></svg></a>
            <a href="https://instagram.com/juan">Juan</a></div>''',{'adapter':'upm'})
        self.fetch.assert_called_once_with('https://revista.example/')
        self.assertEqual(self.channels(),{'https://instagram.com/revista/':('instagram',self.url)})

    def test_cambio_de_estructura_no_borra_la_fuente(self):
        html='<h1>Colectivos de estudiantes</h1><ul>'+''.join(
            f'<li><a href="https://github.com/robot{i}">Robot{i}</a></li>' for i in range(5))+'</ul>'
        self.parse(html)
        before=self.names()
        self.pages[self.url]=page(self.url,html.split('<li>')[0]+'<li>'+html.split('<li>')[1]+
                                  '<li>'+html.split('<li>')[2]+'</ul>')
        student.each(self.c,[self.src],student.directories)
        self.assertEqual(before,self.names())
        self.assertEqual(self.c.execute('SELECT failures FROM monitored').fetchone()[0],1)

    def test_ieee_y_socios_no_son_universidades_ni_personas(self):
        self.pages['https://uni.example/rama']=page('https://uni.example/rama',
            '<h1>Universidad del Norte</h1><a href="https://rama.example/">Web</a>')
        self.pages['https://rama.example/']=page('https://rama.example/','Rama IEEE')
        self.parse('''Ramas de Estudiantes<div class="tmm_member">
           <div class="tmm_names">Universidad del Norte</div><a href="/rama">Ficha</a></div>''',
           {'adapter':'ieee'})
        self.parse('''RITSI estructuras de representación estudiantil
            <ul><li><a href="/uni">Universidad del Norte</a></li>
            <li><a href="/persona">Ana, coordinadora de zona</a></li>
            <li><a href="https://delegacion.example/">Delegación de Alumnos de la Escuela Norte</a></li></ul>''',
            dict(adapter='ritsi',name='RITSI',id='ritsi',kind='Representación estudiantil',
                 quote='estructuras de representación estudiantil'))
        self.assertEqual(self.names(),{'IEEE · Universidad del Norte','RITSI','Delegación de Alumnos de la Escuela Norte'})
        self.assertEqual(set(self.channels()),{'https://rama.example/'})
        self.assertEqual(self.c.execute("SELECT count(*) FROM review_queue WHERE reason='channel_unavailable'").fetchone()[0],1)

    def test_enlaces_invalidos_y_ficha_ajena(self):
        self.pages['https://uni.example/ficha']=page('https://uni.example/ficha',
            '<h1>Club ajeno</h1><a href="https://ajeno.example/">Web</a>')
        self.parse('''<h1>Colectivos de estudiantes</h1>
            <article><h2>Club Sol</h2><a href="/ficha">Ficha</a></article>
            <article><h2>Club Luna</h2><a href="https://usuario@host.example">Web</a>
            <a href="https://github.com/juan">GitHub</a></article>''')
        self.assertFalse(self.channels())
        self.assertEqual(self.fetch.call_count,1)
        self.assertIsNone(directorio.kind('https://github.com/share'))


class Red(TestCase):
    url='https://uni.example/grupos'

    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for obj,key,value in [(estilos,'HTTP_CACHE',Path(tmp.name)),(estilos,'cache',{}),(estilos,'policies',{}),
                              (estilos,'last',estilos.defaultdict(float)),(estilos,'etags',{})]:
            mock=patch.object(obj,key,value)
            mock.start()
            self.addCleanup(mock.stop)
        for obj,key,value in [(estilos.socket,'gethostbyname','8.8.8.8'),(estilos.time,'sleep',None),
                              (estilos.subprocess,'check_output',None)]:
            mock=patch.object(obj,key,return_value=value)
            setattr(self,key,mock.start())
            self.addCleanup(mock.stop)

    def test_reintento_unico_ip_fijada_y_compresion(self):
        for failure in [CalledProcessError(56,'curl'),TimeoutExpired('curl',12),b'\n503\n\n\n\n']:
            self.check_output.reset_mock()
            self.check_output.side_effect=[failure,b'ol\xc3\xa9\n200\n\n\n\n']
            self.assertEqual(estilos.request(self.url)[0],'olé')
            self.assertEqual(self.check_output.call_count,2)
            for call in self.check_output.call_args_list:
                for flag in ['--compressed','--max-filesize','2500000','--resolve','uni.example:443:8.8.8.8']:
                    self.assertIn(flag,call.args[0])
            self.assertGreaterEqual(self.sleep.call_args.args[0],1)

    def test_no_reintenta_permanentes_robots_ni_tamano(self):
        self.check_output.side_effect=[b'\n429\n\n\n\n',b'\n503\n\n\n\n',CalledProcessError(60,'curl'),
                                       b'a'*2500001+b'\n200\n\n\n\n',b'\n502\n\n\n\n',b'\n500\n\n\n\n']
        self.assertEqual(estilos.request(self.url)[1],429)
        with self.assertRaisesRegex(ValueError,'robots'):estilos.policy('uni.example')
        with self.assertRaises(CalledProcessError):estilos.request(self.url)
        with self.assertRaisesRegex(ValueError,'grande'):estilos.request(self.url)
        self.assertEqual(estilos.request(self.url)[1],500)
        self.assertEqual(self.check_output.call_count,6)

    def test_redireccion_revisa_destino(self):
        self.gethostbyname.side_effect=['8.8.8.8','8.8.8.8','127.0.0.1']
        self.check_output.side_effect=[b'\n404\n\n\n\n',b'\n302\nhttps://red.example/\n\n\n']
        with self.assertRaisesRegex(ValueError,'no público'):estilos.fetch(self.url)
        self.assertEqual(self.check_output.call_count,2)
