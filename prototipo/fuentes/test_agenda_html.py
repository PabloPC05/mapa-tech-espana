import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import agenda_html
import seguimiento as s
from test_support import verify


class Ediciones(unittest.TestCase):
    def setUp(self):
        self.db = s.db(':memory:')
        self.addCleanup(self.db.close)
        self.row = dict(name='Tech <Madrid>', id='tech', url='https://example.org/tech',
                        type='Meetups', city='Madrid', start='2099-02-01', end='2099-02-01',
                        place={'venue':'Recinto', 'address':'Calle 1'})

    def test_estados(self):
        def read(row, state, **kw):
            data = dict(kw, name=row['name'], eventStatus=state, **{'@type':'Event'})
            return s.extract(row, '<script type="application/ld+json">'+json.dumps(data)+'</script>',row['url'])

        with TemporaryDirectory() as tmp, patch.object(s,'FEED',Path(tmp)/'agenda.json'):
            for state in ('EventCancelled','EventPostponed'):
                inactive = read(self.row, state, startDate=self.row['start'])
                s.put(self.db, inactive)
                verify(self.db, inactive["id"])
                s.merge(self.db,[self.row],'ical',complete=True)
                feed = s.snapshot(self.db)
                self.assertEqual(feed['events'],[])
                self.assertEqual(len(feed['cancelled']),1)
                agenda_html.generate(feed,Path(tmp))
                path = Path(tmp)/'agenda/eventos/tech/index.html'
                self.assertIn('schema.org/'+state,path.read_text())
                self.assertIn('Tech &lt;Madrid&gt;',path.read_text())
            new = read(inactive,'EventRescheduled',startDate='2099-03-04',previousStartDate='2099-02-01')
            s.put(self.db,new)
            verify(self.db, new["id"])
            feed = s.snapshot(self.db)
            self.assertEqual(feed['cancelled'],[])
            self.assertEqual(feed['events'][0]['previousStartDate'],'2099-02-01')
            agenda_html.generate(feed,Path(tmp))
            self.assertIn('schema.org/EventRescheduled',path.read_text())
            agenda_html.generate({'events':[]},Path(tmp))
            self.assertFalse(path.exists())

    def test_campos_de_dos_fuentes(self):
        original = dict(self.row,place={'venue':'Recinto'},registration={'status':'open'})
        s.merge(self.db,[original],'dev.events')
        richer = dict(self.row,url='https://example.org/otra',registration={'closes':'2099-01-31'},sponsors=['Entidad'])
        s.merge(self.db,[richer],'otra')
        item = json.loads(self.db.execute('SELECT payload FROM events').fetchone()[0])
        self.assertEqual(item['sponsors'],['Entidad'])
        self.assertEqual(item['place']['address'],'Calle 1')
        self.assertEqual(item['registration']['closes'],'2099-01-31')
        self.assertEqual(item['url'],original['url'])

    def test_cambio_tipo(self):
        self.assertEqual(s.editorial({'x':'anterior'},{'x':1},{'x':{'a':False}}),{'x':{'a':False}})

    def test_municipio_corregido(self):
        s.put(self.db,dict(self.row,source_id='dev.events'))
        s.merge(self.db,[dict(self.row,city='Getafe')],'dev.events',complete=True)
        self.assertEqual(self.db.execute('SELECT count(*) FROM events').fetchone()[0],1)
        self.assertEqual(json.loads(self.db.execute('SELECT payload FROM events').fetchone()[0])['city'],'Madrid')
