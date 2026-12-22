"""Circuito directorio, canal, convocatoria y siguientes lecturas sin peticiones externas."""
import json,os
from datetime import datetime,timezone,date
from tempfile import NamedTemporaryFile
from unittest import TestCase
from unittest.mock import patch
from bs4 import BeautifulSoup
import agendas,charlas,db,panorama,release,student,symposium


def page(url,html):
    soup=BeautifulSoup(html,'html.parser')
    return url,student.plain(soup),soup


class Talks(TestCase):
    def setUp(self):
        for target in ['descubrir.today','seguimiento.today']:
            clock=patch(target,return_value=date(2026,12,22) if target.startswith('desc') else '2026-12-22')
            clock.start()
            self.addCleanup(clock.stop)
        self.c=db.connect(':memory:')
        self.addCleanup(self.c.close)
        student.setup(self.c)
        self.site='https://club.example.org/'
        self.directory='https://escuela.example.org/asociaciones/'
        self.org=student.organization(self.c,(self.directory,'Club de estudiantes',None),'Club','Club',
                                      'Club de estudiantes','UPC','Barcelona',[self.site])
        self.src=dict(self.c.execute("SELECT * FROM organization_channels").fetchone(),name='Club')
        self.url=self.site+'charla-ia'
        self.config=dict(events=[],directories=[dict(url=self.directory)],watch=[])
        self.row={'@type':'Event','name':'Charla de inteligencia artificial','url':self.url,
                  'startDate':'2027-02-01','endDate':'2027-02-01','organizer':{'name':'Club'},
                  'description':'Dirigida a estudiantes de informática',
                  'eventAttendanceMode':'https://schema.org/OfflineEventAttendanceMode',
                  'location':dict(name='Auditorio',address=dict(addressLocality='Barcelona',addressCountry='ES'))}
        guard=patch.dict(os.environ,{},clear=True)
        guard.start()
        self.addCleanup(guard.stop)

    def jsonld(self,**changes):
        item=dict(self.row,**changes)
        return page(item['url'],'<script type="application/ld+json">'+json.dumps(item)+'</script>')

    def test_scoped_agenda_and_novelty(self):
        slug=self.site+'agenda/'
        pages={self.site:page(self.site,'<a href="/agenda/">Activitats</a>'),
               slug:page(slug,'<a href="../charla-ia">Xerrada sobre IA</a>'),self.url:self.jsonld()}
        def cycle():
            previous=charlas.initial(self.c)
            with patch.object(student,'document',side_effect=pages.__getitem__):
                student.channels(self.c,self.config)
            charlas.observe_results(self.c,previous,student.now(),self.config)
            return charlas.metrics(self.c)['ultimo_ciclo']
        first=cycle()
        self.assertEqual(len(first['altas']),1)
        event=first['altas'][0]
        self.assertEqual((event['directorio'],event['canal'],event['ficha']),(self.directory,self.site,self.url))
        self.assertIn(slug,event['recorrido'])
        self.assertEqual(event['estado'],'nueva')
        self.assertTrue(event['ia'])
        self.assertEqual(cycle()['eventos'],{'redescubierta':1})
        other=self.site+'otra-charla'
        pages[slug]=page(slug,'<a href="../otra-charla">Charla de IA</a>')
        pages[other]=self.jsonld(url=other,startDate='2027-02-02',endDate='2027-02-02')
        self.assertEqual(cycle()['altas'][0]['estado'],'repeticion')
        self.assertEqual(charlas.metrics(self.c)['titulos'],1)
        fresh=self.site+'tercera-charla'
        pages[slug]=page(slug,'<a href="../tercera-charla">Hitzaldia</a>')
        pages[fresh]=self.jsonld(url=fresh,name='Hitzaldia sobre Linux')
        self.assertEqual(cycle()['altas'][0]['estado'],'nueva')
        self.assertEqual(charlas.metrics(self.c)['titulos'],2)

    def test_discovered_school_agenda_requires_eligibility(self):
        site='https://escuela.example.org/agenda'
        url=site+'/xerrada'
        doc=page(self.directory,'<a href="/agenda">Eventos</a><a href="https://other.example.org/">Agenda</a>')
        agendas.discover(self.c,dict(url=self.directory,adapter='fib'),doc)
        self.assertEqual(self.c.execute('SELECT count(*) FROM discovered_agendas').fetchone()[0],1)
        pages={site:page(site,'<a href="/agenda/xerrada">Charla de IA</a>'),
               url:self.jsonld(url=url,description='Entradas para estudiantes de la escuela')}
        with patch.object(student,'document',side_effect=pages.__getitem__):
            agendas.scan(self.c,self.config)
            self.assertFalse(release.rows(self.c)['events'])
            pages[url]=self.jsonld(url=url)
            agendas.scan(self.c,self.config)
            self.assertEqual([x['url']for x in release.rows(self.c)['events']],[url])

    def test_accounts_shared_official_and_paid_disabled(self):
        doc=page(self.site,'<footer><a href="https://twitter.com/club">X</a>'
                           '<a href="https://x.com/googledevgroups">GDG</a></footer>'
                           '<a href="https://twitter.com/intent/tweet">Share</a>')
        charlas.observe(self.c,self.src,doc)
        self.assertEqual([(h,k) for h,k,_ in charlas.ownership(self.c)],[('club','club'),('googledevgroups','global')])
        with patch.dict(os.environ,{'OSIX_X_BEARER_TOKEN':'test'}),patch.object(charlas,'recent') as call:
            charlas.signals(self.c,[self.src],self.fail)
            call.assert_not_called()
        other=student.organization(self.c,(self.directory,'Grupo B',None),'Grupo B','Club','Grupo B')
        charlas.links_in_card(self.c,other,self.directory,doc[2].select('a[href]'))
        self.assertEqual(dict((h,k)for h,k,_ in charlas.ownership(self.c))['club'],'shared')

    def test_x_needs_confirming_page(self):
        url='https://luma.com/abc'
        doc=page(self.site,'<footer><a href="https://x.com/club">X</a></footer>'
            '<blockquote class="twitter-tweet">Xerrada <a href="'+url+'">Más</a>'
            '<a href="https://x.com/club/status/123">post</a></blockquote>')
        for name,count in [('Otra entidad',0),('Club',1)]:
            with patch.object(student,'document',side_effect={self.site:doc,url:self.jsonld(url=url,organizer={'name':name})}.__getitem__):
                student.channels(self.c,self.config)
            self.assertEqual(len(release.rows(self.c)['events']),count)

    def test_offline_x_does_not_authorize_an_event(self):
        charlas.links_in_card(self.c,self.org,self.directory,page(self.site,'<a href="https://x.com/club">X</a>')[2].select('a'))
        post=dict(id='481',author_id='3',text='Charla de IA https://t.co/x',created_at=datetime.now(timezone.utc).isoformat(),
                  entities=dict(urls=[dict(url='https://t.co/x',expanded_url='https://luma.com/abc')]))
        results=[]
        with NamedTemporaryFile('w')as tmp:
            json.dump(dict(data=[post],includes=dict(users=[dict(id='3',username='Club')])),tmp)
            tmp.flush()
            with patch.dict(os.environ,{'OSIX_X_EXPORT':tmp.name}):
                charlas.signals(self.c,[],lambda src,target:results.append((src['x_signal'],target)))
        self.assertEqual(results,[('https://x.com/club/status/481','https://luma.com/abc')])
        self.assertFalse(release.rows(self.c)['events'])

    def test_request_only_is_not_a_session(self):
        row=dict(self.row,description='Actividad adecuada para público: ESO. PONENTE: A. Se acordará con el centro. '
            'ZONA GEOGRÁFICA Comunidad de Madrid FECHAS DISPONIBLES: 1 de febrero de 2027. Posibilidad de evento',
            location={'name':'Centro educativo'})
        charlas.school_offer(self.c,self.url,row)
        self.assertEqual(len(charlas.offers(self.c)),1)
        self.assertFalse(release.rows(self.c)['events'])
        charlas.school_offer(self.c,self.url,dict(row,eventStatus='EventCancelled'))
        self.assertFalse(charlas.offers(self.c))

    def test_languages_and_audiences(self):
        for label in ('Xerrada','Hitzaldia','Faladoiro','TALK','Seminari','Ponència'):
            self.assertEqual(panorama.category(label),'Charlas')
        for label in ('Intel·ligència artificial','adimen artifiziala','Intelixencia artificial','IA','AI','LLM'):
            self.assertTrue(charlas.AI.search(label))
        self.assertFalse(charlas.AI.search('Geometría en Italia'))
        self.assertFalse(symposium.audience_match('Dirigida a estudiantes y profesionales'))
        self.assertTrue(symposium.audience_match('Dirigida a estudiantes de telecomunicaciones'))

    def test_compare_to_public_version_is_not_a_cold_start(self):
        from medir_descubrimiento import contrast
        a=dict(id='a',url=self.url,type='Charlas',start='2027-02-01',city='Girona',name='Charla de IA')
        b=dict(a,id='b',url=self.url+'/b',name='Xerrada sobre Linux',type='Conferencias')
        past=[a,b]
        new=[a,dict(b,type='Charlas'),dict(a,id='c',start='2027-02-02'),
             dict(a,id='d',url=self.url+'/d',name='Xerrada sobre el clima')]
        result=contrast(past,new)
        self.assertEqual(result['eventos'],dict(redescubierta=1,reclasificada=1,repeticion=1,nueva=1))
        self.assertEqual((result['titulos_charlas'],result['titulos_ia']),(3,1))
