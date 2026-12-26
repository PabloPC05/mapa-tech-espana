"""Recortes de la FIB y el consejo de la EINA. Mutaciones para roles y fechas."""
from datetime import date
from unittest import TestCase
from unittest.mock import patch

import agregadores as agg
import db
import descubrir
import menciones
import noticias
import seguimiento
import student
from test_agregadores import doc, ld
from test_agendas import EVENT

FIB = 'https://www.fib.upc.edu/ca/noticies/'
UPC = 'Universidad Politécnica de Cataluña'
GAME = "Video Games Association d'estudiants de la Facultat d'Informàtica de Barcelona (VGAFIB)"
MARATO = """<h1>BitsxLaMarató 2026: Hackató solidària per les malalties neurodegeneratives i neuromusculars</h1>
<article><div class="data_article">24 nov., 2026</div>
La BitsxLaMarató d'enguany ( 11, 12 i 13 de desembre 2026 ) , està dedicada a les malalties
neurodegeneratives i neuromusculars . Aquest serà la 8a edició de la Hackató que està
organitzada per la Facultat d'Informàtica de Barcelona (FIB), Hackers@UPC (organitzadors de HackUPC ),
el Barcelona Supercomputing Center - Centro Nacional de Supercomputación (BSC) i
l' Institut d'Investigació Biomèdica de Bellvitge (IDIBELL) .
Inscripcions obertes fins al 4 de desembre de 2026.</article>"""
NIGHT = """<h1>HackNights 2026 celebra el seu segon episodi amb JetBrains</h1>
<article><div class="data_article">25 Sep, 2026</div>
El 2 d’octubre , Hackers@UPC celebra el segon episodi de HackNights 2026 , aquesta vegada
en col·laboració amb JetBrains . La trobada tindrà lloc a la Sala Àgora , de 21 h a 5 h .
Data: 2 d’octubre de 2026 Horari: de 21 h a 5 h Lloc: Sala Àgora</article>"""


class Mentions(TestCase):
    def setUp(self):
        self.c = db.connect(':memory:')
        self.addCleanup(self.c.close)
        student.setup(self.c)
        noticias.setup(self.c)
        self.day = date(2026,12,26)
        for obj,key,fn in ((descubrir,'today',lambda:self.day),(seguimiento,'today',lambda:str(self.day)),
                           (student,'now',lambda:str(self.day)+'T12:00:00+00:00')):
            mock = patch.object(obj,key,fn)
            mock.start()
            self.addCleanup(mock.stop)
        self.add('Hackers@UPC','hackers')
        self.add(GAME,'games')

    def add(self,name,ident):
        student.organization(self.c,(FIB,name,None),name,'Asociación estudiantil',name,uni=UPC,ident=ident)

    def visit(self,slug,html):
        url = FIB+slug
        noticias.enqueue(self.c,url,'article')
        row = dict(self.c.execute('SELECT * FROM news_pages WHERE url=?',(url,)).fetchone())
        return noticias.process(self.c,row,(url,doc(url,html)[2],[]),set())

    def test_literal_names_acronyms_uniqueness_and_host(self):
        catalog = agg.verified_organizations(self.c,FIB)
        for phrase in ('Com cada any, VGAFIB organitza la Game Jam Barcelona @ UPC 2025!',
                       'Organiza: '+GAME,'Organizado por la UPC y VGAFIB.',
                       'La asociación VGAFIB coorganiza un nuevo curso de iniciación a Godot.'):
            with self.subTest(phrase=phrase):
                match,quote = menciones.organizer(phrase,catalog)
                self.assertEqual(match,('games',GAME))
                self.assertIn(quote,phrase)
        for url in ('https://www.uc3m.es/','https://upc.edu.example.org/'):
            self.assertIsNone(menciones.organizer('Organiza: VGAFIB',agg.verified_organizations(self.c,url)))
        self.add('Otro club (VGAFIB)','other')
        self.assertIsNone(menciones.organizer('Organiza: VGAFIB',agg.verified_organizations(self.c,FIB)))
        self.c.execute("UPDATE organizations SET status='archived' WHERE id='hackers'")
        self.assertIsNone(menciones.organizer('Organiza: Hackers@UPC',agg.verified_organizations(self.c,FIB)))

    def test_roles_and_generic_names(self):
        for i,name in enumerate(('AGORA','Club de Lectura','NOVIS','BEST','CEO')):
            self.add(name,'other'+str(i))
        catalog = agg.verified_organizations(self.c,FIB)
        for phrase in ('Organiza: AGORA','Organiza: Club de Lectura','Organiza: NOVIS','Organiza: BEST',
                       'Organiza: CEO','Organiza: vgafib','Organiza: VGAFIB2','Organiza: VGAFIB Madrid',
                       'Organizada por la UPC, con la colaboración de Hackers@UPC.',
                       'En la edición anterior, organizada por Hackers@UPC.',
                       'La feria ha estat organitzada per Hackers@UPC.',
                       'Hackers@UPC organizó la edición pasada.', 'Hackers@UPC no organiza el taller.',
                       'Organizan: UPC. Participan: Hackers@UPC.', 'Ponente: la presidenta de VGAFIB.',
                       'Premiados: VGAFIB. Organiza: la UPC.', 'Un socio de VGAFIB organiza el taller.',
                       'Patrocina: Hackers@UPC. Organiza: la facultad.',
                       'Organizado por la UPC con el apoyo de VGAFIB.'):
            with self.subTest(phrase=phrase):self.assertIsNone(menciones.organizer(phrase,catalog))

    def test_real_coorganizer_past_only_idempotent(self):
        for slug,html in [('bits',MARATO),('bits',MARATO),('night',NIGHT)]:
            self.visit(slug,html)
        self.assertEqual(self.c.execute("SELECT last_activity_at FROM organizations WHERE id='hackers'").fetchone()[0],
                         '2026-12-11')
        self.assertEqual(self.c.execute('SELECT count(*) FROM events').fetchone()[0],0)
        rows = self.c.execute("""SELECT field_path,quote FROM evidence WHERE source_url=? AND organization_id=?
                              AND field_path IN ('lastActivityAt','activityOrganizer','activityTitle')""",
                              (FIB+'bits','hackers')).fetchall()
        self.assertEqual(len(rows),3)
        self.assertIn('11, 12 i 13 de desembre 2026',dict(rows)['lastActivityAt'])
        self.assertIn("organitzada per la Facultat d'Informàtica de Barcelona (FIB), Hackers@UPC",
                      dict(rows)['activityOrganizer'])

    def test_future_and_overnight_evidence(self):
        self.day = date(2026,9,26)
        self.assertEqual(self.visit('night',NIGHT),'verified')
        self.assertEqual(tuple(self.c.execute('SELECT organization_id,eligibility,start,end FROM events').fetchone()),
                         ('hackers','organizer','2026-10-02','2026-10-03'))
        self.assertIsNone(self.c.execute('SELECT max(last_activity_at) FROM organizations').fetchone()[0])
        self.assertIn('Horari: de 21 h a 5 h',self.c.execute("SELECT quote FROM evidence WHERE field_path='end'").fetchone()[0])

    def test_no_date_from_deadline_or_editorial_no_cancelled_activity(self):
        for i,page in enumerate((MARATO.replace('11, 12 i 13 de desembre 2026',''),
                                 MARATO.replace('11, 12 i 13 de desembre 2026','11, 12 i 13 de desembre'),
                                 MARATO.replace('organitzada per','patrocinada per'),
                                 MARATO.replace('Inscripcions','Evento cancelado. Inscripcions'))):
            self.visit('bad'+str(i),page)
        self.assertIsNone(self.c.execute('SELECT max(last_activity_at) FROM organizations').fetchone()[0])
        self.assertFalse(self.c.execute('SELECT * FROM events').fetchall())

    def test_agenda_structured_uses_local_organizer_and_real_dates(self):
        url = 'https://agenda.upc.edu/evento/game-jam'
        row = dict(EVENT,url=url,name='Game Jam Barcelona @UPC',description='',
                   startDate='2026-11-02',endDate='2026-11-03',
                   organizer=[dict(name='UPC'),dict(name='VGAFIB',**{'@type':'Organization'})])
        for status in ('EventCancelled','EventScheduled'):
            result = agg.ingest(self.c,doc(url,ld(dict(row,eventStatus=status))),campus=True)
            self.assertEqual(result,'discarded')
            day = self.c.execute("SELECT last_activity_at FROM organizations WHERE id='games'").fetchone()[0]
            self.assertEqual(day,None if status=='EventCancelled' else '2026-11-02')
        self.assertFalse(self.c.execute('SELECT * FROM events').fetchall())
        self.assertEqual(self.c.execute("SELECT method FROM evidence WHERE field_path='activityOrganizer'").fetchone()[0],
                         'structured')

    def test_sections_and_council_agenda_keep_provenance(self):
        url = 'https://deiit.ugr.es/'
        html = '<a href="https://dge.ugr.es/">Delegación General de Estudiantes</a>'
        html += '<a href="https://otro.es/">Asociaciones</a>'
        self.assertEqual(list(noticias.branches(url,doc(url,html)[2],'school')),[('students','https://dge.ugr.es/')])
        url = 'https://ceeina.unizar.es/eventos'
        html = '<a href="/noticia/semana-de-ingenieria-y-arquitectura-2026">Semana de Ingeniería y Arquitectura 2026</a>'
        noticias.student_index(self.c,dict(university='Universidad de Zaragoza'),doc(url,html))
        self.assertEqual(tuple(self.c.execute('SELECT parent,kind FROM news_pages').fetchone()),(url,'article'))

    def test_staff_only_fallback(self):
        self.assertIsNone(agg.campus_open(FIB,'Taller práctico de IA',
                                         'Ofrecemos al PDI y PAS dos formaciones prácticas gratuitas.'))

    def test_postcode_and_catalan_fields(self):
        self.assertEqual(noticias.labelled_venue("Lugar Palacio de Colomina C/ de l'Almodí, 1, 46003 València, Valencia")[0],
                         'Valencia')
        self.assertIsNone(noticias.labelled_venue('Lugar Palacio de Colomina 28001 València, Valencia'))
        self.assertEqual(noticias.labelled_venue('On? Sala Àgora, Campus Nord UPC (c/ Jordi Girona, 1-3, Barcelona)')[0],
                         'Barcelona')
        self.assertEqual(noticias.published(doc(FIB,'<div class="data_article">09 gen., 2025</div>')[2]),'2025-01-09')
