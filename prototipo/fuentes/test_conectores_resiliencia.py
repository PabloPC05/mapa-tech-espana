import datetime as dt
import importlib.util
import json
import subprocess
import unittest
from unittest.mock import patch

import conectores as c
import descubrir as d


class TestConectores(unittest.TestCase):
    def run_source(self, source, responses):
        with patch.object(c, 'CONFIG') as config, patch.object(c, 'fetch', side_effect=responses):
            config.read_text.return_value = json.dumps([dict(source, id='prueba')])
            return list(c.run())[0][3:]

    def test_meses_y_fichas_independientes(self):
        domain = 'https://gdg.community.dev/'
        source = dict(url=domain+'chapters/', kind='bevy', months=2, limit=14)
        chapters = [dict(country='Spain', url=domain+'gdg-lugo/')]
        xml = ''.join(f'<loc>{domain}events/details/google-gdg-lugo-presents-t{i}/</loc>' for i in range(3))
        event = dict(name='WTM Lugo', end='2099-01-01')
        responses = [('var localChapters = '+json.dumps(chapters), source['url']), (xml, ''),
                     ValueError('HTTP 404'), subprocess.TimeoutExpired('curl', 9),
                     subprocess.CalledProcessError(22, 'curl'), ('detalle', 'https://example.org')]
        with patch.object(d, 'gdg_event', return_value=event):
            rows, error = self.run_source(source, responses)
        self.assertEqual(rows, [event])
        self.assertTrue(error.startswith('Parcial:'))
        self.assertEqual(c.stats['prueba']['incidencias'], 3)
        self.assertEqual(c.stats['prueba']['leidos'], 3)

    def test_gdg_municipio_compuesto_y_cp(self):
        url = 'https://gdg.community.dev/events/details/google-gdg-lugo-presents-test/'
        data = dict(id=45, title='Python', url=url, chapter_title='GDG Lugo', status='Published',
                    venue_city='Lugo, Galicia', venue_address='Praza Maior', venue_zip_code='27001',
                    start_date_iso='2099-01-01', end_date_iso='2099-01-02')
        def read():
            body = json.dumps(dict(props=dict(pageProps=dict(eventData=data))))
            return d.gdg_event(f'<script id="__NEXT_DATA__">{body}</script>', url)
        self.assertEqual(read()['city'], 'Lugo')
        data['venue_city'] = ''
        self.assertEqual(read()['city'], 'Lugo')
        data['venue_country_code'] = 'PT'
        self.assertIsNone(read())

    def test_tribe_dia_actual_y_sede_vacia(self):
        row = dict(url='https://example.org/e', title='Meetup de Python',
                   venue=[], start_date='2031-02-01 19:00:00')
        source = dict(kind='tribe', url='https://example.org/api', city='Madrid')
        response = [(json.dumps(dict(events=[row], total_pages=1)), '')]
        with patch.object(d, 'today', side_effect=[dt.date(2031, 2, 1), dt.date(2031, 2, 2)]):
            rows, error = self.run_source(source, response)
            self.assertEqual(rows[0]['city'], 'Madrid')
            self.assertIsNone(error)
            self.assertEqual(self.run_source(source, response), ([], None))
            self.assertEqual(c.stats['prueba']['fecha_descartada'], 1)

    def test_ocgroups_pais(self):
        html = '<a href="/cncf/group/mad/event/xyz"><i class="icon-location"></i><span>Campus, Madrid, Spain</span></a>'
        with patch.object(c, 'calendar', return_value=[]) as ical:
            self.run_source(dict(kind='ocgroups', url='https://ocgroups.dev/explore'), [(html, '')])
            self.assertEqual(ical.call_args.args[0]['city'], 'Madrid')

    @unittest.skipUnless(importlib.util.find_spec('icalendar'), 'requiere icalendar')
    def test_sin_ubicacion_solo_presencial_y_ciudad_fija(self):
        body = """BEGIN:VCALENDAR
VERSION:2.0
BEGIN:VEVENT
SUMMARY:.NET Conf Zaragoza
DESCRIPTION:Evento presencial
URL:https://events.example.org/net
DTSTART;VALUE=DATE:20990101
END:VEVENT
END:VCALENDAR
"""
        source = dict(kind='ical', url='https://example.org/cal.ics', city='Zaragoza')
        rows, error = self.run_source(source, [(body, '')])
        self.assertIsNone(error)
        self.assertEqual(rows[0]['city'], 'Zaragoza')
        self.assertNotIn('place', rows[0])
        self.assertEqual(self.run_source(source, [(body.replace('presencial', 'online'), '')]), ([], None))

    @unittest.skipUnless(importlib.util.find_spec('recurring_ical_events'), 'requiere recurring-ical-events')
    def test_ical_regla_excepcion_sede_y_otra_web(self):
        body = """BEGIN:VCALENDAR
VERSION:2.0
BEGIN:VEVENT
UID:prueba
SUMMARY:Meetup de Kubernetes
LOCATION:Centro Cultural
URL:https://events.example.org/meetup
DTSTART;TZID=Europe/Madrid:20310101T150000
DTEND;TZID=Europe/Madrid:20310101T163000
RRULE:FREQ=MONTHLY
EXDATE;TZID=Europe/Madrid:20310201T150000
END:VEVENT
END:VCALENDAR
"""
        source = dict(kind='ical', url='https://example.org/cal.ics', city='Madrid')
        with patch.object(d, 'today', return_value=dt.date(2031, 1, 1)):
            rows, error = self.run_source(source, [(body, '')])
        self.assertIsNone(error)
        self.assertEqual([item['start'] for item in rows], ['2031-01-01', '2031-03-01'])
        self.assertEqual(rows[0]['url'], 'https://events.example.org/meetup')
        self.assertEqual(rows[0]['place']['address'], 'Centro Cultural')
        self.assertEqual(rows[0]['listingUrl'], source['url'])
        with patch.object(d,'today',return_value=dt.date(2031,1,1)):
            weekly,error=self.run_source(source,[(body.replace('MONTHLY','WEEKLY'),'')])
        self.assertIsNone(error)
        self.assertEqual(len(weekly),3)


class Ubicaciones(unittest.TestCase):
    def test_fuente_municipal(self):
        for address, expected in [
            ('Calle Valencia', 'Madrid'),
            ('Madrid International Lab', 'Madrid'),
            ('Calle Valencia, provincia de Barcelona, España', None),
            ('Centro Cultural, Calle Valencia, 13', 'Madrid'),
            ('Av. de América, 1, 28901 Getafe, Madrid, España', 'Getafe'),
            ('Centro, Alcobendas', 'Alcobendas'),
            ('Centro, Madrid, ES', 'Madrid'),
            ('Centro, Madrid, provincia de Barcelona', None),
            ('Centro, 08001 Madrid, España', None),
            ('Centro, Getafe, Barcelona, Spain', None),
            ('Centro, Barcelona, España', None),
        ]:
            with self.subTest(address=address):
                self.assertEqual(c.local_city(address, 'Madrid'), expected)

    def test_homonimos(self):
        for address, city in [
            ('Toledo, OH', 'Toledo'), ('Toledo OH', 'Toledo'),
            ('Toledo, Ohio, United States', 'Toledo'),
            ('Córdoba, Argentina', 'Córdoba'), ('Córdoba Argentina', 'Córdoba'),
            ('Medellín, Colombia', 'Medellín'), ('Plaza Mayor, Lima, Perú', 'Madrid')
        ]:
            with self.subTest(address=address):
                self.assertIsNone(c.local_city(address, city))

    @unittest.skipUnless(importlib.util.find_spec('icalendar'), 'requiere icalendar')
    def test_pais_en_tarjeta_o_calendario(self):
        source = dict(url='https://ocgroups.dev/explore', kind='ocgroups')
        for card, venue, expected in [
            ('Madrid', 'Centro, Madrid', []),
            ('Madrid', 'Centro, Madrid, Spain', ['Madrid']),
            ('Madrid, España', 'Centro', ['Madrid']),
            ('Madrid, España', 'Madrid, USA', []),
            ('Toledo', 'Toledo, OH', []),
            ('Córdoba, Argentina', 'Córdoba, Argentina', []),
            ('Sevilla, España', 'Sevilla, España', ['Sevilla']),
        ]:
            listing = f'<a href="/cncf/group/mad/event/xyz"><i class="icon-location"></i><span>{card}</span></a>'
            ics = f"""BEGIN:VCALENDAR
VERSION:2.0
BEGIN:VEVENT
SUMMARY:Meetup Kubernetes
LOCATION:{venue}
DTSTART;VALUE=DATE:20990101
END:VEVENT
END:VCALENDAR
"""
            with self.subTest(card=card, venue=venue), patch.object(c, 'fetch', side_effect=[(listing,''), (ics,'')]):
                self.assertEqual([x['city'] for x in c.ocgroups(source) if x], expected)

    def test_gdg_omite_pasadas_antes_del_limite(self):
        domain = 'https://gdg.community.dev/'
        source = dict(id='test', url=domain+'chapters/', kind='bevy', months=1, limit=1)
        chapter = 'var localChapters = '+json.dumps([dict(country='Spain', url=domain+'gdg-lugo/')])
        new, past = [domain+'events/details/google-gdg-lugo-presents-'+slug+'/' for slug in ['new','past']]
        xml = f'<loc>{new}</loc><loc>{past}</loc>'
        event = dict(name='WTM Lugo', end='2099-01-01')
        with patch.object(c, 'CONFIG') as config, patch.object(c, 'fetch', side_effect=[
                (chapter, source['url']), (xml, ''), ('details', new)]) as fetch, patch.object(
                    d, 'gdg_event', return_value=event):
            config.read_text.return_value = json.dumps([source])
            self.assertEqual(list(c.run(past_urls=[past.rstrip('/')]))[0][3:], ([event], None))
            self.assertEqual(fetch.call_args.args[0], new)
            self.assertEqual(c.stats['test']['pasadas_conocidas'], 1)


if __name__ == '__main__':
    unittest.main()
