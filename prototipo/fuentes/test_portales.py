import json
import unittest
from unittest.mock import patch

from portales import enriquecer, API


class Portales(unittest.TestCase):
    evento = dict(city='Sant Boi de Llobregat', place={
        'address':'1 Carrer del Castell, 08830 Sant Boi de Llobregat', 'postalCode':'08830'})
    portal = dict(type='portal', muni='Sant Boi de Llobregat', postalCode='08830',
                  address='CALLE CASTELL DEL 1, Sant Boi de Llobregat', portalNumber=1,
                  lng=2.0443, lat=41.3444)

    def consultar(self, datos, evento=None):
        with patch('portales.estilos.fetch', return_value=(json.dumps(datos), '')) as fetch:
            resultado = enriquecer(evento or self.evento)
            fetch.assert_called_once()
            return resultado

    def test_coincidencia_posterior_sin_mutar(self):
        nuevo = self.consultar([dict(self.portal, address='CALLE CASTELLO 1'), self.portal])
        self.assertNotIn('point', self.evento['place'])
        self.assertEqual(nuevo['place']['point'], [2.0443,41.3444])
        self.assertTrue(nuevo['place']['geo'].startswith(API))

    def test_inexactos(self):
        for cambios in [dict(type='callejero'), dict(muni='Madrid'), dict(postalCode='08831'),
                        dict(portalNumber=2), dict(address='CALLE CASTELL DEL 2'),
                        dict(address='PLAZA CASTELL DEL 1'), dict(extension='B'),
                        dict(noNumber=True), dict(lat=None), dict(lng=0,lat=0)]:
            with self.subTest(cambios=cambios):
                self.assertIs(self.consultar([dict(self.portal, **cambios)]), self.evento)

    def test_ambiguo(self):
        self.assertIs(self.consultar([self.portal, dict(self.portal,lng=2.05)]), self.evento)

    def test_omite_desconocidas_o_ya_localizadas(self):
        for cambios in [dict(point=[1,2]),dict(address='Por determinar'),dict(address='Calle Mayor'),
                        dict(postalCode='08831'),dict(address='Calle Mayor 5 bis')]:
            e = dict(self.evento, place=dict(self.evento['place'],**cambios))
            with patch('portales.estilos.fetch') as fetch:
                self.assertIs(enriquecer(e), e)
                fetch.assert_not_called()

    def test_errores_de_red_aislados(self):
        with patch('portales.estilos.fetch', side_effect=ValueError('robots')):
            self.assertIs(enriquecer(self.evento), self.evento)
        self.assertIs(self.consultar({'error': 'Sin resultados'}), self.evento)

    def test_sin_cp(self):
        e = dict(city='Madrid', place=dict(address='Calle de Cifuentes 5'))
        resultado = self.consultar([dict(self.portal, muni='Madrid', postalCode='28021',
                                        portalNumber=5, address='CALLE CIFUENTES 5, Madrid',
                                        lat=40.3484, lng=-3.6957)], e)
        self.assertEqual(resultado['place']['point'], [-3.6957,40.3484])
