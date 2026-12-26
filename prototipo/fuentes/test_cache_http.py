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
                                  (estilos.subprocess, 'check_output', None)]:
            mock = patch.object(obj, attr, return_value=result)
            self.curl = mock.start()
            self.addCleanup(mock.stop)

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
                                 *(response(code) for code in (429,500,503))]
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

    def test_last_modified_without_etag(self):
        date = b'Tue, 22 Dec 2026 10:30:00 GMT'
        self.curl.side_effect = [response(404), response(200,b'primera',b'\t'+date),response(304)]
        estilos.fetch(self.url)
        estilos.cache.clear()
        self.assertEqual(estilos.fetch(self.url)[0],'primera')
        self.assertIn('If-Modified-Since: '+date.decode(), self.curl.call_args.args[0])
        self.assertNotIn(self.url,estilos.etags)

    def test_domain_lock_and_crawl_delay_cover_redirects(self):
        starts = []
        clock = [1000.]
        def response_at_start(args,**kwargs):
            starts.append(clock[0])
            if args[-1].endswith('/robots.txt'):
                return response(200,b'User-agent: *\nCrawl-delay: 3')
            if args[-1]==self.url:return response(302,redirect=b'/final')
            return response(200,b'OK')
        self.curl.side_effect = response_at_start
        estilos.time.sleep.side_effect = lambda n:clock.__setitem__(0,clock[0]+n)
        with patch.object(estilos.time,'monotonic',side_effect=lambda:clock[0]):
            with ThreadPoolExecutor(4) as pool:
                results = list(pool.map(estilos.fetch,[self.url,self.url+'-2']))
        self.assertEqual(len(results),2)
        self.assertEqual(starts,[1000.,1003.,1006.,1009.])
