"""Pruebas de directorio a publicación sin red y sin fichas iniciales."""
from datetime import datetime, date, timezone, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import json
import socket

import agendas, charlas, db, oncef, rastreo, recuperacion, red_estudiantil, red_nacional
import release, student, symposium, worker
from test_agendas import page

HOME='https://centros.example.org/'
TALKS=HOME+'lista-de-charlas/'
DATES=HOME+'lista-de-actividades/'
CAMPUS='https://www.universidad.es/'
INDEX='https://agenda.universidad.es/sitemap.xml'


class Autonomia(TestCase):
    def setUp(self):
        self.c=db.connect(':memory:')
        self.addCleanup(self.c.close)
        student.setup(self.c)
        self.enterContext(patch('descubrir.today',return_value=date(2026,12,23)))
        self.enterContext(patch('seguimiento.today',return_value='2026-12-23'))
        self.requested=[]
        self.pages={}
        def fetch(url,binary=False,**kw):
            self.requested.append(url)
            raw=self.pages[url]
            if isinstance(raw,Exception):raise raw
            return raw.encode() if binary else raw,url
        self.enterContext(patch('estilos.fetch',side_effect=fetch))
        self.config=dict(watch=[],directories=[],events=[],startups=[])

    def reports(self):
        prev=charlas.initial(self.c)
        student.each(self.c,self.config['watch'],student.watch)
        charlas.observe_results(self.c,prev,student.now(),self.config)
        rastreo.verify_documents(self.c)
        rastreo.audit_records(release.rows(self.c))
        return charlas.metrics(self.c)['ultimo_ciclo']

    def board(self,talks,centers):
        self.pages[HOME]='''<a href="/lista-de-charlas/">Charlas 11F confirmadas</a>
            <a href="https://otro.es/lista-de-fichas/">Charlas 11F confirmadas</a>
            <a href="/lista-de-actividades/">Actividades 11F</a>'''
        for kind,src,rows in [('talks',TALKS,talks),('centers',DATES,centers)]:
            self.pages[src]=f'''<script id="oncefebrero-{kind}-list-shortcode-js-extra">
                var oncefebrero{kind.title()}Data = {json.dumps({kind:rows})};</script>'''
        self.config['watch']=[dict(adapter='oncef',url=HOME)]

    def test_announcements_are_not_calendar_sessions(self):
        item=dict(id=10,title='Aplicaciones de IA',city='Mieres',province='Asturias',
                  level=['1º ESO'],format=['Presencial'],email='ignorar@example.org')
        activity=dict(id=4,title='Charla de "IA" en el aula',city='València',province='Valencia',
            subtype='Charla',audience='Para centros educativos. ESO',format='Presencial',start_date='12/02/2027',
            start_time='11:00:00',email='ignorar@example.org',lat=0,lng=0)
        self.board([item,dict(item,id=11),dict(item,id=12,province='Francia'),dict(item,id=13,format=['Online']),
                    dict(item,id=15,title='Por determinar'),dict(item,id=16,level=[])],
                   [activity,dict(activity,id=5,city='Barcelona',province='Madrid'),
                    dict(activity,id=6,audience='Público general, Para centros educativos. ESO'),
                    dict(activity,id=7,start_date='31/02/2027'),dict(activity,id=8,start_date='20/11/2026')])
        run=self.reports()
        self.assertEqual(self.requested,[HOME,TALKS,DATES])
        result=run['concertadas']
        self.assertEqual((result['anuncios'],result['titulos'],result['nuevos_ia']),(2,1,1))
        self.assertEqual(result['anuncios_por_territorio'],{'Asturias':2})
        event,=release.rows(self.c)['events']
        self.assertEqual((event['access'],event['startAt'],event['city']),('school','2027-02-12T11:00:00','Valencia'))
        self.assertEqual(run['altas'][0]['recorrido'],[HOME,DATES])
        self.assertIsNone(self.c.execute("SELECT 1 FROM documents WHERE body LIKE '%ignorar@%'").fetchone())
        run=self.reports()
        self.assertEqual((run['concertadas']['nuevos'],run['altas']),(0,[]))
        self.pages[TALKS]='<html>Temporal</html>'
        self.assertEqual(self.reports()['concertadas']['titulos'],1)
        self.board([dict(item,id=18,title='Modelos de lenguaje en clase')],[dict(activity,description='Cancelada')])
        self.assertEqual(self.reports()['concertadas']['nuevos_ia'],1)
        self.assertFalse(release.rows(self.c)['events'])

    def test_national_landing_and_department_scope(self):
        self.assertEqual(red_nacional.site(CAMPUS+'es/',campus=True),'universidad.es')
        for path in ('es/?url=otra','facultad/','es/otro'):
            self.assertIsNone(red_nacional.site(CAMPUS+path,campus=True))
        home=page(CAMPUS,'''<a href="/grupos">Listaxe de asociacións universitarias</a>
            <a href="https://agenda.universidad.es/">Veure totes les activitats</a>
            <a href="https://agenda.universidad.es.otra.es/">Ver más eventos</a>''')
        src=dict(adapter='campus_home',url=CAMPUS,university='Universidad de ejemplo')
        red_estudiantil.observe(self.c,src,home)
        agendas.discover(self.c,dict(src,adapter='campus_index'),home)
        self.assertEqual(list(r[0] for r in self.c.execute("SELECT url FROM discovered_agendas")),['https://agenda.universidad.es/'])
        block='''<div class="ficha-body"><div class="ficha-titulo">Club IA</div>
            <div class="ficha-detalle">Somos una asociación estudiantil de tecnología
            <ul><li><a href="https://club.es/">Web</a></li></ul></div></div>'''
        self.pages[CAMPUS+'grupos']='<h1>Asociaciones universitarias</h1>'+block+block.replace(
            'asociación estudiantil','empresa').replace('club.es','tercero.es').replace('Club IA','Robótica')
        red_estudiantil.scan(self.c,dict(self.config,directories=[src]))
        org,=release.rows(self.c)['organizations']
        self.assertEqual((org['name'],org['channels'][0]['url']),('Club IA','https://club.es/'))

    def test_multi_language_agenda(self):
        root=INDEX.removesuffix('sitemap.xml')
        self.config['watch']=[dict(adapter='symposium',url=INDEX)]
        self.pages[INDEX]='<sitemapindex>'+''.join('<sitemap><loc>'+root+'sitemap_lang_'+lang+
            '.xml</loc></sitemap>' for lang in ('es','ca'))+'</sitemapindex>'
        for lang,numbers in [('ca',[21,22]),('es',[21])]:
            self.pages[root+'sitemap_lang_'+lang+'.xml']='<urlset>'+''.join(
                f'<url><loc>{root}{lang}/agenda/{n}/jornada</loc></url>' for n in numbers)+'</urlset>'
        text='''<main><article class="agenda-fitxa"><h1>Xerrada de robòtica</h1>
            <div class="agenda-fitxa__date"><time datetime="2027-01-20"></time></div>
            <div class="agenda-fitxa__loc"><span>Girona</span></div>
            <div class="agenda-fitxa__text">La sessió s’adreça a estudiants de grau.</div></article></main>'''
        self.pages[root+'ca/agenda/22/jornada']=text
        self.pages[root+'es/agenda/21/jornada']=text.replace('de grau','i professionals')
        event,=self.reports()['altas']
        self.assertEqual((event['tipo'],event['ciudad']),('Charlas','Girona'))
        self.assertNotIn(root+'ca/agenda/21/jornada',self.requested)
        self.pages[event['ficha']]=text.replace('s’adreça','no s’adreça')
        self.reports()
        self.assertFalse(release.rows(self.c)['events'])

    def test_canonical_details_must_preserve_source_and_id(self):
        url=CAMPUS+'event_detail/27/detail/taller.html'
        self.assertTrue(symposium.same_detail(url,CAMPUS+'27/detail/workshop.html'))
        for other in (CAMPUS+'28/detail/taller.html',CAMPUS+'27/tickets.html',HOME+'27/detail/taller.html'):
            self.assertFalse(symposium.same_detail(url,other))

    def test_recovery_rechecks_membership_and_honours_backoff(self):
        directories=dict(crue=HOME,symposium_network=CAMPUS)
        self.config['directories']=[dict(adapter=k,url=v)for k,v in directories.items()]
        for kind,domain in [('crue','universidad.es'),('symposium_network','agenda.universidad.es')]:
            self.c.execute('INSERT INTO national_sites VALUES(?,?,?,?,?,?)',
                           (directories[kind],kind,domain,'Universidad','ancla',student.now()))
        for i,error in enumerate([socket.gaierror(),TimeoutError(),ValueError('robots'),ValueError('HTTP 403'),
                                  ValueError('HTTP 503'),ValueError('HTTP 502'),ValueError('HTTP 500')]):
            src=dict(adapter='symposium',url=INDEX if i==0 else f'https://web{i}.es/sitemap.xml')
            if i:self.config['watch'].append(src)
            student.monitored(self.c,src,error)
        stamp=datetime.now(timezone.utc)
        self.assertEqual(recuperacion.due(self.c,self.config,stamp),[])
        urls=recuperacion.due(self.c,self.config,stamp+timedelta(minutes=16))
        self.assertEqual(len(urls),4)
        self.assertIn(INDEX,urls)
        self.assertFalse(any('web2' in u or 'web3' in u for u in urls))
        self.c.execute("UPDATE national_sites SET seen='2021-01-01'")
        self.assertNotIn(INDEX,recuperacion.due(self.c,self.config,stamp+timedelta(hours=1)))
        student.monitored(self.c,self.config['watch'][0],TimeoutError())
        self.assertNotIn(self.config['watch'][0]['url'],recuperacion.due(self.c,self.config,stamp+timedelta(minutes=21)))

    def test_worker_does_not_mark_a_dns_outage_as_success(self):
        src=dict(adapter='symposium',url=INDEX)
        self.config['watch']=[src]
        warnings=[]
        def outage(c,scheduled=False):
            student.monitored(c,src,socket.gaierror())
        with TemporaryDirectory() as temp, patch.object(student,'refresh',side_effect=outage) as refresh, \
                patch.object(student,'configuration',return_value=self.config),patch.object(worker,'backup'), \
                patch.object(worker,'enrich',return_value={}),patch.object(release,'publish',return_value={}):
            worker.cycle(self.c,'full',Path(temp),warnings)
            self.assertTrue(warnings)
            self.assertFalse(self.c.execute("SELECT 1 FROM jobs WHERE name='student_full'").fetchone())
            self.c.execute("UPDATE monitor_failures SET last_attempt=datetime('now','-1 hour') || '+00:00'")
            self.pages[INDEX]='<urlset><url><loc>https://agenda.universidad.es/1/detail/taller.html</loc></url></urlset>'
            self.pages['https://agenda.universidad.es/1/detail/taller.html']=TimeoutError()
            worker.cycle(self.c,'tick',Path(temp),warnings)
            refresh.assert_called_once()
            self.assertIn(INDEX,self.requested)
            self.assertFalse(self.c.execute("SELECT 1 FROM monitor_failures WHERE kind='symposium'").fetchone())

    def test_dynamic_index_new_talk_only_after_evidence(self):
        club='https://club.example.org/'
        url=club+'actividades/sesion/'
        agent=club+'js/events.js'
        feed=club+'api/events'
        student.organization(self.c,(HOME,'Club de IA',None),'Club de IA','Club','Club de IA',links=[club])
        self.pages[club]='<section id="eventos">Eventos</section><script src="/js/events.js"></script><script src="https://otro.es/js/talks.js"></script>'
        self.pages[agent]='const API = "/api"; fetch('+chr(96)+'\x24{API}/events'+chr(96)+'); fetch("/admin")'
        self.pages[feed]='[]'
        def scan():
            prev=charlas.initial(self.c)
            student.channels(self.c,self.config)
            charlas.observe_results(self.c,prev,student.now(),self.config)
            rastreo.verify_documents(self.c)
            return charlas.metrics(self.c)
        self.assertEqual(scan()['agendas_json']['vacias'],1)
        self.assertEqual(self.requested,[club,agent,feed])
        self.pages[feed]=json.dumps([{'title':'Charla de IA','url':url,'date':'2027-01-21'},
            {'title':'Charla de IA','url':'https://otro.es/'},{'title':'Charla sin ficha','date':'2027-01-28'}])
        self.pages[url]='<html>Anuncio sin confirmar</html>'
        self.assertEqual(scan()['titulos'],0)
        self.assertNotIn('https://otro.es/',self.requested)
        data={'@type':'Event','name':'Charla de IA','startDate':'2027-01-21','endDate':'2027-01-21','url':url,
              'location':{'address':{'addressLocality':'Pamplona','addressCountry':'ES'}},'organizer':{'name':'Club de IA'}}
        self.pages[url]='<script type="application/ld+json">'+json.dumps(data)+'</script>'
        event,=scan()['ultimo_ciclo']['altas']
        self.assertEqual(event['recorrido'],[HOME,club,feed,url])
        self.assertTrue(event['ia'])
        self.pages[feed]=TimeoutError()
        metric=scan()['agendas_json']
        self.assertEqual((metric['fallidas'],metric['vacias']),(1,0))
        self.assertEqual(len(release.rows(self.c)['events']),1)
