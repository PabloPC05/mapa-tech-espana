import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import capitulos as c


def directorio(*filas):
    return '<script>var localChapters = '+json.dumps(filas)+';</script>', c.SOURCE


class Capitulos(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.destino = Path(tmp.name)/'capitulos.json'
        destino = patch.object(c, 'OUTPUT', self.destino)
        destino.start()
        self.addCleanup(destino.stop)

    def test_solo_municipios_verificados(self):
        fila = dict(country='Spain', city='Seville, Andalusia', url='/gdg-sevilla/')
        html = directorio(fila, fila, dict(fila, country='France', url='/gdg-paris/'),
                          dict(fila, city='La Rioja, La Rioja', url='/gdg-la-rioja/'),
                          dict(fila, url='https://otra.example/gdg-sevilla/'))
        with patch.object(c.estilos, 'fetch', return_value=html) as fetch:
            datos = c.actualizar()
            fetch.assert_called_once_with(c.SOURCE)
        self.assertEqual(datos, [dict(city='Sevilla', name='GDG Sevilla',
                                      url='https://gdg.community.dev/gdg-sevilla/', source=c.SOURCE)])
        self.assertEqual(datos, json.loads(self.destino.read_text()))

    def test_distintos_capitulos_en_la_misma_ciudad(self):
        url = 'https://gdg.community.dev/gdg-cloud-espanol/'
        html = directorio(dict(country='Spain', city_name='Madrid', url='/gdg-madrid/'),
                          dict(country='Spain', city_name='Madrid', url=url))
        ficha = '<title>Google Developer Groups GDG Cloud Espa&ntilde;ol\n</title>', url
        with patch.object(c.estilos, 'fetch', side_effect=[html, ficha, html]) as fetch:
            datos = c.actualizar()
            self.assertEqual(c.actualizar(), datos)
            self.assertEqual(fetch.call_count, 3)
        self.assertEqual({x['name'] for x in datos}, {'GDG Madrid', 'GDG Cloud Español'})

    def test_conservar_ante_error(self):
        self.destino.write_text('[]')
        for fallo in (('sin marcador', c.SOURCE), ('var localChapters = [', c.SOURCE),
                      directorio(), OSError('red')):
            with patch.object(c.estilos, 'fetch', side_effect=[fallo]):
                with self.assertRaises((ValueError, OSError)):
                    c.actualizar()
            self.assertEqual(self.destino.read_text(), '[]')
