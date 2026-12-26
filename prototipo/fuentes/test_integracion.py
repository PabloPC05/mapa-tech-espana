"""Casos en los que intervienen a la vez ediciones, publicación y revisión."""
from datetime import date, datetime, timezone
from unittest import TestCase
from unittest.mock import patch
from bs4 import BeautifulSoup
import db, descubrir, operacion, release, revision, student

STAMP=datetime(2026,12,24,tzinfo=timezone.utc)


def page(url,text):
    return url,text,BeautifulSoup('<body>'+text+'</body>','html.parser')


class Integration(TestCase):
    def setUp(self):
        self.c=db.connect(':memory:')
        self.addCleanup(self.c.close)
        student.setup(self.c)
        clock=patch.object(descubrir,'today',return_value=date(2026,12,24))
        clock.start()
        self.addCleanup(clock.stop)

    def demo(self,i,extra='',**config):
        src=dict(id=f'e{i}',name=f'Demo{i}',city='Madrid',adapter='event',url=f'https://example.org/{i}',**config)
        student.event(self.c,src,page(src['url'],f'Demo{i} para estudiantes. Se celebra en Madrid. '
                                      f'Fecha: 5 de mayo de 2027.{extra}'))

    def events(self):
        return release.rows(self.c)['events']

    def test_contradictions_only_block_in_bulk(self):
        for i in range(4):self.demo(i)
        before=self.events()
        for i in range(2):self.demo(i,' Fecha: 9 de mayo de 2027.')
        self.assertEqual(len(self.events()),2)
        release.guard(self.c,'events',before,self.events(),STAMP)
        self.demo(2,' Fecha: 9 de mayo de 2027.')
        with self.assertRaisesRegex(ValueError,'30 %'):
            release.guard(self.c,'events',before,self.events(),STAMP)

    def test_unexplained_quarantine_blocks(self):
        for i in range(2):self.demo(i)
        before=self.events()
        self.c.execute("UPDATE events SET status='quarantine'")
        with self.assertRaisesRegex(ValueError,'30 %'):
            release.guard(self.c,'events',before,[],STAMP)

    def test_series_are_not_discoveries(self):
        for i in range(3):self.demo(i)
        self.c.execute("UPDATE events SET series_id='demo' WHERE id='e1'")
        config=dict(directories=[],startups=[],events=[dict(series='demo',published={'2027':['e0']})])
        self.assertEqual(operacion.classify(self.c,config)['events'],1)
        self.assertEqual(dict(self.c.execute("SELECT id,origin FROM origins WHERE collection='events'")),
                         dict(e0='manual',e1='series',e2='discovered'))

    def test_isolated_failure_keeps_cycle_complete(self):
        for errors,complete in [(1,True),(3,False)]:
            operacion.begin(self.c)
            self.c.executemany('INSERT INTO attempts VALUES(?,?,?)',
                               [(f'https://example.org/{i}','x','TimeoutError' if i<errors else None) for i in range(10)])
            run=operacion.result(self.c,{})
            self.assertEqual((run['completo'],run['fuentesFallidas']),(complete,errors))

    def test_university_ambience_counts(self):
        import ediciones
        quote='ambiente será mayoritariamente universitario'
        self.assertEqual(ediciones.audience('Abierto a todo el mundo. El '+quote+'.'),quote)
        for text in ('Se celebra en el campus universitario.','No es un ambiente universitario.',
                     'Organizado en la universidad, abierto a todo el mundo.'):
            self.assertIsNone(ediciones.audience(text),text)

    def test_human_quotes_cover_what_rules_miss(self):
        url='https://example.org/m'
        text='Retos Demo. Acude si eres estudiante de cualquier grado. Nos vemos en Madrid 5 de mayo de 2027.'
        self.c.execute("INSERT INTO submissions(id,url,kind,draft_json) VALUES('x',?,'event','{}')",(url,))
        fields=dict(tipo='event',nombre='Retos Demo',cita='si eres estudiante de cualquier grado',
                    ciudad='Madrid',fechas='5 de mayo de 2027')
        with patch.object(student,'document',return_value=page(url,text)):
            revision.approve(self.c,'alta:x','equipo','cita comprobada',fields)
        self.assertEqual([e['start'] for e in self.events()],['2027-05-05'])
        src=revision.approved(self.c,dict(directories=[],events=[],startups=[]))['events'][0]
        student.event(self.c,src,page(url,text.replace('5 de mayo','por confirmar')))
        self.assertFalse(self.events())
