"""Recortes de directorios y agendas consultados el 26 de diciembre de 2026."""
from datetime import date
from unittest import TestCase
from unittest.mock import patch

from bs4 import BeautifulSoup
import agenda_propia
import canales
import canales_propios as cp
import db
import release
import student


def page(url, html):
    soup = BeautifulSoup(html, 'html.parser')
    return url, student.plain(soup), soup


class CanalesPropios(TestCase):
    def setUp(self):
        self.c = db.connect(':memory:')
        self.addCleanup(self.c.close)
        student.setup(self.c)
        cp.setup(self.c)
        today = patch('descubrir.today',return_value=date(2026,12,26))
        today.start()
        self.addCleanup(today.stop)

    def group(self, name, url, uni=None):
        org = student.organization(self.c,(url,name,None),name,'Asociación estudiantil',name,uni)
        return dict(organization_id=org,name=name,kind='website',adapter='website',depth=0,
                    url=url,domain=canales.normalized_host(url),own_domain=canales.normalized_host(url))

    def test_club_alojado_no_recorrer_portal_comun(self):
        root = 'https://ieconnects.ie.edu/club_signup'
        src = self.group('IE Coding Club',root,'IE University')
        listing = page(root,'''<form id="form_clubs"><div class="media-body">
            <h2 class="media-heading"><a href=" https://ieconnects.ie.edu/ieCoding/ ">IE Coding Club</a></h2>
            <p><a aria-label="Website" href="https://ieconnects.ie.edu/ieCoding/">Website</a></p></div></form>''')
        url = 'https://ieconnects.ie.edu/iecoding/home/'
        home = page(url,'<title>Home - IE Coding Club | IE University</title><body>IE Coding Club</body>')
        cfg = dict(adapter='directory',university='IE University',registry='clubs')
        with patch.object(student,'document',return_value=home) as fetch:
            for _ in range(2):
                cp.collect(self.c,cfg,listing)
                student.channels(self.c,{'events':[]})
        self.assertEqual(fetch.call_count,1)
        self.assertEqual(tuple(self.c.execute('select organization_id,url,adapter from organization_channels').fetchone()),
                         (src['organization_id'],url,'campus_portal'))
        self.assertEqual(self.c.execute("select count(*) from evidence where field_path='channelLink'").fetchone()[0],1)

    def test_detail_and_redirect(self):
        base = 'https://www.upv.es/entidades/adge/'
        org = self.group('ESN València UPV',base,'Universitat Politècnica de València')['organization_id']
        cp.collect(self.c,dict(adapter='directory',northeast='roster',university='Universitat Politècnica de València'),
                   page(base,'''<div class="upv-tarjeta"><a href="esn-valencia-upv/" title="ESN València UPV">
                             <h3>ESN València UPV</h3></a></div>'''))
        detail = page(base+'esn-valencia-upv/', '''<title>ESN València UPV | ADGE | UPV</title>
            <main><div class="entry-content"><p><a href="https://esnvalenciaupv.org">esnvalenciaupv.org</a></p>
            <p><a href="https://www.instagram.com/esnvalenciaupv/">Instagram</a></p></div></main>''')
        home = page('https://esnvalenciaupv.org','<title>Pagina Principal | ESN</title><body>ESN VALÈNCIA UPV</body>')
        with patch.object(student,'document',side_effect=[detail,home]) as fetch:
            cp.refresh(self.c)
            self.assertFalse(self.c.execute('select 1 from organization_channels').fetchone())
            cp.refresh(self.c)
        self.assertEqual(fetch.call_count,2)
        self.assertEqual(self.c.execute('select website from organizations where id=?',(org,)).fetchone()[0],home[0])

    def test_mismo_nombre_y_centro(self):
        url = 'https://aepuma.org/'
        row = dict(name='Asociación de Alumnos Programa Universidad para Mayores (AEPUMA)',
                   url=url, university='Universidad Autónoma de Madrid',mode='guess')
        self.assertTrue(cp.identity(row,page(url,'<title>AEPUMA – Asociación Estudiantes</title><body>Universidad Autónoma de Madrid</body>')))
        self.assertFalse(cp.identity(row,page(url,'<title>AEPUMA – Asociación Estudiantes</title><body>Universidad de Granada</body>')))
        self.assertFalse(cp.identity(row,page(url,'<title>Asociación</title><body>Universidad Autónoma de Madrid</body>')))

    def test_terceros_y_dominios_reasignados(self):
        for name,base,url,title,body in [
            ('AETEL','aetel.io','hardcoresloerie.nl','ABC8','ABC8'),
            ('RaST UC3M','rastuc3m.com','expireddomains.com','rastuc3m.com — ExpiredDomains.com','RaST UC3M'),
            ('FNEC. Federació Nacional d’Estudiants de Catalunya','www.fnec.cat','www.fnec.cat','FNEC - Federació Nacional d’Estudiants de Catalunya','Nuclis'),
            ('AVED','www.aved.es','www.aved.es','Portada - AVED Producciones','Documental en desarrollo'),
            ('4Food','foodupv.webs.upv.es','foodupv.webs.upv.es','Inicio - Instituto Universitario de Ingeniería de Alimentos','FoodUPV')]:
            row = dict(name=name,url='https://'+base,source='https://www.upf.edu/',mode='link',university='Universitat Pompeu Fabra')
            self.assertFalse(cp.identity(row,page('https://'+url,'<title>'+title+'</title><body>'+body+'</body>')),name)
        for host in ('www.instagram.com','t.me','www.meetup.com','www.linkedin.com','x.com','www.best.eu.org'):
            self.assertFalse(cp.allowed('https://'+host+'/club'))

    def test_fallo_rotacion_y_caducidad(self):
        org = self.group('AESS Estudiants','https://telecos.upc.edu/')['organization_id']
        for n in range(6):
            cp.offer(self.c,org,'https://grupo%d.es/'%n,'https://telecos.upc.edu/','url','link')
        with patch.object(student,'document',side_effect=ValueError('robots')) as fetch:
            cp.refresh(self.c)
            self.assertEqual(fetch.call_count,4)
            cp.refresh(self.c)
            cp.refresh(self.c)
            self.assertEqual(fetch.call_count,6)
            self.c.execute("update own_pages set seen='2020-01-01'")
            cp.refresh(self.c)
            self.assertFalse(self.c.execute('select 1 from own_pages').fetchone())

    def test_programa_no_confunde_el_dia_ni_la_sede(self):
        src = self.group('enode','https://esadenode.com/')
        html = '''<title>enode — research, quantitative finance &amp; AI4Law</title>
            <p>Our workshops move from real analysis and optimization into stochastic processes.</p>
            <section><h2>The Quantitative Finance Workshops return.</h2>
            <dl><dt>Where</dt><dd>ESADE Sant Cugat, Room 005</dd><dt>When</dt><dd>Tuesdays, Nov → Apr</dd>
            <dt>Who</dt><dd>Open to all students</dd></dl><div class="season-programme"><ol>
            <li data-date="2027-01-12"><time datetime="2027-01-12">12 Jan</time><span>Volatility clustering and modeling <em>I</em></span></li>
            </ol></div></section>'''
        for old,new in [('12 Jan','19 Jan'),('Our workshops','Workshops'),('ESADE Sant Cugat','ESADE Pedralbes'),
                        ('Open to all students','Cancelled'),('data-date="2027','data-date="2026')]:
            agenda_propia.read(self.c,src,page(src['url'],html.replace(old,new)))
        self.assertFalse(release.rows(self.c)['events'])
        for _ in range(2):
            agenda_propia.read(self.c,src,page(src['url'],html))
        event, = release.rows(self.c)['events']
        self.assertEqual((event['start'],event['city']),('2027-01-12','Sant Cugat del Vallès'))

    def test_publicacion_no_es_celebracion(self):
        src = self.group('ASAAF','https://asaaf.org/')
        html = '''<article><h2><a href="/calendarios/">Calendarios 2027</a></h2>
            <time class="entry-date published" datetime="2026-12-01T12:17:05+01:00">1 de diciembre</time></article>'''
        for old,new in [('2026','2027'),('entry-date published','updated'),('/calendarios/','https://otros.es/')]:
            agenda_propia.read(self.c,src,page(src['url'],html.replace(old,new)))
        self.assertIsNone(self.c.execute('select last_activity_at from organizations').fetchone()[0])
        agenda_propia.read(self.c,src,page(src['url'],html))
        self.assertEqual(self.c.execute('select last_activity_at from organizations').fetchone()[0],'2026-12-01')
        self.assertFalse(release.rows(self.c)['events'])

    def test_sede_y_organizador_explicitos(self):
        src = self.group('AMUVA','https://amuva.eii.uva.es/')
        html = '''<title>Robolid 2027</title><h1>Feria de robótica y tecnología en Valladolid</h1>
            <div><p>12 y 13 de marzo de 2027</p><p>Ágora de IndUVa · Valladolid</p></div>
            Modalidades de competición<footer>Feria de robótica y tecnología de la Universidad de Valladolid,
            organizada por AMUVA. Robolid 12 y 13 de marzo de 2027 · Ágora de IndUVa, Valladolid.</footer>'''
        for old,new in [('organizada por','patrocinada por'),('12 y 13','12 y 15'),('2027',''),('Robolid 2027','Robolid 2027 cancelado')]:
            agenda_propia.read(self.c,src,page(src['url'],html.replace(old,new)))
        self.assertFalse(release.rows(self.c)['events'])
        agenda_propia.read(self.c,src,page(src['url'],html))
        event, = release.rows(self.c)['events']
        self.assertEqual((event['name'],event['end']),('Robolid 2027','2027-03-13'))

    def test_blog_exige_autoria_y_fecha_de_celebracion(self):
        src = self.group('Asociación Nacional de Estudiantes de Matemáticas – ANEM','https://www.anem.es/web/')
        src.pop('own_domain')
        html = '''<title>Asociación Nacional de Estudiantes de Matemáticas</title>
            Además, organizamos anualmente el Encuentro Nacional de Estudiantes de Matemáticas .
            <a href="/web/2026/12/abren-las-inscripciones-al-xxviii-enem/"><div class="tarjeta__contenido">
            <time datetime="2026-12-12">12 de diciembre de 2026</time>
            <h2>Abren las inscripciones al XXVIII ENEM</h2>
            El XXVIII Encuentro Nacional de Estudiantes de Matemáticas (ENEM) tendrá lugar en la hermosa ciudad de València,
            del 26 al 31 de julio de 2027.</div></a>'''
        for old,new in [('organizamos','no organizamos'),('tendrá lugar','abre inscripciones'),('de 2027','')]:
            agenda_propia.read(self.c,src,page(src['url'],html.replace(old,new)))
        self.assertFalse(release.rows(self.c)['events'])
        agenda_propia.read(self.c,src,page(src['url'],html))
        event, = release.rows(self.c)['events']
        self.assertEqual((event['start'],event['end'],event['city']),('2027-07-26','2027-07-31','Valencia'))

    def test_programa_de_curso_no_mezcla_sedes_ni_plazos(self):
        src = self.group('JIMENA (Jóvenes Investigadores Medievalistas en Nuevas Aproximaciones)',
                         'https://asociacionjimena.wixsite.com/jimena')
        src.pop('own_domain')
        home = page(src['url'],'''<nav><a href="/jimena/curso-2026-2027">Curso 2026/2027</a>
            <a href="/jimena/curso-2019-2020">Curso 2019/2020</a></nav>''')
        child, = [r for r in canales.html_links(src,home) if r and r['adapter']=='detail']
        html = '''<title>Curso 2026/2027 | Asociación JIMENA</title><div>
            <h6>Europa Cluniacensis. Poder, cultura y memoria</h6><div>19 y 20 de abril de 2027
            <p>La Asociación Jimena y la Asociación Cluny Iberica se complacen en presentar el Seminario Internacional
            Europa Cluniacensis: poder, cultura y memoria, que se celebrará en la Facultad de Geografía e Historia
            de la Universidad Complutense de Madrid, los días 19 y 20 de abril de 2027.
            Tiene abierta su fase de call for papers hasta el día 16 de noviembre de 2026.</p></div></div>'''
        for old,new in [('Asociación Jimena','Asociación Cluny'),('Facultad de Geografía','Facultad de Derecho'),
                        ('se celebrará','se aplazó'),('abril de 2027','abril')]:
            agenda_propia.read(self.c,child,page(child['url'],html.replace(old,new)))
        self.assertFalse(release.rows(self.c)['events'])
        agenda_propia.read(self.c,child,page(child['url'],html))
        event, = release.rows(self.c)['events']
        self.assertEqual((event['start'],event['end'],event['city']),('2027-04-19','2027-04-20','Madrid'))
