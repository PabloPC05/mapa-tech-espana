import importlib.util
import json
import unittest
from unittest.mock import patch

import conectores as c


class Connectors(unittest.TestCase):
    def test_chapters(self):
        domain = 'https://gdg.community.dev/'
        source = dict(url=domain+'chapters/', months=1, limit=2)
        chapters = [dict(country=country, url=domain+'gdg-'+city+'/')
                    for country, city in [('Spain', 'lugo'), ('France', 'lyon')]]
        links = [domain+'events/details/google-gdg-'+city+'-presents-wtm/'
                 for city in ('lugo', 'lyon')]
        xml = ''.join(f'<loc>{url}</loc>' for url in links)
        event = dict(name='WTM Lugo', end='2099-01-01')
        with patch.object(c, 'fetch', side_effect=[
                ('var localChapters = '+json.dumps(chapters), source['url']),
                (xml, ''), ('details', links[0])]), patch.object(
                    c.descubrir, 'gdg_event', return_value=event) as parser:
            self.assertEqual(list(c.bevy(source)), [event])
            parser.assert_called_once_with('details', links[0])

    def test_wp(self):
        row = dict(url='https://example.org/hack', title='Hackathon de robótica',
                   venue=dict(city='Madrid'), start_date='2099-01-02 12:00:00')
        rows = [row, dict(row, status='private'), dict(row, title='Teatro de programación'),
                dict(row, venue=dict(city='Madrid', country='US'))]
        with patch.object(c, 'fetch', return_value=(json.dumps(dict(events=rows, total_pages=1)), '')):
            records = list(filter(None, c.tribe(dict(url='https://example.org/api'))))
            self.assertEqual([x['city'] for x in records], ['Madrid'])
            self.assertEqual(records[0]['startAt'], '2099-01-02T12:00:00')

    @unittest.skipUnless(importlib.util.find_spec('icalendar'), 'icalendar opcional')
    def test_ical(self):
        event = """BEGIN:VEVENT
SUMMARY:Taller de Python
URL:https://example.org/item
LOCATION:Campus Madrid
DTSTART;VALUE=DATE:20990101
DTEND;VALUE=DATE:20990103
CLASS:PUBLIC
END:VEVENT
"""
        data = ('BEGIN:VCALENDAR\nVERSION:2.0\n'+event+event.replace('PUBLIC','PRIVATE')
                +event.replace('CLASS:PUBLIC','STATUS:CANCELLED')+'END:VCALENDAR\n')
        with patch.object(c, 'fetch', return_value=(data, '')):
            records = list(c.calendar(dict(url='https://example.org/index.ics', city='Madrid')))
            self.assertEqual([x['end'] for x in records], ['2099-01-02'])

    def test_ocgroups(self):
        listing = '<a href="/cncf/group/mad/event/xyz"><div class="icon-location"></div><span>Campus, Madrid</span></a>'
        with patch.object(c, 'fetch', return_value=(listing, '')), patch.object(c, 'calendar', return_value=[]) as ical:
            list(c.ocgroups(dict(url='https://ocgroups.dev/explore')))
            self.assertEqual(ical.call_args.args[0]['url'], 'https://ocgroups.dev/cncf/group/mad/event/xyz/calendar.ics')


if __name__ == '__main__':
    unittest.main()
