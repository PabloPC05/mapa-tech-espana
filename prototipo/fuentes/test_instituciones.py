import importlib.util
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import conectores as c
import descubrir as d

SOURCES = {s['id']: s for s in json.loads(Path(__file__).with_name('instituciones.json').read_text(encoding='utf-8'))}


class Instituciones(unittest.TestCase):
    def test_comunidades_y_alias(self):
        for town, suffix in [('Barcelona', 'Catalunya'), ('Santiago de Compostela', 'Galicia'),
                             ('Bilbao', 'Euskadi'), ('Valencia', 'Comunitat Valenciana'),
                             ('Sevilla', 'Andalucía'), ('Madrid', 'Comunidad de Madrid')]:
            with self.subTest(town=town):
                self.assertEqual(c.local_city(town+', '+suffix), town)
        self.assertEqual(c.local_city('La Nave, Auditorio', 'Madrid'), 'Madrid')
        self.assertEqual(c.PROVINCES['islasbaleares'], '07')
        self.assertEqual(c.PROVINCES['coruna'], '15')
        self.assertIsNone(c.local_city('Barcelona, Andalucía'))
        self.assertIsNone(c.local_city('Madrid, Colombia', 'Madrid'))

    def test_fallback_solo_sala_acreditada(self):
        for source in SOURCES.values():
            if source['kind'] != 'ical':
                continue
            with self.subTest(source=source['id']):
                self.assertEqual(source.get('country'), 'ES')
                self.assertNotIn('city', source)
                for room in source['internal_venues']:
                    self.assertEqual(c.calendar_city(source, room), source['default_city'])
                    self.assertIsNone(c.calendar_city(source, room+', Argentina'))
                for unknown in ('Sala B', '', 'Córdoba, Argentina', 'Toledo, OH', 'Galería privada'):
                    self.assertIsNone(c.calendar_city(source, unknown))
                self.assertEqual(c.calendar_city(source, 'Santiago de Compostela, Galicia'), 'Santiago de Compostela')

    def test_fuente_fisica_tambien_en_la_web(self):
        item = dict(name='Angular distribution in particle physics', description='Simulation software',
                    startDate='2099-01-01', location='Madrid, Spain')
        self.assertIsNone(d.parse(item, 'https://agenda.ciemat.es/event/123/'))
        self.assertIsNotNone(d.parse(dict(item, name='Aprender Python'), 'https://agenda.ciemat.es/event/123/'))

    def test_temas(self):
        for term in ('Rust', 'Linux', 'Robótica', 'React', 'Angular', 'Vue', 'TypeScript', 'Java',
                     'C++', 'Go', 'Golang', 'PHP', 'Kotlin', 'Swift', 'Android', 'Docker',
                     'LLM', 'Agentes', 'Deep Learning', 'Big Data', 'Arduino', 'Raspberry Pi',
                     'Electrónica', 'WordPress', 'Drupal', 'Código abierto', 'Computación cuántica'):
            with self.subTest(term=term):
                self.assertTrue(d.relevant('Taller de '+term, ''))
        self.assertFalse(d.relevant('Congreso de comercio', 'Go to the website for more details'))
        self.assertFalse(d.relevant('Trust Day', ''))

    @unittest.skipUnless(importlib.util.find_spec('icalendar'), 'requiere icalendar')
    def test_indico_sin_pais_y_fisica(self):
        source = {'id': 'ciemat', 'kind': 'ical', 'url': 'https://agenda.ciemat.es/category/0/events.ics', 'country': 'ES', 'default_city': 'Madrid', 'internal_venues': ['E16/P0-14 - Aula Hedy Lamarr (Aulas)', 'Auditorio / Salón de actos. Margarita Salas (E01.S1.17) (CIEMAT, Madrid, Spain)'], 'computing_only': True}
        def events(name, room):
            payload = f"""BEGIN:VCALENDAR
VERSION:2.0
BEGIN:VEVENT
SUMMARY:{name}
DESCRIPTION:Simulation software and tools for developers
LOCATION:{room}
URL:https://agenda.ciemat.es/event/5747/
DTSTART;VALUE=DATE:20990512
END:VEVENT
END:VCALENDAR
"""
            with patch.object(c, 'fetch', return_value=(payload, '')):
                return list(filter(None, c.calendar(source)))
        room = source['internal_venues'][0]
        self.assertFalse(events('8th Technical Workshop on Fuel Cycle Simulation (TWoFCS2027)', room))
        self.assertFalse(events('Quantum Technologies Journal Club', room))
        self.assertFalse(events('Python', 'Toledo, OH'))
        self.assertEqual(events('Quantum Computing for High-Energy Physics', room)[0]['city'], 'Madrid')
        self.assertEqual(events('Machine Learning', 'Barcelona, Catalunya')[0]['city'], 'Barcelona')


if __name__ == '__main__':
    unittest.main()
