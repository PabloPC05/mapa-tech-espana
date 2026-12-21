from unittest import TestCase
from event_schema import event_status, registration, schema, when


class EventSchema(TestCase):
    url = 'https://example.org/eventos/demo/'
    base = dict(name='Demo técnica', status='confirmed', start='2027-06-07',
                city='Madrid', place=dict(venue='Sala Norte', address='Calle Mayor 1', postalCode='28013'))

    def test_day_only(self):
        data = schema(self.base, self.url)
        self.assertEqual(data['startDate'], '2027-06-07')
        self.assertEqual(data['url'], self.url)
        self.assertEqual(data['location']['address']['postalCode'], '28013')
        self.assertEqual(when(self.base), '7 de junio de 2027')
        for field in ('offers','performer','organizer','endDate','previousStartDate'):
            self.assertNotIn(field, data)

    def test_incomplete(self):
        for changes in (dict(status='pending'), dict(start='2027-06'), dict(start=None),
                        dict(place=None), dict(place=dict(venue='Sala Norte')),
                        dict(place=dict(venue='Por determinar', address='Calle Mayor')),
                        dict(city=None), dict(conflict=True), dict(end='2027-01-01')):
            with self.subTest(changes=changes):
                self.assertIsNone(schema(dict(self.base, **changes), self.url))
        self.assertEqual(when(dict(start=None,expected='Marzo de 2027')), 'Marzo de 2027')

    def test_midnight_precision(self):
        row = dict(self.base, source_id='dev.events', startAt='2027-06-07T00:00:00.000+00:00')
        self.assertEqual(schema(row, self.url)['startDate'], row['start'])
        self.assertNotIn('00:00', when(row))
        row.update(source_id='official',startAt='2027-06-07T00:00:00+02:00')
        self.assertIn('00:00', when(row))

    def test_local_time(self):
        row = dict(self.base, startAt='2027-06-07T10:30Z', endAt='2027-06-07T11:00Z')
        self.assertIn('12:30–13:00', when(row))
        self.assertEqual(schema(row, self.url)['startDate'], '2027-06-07T12:30+02:00')
        row.update(coords=[-15.44,28.12], city='Las Palmas de Gran Canaria')
        self.assertIn('11:30–12:00', when(row))
        self.assertEqual(schema(row, self.url)['endDate'], '2027-06-07T12:00+01:00')

    def test_status(self):
        for state, human, machine in [('cancelled','Cancelado','EventCancelled'),
                                      ('postponed','Aplazado','EventPostponed')]:
            row = dict(self.base, status=state, previousStartDate='2027-05-01', registration={'status':'open'})
            data = schema(row, self.url)
            self.assertEqual(event_status(row), human)
            self.assertEqual(data['eventStatus'], 'https://schema.org/'+machine)
            self.assertEqual(data['startDate'], self.base['start'])
            self.assertNotIn('previousStartDate', data)
            self.assertNotIn('abierta', registration(row))
            self.assertIn('original', when(row))

    def test_reschedule(self):
        row = dict(self.base, previousStart='2026-04-04')
        self.assertNotIn('previousStartDate', schema(row, self.url))
        row['previousStartDate'] = '2027-05-01'
        data = schema(row, self.url)
        self.assertEqual(data['eventStatus'], 'https://schema.org/EventRescheduled')
        self.assertEqual(data['previousStartDate'], '2027-05-01')
        self.assertIn('1 de mayo de 2027', when(row))
        row['previousStartDate'] = row['start']
        self.assertNotIn('previousStartDate', schema(row, self.url))

    def test_registration(self):
        row = dict(self.base, registration=dict(status='preregistration',
                   opensLabel='Mayo de 2027', closes='2027-06-02'))
        label = registration(row)
        self.assertIn('Preinscripción', label)
        self.assertIn('Mayo de 2027', label)
        self.assertIn('2 de junio de 2027', label)
        self.assertNotIn('2 de junio', when(row))
        self.assertNotIn('offers', schema(row, self.url))

    def test_soldout(self):
        item=dict(self.base,registration=dict(url='https://example.org/tickets',status='soldout'))
        self.assertEqual(schema(item,self.url)['offers']['availability'],'https://schema.org/SoldOut')
