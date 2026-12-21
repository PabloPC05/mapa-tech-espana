import unittest

from geografia import CITIES, CITY_KEYS, coords, event_place


class GeografiaTest(unittest.TestCase):
    def locate(self, address):
        return event_place({'location': {'address': address}})

    def test_national_index(self):
        self.assertGreaterEqual(len(CITIES), 8131)
        for city in ('Fuenlabrada', 'Gandia', 'San Cristóbal de La Laguna',
                     'Vilanova i la Geltrú', 'San Vicente del Raspeig', 'Ceuta', 'Melilla'):
            self.assertEqual(self.locate({'addressLocality': city, 'addressCountry': 'ES'})[0], city)
        self.assertLess(CITIES['San Cristóbal de La Laguna'][0], -16)

    def test_aliases(self):
        for alias, city in [('La Coruña', 'A Coruña'), ('Seville', 'Sevilla'),
                            ('Palma de Mallorca', 'Palma'), ('Vitoria-Gasteiz', 'Vitoria'),
                            ('Donostia', 'San Sebastián'), ('Gandía', 'Gandia'),
                            ('Sant Vicent del Raspeig', 'San Vicente del Raspeig')]:
            self.assertEqual(self.locate({'addressLocality': alias, 'addressCountry': {'name':'España'}})[0], city)
        self.assertEqual(CITY_KEYS['madridspain'], 'Madrid')

    def test_strings(self):
        self.assertEqual(event_place({'location': 'Madrid, Spain'})[0], 'Madrid')
        self.assertEqual(self.locate({'addressLocality': 'Madrid, Spain'})[0], 'Madrid')
        city, location = self.locate('Av. de la Universidad, 28941 Fuenlabrada, Madrid, España')
        self.assertEqual(city, 'Fuenlabrada')
        self.assertEqual(location['address']['postalCode'], '28941')

    def test_postal(self):
        for city in ('Barrio sin identificar', None):
            address = {'addressLocality': city, 'addressCountry': 'ESP', 'postalCode': '03690'}
            self.assertEqual(self.locate(address)[0], 'San Vicente del Raspeig')
            self.assertEqual(coords(city, {'address':address}), CITIES['San Vicente del Raspeig'])
        self.assertEqual(self.locate({'postalCode': '15839', 'addressCountry':'ES'}), (None, {}))
        self.assertEqual(self.locate('Calle Mayor, 28941, Madrid, España')[0], 'Fuenlabrada')
        self.assertIsNone(coords(None, {'addressCountry':'US', 'postalCode':'28001'}))
        self.assertEqual(self.locate('Mieres, España'), (None, {}))
        self.assertEqual(self.locate('33600 Mieres, España')[0], 'Mieres (Asturias)')

    def test_country_required(self):
        for value in ('Madrid', 'Toledo, USA', {'addressLocality':'Madrid, Spain', 'addressCountry':'PT'},
                      {'postalCode':'28001'}, {'addressCountry':'US','postalCode':'28001'}):
            self.assertEqual(self.locate(value), (None, {}))
