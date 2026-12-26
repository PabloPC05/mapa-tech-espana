"""Recortes de los directorios del 26-12-2026 y casos adversos, sin tráfico."""
from datetime import date
import json
from unittest import TestCase
from unittest.mock import patch

import db, descubrir, redes_estudiantiles as rs, student
from test_directorio import page


FORMULA='''<h1>FSS 2026 Participant Teams List</h1><table class="teams-table"><tbody>
<tr><td class="country-cell"><img alt="es" title="Spain"></td>
<td class="team-name">UJI Motorsport</td><td>Universitat Jaume I</td></tr>
<tr><td class="country-cell"><img alt="si" title="Slovenia"></td>
<td class="team-name">Superior Engineering</td><td>University of Ljubljana</td></tr>
<tr><td class="country-cell"><img alt="es" title="Spain"></td>
<td class="team-name">EUSS Motorsport</td><td>Escola Universitària Salesiana de Sarrià</td></tr>
</tbody></table>'''
COMITE='''<div class="elementor-widget-wrap">
<div class="elementor-widget-image-box"><h3 class="elementor-image-box-title">AIEMUM</h3></div>
<div class="elementor-widget-text-editor"><p>Universidad de Murcia (UMu) – Murcia</p></div>
<a class="elementor-social-icon-instagram" href="https://www.instagram.com/aiemum.ifmsamurcia/"></a>
</div>'''
MULTI='''<div class="elementor-widget-wrap">
<div class="elementor-widget-image-box"><h3 class="elementor-image-box-title">IFMSA UCLM Albacete</h3></div>
<div class="elementor-widget-text-editor"><p>Universidad de Castilla La Mancha (UCLM) – Albacete y Ciudad Real</p></div>
</div>'''
BOT='''<h1>Participantes 2026</h1><h2>Categoría Senior</h2><table class="styled-table"><tbody>
<tr><td></td><td>S03</td><td>Garrins Metàl·lics</td><td>Universitat De Vic - Universitat Central De Catalunya</td><td>Vic</td><td>Barcelona</td><td>✅</td></tr>
<tr><td></td><td>S02</td><td>Gaudí Robotics</td><td>Ies Antonio Gaudí</td><td>Coslada</td><td>Madrid</td><td>✅</td></tr>
<tr><td></td><td>S10</td><td>VORTEx UVigo</td><td>Universidade De Vigo</td><td>Vigo</td><td>Pontevedra</td><td>❌</td></tr>
</tbody></table>'''


class Sections(TestCase):
    def setUp(self):
        self.c=db.connect(':memory:')
        self.addCleanup(self.c.close)
        student.setup(self.c)
        self.seeds={s['studentNetwork']:s for s in student.load()['directories'] if s.get('studentNetwork')}
        self.pages={}
        for mock in (patch.object(student,'document',side_effect=self.pages.__getitem__),
                     patch.object(descubrir,'today',return_value=date(2026,12,26))):
            mock.start()
            self.addCleanup(mock.stop)

    def ingest(self,network,html):
        src=self.seeds[network]
        student.directories(self.c,src,page(src['url'],html))

    def active(self):
        return dict(self.c.execute("""SELECT o.name,m.name FROM organizations o LEFT JOIN municipalities m
                                    ON m.id=o.municipality_id WHERE o.status='active'"""))

    def test_censo_alias_y_sede_unica_conservan_identificadores(self):
        c=self.c
        c.executemany("INSERT INTO universities VALUES(?,?,NULL)",[
            ('solo','UOC'),('alias','UAB'),('oficial','Universitat Autònoma de Barcelona')])
        c.execute("INSERT INTO startups(id,name,university_id,source_url) VALUES('p','Proyecto','alias','https://uab.cat/')")
        c.execute("INSERT INTO organizations(id,name,kind,university_id,source_url) VALUES('o','Tecno','Club','alias','https://uab.cat/')")
        for _ in range(2):student.setup(c)
        self.assertEqual(student.university(c,'UOC'),'solo')
        self.assertEqual(student.university(c,'UAB'),'oficial')
        self.assertEqual(student.university(c,'University of Girona'),student.university(c,'Universitat de Girona'))
        self.assertNotEqual(student.university(c,'Universidad de Valencia'),student.university(c,'Universidad Politécnica de Valencia'))
        self.assertNotEqual(student.university(c,'Universidad de Vigo'),student.university(c,'Universidad de Vigo. Escuela'))
        for table,ident in [('organizations','o'),('startups','p')]:
            self.assertEqual(tuple(c.execute(f'SELECT id,university_id FROM {table}').fetchone()),(ident,'oficial'))
        db.check(c)

    def test_migracion_atomica(self):
        self.c.execute("INSERT INTO universities VALUES('vieja','UCAM',NULL)")
        with patch.object(rs,'locate_missing',side_effect=RuntimeError),self.assertRaises(RuntimeError):
            rs.migrate(self.c)
        self.assertEqual(self.c.execute('SELECT name FROM universities').fetchone()[0],'UCAM')

    def test_campus_solo_con_prueba_y_sin_refrescar_fechas(self):
        url='https://eebe.upc.edu/ca/lescola/associacions'
        title='ecoEEBE'
        doc=page(url,title+' Av. Eduard Maristany, 16 08019 Barcelona')
        with patch.object(rs,'locate'):
            ident=student.organization(self.c,doc,title,'Asociación estudiantil',title,rs.redes.UPC)
        self.c.execute("UPDATE organizations SET verified_at='2025-01-01'")
        for _ in range(2):student.setup(self.c)
        self.assertEqual(self.active(),{title:'Barcelona'})
        self.assertEqual(self.c.execute('SELECT verified_at FROM organizations').fetchone()[0],'2025-01-01')
        self.assertEqual(self.c.execute("SELECT count(*) FROM evidence WHERE organization_id=? AND field_path='city'",(ident,)).fetchone()[0],1)
        self.assertIsNone(rs.campus(url,title,'Barcelona'))
        self.assertIsNone(rs.campus('https://www.upc.edu/',title,doc[1]))
        self.assertIsNone(rs.campus('https://ieeespain.org/grupos/ramas-estudiantes/',rs.redes.UPC,doc[1]))

    def test_guadalajara_no_es_la_sede_del_pie(self):
        url='https://consejoestudiantes.uah.es/quienes-somos/delegaciones/'
        name='Delegación de Empresariales'
        doc=page(url,'<div id="campus-guadalajara"><div class="listadodelegaciones"><h3>'+name+
                 '</h3></div></div><footer>28801 Alcalá de Henares</footer>')
        student.organization(self.c,doc,name,'Delegación de estudiantes',name,'Universidad de Alcalá')
        self.assertEqual(self.active(),{name:'Guadalajara'})

    def test_formula_pais_y_universidad_son_necesarios(self):
        self.ingest('formula',FORMULA)
        self.assertEqual(self.active(),{'UJI Motorsport':'Castelló de la Plana'})
        for altered in (FORMULA.replace('title="Spain"','title="Slovenia"'),
                        FORMULA.replace('2026','2023'),FORMULA.replace('UJI Motorsport','Withdrawn')):
            with self.assertRaises(ValueError):self.ingest('formula',altered)
        self.assertEqual(self.active(),{'UJI Motorsport':'Castelló de la Plana'})

    def test_dominio_de_equipo_funciona_en_ambos_ordenes(self):
        name='UJI Fòrmula Student'
        site='https://www.ujimotorsport.uji.es/'
        def local():
            return student.organization(self.c,page(site,name),name,'Asociación estudiantil',name,
                                        'Universitat Jaume I','Castelló de la Plana',[site])
        self.ingest('formula',FORMULA)
        ident=local()
        self.ingest('formula',FORMULA)
        self.assertEqual(len(self.active()),1)
        self.assertEqual(self.c.execute('SELECT id FROM organizations').fetchone()[0],ident)

    def test_eurobot_ultima_edicion_no_profes_ni_no_homologados(self):
        link='https://www.eurobot.es/eurobot-spain-2026/participantes-2026/'
        a='<a href="'+link+'">Participantes</a>'
        self.pages[link]=page(link,BOT)
        self.ingest('eurobot',a.replace('2026','2025')+a)
        self.assertEqual(self.active(),{'Garrins Metàl·lics':'Vic'})
        for h in ('Junior','Profes','Novel'):
            self.pages[link]=page(link,BOT.replace('Senior',h))
            with self.assertRaises(ValueError):self.ingest('eurobot',a)
        with self.assertRaises(ValueError):self.ingest('eurobot',a.replace('www.eurobot.es','example.org'))

    def test_comites_retirada_solo_en_lista_completa(self):
        src=self.seeds['ifmsa']
        url=src['url']
        def crawl(total,cards):
            html=f"<main>IFMSA-Spain está compuesta por un total de {total} {src['scope']}"+cards+'</main>'
            self.pages[url]=page(url,html)
            student.each(self.c,[src],student.directories)
        crawl(2,COMITE+MULTI)
        self.assertEqual(self.active(),{'AIEMUM':'Murcia','IFMSA UCLM Albacete':None})
        self.assertEqual(self.c.execute('SELECT kind FROM organization_channels').fetchone()[0],'instagram')
        crawl(2,MULTI)
        self.assertEqual(len(self.active()),2)
        crawl(1,MULTI)
        self.assertEqual(self.active(),{'IFMSA UCLM Albacete':None})
        crawl(2,COMITE+MULTI)
        self.assertEqual(len(self.active()),2)

    def test_junior_solo_en_espana_con_escuela_y_equipo_estudiantil(self):
        row=dict(name='Dawn Advisory Barcelona',lists=[dict(label='University',text='Esade Business & Law School')],
                 paragraphs=['It takes on several projects per semester that are tackled by teams of top students.'])
        def markup(country,record):
            payload=json.dumps(dict(countries=[dict(name=country,orgs=[record])]),separators=(',',':'))
            return 'Junior Enterprises Europe<script>self.__next_f.push('+json.dumps([1,payload])+')</script>'
        self.ingest('junior',markup('Spain',row))
        self.assertEqual(self.active(),{row['name']:'Barcelona'})
        self.ingest('junior',markup('Spain',dict(row,name='Dawn Advisory')))
        self.assertIsNone(self.active()['Dawn Advisory'])
        for html in (markup('Austria',row),markup('Spain',dict(row,lists=[])),markup('Spain',dict(row,paragraphs=[]))):
            with self.assertRaises(ValueError):self.ingest('junior',html)

    def test_consultoria_sin_directivos_y_con_ficha_de_la_misma_sede(self):
        link='https://www.180dc.org/branches/Madrid'
        address='Calle María de Molina, 13 28006 Madrid, Spain'
        html='''Our Branch Network<div class="branch-item-wrap"><h4 fs-cmsfilter-field="NAME">IE University Madrid</h4>
        <div class="bi-details"><div>'''+address+'''</div></div><a href="/branches/Madrid">Find out more</a>
        <div fs-cmsfilter-field="COUNTRY">Spain</div></div>'''
        body='''<h1>IE University Madrid</h1><div class="branch-content">Welcome to 180 Degrees Consulting Madrid,
        a student-led consultancy</div>Contact details '''+address+' Leadership Team'
        self.pages[link]=page(link,body)
        self.ingest('180dc',html)
        self.assertEqual(self.active(),{'180 Degrees Consulting IE University Madrid':'Madrid'})
        self.assertFalse(self.c.execute("SELECT 1 FROM documents WHERE body LIKE '%Leadership Team%'").fetchone())
        for text in (body.replace('Madrid','Barcelona'),body.replace('student-led','commercial')):
            self.pages[link]=page(link,text)
            with self.assertRaises(ValueError):self.ingest('180dc',html)

    def test_sede_estudiantil_sin_inferir_universidad_de_la_calle(self):
        link='https://www.180dc.org/branches/180-degrees-consulting-valencia'
        address='Camino de Vera, s/n Edificio 4K, 46022 Valencia'
        html='''Our Branch Network<div class="branch-item-wrap"><h4 fs-cmsfilter-field="NAME">Valencia</h4>
        <div class="bi-details"><div>'''+address+'''</div></div><a href="/branches/180-degrees-consulting-valencia">Find out more</a>
        <div fs-cmsfilter-field="COUNTRY">Spain</div></div>'''
        body='''<h1>Valencia</h1><div class="branch-content">Welcome to 180 Degrees Consulting Valencia,
        the first branch of 180 Degrees Consulting in Valencia founded and formed by university students</div>Contact details '''+address
        self.pages[link]=page(link,body)
        self.ingest('180dc',html)
        self.assertEqual(self.active(),{'180 Degrees Consulting Valencia':'València'})
        self.assertIsNone(self.c.execute('SELECT university_id FROM organizations').fetchone()[0])
