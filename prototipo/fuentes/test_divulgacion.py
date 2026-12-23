"""Pruebas sintéticas. Ninguna URL de ficha se usa para la medición real."""
from datetime import date, datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from bs4 import BeautifulSoup
import db
import divulgacion as div
import retrospectiva as lab
import student

START = date(2026, 10, 1)
END = date(2026, 11, 30)
FORM = '''<select name="field_tipo_de_actividad_target_id">
<option value="88">Mesas redondas y conferencias</option></select>'''
LINK = '<article><a href="/actividad/uno">Límites de la IA</a></article>'
DETAIL = '''<main><span class="field--name-title">Límites de la IA</span>
 Mesas redondas y conferencias ◄ Atrás Plazas disponibles
 <h3>Fechas y horario Lun, 30 Nov 2026 de 11:00 a 12:00</h3>
 <h3>Lugar Actividad presencial Salón de actos, 28012 Madrid</h3>
 <h3>Público al que va dirigido Estudiantes Bachillerato Público general</h3>
 <h3>Organiza Club</h3></main>'''
ROOT = div.ROOTS['madrid_ciencia']
TARGET = div.same_site(ROOT, '/actividad/uno')


def page(html):
    return BeautifulSoup(html, 'html.parser')


def extract(html=DETAIL):
    return next(div.madrid(page(html)))


class Retrospective(TestCase):
    def test_inclusive_dates_and_context(self):
        for day in (START, END):
            row = extract()
            row['when'] = day
            self.assertEqual(div.reason(row, START, END), 'admitida')
        for change in [('30 Nov', '01 Dic'), ('30 Nov', '30 Sep'),
                       ('Estudiantes Bachillerato', 'Público universitario'),
                       ('Plazas disponibles', 'Actividad cancelada'),
                       ('Actividad presencial', 'Actividad virtual'),
                       ('Límites de la IA', 'El diseño en la era de la IA'),
                       ('Límites de la IA', 'Modelos financieros'),
                       ('Mesas redondas y conferencias', 'Cursos y talleres')]:
            self.assertNotEqual(div.reason(extract(DETAIL.replace(*change)), START, END), 'admitida')
        row = extract()
        row['organizer'] = 'organización ajena'
        self.assertEqual(div.reason(row, START, END), 'falta_prueba_organizer')

    def test_conferences_have_individual_date_and_title(self):
        html = '''<main>Imprimir Escuela ◷ 01/11/2026 a 07/11/2026:
            <h2 class="detail-title">Cicle d’IA</h2> Tipus d'activitat: Presencial: Taules rodones i conferències
            Tipus de públic: Estudiants ESO Orientat: Grups
            2/11/26 a les 19 h.: Conferència «Ètica i IA» 6/11/26 a les 19 h.: Conferència «Art medieval»
            On es celebra Lloc: Sala, Barcelona Necessita reserva</main>'''
        rows = list(div.setmana(page(html)))
        self.assertEqual([(r['when'].day,div.reason(r,START,END)) for r in rows],[(2,'admitida'),(6,'tema_sin_acreditar')])
        self.assertEqual(list(div.setmana(page(html.replace('Conferència «','Sessió «')))),[])

    def test_no_published_time_or_wrong_campus(self):
        self.assertIsNone(div.municipality({'place':'Aula Magna (Campus Rabanales)'}))
        self.assertIsNone(div.municipality({'place':'Campus de Rabanales'}))
        self.assertIsNone(div.municipality({'place':'Salón, 28012, Barcelona'}))
        self.assertEqual(div.municipality(extract()), 'Madrid')

    def test_talk_vs_workshop(self):
        import charlas
        self.assertTrue(charlas.is_presentation({'description':'A session by our student club'}))
        self.assertFalse(charlas.is_presentation({'description':'Taller práctico con una charla inicial'}))
        self.assertFalse(charlas.is_presentation({'description':'Concurso de ideas'}))

    def test_cafe_requires_same_day_title_organizer_and_scope(self):
        from estilos import norm
        html = '''<div class="bloque-detalle-cafe"><h1>Ciencia</h1>
            <p class="organizador">Centro Sur</p><div class="num-mesas">3 mesas</div></div>
            <div class="acordeon"><div class="card"><div class="card-header">Presencial
            <button>El futuro de la IA</button></div><p class="datos">Aula | 01/10/2026</p></div></div>'''
        key = norm('El futuro de la IA'), START
        proof = dict(title='El futuro de la IA',audience='Estudiantes ESO',stamp='1 de octubre',
                     body='Centro Sur Estudiantes ESO El futuro de la IA',path=['https://programa.es/'],
                     city=None,address='')
        for programs, accepted in [({key:proof},True), ({(key[0],END):proof},False),
                                   ({key:dict(proof,body='Otro Estudiantes ESO')},False), ({key:None},False)]:
            row = next(div.cafes(page(html), programs))
            self.assertEqual(div.reason(row,START,END)=='admitida',accepted)

    def test_capture_is_read_only_and_checked(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            c = lab.connect(root,False)
            with patch('estilos.fetch',return_value=(b'body',ROOT)):
                self.assertEqual(lab.Capture(c,False).get([ROOT]),'body')
            with patch('estilos.fetch',side_effect=AssertionError):
                ro = lab.connect(root,True)
                replay = lab.Capture(ro,True)
                self.assertEqual(replay.get([ROOT]),'body')
                with self.assertRaises(ValueError):
                    replay.get([TARGET])
                c.execute("UPDATE http SET content=x'00'")
                c.commit()
                with self.assertRaises(ValueError):
                    replay.get([ROOT])
                ro.close()
            c.close()

    def test_dedup(self):
        class Capture:
            roots=[]
            errors=[]
            get=None
        records = [('source',[ROOT,TARGET],[extract(),extract(DETAIL.replace('30 Nov','20 Nov'))])]
        with patch.object(lab,'discover',return_value=records):
            accepted, excluded = lab.evaluate(Capture(), START, END)
        self.assertEqual(len(accepted),1)
        self.assertEqual(excluded[0]['reason'],'repetida')

    def test_regular_cycle_repeats_and_withdrawals(self):
        for revised in (DETAIL.replace('Plazas disponibles','Actividad cancelada'), DETAIL.replace('30 Nov','29 Nov')):
            c = db.connect(':memory:')
            self.addCleanup(c.close)
            student.setup(c)
            src = {'url':ROOT,'adapter':'madrid_ciencia'}
            fixture = {ROOT:FORM, ROOT+'?field_tipo_de_actividad_target_id=88':LINK, TARGET:DETAIL}
            def fetch(url,binary=False):
                return fixture[url].encode(), url
            with patch('estilos.fetch',side_effect=fetch),patch('descubrir.today',return_value=START),patch(
                    'seguimiento.now',return_value=datetime(2026,10,1,tzinfo=timezone.utc)):
                for _ in range(2):
                    student.each(c,[src],student.watch)
                self.assertEqual(c.execute("SELECT COUNT(*) FROM events WHERE status='active'").fetchone()[0],1)
                self.assertEqual(c.execute("SELECT quote FROM evidence WHERE field_path='eligibility'").fetchone()[0],
                                 'Estudiantes Bachillerato Público general')
                fixture[TARGET]=revised
                for _ in range(2):
                    student.each(c,[src],student.watch)
                self.assertEqual([x[0] for x in c.execute('SELECT status FROM events')],['quarantine'])

    def test_past_sessions_never_enter_catalogue(self):
        c = db.connect(':memory:')
        self.addCleanup(c.close)
        student.setup(c)
        div.upcoming(c,[ROOT,TARGET],extract(),date(2026,12,1))
        self.assertEqual(c.execute("SELECT COUNT(*) FROM events").fetchone()[0],0)
        self.assertEqual(c.execute("SELECT COUNT(*) FROM review_queue").fetchone()[0],0)
