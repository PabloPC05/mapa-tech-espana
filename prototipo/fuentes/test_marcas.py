from datetime import date, timedelta
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import json
import marcas
import publicacion


class Marcas(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for module in (marcas, publicacion):
            change = patch.object(module, 'ROOT', self.root)
            change.start()
            self.addCleanup(change.stop)

    def test_age(self):
        url = 'https://demo.example/'
        event = dict(id='demo',name='Demo',type='Hackathons',url=url)
        for age in (6,7):
            item = dict(source=url,attempted=True,checked=str(date.today()-timedelta(days=age)))
            (self.root/'marcas.json').write_text(json.dumps(dict(demo=item)))
            with patch.object(marcas,'fetch',return_value=('',url)) as fetch:
                marcas.update(rows=[event],palettes={},write=False)
                self.assertEqual(fetch.call_count,int(age==7))

    def test_prune(self):
        folder = self.root/'marcas'
        folder.mkdir()
        data = b'RIFF____WEBPtest'
        suffix = '-' + sha256(data).hexdigest()[:16] + '.webp'
        for key in ('asturias','fixed','used','old'):
            (folder/(key+suffix)).write_bytes(data)
        (folder/'manual.webp').write_bytes(data)
        (folder/('another'+suffix)).write_bytes(b'unrelated')
        (folder/('linked'+suffix)).symlink_to(folder/'manual.webp')
        (self.root/'identidad.js').write_text('marcas/fixed'+suffix)
        for name in ('agenda','paletas','marcas'):
            (self.root/(name+'.json')).write_text('{}')
        publicacion.manifest()
        (self.root/'marcas.json').write_text(json.dumps({'demo':{'logo':'marcas/used'+suffix}}))
        self.assertEqual(marcas.prune(),0)
        publicacion.manifest()
        self.assertEqual(marcas.prune(),1)
        self.assertFalse((folder/('old'+suffix)).exists())
        self.assertEqual(len(list(folder.iterdir())),6)

    def test_cairo_aspect_ratio(self):
        try:
            from PIL import Image
            import cairosvg
        except (ImportError,OSError):
            self.skipTest('Se requieren Pillow y CairoSVG para la conversión opcional')
        with patch.object(marcas.shutil,'which',return_value=None):
            path = marcas.image(b'<svg xmlns="http://www.w3.org/2000/svg" width="100" height="50"><rect width="100" height="50"/></svg>', 'example')
        with Image.open(self.root/path) as logo:
            self.assertEqual(logo.width,2*logo.height)
