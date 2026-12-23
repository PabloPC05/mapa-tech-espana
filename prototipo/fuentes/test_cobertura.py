from datetime import datetime, timedelta, timezone
from unittest import TestCase
import sqlite3

import cobertura
import student

NOW = datetime(2026, 12, 24, tzinfo=timezone.utc)


class Coverage(TestCase):
    def setUp(self):
        self.c = sqlite3.connect(':memory:')
        self.c.executescript("""CREATE TABLE monitored(url,kind,last_ok);CREATE TABLE news_pages(url,last_read,result);
            CREATE TABLE universities(id,name);CREATE TABLE organizations(university_id,status);
            INSERT INTO universities VALUES(1,'UAB');INSERT INTO organizations VALUES(1,'active'),(1,'archived')""")

    def row(self, config, name):
        return next(r for r in cobertura.report(self.c, config, NOW) if r['universidad']==name)

    def test_census(self):
        rows = cobertura.census()
        self.assertEqual(sum(r['type']=='publica' for r in rows), 50)
        domains = [d for r in rows for d in r['domains']]
        self.assertEqual(len(domains), len(set(domains)))

    def test_state_of_each_source(self):
        name = 'Universitat Autònoma de Barcelona'
        config = dict(noticias=[dict(url='https://www.uab.cat/enginyeria/')],
                      directories=[dict(url='https://ajena.example/', university='UAB')])
        self.assertEqual(self.row(config, name)['noticias'], 'sin leer')
        self.c.execute('INSERT INTO news_pages VALUES(?,?,?)', ('https://www.uab.cat/x', NOW.isoformat(), 'failed'))
        self.assertEqual(self.row(config, name)['noticias'], 'sin leer')
        for days, state in [(0, 'viva'), (13, 'viva'), (14, 'parada')]:
            self.c.execute('DELETE FROM news_pages')
            self.c.execute('INSERT INTO news_pages VALUES(?,?,?)',
                           ('https://www.uab.cat/x', (NOW-timedelta(days=days)).isoformat(), 'index'))
            self.assertEqual(self.row(config, name)['noticias'], state)
        self.c.execute('INSERT INTO monitored VALUES(?,?,?)', ('https://ajena.example/', 'directory', NOW.isoformat()))
        row = self.row(config, name)
        self.assertEqual((row['asociaciones'], row['agenda'], row['colectivos']), ('viva', 'falta', 1))

    def test_similar_domain_is_not_the_university(self):
        domains = {'us.es': 'Sevilla'}
        self.assertIsNone(cobertura.owner('https://campus.es/', domains))
        self.assertEqual(cobertura.owner('https://www.etsii.us.es/', domains), 'Sevilla')

    def test_every_configured_university_is_in_the_census(self):
        names = {cobertura.estilos.norm(n) for r in cobertura.census() for n in (r['name'], *r.get('aliases', []))}
        used = {s['university'] for s in student.load()['directories'] if s.get('university')}
        self.assertEqual([u for u in used if cobertura.estilos.norm(u) not in names], [])
