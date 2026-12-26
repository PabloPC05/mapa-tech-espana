"""Rotación, continuidad de la cola y salud por campus, sin acceso a red."""
from datetime import datetime, timedelta, timezone
from threading import Event
from time import monotonic
from unittest import TestCase
from unittest.mock import patch

import canales
import cobertura
import db
import estilos
import noticias
import operacion
import student
import turnos

NOW = datetime(2027,1,1,tzinfo=timezone.utc)
ROOT = 'https://www.uab.cat/'
OTHER = 'https://agenda.us.es/'


class Turns(TestCase):
    def setUp(self):
        self.c = db.connect(':memory:')
        self.addCleanup(self.c.close)
        student.setup(self.c)
        self.now = NOW
        clock = patch.object(student,'now',lambda:self.now.isoformat())
        clock.start()
        self.addCleanup(clock.stop)

    def test_round_robin_alias_and_subdomain(self):
        many = [dict(url=ROOT+str(i)) for i in range(80)]
        many.insert(0,dict(url='https://externa.example/',university='UAB'))
        many.append(dict(url=OTHER))
        self.assertEqual(list(turnos.alternate(many,turnos.campus))[:2],[many[0],many[-1]])
        self.assertGreater(turnos.quota(600,24),turnos.quota(89,24))

    def test_directory_rotation_and_recent_error(self):
        sources = [dict(adapter='directory',url=ROOT+str(i)) for i in range(300)]
        # Instalación nueva: el primer censo no se reparte entre varios días.
        self.assertEqual(len(turnos.directories(self.c,sources,NOW)),300)
        self.now = NOW-timedelta(days=30)
        for src in sources:student.monitored(self.c,src,('',None,None))
        self.now = NOW
        first = turnos.directories(self.c,sources,NOW)
        self.assertLess(len(first),12)
        for src in first:student.monitored(self.c,src,('',None,None))
        student.monitored(self.c,first[0],OSError())
        self.assertNotIn(first[0],turnos.directories(self.c,sources,NOW))
        self.assertIn(first[0],turnos.directories(self.c,sources,NOW+timedelta(hours=4)))
        self.assertNotIn(first[1],turnos.directories(self.c,sources,NOW+timedelta(days=5)))

    def test_first_census_continues_when_time_ran_out(self):
        sources = [dict(url=f'https://u{i}.es/grupos',adapter='directory') for i in range(80)]
        old = (NOW-timedelta(days=9)).isoformat()
        self.c.executemany("INSERT INTO monitored(url,kind,last_attempt) VALUES(?,'directory',?)",
                           [(s['url'],old) for s in sources[:67]])
        chosen = turnos.directories(self.c,sources,NOW)
        self.assertEqual({s['url'] for s in chosen},{s['url'] for s in sources[67:]})

    def test_only_reader_threads_and_deterministic_order(self):
        ready = Event()
        def fetch(src):
            if src['url']==ROOT:
                if not ready.wait(2):raise AssertionError('lectura en serie')
                return 'primero'
            ready.set()
            raise ValueError('fallo aislado')
        items = [dict(url=ROOT),dict(url=OTHER)]
        results = list(turnos.read(items,fetch))
        self.assertEqual(results[0],(items[0],'primero'))
        self.assertIsInstance(results[1][1],ValueError)

    def test_deadline_is_not_a_source_failure(self):
        cfg = dict(noticias=[dict(url=ROOT,channels={'wp':ROOT+'wp'})])
        with turnos.until(monotonic()-1),self.assertRaises(turnos.Deferred):
            noticias.refresh(self.c,cfg)
        self.assertEqual(self.c.execute('SELECT count(*) FROM news_pages WHERE last_read IS NULL').fetchone()[0],2)
        self.assertEqual(len(list(noticias.select(self.c,set()))),2)
        self.assertFalse(self.c.execute('SELECT * FROM source_state').fetchall())

    def test_links_survive_without_rereading_parent(self):
        student.organization(self.c,(ROOT,'Club',None),'Club','Club','Club',links=[ROOT])
        def fetch(url,binary=False):
            if url==ROOT:return ''.join(f'<a href="/eventos/{i}">Taller</a>' for i in range(4)),url
            if url.endswith('sitemap.xml'):return '<urlset/>',url
            return '<main>Sin fecha</main>',url
        with patch.object(estilos,'fetch',side_effect=fetch) as reader,patch.object(canales,'LIMIT',1):
            for _ in range(5):canales.channels(self.c,{})
        urls = [call.args[0] for call in reader.call_args_list]
        self.assertEqual(urls.count(ROOT),1)
        self.assertEqual(sum('/eventos/' in url for url in urls),4)
        self.assertFalse(self.c.execute('SELECT * FROM channel_pending').fetchall())

    def test_backlog_does_not_starve_a_new_call(self):
        student.organization(self.c,(ROOT,'Club',None),'Club','Club','Club',links=[ROOT])
        def fetch(url,binary=False):
            if url==ROOT:return ''.join(f'<a href="/archivo/eventos/{i}">Taller</a>' for i in range(20)),url
            if url.endswith('sitemap.xml'):return '<urlset/>',url
            return '<main>Sin fecha</main>',url
        with patch.object(estilos,'fetch',side_effect=fetch),patch.object(canales,'LIMIT',1):
            canales.channels(self.c,{})
        self.assertGreater(self.c.execute('SELECT count(*) FROM channel_pending').fetchone()[0],10)
        self.c.execute('UPDATE organization_channels SET next_check_at=NULL')
        root = self.c.execute('SELECT url FROM organization_channels').fetchone()[0]
        new = ROOT+'eventos/nuevo'
        def parse(c,src,doc,past):
            if src['url']==root:yield canales.linked(src,root,new,priority=0)
        with (patch.object(estilos,'fetch',side_effect=fetch) as reader,patch.object(canales,'LIMIT',4),
              patch.object(canales,'parse',side_effect=parse)):
            canales.channels(self.c,{})
        urls = [call.args[0] for call in reader.call_args_list]
        self.assertIn(new,urls)
        self.assertEqual(sum('/archivo/' in u for u in urls),3)

    def test_news_burst_and_published_without_stealing_turns(self):
        noticias.setup(self.c)
        for i in range(80):noticias.enqueue(self.c,ROOT+str(i),'article',ROOT)
        noticias.enqueue(self.c,OTHER,'rss')
        selected = list(noticias.select(self.c,set()))
        self.assertEqual(len(selected),81)
        self.assertIn(OTHER,[s['url'] for s in selected[:2]])

    def test_stalled_index_not_hidden_by_a_detail_or_another_school(self):
        cfg = dict(noticias=[dict(url=ROOT,channels={'rss':ROOT+'feed','wp':ROOT+'wp'})])
        noticias.setup(self.c)
        old = (NOW-timedelta(hours=26)).isoformat()
        turnos.observe(self.c,'noticias',ROOT+'feed',old,True)
        turnos.observe(self.c,'noticias',ROOT+'wp',old,True)
        for _ in range(3):turnos.observe(self.c,'noticias',ROOT+'wp',student.now(),False)
        noticias.enqueue(self.c,ROOT+'evento','article')
        self.c.execute("UPDATE news_pages SET result='verified',last_read=?",(student.now(),))
        with patch.object(student,'load',return_value=cfg):
            report = {}
            operacion.health(self.c,NOW,report)
        row = next(r for r in report['universidades'] if r['universidad']=='Universitat Autònoma de Barcelona')
        self.assertEqual(row['noticias'],'parada')
        self.assertEqual(row['frescura']['noticias']['horasMax'],26)
        self.assertEqual(row['frescura']['noticias']['sinResultados'],1)
        self.assertEqual(len(report['incidenciasUniversidades']),2)
        self.assertEqual(report['alertas'],report['avisosUnicos'])
        turnos.observe(self.c,'noticias',ROOT+'wp',student.now(),True)
        turnos.observe(self.c,'noticias',ROOT+'feed',student.now(),True)
        self.assertFalse(cobertura.incidents(cobertura.report(self.c,cfg,NOW),NOW,{})[0])

    def test_unchanged_rejection_skips_extraction(self):
        cfg = dict(noticias=[dict(url=ROOT)])
        noticias.setup(self.c)
        noticias.enqueue(self.c,ROOT+'noticia','article',ROOT)
        def read(row):
            return row['url'],student.BeautifulSoup('<main>Premios</main>','html.parser'),[]
        with patch.object(noticias,'read',side_effect=read),patch.object(noticias,'detail',return_value='discarded') as detail:
            noticias.refresh(self.c,cfg)
            self.c.execute("UPDATE news_pages SET next_read=NULL")
            self.assertEqual(noticias.refresh(self.c,cfg)['unchanged'],1)
            self.assertEqual(detail.call_count,1)
