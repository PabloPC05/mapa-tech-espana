"""Recortes de GPUL y SUGUS (23-12-2026). Mutaciones para conflictos y cambios."""
from datetime import date
import unittest
from unittest.mock import patch

from bs4 import BeautifulSoup
import canales
import db
import descubrir
import directorio
import estilos
import release
import seguimiento
import social
import student

GPUL = 'https://gpul.org'
BSKY = 'https://bsky.app/profile/gpul.org'
SUGUS = 'https://masto.es/@sugus'
KRITA = social.Post(SUGUS+'/117665786447935832','2026-11-23T12:36:55.282Z',
                    'Este jueves tenemos taller de krita en la facultad de Bellas Artes de la US.',())
LIBRE = social.Post(SUGUS+'/117517956254808878','2026-10-28T10:01:45.548Z',
                    'HOY, dia 28 de octubre a las 17:30, tenemos una charla de introducción al software libre '
                    'en el FABLAB de arquitectura en Reina Mercedes, siendo el ponente',())
HACK = social.Post('https://mastodon.social/@gpul_/117462672084797965','2026-10-18T15:42:16.063Z',
                   'Hacktoberfest 2026\nUn ano máis coorganizamos un pequeno evento polo hacktoberfest '
                   'xunto a Python Coruña e GDG A Coruña.\n📆 Sábado, 24 de outubro\n🕐 10:30 - 21:00',())
GIT = GPUL+'/eventos/2026/intro-git/'


class Social(unittest.TestCase):
    def setUp(self):
        self.c = db.connect(':memory:')
        self.addCleanup(self.c.close)
        student.setup(self.c)
        for obj,attr,value in [(descubrir,'today',date(2026,10,1)),(seguimiento,'today','2026-10-01'),
                               (student,'now','2026-12-23T10:00:00+00:00')]:
            clock = patch.object(obj,attr,return_value=value)
            clock.start()
            self.addCleanup(clock.stop)
        self.org = student.organization(self.c,(GPUL,'GPUL',None),'GPUL','Club','GPUL')
        student.channel(self.c,self.org,GPUL,GPUL)
        self.src = dict(name='GPUL',organization_id=self.org,kind='website',url=GPUL,
                        own_domain='gpul.org',depth=0,adapter='website',domain='gpul.org')

    def profiles(self,html):
        return list(social.profiles(self.c,self.src,(GPUL,'',BeautifulSoup(html,'html.parser'))))

    def posts(self,*posts):
        url = posts[0].url.rsplit('/',1)[0].removesuffix('/post')
        src = dict(self.src,url=url,home=GPUL,depth=1,adapter='social')
        return list(social.parse(self.c,src,posts))

    def events(self):
        return release.rows(self.c)['events']

    def test_solo_enlace_desde_portada(self):
        self.assertIsNone(directorio.kind(SUGUS))
        anchor = '<a href="'+BSKY+'"><span class="sr-only">Bluesky</span></a>'
        for html in ['<article>'+anchor+'</article>', '<footer class="team">'+anchor+'</footer>',
                     '<footer>'+anchor.replace('gpul.org','gpul.org/post/3my5wyqe4mc2l')+'</footer>',
                     '<footer>'+anchor.replace(BSKY,'https://t.me/+PrK44xhqJ9eP9ZUf')+'</footer>',
                     '<footer>'+anchor.replace(BSKY,'https://masto.example/@gpul_')+'</footer>',
                     '<footer>'+anchor+anchor.replace('gpul.org','other.org')+'</footer>']:
            self.assertFalse(self.profiles(html))
        src, = self.profiles('<footer>'+anchor+'</footer>')
        self.assertEqual(src['url'],BSKY)
        self.assertEqual(self.c.execute("SELECT source_url FROM evidence WHERE field_path='channel'").fetchone()[0],GPUL)
        self.src['depth'] = 1
        self.assertFalse(self.profiles('<footer>'+anchor+'</footer>'))

    def test_mastodon_solo_originales_publicos(self):
        profile = dict(id='116069593119611277',url=SUGUS)
        row = dict(id='117665786447935832',url=KRITA.url,account=profile,content='<p>'+KRITA.text+'</p>',
                   visibility='public',created_at=KRITA.published)
        rows = [dict(row,**change) for change in (dict(visibility='private'),dict(in_reply_to_id='123'),
                dict(account={'id':'123'}),dict(reblog=True),dict(url=LIBRE.url),dict(quote=True),{})]
        with patch.object(social,'api',side_effect=[profile,rows]):
            self.assertEqual(list(social.feed(SUGUS)),[KRITA])
        with patch.object(social,'api',return_value=dict(profile,url=BSKY)):
            with self.assertRaises(ValueError):
                list(social.feed(SUGUS))

    def test_bluesky_facetas_y_preferencia_de_ficha(self):
        actor = dict(handle='gpul.org',did='did:plc:test')
        record = {'$type':'app.bsky.feed.post','text':'#GPULSchool - Introdución ao control de versións con Git',
                  'createdAt':'2026-11-03T13:46:39Z',
                  'facets':[{'features':[{'$type':'app.bsky.richtext.facet#link','uri':GIT}]}]}
        post = dict(author=actor,uri='at://did:plc:test/app.bsky.feed.post/3mzfxyzhvxs2t',record=record)
        data = dict(feed=[dict(post=post,reason={}),dict(post=dict(post,record=dict(record,reply={}))),
                          dict(post=dict(post,author=dict(actor,handle='other.org'))),dict(post=post)])
        with patch.object(social,'api',return_value=data):
            p, = social.feed(BSKY)
        link, = self.posts(p)
        self.assertEqual((link['url'],link['adapter'],link['own_domain']),(GIT,'detail','gpul.org'))
        for target in ['https://luma.com/8guec93e','https://www.meetup.com/wordpresscoruna/events/313655369/',
                       'https://www.eventbrite.es/e/taller-1234']:
            with self.subTest(target=target):
                row, = self.posts(social.Post(HACK.url,HACK.published,HACK.text,(target,)))
                self.assertEqual(row['url'],target)
                self.assertFalse(self.events())

    def test_anuncios_y_privacidad(self):
        self.posts(HACK)
        self.posts(KRITA,LIBRE)
        self.assertEqual([e['start'] for e in self.events()],['2026-10-24','2026-10-28','2026-11-26'])
        self.assertEqual(self.events()[0]['endAt'],'2026-10-24T21:00')
        self.assertEqual(self.events()[1]['startAt'],'2026-10-28T17:30')
        proofs = dict(self.c.execute('SELECT field_path,quote FROM evidence WHERE source_url=?',(KRITA.url,)))
        self.assertEqual(proofs['start'],'Este jueves')
        self.assertEqual(proofs['publishedAt'],KRITA.published)
        self.assertFalse(self.c.execute("SELECT 1 FROM documents WHERE body LIKE '%ponente%'").fetchone())
        with patch.object(social,'ingest',side_effect=AssertionError):
            self.posts(KRITA,LIBRE)

    def test_fecha_incompleta_o_contradictoria(self):
        for text in ['Este lunes tenemos taller de krita','Este domingo tenemos taller de krita provisional',
                     'Pasado mañana tenemos taller de krita','Este jueves o mañana tenemos taller de krita',
                     'Fecha: 25 de noviembre de 2025','Fecha: jueves 25 de noviembre',
                     'Fecha: 20 de junio','Inscripción para el 25 de noviembre', 'Fecha: 24 al 27 de noviembre']:
            with self.subTest(text=text):
                self.assertIsNone(social.day_of(text,KRITA.published))
        self.assertEqual(social.day_of('Mañana tenemos taller de krita',KRITA.published).start,'2026-11-24')
        self.assertEqual(social.day_of('Fecha: 5 de enero',KRITA.published).start,'2027-01-05')
        self.assertIsNone(social.day_of(KRITA.text,'2026-11-23T23:30:00Z'))

    def test_difusion_recordatorio_y_dudas(self):
        for prefix in ['Difundimos. ','Asistimos. ','Oferta de prácticas. ','Aviso de examen. ',
                       'No organizamos. ','Organiza: otro club. ','Gracias a los ponentes. ']:
            self.posts(social.Post(KRITA.url,KRITA.published,prefix+KRITA.text,()))
        self.assertFalse(self.events())
        self.posts(social.Post(KRITA.url,KRITA.published,KRITA.text+' Otra sesión el 28 de noviembre.',()))
        self.assertFalse(self.events())
        self.assertEqual(self.c.execute('SELECT count(*) FROM review_queue').fetchone()[0],1)
        self.posts(KRITA)
        self.posts(social.Post(SUGUS+'/2','2026-11-24T11:00:00Z',KRITA.text,()))
        self.assertEqual(len(self.events()),1)

    def test_reprogramacion_y_cancelacion_de_una_sola_sesion(self):
        self.posts(KRITA)
        original, = self.events()
        self.posts(social.Post(SUGUS+'/2','2026-11-24T11:00:00Z','Taller de krita. Nueva fecha: 30 de noviembre.',()))
        new, = self.events()
        self.assertEqual((new['id'],new['start']),(original['id'],'2026-11-30'))
        self.posts(social.Post(SUGUS+'/3','2026-11-25T10:00:00Z','No cancelamos el taller de krita.',()))
        self.assertEqual(len(self.events()),1)
        self.posts(social.Post(SUGUS+'/4','2026-11-26T10:00:00Z','Cancelamos el taller de krita.',()))
        self.assertFalse(self.events())
        self.assertEqual(self.c.execute('SELECT state FROM events').fetchone()[0],'cancelled')

    def test_descubre_y_lee_desde_cola_con_cupo_y_sin_cache(self):
        profile = 'https://mastodon.social/@gpul_'
        html = '<footer><a href="'+profile+'"><span class="sr-only">Mastodon</span></a></footer>'
        account = dict(id='112252844515020001',url=profile)
        post = dict(id='117462672084797965',url=HACK.url,account=account,content=HACK.text,
                    visibility='public',created_at=HACK.published)

        def fetch(url,binary=False,*,volatile=False):
            import json
            if url==GPUL:
                return html,url
            if url.startswith('https://mastodon.social/api/v1/accounts/'):
                self.assertTrue(volatile)
                return json.dumps(account if 'lookup?' in url else [post]),url
            raise ValueError('HTTP 404')

        with patch.object(estilos,'fetch',side_effect=fetch) as get:
            with patch.object(social,'PROFILES_PER_CYCLE',0):
                canales.channels(self.c,{})
            self.assertFalse(self.events())
            self.c.execute("UPDATE organization_channels SET next_check_at=NULL")
            canales.channels(self.c,{})
            self.assertEqual(self.events()[0]['url'],HACK.url)
            self.c.execute("UPDATE organization_channels SET next_check_at=NULL")
            canales.channels(self.c,{})
            self.assertEqual(len([call for call in get.call_args_list if '/api/' in call.args[0]]),2)

    def test_cache_http_no_conserva_json_ni_etag(self):
        from test_cache_http import response
        with patch.object(estilos.socket,'gethostbyname',return_value='8.8.8.8'), \
             patch.object(estilos.subprocess,'check_output',return_value=response(200,b'{}',b'"social"')), \
             patch.object(estilos,'_store') as store, patch.object(estilos,'_cached') as read:
            self.assertEqual(estilos.request(BSKY,volatile=True)[0],'{}')
            store.assert_not_called()
            read.assert_not_called()
            self.assertNotIn(BSKY,estilos.cache)
            self.assertNotIn(BSKY,estilos.etags)

    def test_prevalece_web_y_no_vuelve_un_recordatorio(self):
        self.posts(KRITA)
        student.save_event(self.c,'web',dict(name='Introducción a krita',start='2026-11-26',
                           url='https://sugus.eii.us.es/2026/11/taller-krita2/',city='Sevilla',type='Talleres'),
                           self.org,(GPUL,'GPUL',None),dict(eligibility=('organizer','GPUL')))
        social.prefer_details(self.c)
        self.assertEqual([e['id'] for e in self.events()],['web'])
        self.posts(LIBRE)
        self.posts(social.Post(SUGUS+'/5','2026-10-28T11:00:00Z','Cancelamos la charla de introducción al software libre.',()))
        self.posts(social.Post(SUGUS+'/6','2026-10-28T12:00:00Z',LIBRE.text,()))
        self.assertEqual([e['id'] for e in self.events()],['web'])

    def test_dos_sesiones_y_cancelacion_ambigua(self):
        self.posts(KRITA)
        self.posts(social.Post(SUGUS+'/2','2026-11-30T12:00:00Z',KRITA.text,()))
        self.posts(social.Post(SUGUS+'/3','2026-12-01T10:00:00Z','Cancelamos el taller de krita.',()))
        self.assertEqual(len(self.events()),2)
        self.assertEqual(self.c.execute("SELECT reason FROM review_queue").fetchone()[0],'ambiguous_social')
