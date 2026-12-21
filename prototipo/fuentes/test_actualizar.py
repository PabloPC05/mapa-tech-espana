import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import actualizar as a
import seguimiento as s

class Updates(unittest.TestCase):
    def setUp(self):
        self.c=s.db(':memory:')
        self.addCleanup(self.c.close)
        self.e=dict(name='Dev',type='Meetups',url='https://dev.events/a',city='Madrid',start='2099-01-10',end='2099-01-10')

    def test_timeout_does_not_remove_other_sources(self):
        s.merge(self.c,[self.e],'dev.events',complete=True)
        self.c.execute("UPDATE events SET checked='2026-01-01'")
        other=dict(self.e,name='Django',url='https://example.org/b')
        with patch.object(a,'dev_events',side_effect=TimeoutError),patch.object(
                a.descubrir,'run',return_value=[other]),patch('conectores.run',return_value=[]):
            for _ in range(4):a.full(self.c,{})
        self.assertEqual(self.c.execute('SELECT count(*) FROM events').fetchone()[0],2)
        self.assertEqual(self.c.execute("SELECT checked FROM events WHERE payload LIKE '%dev.events%'").fetchone()[0],'2026-01-01')
        self.assertFalse(self.c.execute("SELECT 1 FROM jobs WHERE name='full'").fetchone())
        self.assertFalse(self.c.execute('SELECT 1 FROM source_events WHERE missing_since IS NOT NULL').fetchone())

    def test_discovery_down_still_publishes_and_styles(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(a,'REPORT',Path(tmp)/'informe.json'),patch.object(
                s,'FEED',Path(tmp)/'agenda.json'),patch.object(s,'SEEDS',()),patch.object(
                a,'dev_events',return_value=[self.e]),patch.object(a.descubrir,'run',side_effect=RuntimeError),patch(
                'conectores.run',return_value=[]),patch.object(a.estilos,'update',return_value={}) as styles,patch.object(
                a.marcas,'update',return_value={}) as logos,patch.object(a.publicacion,'manifest'),patch.object(s,'ROOT',Path(tmp)):
            a.update(self.c,'full')
            self.assertEqual(s.read_feed()['events'][0]['name'],'Dev')
            self.assertTrue(a.REPORT.exists())
            styles.assert_called_once()
            logos.assert_called_once()

    def test_zero_alert(self):
        s.record_source(self.c,'index','catalog','',9)
        report={}
        a.ingest(self.c,report,'index','catalog','',[],complete=True)
        self.assertTrue(report['alertas'])
        self.assertEqual(self.c.execute('SELECT last_count FROM sources').fetchone()[0],9)

    def test_tick_refreshes_images_when_date_confirmed(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(a,'REPORT',Path(tmp)/'informe.json'),patch.object(
                s,'FEED',Path(tmp)/'agenda.json'),patch.object(s,'SEEDS',()),patch.object(s,'due_full',return_value=False),patch.object(
                a.estilos,'update',return_value={}) as styles,patch.object(a.marcas,'update',return_value={}) as logos,patch.object(
                a.publicacion,'manifest'),patch.object(s,'ROOT',Path(tmp)):
            s.put(self.c,dict(self.e,id='test',start=None,end=None))
            s.publish(self.c)
            with patch.object(s,'poll',side_effect=lambda c:s.put(c,dict(self.e,id='test'))):
                a.update(self.c,'tick')
            styles.assert_called_once()
            logos.assert_called_once()

    def test_lock_excludes_a_second_updater(self):
        import fcntl
        with tempfile.TemporaryDirectory() as tmp,patch.object(s,'DATA',Path(tmp)):
            with a.lock(),(s.DATA/'agenda.lock').open('a') as other:
                with self.assertRaises(BlockingIOError):
                    fcntl.flock(other,fcntl.LOCK_EX|fcntl.LOCK_NB)

    def test_calendar_empty_after_one(self):
        a.ingest(self.c,{},'series','ical','',[self.e],complete=True)
        a.ingest(self.c,{},'series','ical','',[],error='Timeout',complete=False)
        self.assertIsNone(self.c.execute('SELECT missing_since FROM source_events').fetchone()[0])
        a.ingest(self.c,{},'series','ical','',[],complete=True)
        self.assertEqual(self.c.execute('SELECT missing_since FROM source_events').fetchone()[0],s.today())
