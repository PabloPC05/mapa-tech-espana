import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from organizaciones import generar


class Directorio(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)/'prototipo'
        sources = self.root/'fuentes'
        sources.mkdir(parents=True)
        for name in ('municipios.json','canales.json'):
            (sources/name).write_bytes(Path(__file__).with_name(name).read_bytes())
        self.base = dict(id='prueba',city='Madrid',status='confirmed',start='2027-01-02',
                         organizer='GDG Madrid',url='https://example.org/agenda')
        self.feed = dict(asOf='2027-01-01',updatedAt='2027-01-01T10:00:00Z',events=[])

    def rows(self,*events):
        result = generar(dict(self.feed,events=events),self.root)
        self.assertEqual(result['updatedAt'],self.feed['updatedAt'])
        return result['organizations']

    def test_channels(self):
        rows = self.rows(dict(self.base,city='Zaragoza',organizer='DotNetters Zaragoza'))
        self.assertEqual(len(rows),6)
        row = next(r for r in rows if r['name']=='DotNetters')
        self.assertEqual(row['kind'],'comunidad')
        self.assertEqual(row['eventIds'],['prueba'])
        self.assertEqual(row['region'],'Aragón')
        self.assertEqual(row['url'],'https://www.meetup.com/dotnetters/')
        self.assertEqual(len(row['coords']),2)

    def test_gdg_precedence_and_clean_start(self):
        chapter = dict(name='GDG Madrid',city='Madrid',url='https://gdg.community.dev/gdg-madrid/',
                       source='https://gdg.community.dev/chapters/')
        cache = self.root.parent/'datos'/'capitulos.json'
        cache.parent.mkdir()
        cache.write_text(json.dumps([chapter]))
        later = dict(self.base,id='otra',start='2027-02-01')
        rows = self.rows(later,self.base,self.base)
        self.assertIn(dict(chapter,kind='comunidad',region='Madrid',eventIds=['prueba','otra'],
                           coords=next(r['coords'] for r in rows if r['name']=='GDG Madrid')),rows)
        cache.unlink()
        (self.root/'organizaciones.json').write_text(json.dumps(dict(organizations=rows)))
        restored = next(r for r in self.rows() if r['name']=='GDG Madrid')
        self.assertEqual(restored['url'],chapter['url'])
        self.assertEqual(restored['eventIds'],[])

    def test_exclusions(self):
        for changes in [dict(status='cancelled'),dict(status='postponed'),dict(start='2026-01-01'),
                        dict(organizer='José J. Luis'),dict(organizer={'@type':'Person','name':'GDG Madrid'}),
                        dict(organizer=None,sponsors=['GDG Madrid']),dict(url='http://example.org'),
                        dict(url='javascript:alert(1)'),dict(city='Municipio desconocido')]:
            with self.subTest(changes=changes):
                self.assertEqual(len(self.rows(dict(self.base,**changes))),6)

    def test_municipality_and_source(self):
        org = {'@type':'Organization','name':'Red local','url':'https://example.org/'}
        row = next(r for r in self.rows(dict(self.base,organizer=org,city='Alicante',
                   status='pending',start=None)) if r['name']=='Red local')
        self.assertEqual(row['region'],'Comunidad Valenciana')
        self.assertEqual(row['source'],self.base['url'])
        self.assertEqual(row['url'],org['url'])
        self.assertEqual(row['kind'],'organizador')

    def test_multiple_organizers(self):
        names = ['Mobile World Capital Barcelona','Barça Innovation Hub','Metrica Sports']
        event = dict(self.base,id='morethanahack2027barcelona',city='Barcelona',organizer=' · '.join(names))
        rows = self.rows(event)
        self.assertCountEqual([row['name'] for row in rows if row['eventIds']],names)
