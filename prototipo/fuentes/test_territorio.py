from unittest import TestCase

from territorio import lugar


class Territorio(TestCase):
    def test_alias(self):
        for city, province, region in [
            ('Vitoria', 'Araba', 'País Vasco'),
            ('Vitoria-Gasteiz', 'Araba', 'País Vasco'),
            ('San Vicente del Raspeig', 'Alacant', 'Comunidad Valenciana'),
            ('Valencia', 'València', 'Comunidad Valenciana'),
            ('La Coruña', 'A Coruña', 'Galicia'),
            ('La Laguna', 'Santa Cruz de Tenerife', 'Canarias'),
            ('L’Hospitalet de Llobregat', 'Barcelona', 'Cataluña'),
        ]:
            with self.subTest(city=city):
                self.assertEqual(lugar(dict(city=city)), dict(region=region, province=province))

    def test_homonimos(self):
        self.assertEqual(lugar(dict(city='Sada')), dict(region=None,province=None))
        self.assertEqual(lugar(dict(city='Sada (Navarra)')), dict(region='Navarra',province='Navarra'))
        self.assertEqual(lugar(dict(city='Sada',region='Galicia')), dict(region='Galicia',province='A Coruña'))
        for code, province in [('15160','A Coruña'),('31491','Navarra'),('15999',None),('28001',None)]:
            with self.subTest(code=code):
                self.assertEqual(lugar(dict(city='Sada',place={'postalCode':code}))['province'],province)

    def test_codigo_documentado(self):
        for place in [{'address':{'postalCode':'08039'}},{'address':'Plaça Rosa dels Vents, 1, 08039 Barcelona'}]:
            self.assertEqual(lugar(dict(place=place)),dict(region='Cataluña',province='Barcelona'))
        self.assertEqual(lugar(dict(place={'postalCode':'08999'})),dict(region=None,province=None))

    def test_conflictos(self):
        self.assertEqual(lugar(dict(city='Madrid',region='Galicia')),dict(region='Galicia',province=None))
        self.assertEqual(lugar(dict(city='Madrid',place={'postalCode':'08039'})),dict(region=None,province=None))
        self.assertEqual(lugar(dict(city='Toledo',place={'addressCountry':'US'})),dict(region=None,province=None))

    def test_region_sin_ciudad(self):
        self.assertEqual(lugar(dict(region='Galicia',city=None,coords=None)),dict(region='Galicia',province=None))
        self.assertEqual(lugar(dict(city=None,coords=[2.19,41.36])),dict(region=None,province=None))
