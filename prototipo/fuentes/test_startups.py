"""Recortes oficiales del 23-12-2026, con nombres personales anonimizados y casos adversos.

Control manual en tres pasadas de los índices y el canal de HackUDC sobre las mismas descargas.
De 22 enlaces de noticias distintos, dos devolvieron 404 y once no aportaron candidatos.
Se comprobaron los tres proyectos de arranque y RePET, que pasa a revisión. Quedaron ocho borradores
de prensa y diez de HackUDC. La cuarta pasada no volvió a extraer noticias.

Muestra de 30 proyectos descartados sin prueba de condición fundadora en esas noticias:
UPV 2K26 (12), XX Premios IDEAS (7), Top 101 (2 sin repetir Mekreo), catálogo UPC (5),
Conexxia UCM (2 sin contar rePhlow, en revisión) y Santander X Spain Award UCM 2024 (2).
"""
from datetime import datetime, timezone
from unittest import TestCase
from unittest.mock import patch
import json

from bs4 import BeautifulSoup
import db, hygiene, release, revision, startups, student

UCM = 'https://tribuna.ucm.es/news/'
REPET = UCM + 'repet-estudiantes-ucm-igem-2024'
TEAM = """<header><h1>RePET, el proyecto de estudiantes de la UCM, que aspira a triunfar en el iGEM</h1></header>
<p>estudiantes de la Facultad de Ciencias Biológicas , fueron las que iniciaron la iniciativa RePET y las que,</p>
<p>La primera fase del iGEM, que consiste en formar un equipo en la universidad, ya está consolidada</p>"""
IGEM = TEAM
# Los mecanismos comunes se prueban con un programa que sí es de emprendimiento.
TEAM = TEAM.replace('iGEM', 'DreamBIG UCM')
KREIOS = """<p>La 'start-up' Kreios Space, fundada por siete estudiantes de la Escuela Superior de Ingenierías Industrial,
 Aeroespacial y Audiovisual de Terrassa (ESEIAAT) de la UPC en el marco del programa Emprèn UPC,
 ha sido una de las 46 pymes europeas seleccionadas por el proyecto Galactica</p>
<a href="https://www.kreiosspace.com/">Kreios Space</a>"""
MYKO = """<p>Myko, el proyecto de construcción sostenible ideado y realizado por Persona Uno y Persona Dos, estudiantes del Máster Universitario en Arquitectura Avanzada, Paisaje, Urbanismo y Diseño de la
 Universitat Politècnica de València (MAPUD-UPV), es el ganador de la quinta edición del imaginPlanet Challenge</p>"""
BISOUNDS = """<p>26.02.2016 Persona Uno y Persona Dos son estudiantes de la ETSI de Telecomunicación UPM.
 Ambos han fundado Bisounds. Con este proyecto empresarial se presentaron a la pasada edición de la competición actúaUPM.</p>
<p>Hace justo un año Bisounds era una idea con buena pinta y a día de hoy somos una empresa ya constituida. Creo que eso dice mucho de nuestra evolución. Por ser más concretos, a lo largo de la competición hemos terminado nuestro propio prototipo</p>"""
PROXUS = """<p>Proxus es un proyecto nacido en la Universidad Complutense de Madrid, donde Compluemprende ha sido
 clave para su desarrollo, a través del asesoramiento y los espacios del centro.</p>"""


def document(html, url=REPET):
    soup = BeautifulSoup(html, 'html.parser')
    return url, student.plain(soup), soup


class Projects(TestCase):
    def setUp(self):
        self.c = db.connect(':memory:')
        self.addCleanup(self.c.close)
        student.setup(self.c)

    def drafts(self):
        return [json.loads(x['draft']) for x in self.c.execute(revision.OPEN + " AND kind='startup'")]

    def rows(self):
        return release.rows(self.c)['startups']

    def test_seed_ids_literals_and_privacy(self):
        c = self.c
        for src, html in zip(student.load()['startups'], [KREIOS, MYKO, BISOUNDS], strict=True):
            self.assertFalse(set(src) & {'name','program','university','quote','stage','stageQuote','legalQuote'})
            legal = document('<p>Kreios Space Ltd</p>', src.get('legal'))
            with patch.object(student, 'document', return_value=legal):
                student.startup(c, src, document(html, src['url']))
        rows = self.rows()
        self.assertEqual([(r['name'],r['id'],r['stage']) for r in rows], [
            ('Bisounds','d21272de01f3874b9a2d5d7c','constituida'),
            ('Kreios Space','1e9003df53a5cc9f0d8a7486','constituida'),
            ('Myko','1d9a4568caabbc975798bd23','proyecto')])
        self.assertNotIn('imaginPlanet',rows[-1]['programOrHackathon'])
        self.assertNotRegex(json.dumps(rows), 'Persona|fundador')
        for row in rows:
            self.assertIsNone(row['lastConfirmedAt'])
            fields = set()
            for field, literal, body in c.execute("""SELECT field_path,quote,body FROM evidence e
                    JOIN documents d ON e.document_sha256=d.digest JOIN revision_evidence re ON re.evidence_id=e.id
                    WHERE startup_id=? AND quote IS NOT NULL""", (row['id'],)):
                self.assertIn(literal, body)
                fields.add(field)
            expected = {'university','name','program','stage','eligibility'}
            if row['name'] == 'Bisounds':
                expected.add('development')
            self.assertEqual(fields,expected)

    def test_award_does_not_establish_origin(self):
        src = student.load()['startups'][2]
        student.startup(self.c,src,document(BISOUNDS.split('Creo que')[0],src['url']))
        self.assertFalse(self.rows())
        self.assertIn('program',self.drafts()[0]['missing'])

    def test_legal_name_and_host_required(self):
        src = student.load()['startups'][0]
        for name, url in [('Other Ltd',src['legal']),('Kreios Space Ltd','https://example.org/')]:
            with patch.object(student, 'document', return_value=document(name, url)):
                student.startup(self.c,src,document(KREIOS, src['url']))
        self.assertFalse(self.rows())
        self.assertEqual(self.drafts()[0]['missing'], ['stage'])

    def test_academic_competition_needs_review(self):
        student.startup(self.c,{},document(IGEM))
        self.assertFalse(self.rows())
        self.assertEqual(self.drafts()[0]['missing'],['Competición académica sin prueba de emprendimiento'])

    def test_index_to_article_only_institutional_and_cached(self):
        page = document("""<article><header><a href="/news/repet-estudiantes-ucm-igem-2024">
            COMPLUEMPRENDE colabora y apoya el proyecto RePET que aspira a triunfar en el iGEM</a></header></article>
            <a href="https://example.org/">Una startup creada por estudiantes</a>""", UCM)
        with patch.object(student,'document',return_value=document(TEAM)) as read, \
             patch.object(startups,'extract',wraps=startups.extract) as parse:
            for _ in range(2):
                student.watch(self.c,{},page)
            self.assertEqual(parse.call_count,1)
            self.assertEqual(read.call_count,2)
            read.return_value = document(TEAM.replace('iniciaron la iniciativa RePET','iniciaron la iniciativa Otra'))
            student.watch(self.c,{},page)
            self.assertEqual(parse.call_count,2)
        self.assertEqual([x['name'] for x in self.rows()],['RePET'])
        self.assertFalse(self.drafts())

    def test_no_borrowing_or_renewal(self):
        c = self.c
        other = TEAM.replace('iniciaron la iniciativa RePET','iniciaron la iniciativa Proxus')
        for _ in range(2):
            student.startup(c,{},document(other+PROXUS+'<p>Premio Estudiantes: NeuraSun.</p>'))
        self.assertFalse(self.rows())
        self.assertEqual(len(self.drafts()),3)
        student.startup(c,{},document(TEAM,REPET+'-2'))
        self.assertEqual(len(self.drafts()),2)
        c.execute("UPDATE startups SET verified_at='2024-01-01',last_confirmed_at='2024-02-01'")
        with patch.object(student,'document',side_effect=ValueError('HTTP 404')):
            student.each(c,[dict(adapter='startup_seed',url=REPET+'-2')],student.startup)
        student.startup(c,{},document(TEAM,REPET+'-2'))
        hygiene.maintain(c,datetime(2026,12,23,tzinfo=timezone.utc))
        row, = self.rows()
        self.assertEqual((row['verification'], row['lastConfirmedAt'], row['verifiedAt']),
                         ('stale','2024-02-01','2024-01-01'))

    def test_several_articles_one_project(self):
        for i,name in enumerate(('Proxus','PROXUS','Proxus')):
            student.startup(self.c,{},document(PROXUS.replace('Proxus',name),UCM+str(i)))
        row, = self.drafts()
        self.assertEqual(row['missing'],['eligibility'])
        self.assertIn('Proxus',row['quotes']['stage'])
        for i in range(2):
            student.startup(self.c,{},document(TEAM.replace('RePET','Proxus'),UCM+str(i)))
        self.assertFalse(self.drafts())
        self.assertEqual(len(self.rows()),1)
        self.assertEqual(len(self.rows()[0]['sources']),2)

    def test_graduation_relative_to_creation(self):
        prefix = '<p>El proyecto RePET, creado por dos graduadas de la UCM'
        for age, expected in [('',0),(' 25 meses antes de la fundación',0),(' 24 meses antes de la fundación',1)]:
            student.startup(self.c,{},document(prefix+age+' en el programa Compluemprende.</p>'))
            self.assertEqual(len(self.rows()),expected)
        self.assertEqual(self.c.execute('SELECT founder_basis FROM startups').fetchone()[0],'recent_graduate')

    def test_hackathon_card_only_after_verified_channel(self):
        url = 'https://hackudc.com/'
        card = '''<article>GPUL <a href="https://devpost.com/software/stepcode">stepcode</a>
                  Mejor proyecto Open Source Equipo: 3</article>'''
        doc = document('<h2>Así se vivió HackUDC 2026.</h2>'+2*card+
                       '<p>Pueden participar estudiantes y personas recién graduadas</p>',url)
        student.watch(self.c,{},doc)
        self.assertFalse(self.drafts())
        org = student.organization(self.c,doc,'GPUL','Club','GPUL')
        student.channel(self.c,org,url,url)
        student.watch(self.c,dict(organization_id=org),doc)
        row, = self.drafts()
        self.assertEqual((row['name'],row['program']),('stepcode','HackUDC 2026'))
        self.assertIn('eligibility',row['missing'])
        self.assertFalse(self.rows())

    def test_review_uses_only_same_project_and_rechecks_quotes(self):
        student.startup(self.c,{},document(PROXUS))
        ticket = self.c.execute(revision.OPEN).fetchone()['ticket']
        quote = 'Proxus fue creado por estudiantes de la Universidad Complutense de Madrid.'
        other = quote.replace('Proxus','RePET')
        with patch.object(student,'document',return_value=document(PROXUS+'<p>'+other+'</p>')):
            for bad in (quote, other):
                with self.assertRaises(ValueError):
                    revision.approve(self.c,ticket,'equipo','verificación',dict(cita=bad))
        self.assertFalse(self.rows())
        with patch.object(student,'document',return_value=document(PROXUS+'<p>'+quote+'</p>')):
            revision.approve(self.c,ticket,'equipo','verificación',dict(cita=quote))
        self.assertEqual(self.rows()[0]['name'],'Proxus')
        self.assertFalse(self.drafts())

    def test_contradiction_and_negation(self):
        html = '<p>El proyecto Proxus fue creado por estudiantes de la UCM en el programa Compluemprende.</p>'
        student.startup(self.c,{},document(html+html.replace('Compluemprende','DreamBig UCM')))
        self.assertFalse(self.rows())
        self.assertIn('contradictorias',str(self.drafts()))
        student.startup(self.c,{},document(html.replace('fue','no fue')))
        self.assertFalse(self.rows())

    def test_noise_and_old_queue(self):
        for title in ['Publicado el Informe GUESSS UCM 2025/2026 sobre emprendimiento universitario',
                      'Compluemprende participa en Startup OLÉ Salamanca ‘26',
                      'Fábrica UCM - Módulo 5: Construir, medir y aprender. Metodología Lean Startup.',
                      'Triplete de makers en el Hackathon Castellón. Una buena forma de inaugurar el curso.',
                      'MXNJ-inditex-HackUDC2026']:
            self.assertFalse(startups.promising(title))
            self.assertTrue(revision.noise(title,UCM+'old',UCM,datetime.now().date()))
        student.hold(self.c,'startup',UCM+'old','candidate',dict(source=UCM,quote=title))
        student.watch(self.c,{},document('<a href="/new">Hackathon de estudiantes</a>'))
        revision.clean(self.c,datetime.now(timezone.utc))
        row, = self.c.execute(revision.OPEN)
        self.assertEqual(row['kind'],'event')
