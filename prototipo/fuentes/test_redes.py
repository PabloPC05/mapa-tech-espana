"""Recortes de directorios y canales del 23-12-2026. Sin consultas de red."""
from datetime import date
from unittest import TestCase
from unittest.mock import patch

import canales, db, descubrir, directorio, redes, student
from test_directorio import page

CEET='https://ceet.org.es/socios/'
CEUNE='https://ceune.org.es/miembros/sectoriales/'
BEST='https://www.best.eu.org/aboutBEST/structure/lbgList.jsp'
EURO='https://euroavia.eu/country/spain/'
SOCIOS="""<title>SOCIOS – CEET</title><div class="tmm tmm_socios">
<div class="tmm_member"><div class="tmm_names">Delegación de Alumnos</div>
<div class="tmm_job">Escuela Técnica Superior de Ingenieros Industriales y de Telecomunicación</div>
<div class="tmm_desc"><p>Universidad de Cantabria</p></div></div>
<div class="tmm_member"><div class="tmm_names">Delegación de Alumnos</div>
<div class="tmm_job">Escuela Técnica Superior de Ingeniería y Sistemas de Telecomunicación</div>
<div class="tmm_desc"><p>Universidad Politécnica de Madrid</p></div>
<div class="tmm_scblock"><a href="http://da.etsist.upm.es"><img src="/links/website.png"></a></div></div>
<div class="tmm_member"><div class="tmm_names">Delegación de Alumnos de Telecomunicación</div>
<div class="tmm_job">Escuela Técnica Superior de Ingenieros de Telecomunicación</div>
<div class="tmm_desc"><p>Universidad Politécnica de Madrid</p></div></div></div>"""
CITA="""<h1>EVENTOS PROPIOS</h1><div class="column_attr mfn-inline-editor clearfix">
<h3>📅 PRÓXIMA CITA: XII JFET</h3><h4>DEL 16 AL 20 DE MARZO DE 2027 · UNIVERSIDAD DE CANTABRIA (SANTANDER)</h4>
<p>Organizadas por la Delegación de Alumnos de la ETSIIT de la Universidad de Cantabria en colaboración con el CEET.</p></div>"""


class Redes(TestCase):
    def setUp(self):
        self.c=db.connect(':memory:')
        self.addCleanup(self.c.close)
        student.setup(self.c)
        self.pages={}
        for mock in (patch.object(student,'document',side_effect=self.pages.__getitem__),
                     patch.object(descubrir,'today',return_value=date(2026,10,1))):
            mock.start()
            self.addCleanup(mock.stop)

    def ingest(self,adapter,url,html,**extra):
        student.directories(self.c,dict(url=url,adapter=adapter,**extra),page(url,html))

    def test_socios_de_dos_escuelas_y_organizador_de_la_cita(self):
        web='https://da.etsist.upm.es'
        self.pages[web]=page(web,'<title>Delegación de Alumnos ETSIST</title>')
        self.ingest('ceet',CEET,SOCIOS)
        self.assertEqual(self.c.execute('select count(*) from organizations').fetchone()[0],3)
        self.assertEqual(self.c.execute('select url from organization_channels').fetchone()[0],web)
        src=dict(name='Consejo Estatal de Estudiantes de Telecomunicación – CEET')
        url='https://ceet.org.es/actividad/eventos-propios/'
        for text in (CITA.replace('ETSIIT','ETSIT'),CITA.replace('Organizadas','Difundidas'),
                     CITA.replace('2027','2025'),CITA.replace('16 AL 20','20 AL 16'),CITA+' Aplazadas'):
            redes.sessions(self.c,src,page(url,text))
        self.assertIsNone(self.c.execute('select 1 from events').fetchone())
        for _ in range(2):canales.structured(self.c,src,page(url,CITA))
        row,=self.c.execute('select e.start,e.end,o.name from events e join organizations o on o.id=e.organization_id')
        self.assertEqual(tuple(row)[:2],('2027-03-16','2027-03-20'))
        self.assertTrue(row[2].endswith('Universidad de Cantabria'))

    def test_activas_no_inactivas_ni_web_reasignada(self):
        html="""<main>asociaciones sectoriales de estudiantes universitarios
        <div class="awsm-grid-wrapper"><span class="awsm-filter-btn" data-rel="awsm-32">[Activa]</span>
        <span class="awsm-filter-btn" data-rel="awsm-33">[Inactiva]</span>
        <div class="awsm-grid-card awsm-33"><div class="awsm-personal-info">
        <h3>Asociación Nacional de Estudiantes de Economía y Empresa – ANECOE</h3></div></div>
        <div class="awsm-grid-card awsm-32"><div class="awsm-personal-info">
        <h3>Asociación Sectorial de Estudiantes de Ingeniería de Edificación – ASAT</h3></div>
        <div class="awsm-social-icons"><a href="https://asat.es/"><i class="awsm-icon-link"></i></a></div></div>
        <div class="awsm-grid-card awsm-32"><div class="awsm-personal-info">
        <h3>Reunión de Estudiantes en Ingenierías Técnicas y Superiores en Informática – RITSI</h3></div></div>
        </div></main>"""
        self.pages['https://asat.es/']=page('https://asat.es/','<title>Transforma tu espacio, crea un hogar acogedor y un jardín vibrante</title>')
        self.ingest('ceune',CEUNE,html)
        self.assertEqual(self.c.execute('select count(*) from organizations').fetchone()[0],2)
        self.assertIsNotNone(self.c.execute("select 1 from organizations where id='ritsi'").fetchone())
        self.assertIsNone(self.c.execute('select 1 from organization_channels').fetchone())
        with self.assertRaises(ValueError):self.ingest('ceune',CEUNE,html.replace('[Activa]',''))

    def test_best_por_universidad_y_no_por_ciudad(self):
        expanded='BEST (Board of European Students of Technology) Madrid'
        student.organization(self.c,page(BEST,expanded),expanded,'Asociación estudiantil',expanded,redes.UPM,ident='actual')
        self.ingest('best',BEST,"""Local BEST Groups
        <section class="lbg"><h4><a>Local Group Madrid</a></h4>
        <dl><dt>University:</dt><dd>Technical University of Madrid</dd></dl></section>
        <section class="lbg"><h4><a>Local Group Madrid Carlos III</a></h4>
        <dl><dt>University:</dt><dd>Universidad Carlos III de Madrid</dd></dl></section>
        <section class="lbg"><h4><a>Local Group Lisbon</a></h4>
        <dl><dt>University:</dt><dd>University of Lisbon</dd></dl></section>""")
        self.assertEqual({r[0] for r in self.c.execute('select name from organizations')},{expanded,'BEST Madrid Carlos III'})
        self.assertTrue(self.c.execute("select 1 from evidence where organization_id='actual' and field_path='alias'").fetchone())

    def test_best_con_solo_las_siglas_no_se_duplica(self):
        student.organization(self.c,page(BEST,'BEST'),'BEST','Asociación estudiantil','BEST','Universidad de Valladolid',ident='uva')
        self.ingest('best',BEST,"""Local BEST Groups
        <section class="lbg"><h4><a>Local Group Valladolid</a></h4>
        <dl><dt>University:</dt><dd>UNI</dd></dl></section>""".replace('UNI',next(
            k for k,v in redes.BEST_UNIVERSITIES.items() if v=='Universidad de Valladolid')))
        self.assertEqual([r[0] for r in self.c.execute('select id from organizations')],['uva'])

    def test_euroavia_exige_ficha_de_la_misma_sede(self):
        home='https://euroavia.eu/lg/terrassa/'
        html='<h1>Country: Spain</h1><h2 class="entry-title"><a href="'+home+'">Terrassa</a></h2>The European Association of Aerospace Students'
        self.pages[home]=page(home,'<h2>AS</h2><h2>Sevilla</h2>Spain')
        with self.assertRaises(ValueError):self.ingest('euroavia',EURO,html)
        self.pages[home]=page(home,'<h2>AS</h2><h2>Terrassa</h2>Spain')
        self.ingest('euroavia',EURO,html)
        self.assertEqual(self.c.execute('select name from organizations').fetchone()[0],'EUROAVIA Terrassa')

    def test_actividades_best_anio_explicito_y_dos_sesiones(self):
        name='BEST Valladolid'
        url='https://bestvalladolid.org/eventos/sib/'
        ident=student.organization(self.c,page(url,name),name,'Asociación estudiantil',name)
        src=dict(name=name,organization_id=ident)
        html="""<title>SiB2026 · Semana del Ingenio BEST · Valladolid</title>
        <div class="bv-page-intro"><h1>SiB2026 · Semana del Ingenio BEST</h1>
        <p>Talleres y actividades para estudiantes de la Universidad de Valladolid</p></div>
        <article class="bv-activity wp-block-best-valladolid-event-activity" id="escape-room-2026">
        <h3>Escape Boom</h3><dl class="bv-activity-facts"><div><dt>Cuándo</dt><dd>7 octubre 2026 · 09:00</dd></div>
        <div><dt>Dónde</dt><dd>Escuela de Ingeniería Informática y Escuela Técnica Superior de Ingenieros de Telecomunicación</dd></div></dl></article>
        <article class="bv-activity wp-block-best-valladolid-event-activity" id="creators-2026">
        <h3>Creators</h3><dl class="bv-activity-facts"><div><dt>Cuándo</dt><dd>8 octubre 2026 · 09:00</dd></div>
        <div><dt>Dónde</dt><dd>Escuela de Ingenierías Industriales sede Mergelina</dd></div></dl></article>"""
        redes.sessions(self.c,src,page(url,html.replace('octubre 2026','octubre')))
        self.assertIsNone(self.c.execute('select 1 from events').fetchone())
        for _ in range(2):redes.sessions(self.c,src,page(url,html))
        self.assertEqual([r[0] for r in self.c.execute('select start from events order by start')],['2026-10-07','2026-10-08'])

    def test_asamblea_ritsi_sin_asignar_organizador_local(self):
        url='https://asambleas.ritsi.org/'
        html="""Una asamblea de RITSI reúne a delegaciones y representantes de estudiantes de informática de toda España.
        <div class="et_pb_text_inner"><h2>LXV Asamblea General Ordinaria de Santiago de Compostela</h2>
        <p>Del 4 al 8 de noviembre de 2026, organizada por estudiantes de la Escola Técnica Superior de Enxeñaría de la Universidade de Santiago de Compostela.</p></div>"""
        redes.sessions(self.c,dict(organization_id='ritsi'),page(url,html))
        row,=self.c.execute('select start,end,organization_id,eligibility from events')
        self.assertEqual(tuple(row),('2026-11-04','2026-11-08',None,'audience'))

    def test_ambito_real_conserva_cita_y_descarta_otras_secciones(self):
        html="""<h1 class="page-title"><span>Asociaciones estudiantiles</span></h1>
        <div><h2><span>GreyHat UPC</span></h2>Requisits per ser soci Ser estudiante de la UPC.
        <a href="https://www.greyhatupc.com/">https://www.greyhatupc.com/</a></div>
        <div><h2><span>Linux UPC</span></h2>Requisits per ser soci Ser estudiante de la UPC.
        <a href="https://linuxupc.org/">https://linuxupc.org/</a></div>"""
        self.ingest('directory','https://www.fib.upc.edu/',html,scope='Asociaciones',university=redes.UPC,kind='Asociación estudiantil')
        self.assertEqual(self.c.execute("select distinct quote from evidence where field_path='scope'").fetchone()[0],
                         'Asociaciones estudiantiles')
        for other in ('Asociaciones de antiguos alumnos','Asociaciones y empresas','<nav>Asociaciones</nav>'):
            soup=page('',html.replace('Asociaciones estudiantiles',other))[2]
            with self.assertRaises(ValueError):directorio.blocks({'scope':'Asociaciones'},soup)

    def test_idiomas_y_campus_no_borran_ids(self):
        url='https://ieeespain.org/grupos/ramas-estudiantes/'
        names=['Universidad Politécnica de Madrid. ETSIT','Universidad Politécnica de Madrid. Campus Sur']
        self.ingest('ieee',url,'Ramas de Estudiantes'+''.join(
            f'<div class="tmm_member"><div class="tmm_names">{n}</div></div>' for n in names))
        rows=list(self.c.execute('select id,university_id from organizations'))
        self.assertEqual(len({r[0] for r in rows}),2)
        self.assertEqual({r[1] for r in rows},{student.university(self.c,redes.UPM)})
        self.assertEqual(student.university(self.c,'Universidad Politécnica de Cataluña'),student.university(self.c,redes.UPC))
        self.assertEqual(student.university(self.c,'Polytechnic University of Valencia'),student.university(self.c,redes.UPV))
        self.assertNotEqual(student.university(self.c,'Universidad de Valencia'),student.university(self.c,redes.UPV))

    def test_reconcilia_alias_sin_cambiar_la_clave_anterior(self):
        university='Universidad Politécnica de Valencia'
        label='IEEE · '+university
        doc=page('https://ieeespain.org/grupos/ramas-estudiantes/',label)
        kind='IEEE Student Branch'
        with patch.object(redes,'institution',side_effect=lambda n:n):
            old=student.organization(self.c,doc,label,kind,university,university)
        student.organization(self.c,doc,label,kind,university,university)
        alias=student.organization(self.c,page(doc[0],redes.UPV),'IEEE · '+redes.UPV,kind,redes.UPV,redes.UPV)
        self.assertEqual(old,alias)
        self.assertEqual(self.c.execute('select university_id from organizations').fetchone()[0],
                         student.university(self.c,redes.UPV))

    def test_las_agendas_compartidas_conservan_cupo_sin_rebasarlo(self):
        sources=[dict(organization_id=str(i),depth=0,url=f'https://red{i}.example/') for i in range(71)]
        sources.extend(dict(organization_id=f'gdg{i}',depth=0,slug=str(i),
                            url=f'https://gdg.community.dev/gdg-on-campus-{i}/') for i in range(9))
        roots=list(canales.fair(sources,60))
        self.assertEqual(len(roots),60)
        self.assertEqual(sum('slug' in s for s in roots),9)

    def test_upm_corrige_ong_y_contacto_compartido_en_base_previa(self):
        url='https://www.industriales.upm.es/estudiantes/participacion-de-estudiantes/asociaciones-de-estudiantes/'
        html="""Asociaciones de estudiantes
        <div class="jet-listing-grid__item"><h3 class="jet-listing-dynamic-field__content">ONGAWA</h3>
        Nosotros somos la delegación de ONGAWA en la ETSII, una ONG de Desarrollo</div>
        <div class="jet-listing-grid__item"><h3 class="jet-listing-dynamic-field__content">AwA Revista Cultural</h3>
        Somos la revista, el podcast y el club de lectura de la escuela
        <a href="https://www.instagram.com/awa_etsii/"></a></div>
        <div class="jet-listing-grid__item"><h3 class="jet-listing-dynamic-field__content">Club de Lectura</h3>
        ponte en contacto con nosotros por medio de AwA Revista Cultural
        <a href="https://www.instagram.com/awa_etsii/"></a></div>"""
        student.organization(self.c,page(url,html),'ONGAWA','Asociación estudiantil','ONGAWA',ident='previa')
        for _ in range(2):self.ingest('upm',url,html)
        self.assertEqual(self.c.execute("select status from organizations where id='previa'").fetchone()[0],'quarantine')
        self.assertEqual([r[0] for r in self.c.execute("select name from organizations where status='active'")],['AwA Revista Cultural'])
