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

    def test_editorial_bootstrap_and_removals(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            feed,seed=(Path(tmp)/f for f in ('agenda.json','hackathons.json'))
            feed.write_text(json.dumps({'events':[dict(self.e,organizer='Web')]}))
            item=dict(self.e,name='Nombre corregido',art='art.svg',registration={'opens':'2098-01-01','status':'open'})
            seed.write_text(json.dumps([item]))
            with patch.object(s,'FEED',feed),patch.object(s,'SEEDS',(seed,)):
                s.seed(self.c)
                first=json.loads(self.c.execute('SELECT payload FROM events').fetchone()[0])
                self.assertEqual(first['name'],item['name'])
                self.assertEqual(first['organizer'],'Web')
                del item['art'],item['registration']['status']
                seed.write_text(json.dumps([item]))
                s.seed(self.c)
                second=json.loads(self.c.execute('SELECT payload FROM events').fetchone()[0])
                self.assertNotIn('art',second)
                self.assertNotIn('status',second['registration'])

    def test_recurrence_and_absence(self):
        items=[dict(self.e,start=day,end=day,type='Meetups',url='https://agenda.example/'+day)
               for day in ('2099-03-01','2099-03-08')]
        s.merge(self.c,items,'catalog',complete=True)
        s.merge(self.c,items,'catalog',complete=True)
        self.assertEqual(self.c.execute('SELECT count(*) FROM events').fetchone()[0],2)
        s.merge(self.c,items[:1],'catalog',complete=False)
        self.assertFalse(self.c.execute('SELECT 1 FROM source_events WHERE missing_since IS NOT NULL').fetchone())
        s.merge(self.c,items[:1],'catalog',complete=True)
        with patch.object(s,'today',return_value='2098-02-08'):
            s.merge(self.c,[],'other',complete=True)
            self.assertEqual(self.c.execute("SELECT COUNT(*) FROM events WHERE state='confirmed'").fetchone()[0],2)
            s.merge(self.c,items[:1],'catalog',complete=True)
            self.assertEqual(self.c.execute("SELECT COUNT(*) FROM events WHERE state='missing'").fetchone()[0],1)

    def test_reschedule_without_flag_and_ambiguous_page(self):
        current=dict(self.e,name='Encuentro Tech · Final',start='2099-02-01',end='2099-02-01')
        def page(day):
            return '<script type="application/ld+json">'+json.dumps({'@type':'Event','name':'Encuentro Tech',
                'startDate':day,'url':current['url']})+'</script>'
        new=page('2099-02-08')
        self.assertEqual(s.extract(current,new,current['url'])['start'],'2099-02-08')
        self.assertEqual(s.extract(current,new+page('2099-03-01'),current['url'])['start'],current['start'])

    def test_secondary_faq_timeout(self):
        import subprocess
        url='https://hackasturias.com/'
        html='<script type="application/ld+json">{"@type":"Event","name":"Encuentro Tech","startDate":"2099-02-01"}</script>'
        with patch.object(s.estilos,'fetch',side_effect=[(html,url),subprocess.TimeoutExpired('curl',9)]):
            event,error=s.check({'payload':json.dumps(dict(self.e,url=url))})
        self.assertIsNone(error)
        self.assertEqual(event['start'],'2099-02-01')

    def test_english_heading(self):
        e=dict(self.e,name='HackUPC')
        self.assertEqual(s.dated_heading(e,'<title>HackUPC 2099 | April 24-26</title>',
                                         'https://hackupc.com/')['end'],'2099-04-26')

    def test_rejected_link_cannot_return(self):
        rule=dict(url=self.e['url'],start='2099-01-02')
        with patch.object(s,'REVIEWS',[rule]):
            s.merge(self.c,[dict(self.e,**rule)],'discovery')
            self.assertEqual(self.c.execute('SELECT COUNT(*) FROM events').fetchone()[0],0)
            s.merge(self.c,[dict(self.e,start='2099-01-03')],'discovery')
            self.assertEqual(self.c.execute('SELECT COUNT(*) FROM events').fetchone()[0],1)

    def test_text_hash_and_literal_evidence(self):
        import evidencia,os
        quote='Encuentro Tech 2099-01-05'
        answer=dict(start='2099-01-05',end='2099-01-05',quote=quote)
        html='<p>'+quote+'</p>'
        with patch.dict(os.environ,OSIX_OLLAMA_MODEL='local'),patch.object(evidencia,'ask',return_value=answer) as ask:
            result,digest=evidencia.fallback(self.e,html,self.e['url'],s.today())
            self.assertEqual(result['start'],answer['start'])
            evidencia.fallback(self.e,html,self.e['url'],s.today(),digest)
            ask.assert_called_once()
            for field,value in [('start','2099-01-04'),('quote','Evento inventado')]:
                ask.return_value={**answer,field:value}
                unchanged,_=evidencia.fallback(self.e,html,self.e['url'],s.today())
                self.assertEqual(unchanged,self.e)

class OfficialPage(unittest.TestCase):
    def test_unique_same_day_and_city(self):
        event=dict(name='Python Madrid',city='Madrid',start='2099-01-02',url='https://dev.events/python')
        item={'@type':'Event','name':'Python Day','startDate':event['start'],'location':'Madrid, Spain','organizer':{'name':'Pythonistas'}}
        def inspect(items):
            html='<script type="application/ld+json">'+json.dumps(items)+'</script>'
            return s.extract(event,html,'https://python.example.org/',official=True).get('organizer')
        self.assertEqual(inspect([item]),'Pythonistas')
        self.assertIsNone(inspect([item,item]))
        self.assertIsNone(inspect([dict(item,location='Barcelona, Spain')]))
