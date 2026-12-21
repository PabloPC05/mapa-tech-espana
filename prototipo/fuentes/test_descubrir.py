import unittest
import descubrir

from descubrir import dated,events,parse,host

class DiscoveryTest(unittest.TestCase):
    def setUp(self):
        self.event={'@type':'EventSeries','name':'HackUDC','description':'Del 26 al 28 de febrero de 2099.',
            'location':{'address':{'addressLocality':'A Coruña','addressCountry':'ES'}}}
        self.url='https://hackudc.com/'
    def test_graph(self):
        self.assertEqual(list(events({'@graph':[self.event]})),[self.event])
        self.assertEqual(str(dated(self.event)[1]),'2099-02-28')
        self.assertEqual(parse(self.event,self.url)['type'],'Hackathons')
    def test_ignore(self):
        for changes in [{'eventStatus':'EventCancelled'},{'eventAttendanceMode':'OnlineEventAttendanceMode'},
                        {'url':'https://example.com'},{'startDate':'2020-03-01'},{'location':{'address':{'addressCountry':'PT'}}}]:
            self.assertIsNone(parse({**self.event,**changes},self.url))
    def test_missing(self):
        with self.assertRaises(ValueError):dated({'description':'Próximamente'})
        for url in ['file:///tmp/x','http://example.org','https://user@domain.org']:
            with self.assertRaises(ValueError):host(url)

class RegistrationTests(unittest.TestCase):
    def test_structured_dates_and_logos_are_independent(self):
        item = {
            'name': 'Hackathon de prueba', 'startDate': '2099-02-20',
            'location': [{'address': {'addressCountry': {'name':'España'}, 'addressLocality':'Madrid'}}],
            'offers': {'url':'/register', 'validFrom':'2099-01-03T08:00:00+01:00', 'validThrough':'2099-02-01'},
            'sponsor': [{'name':'Acme', 'logo':{'contentUrl':'/acme.svg'}}, {'name':'Beta','logo':'http://example.org/beta.svg'}],
        }
        record = descubrir.parse(item, 'https://example.org/hackathon')
        self.assertEqual(record['start'], '2099-02-20')
        self.assertEqual(record['registration'], {
            'opens':'2099-01-03', 'closes':'2099-02-01', 'url':'https://example.org/register',
            'source':'https://example.org/hackathon',
        })
        self.assertEqual(record['sponsors'], ['Acme', 'Beta'])
        self.assertEqual(record['sponsorLogos'], {'Acme':'https://example.org/acme.svg'})

    def test_links_keep_nested_labels(self):
        links = descubrir.Links('<a href="/jornada"><span>Hackathon universitario</span></a>').links
        self.assertEqual(links, [['/jornada', 'Hackathon universitario']])

    def test_registration_not_event_dates(self):
        item={'description':'Inscripciones del 1 al 5 de marzo de 2099.'}
        with self.assertRaises(ValueError):dated(item)
        self.assertEqual(descubrir.registration(item,'https://example.org/')['closes'],'2099-03-05')
        item['description']+=' Evento del 15 al 17 de marzo de 2099.'
        self.assertEqual(str(dated(item)[0]),'2099-03-15')

    def test_gdg_scan(self):
        from unittest.mock import patch
        import json
        url='https://gdg.community.dev/events/details/example/'
        data=dict(id=14,chapter_slug='gdg-madrid',chapter_title='GDG Madrid',url=url,
                  title='Encuentro',venue_city='Madrid',venue_name='Sede',venue_address='Calle 2',
                  venue_zip_code='28020',start_date_iso='2099-01-20',end_date_iso='2099-01-20',status='Published')
        html='<script id="__NEXT_DATA__">'+json.dumps({'props':{'pageProps':{'eventData':data}}})+'</script>'
        html+='Globals.eventInfo.tickets = [{"event":14,"visible":true,"sale_start_date":"2098-12-01"}];'
        with patch.object(descubrir,'fetch',return_value=(html,url)):
            event=descubrir.scan(url)[0][0]
        self.assertEqual(event['registration']['opens'],'2098-12-01')
        self.assertEqual(event['place']['postalCode'],'28020')
        self.assertEqual(event['place']['address'],'Calle 2')

    def test_partial_refresh(self):
        prior={'registration':{'opensLabel':'Sin concretar','closes':'2099-02-01'},
               'place':{'venue':'Primera sede','point':[0,0]}}
        after=descubrir.combine(prior,{'registration':{'opens':'2099-01-01'},'place':{'venue':'Nueva sede'}})
        self.assertEqual(after['registration'],{'opens':'2099-01-01','closes':'2099-02-01'})
        self.assertNotIn('point',after['place'])
        self.assertNotIn('place',descubrir.fields({'location':{'name':'Madrid, Spain','address':{
            'addressCountry':'ES','addressLocality':'Madrid'}}},'https://example.org/'))
