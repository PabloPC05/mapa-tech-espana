from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import time
import unittest
from unittest.mock import patch

import estilos


def response(status, body=b'', etag=b'', redirect=b'', control=b'', vary=b''):
    return b'\n'.join((body, str(status).encode(), redirect, etag, control, vary))


class HttpCache(unittest.TestCase):
    url = 'https://sitio.example/agenda'

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for obj, attr, value in [(estilos, 'HTTP_CACHE', Path(tmp.name)),
                                 (estilos, 'cache', {}), (estilos, 'etags', {}),
                                 (estilos, 'policies', {}), (estilos, 'last', estilos.defaultdict(float))]:
            mock = patch.object(obj, attr, value)
            mock.start()
            self.addCleanup(mock.stop)
        for obj, attr, result in [(estilos.socket, 'gethostbyname', '8.8.8.8'),
                                  (estilos.time, 'sleep', None),
                                  (estilos,'limited_output', None)]:
            mock = patch.object(obj, attr, return_value=result)
            self.curl = mock.start()
            self.addCleanup(mock.stop)

    def test_transient_read_retry(self):
        import subprocess
        self.curl.side_effect=[response(404),subprocess.CalledProcessError(56,'curl'),response(200,b'OK')]
        self.assertEqual(estilos.fetch(self.url)[0],'OK')
        self.assertEqual(self.curl.call_count,3)

    def test_timeout_once_per_resource_and_no_retry_on_denial(self):
        import subprocess
        timeout=subprocess.CalledProcessError(28,'curl')
        self.curl.side_effect=[timeout,response(404),timeout,response(200,b'OK')]
        self.assertEqual(estilos.fetch(self.url)[0],'OK')
        self.assertEqual(self.curl.call_count,4)
        self.curl.side_effect=[response(429)]
        with self.assertRaisesRegex(ValueError,'429'):estilos.fetch(self.url+'-2')
        self.assertEqual(self.curl.call_count,5)
        with self.assertRaisesRegex(ValueError,'429'):estilos.fetch(self.url+'-3')
        self.assertEqual(self.curl.call_count,5)
        estilos.rate_path('sitio.example').unlink()
        self.curl.side_effect=[timeout,timeout]
        with self.assertRaises(subprocess.CalledProcessError):estilos.fetch(self.url+'-3')
        self.assertEqual(self.curl.call_count,7)

    def test_persistent_binary_and_text(self):
        body = b'\xff\nraw\n'
        self.curl.side_effect = [response(404), response(200, body, b'W/"v1"'), response(304)]
        self.assertEqual(estilos.fetch(self.url)[0], body.decode(errors='replace'))
        estilos.cache.clear()
        estilos.etags.clear()
        self.assertEqual(estilos.fetch(self.url, True), (body, self.url))
        self.assertIn('If-None-Match: W/"v1"', self.curl.call_args.args[0])
        self.assertEqual(estilos.etags[self.url], 'W/"v1"')

    def test_redirect_isolation(self):
        target = 'https://otro.example/agenda'
        self.curl.side_effect = [response(404), response(200,b'old',b'"a"'),
                                 response(302,redirect=target.encode()), response(404), response(200,b'new')]
        estilos.fetch(self.url)
        estilos.cache.clear()
        self.assertEqual(estilos.fetch(self.url), ('new', target))
        self.assertIn('If-None-Match: "a"', self.curl.call_args_list[2].args[0])
        for call in self.curl.call_args_list[3:]:
            self.assertNotIn('-H', call.args[0])

    def test_corruption_and_invalid_304(self):
        self.curl.side_effect = [response(404), response(200,b'v1',b'"a"'), response(304), response(304)]
        estilos.fetch(self.url)
        estilos.cache.clear()
        path = next(estilos.HTTP_CACHE.iterdir())
        path.write_bytes(path.read_bytes()+b'x')
        with self.assertRaisesRegex(ValueError, '304'):
            estilos.fetch(self.url)
        self.assertNotIn('-H', self.curl.call_args.args[0])
        self.assertFalse(path.exists())

    def test_bad_validator_retries_without_conditional_headers(self):
        self.curl.side_effect = [response(404), response(200,b'v1',b'"a"'),
                                 response(304,etag=b'"b"'),response(200,b'v2',b'"b"')]
        estilos.fetch(self.url)
        estilos.cache.clear()
        self.assertEqual(estilos.fetch(self.url)[0],'v2')
        self.assertIn('If-None-Match: "a"', self.curl.call_args_list[-2].args[0])
        self.assertNotIn('-H', self.curl.call_args.args[0])

    def test_prune_cache(self):
        for i in (0,1,16):
            path = estilos.HTTP_CACHE / (str(i).zfill(64))
            path.write_bytes(b'1234')
            os.utime(path, (time.time(),time.time()-i*86400))
        (estilos.HTTP_CACHE/'tmp').write_bytes(b'tmp')
        self.assertEqual(estilos.prune_cache(),1)
        self.assertEqual(estilos.prune_cache(max_bytes=4),1)
        self.assertEqual({p.name for p in estilos.HTTP_CACHE.iterdir()}, {'tmp','0'*64})

    def test_no_store_removes_validator(self):
        self.curl.side_effect = [response(404), response(200,b'v1',b'"a"'),
                                 response(200,b'v2',b'"b"',control=b'private, no-store'),
                                 response(200,b'v3')]
        estilos.fetch(self.url)
        estilos.cache.clear()
        self.assertEqual(estilos.fetch(self.url)[0], 'v2')
        self.assertFalse(list(estilos.HTTP_CACHE.iterdir()))
        self.assertEqual(estilos.fetch(self.url)[0], 'v3')
        self.assertNotIn('-H', self.curl.call_args.args[0])

    def test_revalidate_no_cache_after_304(self):
        self.curl.side_effect = [response(404), response(200,b'v1',b'"a"',control=b'no-cache'),
                                 response(304), response(200,b'v2',b'"b"',control=b'max-age=0'),
                                 response(304)]
        for expected in ('v1','v1','v2','v2'):
            self.assertEqual(estilos.fetch(self.url)[0], expected)
        self.assertIn('If-None-Match: "b"', self.curl.call_args.args[0])

    def test_cached_robots_do_not_override_errors(self):
        self.curl.side_effect = [response(200,b'User-agent: *\nAllow: /',b'"a"'), response(200,b'v1'),
                                 *(response(code) for code in (500,503,429))]
        estilos.fetch(self.url)
        for _ in range(3):
            estilos.policies.clear()
            with self.assertRaisesRegex(ValueError,'robots'):
                estilos.fetch(self.url)
        self.assertEqual(self.curl.call_count,5)

    def test_unavailable_robots_does_not_override_page_denial(self):
        for code in (401,403,404,410,451):
            estilos.policies.clear()
            self.curl.side_effect = [response(code), response(403)]
            with self.assertRaisesRegex(ValueError, 'HTTP 403'):
                estilos.fetch(self.url)

    def test_concurrent_revalidation(self):
        self.curl.side_effect = [response(404), response(200,b'v1',b'"a"'), response(304)]
        estilos.fetch(self.url)
        estilos.cache.clear()
        with ThreadPoolExecutor(8) as pool:
            result = list(pool.map(estilos.fetch, [self.url]*16))
        self.assertEqual(result, [('v1',self.url)]*16)
        self.assertEqual(self.curl.call_count,3)

    def test_domain_respects_retry_after(self):
        self.curl.side_effect=[response(404),response(429)+b'\nretry-after:1800',response(200,b'next')]
        with patch.object(estilos.time,'time',return_value=120000):
            with self.assertRaisesRegex(ValueError,'429'):estilos.fetch(self.url)
        with patch.object(estilos.time,'time',return_value=121799):
            with self.assertRaisesRegex(ValueError,'429'):estilos.fetch(self.url+'-2')
        self.assertEqual(self.curl.call_count,2)
        with patch.object(estilos.time,'time',return_value=121801):
            self.assertEqual(estilos.fetch(self.url+'-2')[0],'next')
