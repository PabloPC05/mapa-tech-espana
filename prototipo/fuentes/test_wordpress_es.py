import datetime as dt
import importlib.util
import json
import unittest
from unittest.mock import patch

import conectores
import wordpress_es as wp

URL = 'https://www.meetup.com/grupo/events/123/'
ROW = dict(country='es', location='Madrid, Spain', type='meetup', url=URL,
           meetup='Comunidad WordPress Madrid', title='Taller de WordPress',
           timestamp=dt.datetime(2099, 1, 1, 23, tzinfo=dt.timezone.utc).timestamp(), tz_offset='3600')
DETAIL = {'@type':'Event', 'name':ROW['title'], 'url':URL, 'startDate':'2099-01-02T00:00:00+01:00',
          'endDate':'2099-01-02T02:00:00+01:00', 'location':{'name':'Sede',
          'address':{'addressCountry':'ES','addressLocality':'Madrid'}}}


def page(**changes):
    return '<script type="application/ld+json">'+json.dumps(dict(DETAIL,**changes))+'</script>', URL


def listing(*rows):
    return 'wporgGoogleMap["all-upcoming-map"] = '+json.dumps(dict(markers=rows))+';', wp.URL


class WordPress(unittest.TestCase):
    def test_fuentes_y_hora_local(self):
        with patch.object(wp.estilos, 'fetch', side_effect=[
                listing(ROW,dict(ROW,country='pt'),dict(ROW,url='https://externo.example/')),page()]):
            sid, kind, source, items, error = next(wp.run())
        self.assertIsNone(error)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]['start'], '2099-01-02')
        self.assertEqual(items[0]['detailSource'], URL)
        self.assertEqual(items[0]['listingUrl'], wp.URL)
        self.assertEqual(items[0]['place']['venue'],'Sede')
        self.assertEqual(wp.stats[sid]['aceptados'],1)

    def test_no_publicar_sin_confirmacion(self):
        for ficha in (page(eventStatus='EventCancelled'),page(eventAttendanceMode='OnlineEventAttendanceMode'),
                      page(startDate='2099-01-03'),page(location=dict(address=dict(addressCountry='PT')))):
            with patch.object(wp.estilos, 'fetch', side_effect=[listing(ROW),ficha]):
                self.assertEqual(next(wp.run())[3],[])

    def test_error_parcial(self):
        with patch.object(wp.estilos,'fetch',side_effect=[
                listing(ROW,dict(ROW,url=URL.replace('123','222'))),page(),ValueError('robots')]):
            result = next(wp.run())
        self.assertEqual(len(result[3]),1)
        self.assertIn('Parcial',result[4])

    def test_fuente_invalida(self):
        with patch.object(wp.estilos,'fetch',return_value=('sin mapa',wp.URL)):
            self.assertTrue(next(wp.run())[4])

    def test_gatherpress(self):
        html = ('<time datetime="2099-01-02T18:00:00+01:00"></time>'
                '<time datetime="2099-01-02T19:00:00+01:00"></time>'
                '<p class="wp-block-post-title">La Nave</p><div class="gatherpress--has-venue-address">'
                '<address class="gatherpress-venue-detail__address">Calle Mayor</address>')
        item = wp._ficha(html,wp.URL+'group/grupo/event/ficha/','Madrid','2099-01-02')
        self.assertEqual(item['location']['name'],'La Nave')

    @unittest.skipUnless(importlib.util.find_spec('icalendar'), 'icalendar opcional')
    def test_meetup_sin_location(self):
        feed = 'https://www.meetup.com/grupo/events/ical/'
        ics = """BEGIN:VCALENDAR
VERSION:2.0
NAME:Grupo
X-WR-CALNAME:Grupo
BEGIN:VEVENT
SUMMARY:Taller de WordPress
URL:https://www.meetup.com/grupo/events/123/
DTSTART;VALUE=DATE:20990102
END:VEVENT
END:VCALENDAR
"""
        source = dict(url=feed, city='Madrid')
        with patch.object(conectores,'fetch',side_effect=[(ics,feed),page()]):
            event, = conectores.calendar(source)
        self.assertEqual(event['organizer'],'Grupo')
        self.assertEqual(event['place']['venue'],'Sede')
        short=feed.replace('www.','')
        signed=ics.replace('www.meetup.com/','meetup.com/es-ES/').replace('SUMMARY:', 'UID:123\nSUMMARY:')
        with patch.object(conectores,'fetch',side_effect=[(signed,feed),page()]):
            captured,=conectores.calendar(dict(source,url=short,_capture=True))
            self.assertEqual(captured['_uid'],'123')
            self.assertEqual(captured['_detail'][0],URL)
            self.assertIn('Madrid',captured['_detail'][1])
        for town, expected in [('Getafe',1),('Barcelona',0)]:
            location=dict(name='Sede',address=dict(addressLocality=town,addressCountry='ES'))
            with patch.object(conectores,'fetch',side_effect=[(ics,feed),page(location=location)]):
                self.assertEqual(len(list(conectores.calendar(source))),expected)
        with patch.object(conectores,'fetch',side_effect=[(ics,feed),page(eventStatus='EventCancelled')]):
            self.assertEqual(list(conectores.calendar(source)),[])

    def test_marker_is_not_an_exact_venue(self):
        for lon in (-3.72, 12.5):
            row=dict(ROW,latitude=40.41,longitude=lon,title='WordPress\u200b')
            with patch.object(wp.estilos,'fetch',side_effect=[listing(row),page()]):
                item=next(wp.run())[3][0]
                self.assertEqual(item['name'],'WordPress')
                self.assertEqual('coordinateSource' in item,lon<0)
                self.assertNotIn('point',item['place'])
