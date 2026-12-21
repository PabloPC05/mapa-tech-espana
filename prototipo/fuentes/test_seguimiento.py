import json
import unittest
from unittest.mock import patch
import seguimiento as s

class TestTracker(unittest.TestCase):
    def setUp(self):
        self.c=s.db(':memory:')
        self.addCleanup(self.c.close)
        self.e={'name':'Encuentro Tech','type':'Hackathons','city':'Madrid','url':'https://example.org','id':'evento','expected':'Pendiente'}

    def test_udc_roles(self):
        rows=[dict(name='Entidad',kind='collaborator'),dict(name='Empresa',kind='sponsor'),dict(name='Otra',kind='unknown')]
        with patch.object(s.estilos,'fetch',return_value=(json.dumps(dict(items=rows)),'')):
            item=s.udc_partners(self.e)
        self.assertEqual(item['sponsors'],['Empresa'])
        self.assertEqual(item['collaborators'],['Entidad'])

    def test_pending_to_confirmed(self):
        s.put(self.c,self.e)
        s.put(self.c,self.e)
        self.assertEqual(len(s.schedule(self.c)),1)
        item={'@type':'Event','name':'Encuentro Tech 2098','startDate':'2098-02-02','sponsor':[{'name':'Acme'},'Acme']}
        html='<script type="application/ld+json">'+json.dumps(item)+'</script>'
        with patch.object(s.estilos,'fetch',return_value=(html,self.e['url'])):s.poll(self.c)
        row=self.c.execute('select * from events').fetchone()
        self.assertEqual(row['state'],'confirmed')
        self.assertEqual(json.loads(row['payload'])['sponsors'],['Acme'])
        self.assertEqual(self.c.execute('select count(*) from history').fetchone()[0],2)
        self.assertFalse(s.schedule(self.c))

    def test_failure_retains_sponsors(self):
        s.put(self.c,{**self.e,'sponsors':['Acme']})
        with patch.object(s.estilos,'fetch',side_effect=TimeoutError):s.poll(self.c)
        row=self.c.execute('select * from events').fetchone()
        self.assertEqual(row['state'],'pending')
        self.assertEqual(json.loads(row['payload'])['sponsors'],['Acme'])
        self.assertEqual(row['error'],'TimeoutError')
        self.assertFalse(s.schedule(self.c))

    def test_no_guessing(self):
        for text in ['HackVigo marzo de 2099','HackVigo del 1 al 3 de enero de 2099 provisional','HackVigo del 2 al 4 de mayo de 2010']:
            e={**self.e,'name':'HackVigo'}
            self.assertEqual(s.dated_heading(e,'<title>'+text+'</title>','https://hackvigo.com/'),e)

    def test_sponsors_not_coorganizers(self):
        html='<section id="sponsors"><a class="sponsor-link" aria-label="Acme">Oro</a><a class="sponsor-link" aria-label="Universidad">Coorganiza</a></section>'
        self.assertEqual(s.sponsor_section(self.e,html,'https://hackasturias.com/')['sponsors'],['Acme'])

    def test_edition_isolation_and_reschedule(self):
        current={**self.e,'start':'2099-01-20','end':'2099-01-20'}
        def run(**fields):
            item={'@type':'Event','name':current['name'],**fields}
            html='<script type="application/ld+json">'+json.dumps(item)+'</script>'
            return s.extract(current,html,current['url'])
        self.assertEqual(run(startDate='2098-01-20',eventStatus='EventCancelled'),current)
        self.assertEqual(run(startDate='2099-03-12',eventStatus='EventRescheduled',
                             previousStartDate='2099-01-20')['start'],'2099-03-12')

    def test_view_and_news(self):
        s.put(self.c,self.e)
        s.put(self.c,{**self.e,'registration':{'opens':'2099-01-12'}})
        self.assertEqual(self.c.execute('SELECT registration_opens FROM event_details').fetchone()[0],'2099-01-12')
        self.assertEqual(s.news(self.c,self.e['id'])['labels'],['Inscripción'])
        self.assertEqual(s.upc_partners(self.e,'<title>HackUPC 2026</title><img src="/Sponsors/a.svg" alt="A">'),self.e)
