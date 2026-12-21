import json
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import estilos
import publicacion

class Publicacion(unittest.TestCase):
    def test_hash_y_fallo_de_reemplazo(self):
        with TemporaryDirectory() as directory, patch.object(publicacion,'ROOT',Path(directory)):
            root=Path(directory)
            for name in ('agenda.json','paletas.json','marcas.json'):
                publicacion.atomic(root/name,b'{}')
            publicacion.manifest()
            manifest=json.loads((root/'manifest.json').read_text())
            self.assertEqual(manifest['files']['agenda.json']['sha256'],sha256(b'{}').hexdigest())
            with patch('os.replace',side_effect=OSError), self.assertRaises(OSError):
                publicacion.atomic(root/'agenda.json',b'[]')
            self.assertEqual((root/'agenda.json').read_bytes(),b'{}')
            self.assertEqual(len(list(root.iterdir())),4)

    def test_logos_publicados(self):
        for row in json.loads((publicacion.ROOT/'marcas.json').read_text()).values():
            if 'logo' not in row:continue
            self.assertRegex(row['logo'],r'^marcas/[a-zA-Z0-9_-]+\.webp$')
            data=(publicacion.ROOT/row['logo']).read_bytes()
            self.assertLessEqual(len(data),48000)
            self.assertEqual(data[8:12],b'WEBP')

class Robots(unittest.TestCase):
    def setUp(self):
        estilos.policies.clear()
        estilos.cache.clear()

    def test_redireccion_respeta_reglas(self):
        replies=[('',301,'/next'),('',302,'https://cdn.example/robots.txt'),('',308,'/robot'),
                 ('User-agent: *\nDisallow: /privado',200,''),('ok',200,'')]
        with patch.object(estilos,'request',side_effect=replies) as request:
            with self.assertRaises(ValueError):
                estilos.fetch('https://web.example/privado')
            self.assertEqual(estilos.fetch('https://web.example/agenda')[0],'ok')
            self.assertEqual(request.call_count,5)

    def test_fallo_cacheado(self):
        with patch.object(estilos,'request',return_value=('',429,'')) as request:
            for path in ('/a','/b'):
                with self.assertRaises(ValueError):
                    estilos.fetch('https://cache.example'+path)
            request.assert_called_once()

    def test_limite(self):
        with patch.object(estilos,'request',return_value=('',301,'/loop')) as request:
            with self.assertRaises(ValueError):
                estilos.fetch('https://loop.example/a')
            self.assertEqual(request.call_count,6)

    def test_redireccion_no_segura(self):
        with patch.object(estilos,'request',return_value=('',302,'http://other.example')) as request:
            with self.assertRaises(ValueError):
                estilos.fetch('https://secure.example/a')
            request.assert_called_once()

    def test_ip_no_publica(self):
        with patch.object(estilos.socket,'gethostbyname',return_value='127.0.0.1'), patch.object(estilos.subprocess,'check_output') as curl:
            with self.assertRaises(ValueError):
                estilos.fetch('https://local.example/agenda')
            curl.assert_not_called()

class Marcas(unittest.TestCase):
    def test_usa_edicion_del_evento(self):
        import marcas
        event=dict(id='hackdemo',name='HackDemo',start='2031-02-01')
        html='<img src="logo-hackdemo-2030.png"><img src="logo-hackdemo-2031.png">'
        with patch.object(marcas,'fetch',return_value=(b'png','https://hackdemo.example/logo-hackdemo-2031.png')) as fetch, patch.object(marcas,'image',return_value='demo.webp'):
            result=marcas.choose(event,html,'https://hackdemo.example/')
        self.assertEqual(result['logo'],'demo.webp')
        fetch.assert_called_once_with('https://hackdemo.example/logo-hackdemo-2031.png',True)
