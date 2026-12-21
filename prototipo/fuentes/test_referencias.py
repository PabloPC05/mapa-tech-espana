import unittest

from referencias import referencias


class ReferenciasTest(unittest.TestCase):
    def test_valencia_via_alicante(self):
        ficha = 'https://www.eventbrite.es/e/tuesday-artificial-intelligence-talks-for-digital-nomads-expats-tickets-2006071345396'
        lista = 'https://www.eventbrite.es/b/spain--alicante/science-and-tech/'
        datos = dict(url=ficha, detailSource=lista, listingUrl=lista,
                     registration={'source': ficha}, place={'source': lista})
        self.assertEqual(referencias(datos), [
            ('Plataforma · Eventbrite', ficha), ('Listado de terceros · Eventbrite', lista)])

    def test_sede_especifica(self):
        sede = 'https://globalgamejam.org/jam-sites/2027/ggj27-machanguito-jam-2027-tenerife'
        refs = referencias(dict(url='https://www.acadevi.es/global-game-jam/', venueSource=sede))
        self.assertEqual(refs[0][1], sede)

    def test_fuente_contrastada(self):
        web = 'https://www.nerdearla.com/sp/'
        ficha = 'https://dev.events/conferences/nerdearla-espana-2027-0yrnpb9m'
        refs = referencias(dict(url=ficha, detailSource=web))
        self.assertEqual(refs, [('Fuente oficial', web), ('Listado de terceros · dev.events', ficha)])

    def test_no_presuponer_oficialidad(self):
        url = 'https://example.org/hackathon'
        self.assertNotIn('oficial', referencias(dict(url=url, origin='example.org'))[0][0])
        self.assertEqual(referencias(dict(officialUrl=url, url=url+'/')), [('Fuente oficial', url)])
        self.assertNotIn('oficial', referencias(dict(url='https://hackudc.com/articulo'))[0][0])

    def test_descarta_enlaces_invalidos_y_api(self):
        self.assertEqual(referencias({'references': ['http://example.org', 'javascript:alert(1)',
            'https://hackudc.com@otro.es', 'https://[', 'https://example.org/wp-json/feed',
            'https://example.org/a\nb', None, {}]}), [])

    def test_duplicados_y_consulta(self):
        url = 'https://example.org/?event=1'
        urls = referencias(dict(url=url, references=[url, 'https://example.org/?event=2']))
        self.assertEqual(len(urls), 2)
