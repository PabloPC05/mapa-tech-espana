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

    def test_fallos_aislados_y_municipio_anterior(self):
        import subprocess
        base = dict(country='Spain',city_name='Madrid')
        anterior = dict(name='GDG Cloud Español',city='Madrid',url='https://gdg.community.dev/cloud-espanol/',source=c.SOURCE)
        self.destino.write_text(json.dumps([anterior]))
        html = directorio(dict(base,url='/sin-titulo/'),dict(base,url='/sin-red/'),
                          dict(base,url='/cloud-espanol/',city_name='Localidad sin confirmar'),
                          dict(base,url='/gdg-madrid/'))
        with patch.object(c.estilos,'fetch',side_effect=[html,('<title>Error</title>','https://gdg.community.dev/sin-titulo/'),
                                                      subprocess.TimeoutExpired('curl',9)]):
            data = c.actualizar()
        self.assertIn(anterior,data)
        self.assertEqual({r['name'] for r in data},{'GDG Madrid','GDG Cloud Español'})
        self.assertEqual(json.loads(self.destino.read_text()),data)

    def test_women_techmakers_y_host(self):
        base = dict(country='Spain',city_name='Vigo')
        location = 'https://gdg.community.dev/wtm-vigo/'
        html = directorio(dict(base,url=location),dict(base,url='/otro-slug/'),
                          dict(base,url='//gdg.community.dev.ejemplo.org/gdg-vigo/'),
                          dict(base,url='https://gdg.community.dev@otro.org/gdg-vigo/'),
                          dict(base,url='/unsafe/'),dict(base,url='https://[malformada'))
        with patch.object(c.estilos,'fetch',side_effect=[html,
                    ('<title>Women Techmakers Vigo | Google Developer Groups</title>',location),
                    ('<title>Google Developer Groups WTM Galicia</title>','https://gdg.community.dev/otro-slug/'),
                    ('<title>GDG Madrid</title>','https://dominio-ajeno.es/unsafe/')]) as fetch:
            data = c.actualizar()
        self.assertEqual(fetch.call_count,4)
        self.assertEqual({r['name'] for r in data},{'Women Techmakers Vigo','WTM Galicia'})
