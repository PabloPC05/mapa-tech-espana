"""Recorridos de prueba desde directorios, sin saltarse la verificación de las fichas."""
from datetime import date
import gzip
import json
from unittest import TestCase
from unittest.mock import patch
import charlas, db, divulgacion, rastreo, red_estudiantil, red_nacional, release, student, symposium
from test_agendas import page

CENSO='https://censo.example.org/'
RED='https://red.example.org/'
ESN='https://directorio.example.org/'
UNI='https://www.universidad.es/'
AGENDA='https://eventos.universidad.es/'
INDEX=AGENDA+'sitemap.xml'
UNIVERSIDAD='<tr class="rowComunidad"><td class="col1">Universidad de ejemplo</td><td class="col4"><a href="'+UNI+'">Web</a></td></tr>'
RED_HTML='<ul class="symc-cl__grid"><li><a href="'+AGENDA+'"><img alt="Universidad de ejemplo"/></a></li></ul>'


class RedNacional(TestCase):
    def setUp(self):
        for name,value in [('descubrir.today',date(2026,12,22)),('seguimiento.today','2026-12-22')]:
            clock=patch(name,return_value=value)
            clock.start()
            self.addCleanup(clock.stop)
        self.c=db.connect(':memory:')
        self.addCleanup(self.c.close)
        student.setup(self.c)
        self.cfg=dict(events=[],watch=[],directories=[
            dict(adapter='crue',url=CENSO),dict(adapter='symposium_network',url=RED)])
        self.web={CENSO:UNIVERSIDAD,RED:RED_HTML}
        self.requests=[]
        def fetch(url,binary=False,**kw):
            self.requests.append(url)
            data=self.web[url]
            return (data.encode() if binary and isinstance(data,str) else data),url
        mock=patch('estilos.fetch',side_effect=fetch)
        mock.start()
        self.addCleanup(mock.stop)
        student.each(self.c,self.cfg['directories'],student.directories)

    def test_learn_then_revisit(self):
        urls=[]
        def add(i,name,body):
            url=AGENDA+str(i)+'/detail/charla-ia.html'
            urls.append(url)
            item=dict(name=name,description=body,url=url,startDate='2027-02-0'+str(i),
                      endDate='2027-02-0'+str(i),eventAttendanceMode='https://schema.org/OfflineEventAttendanceMode',
                      location=dict(name='Aula 2',address=dict(addressLocality='Murcia',addressCountry='ES')))
            self.web[url]='<script type="application/ld+json">'+json.dumps({'@type':'Event',**item})+'</script>'
        def scan():
            self.web[INDEX]=gzip.compress(('<urlset>'+''.join(
                '<url><loc>'+u+'</loc></url>' for u in urls)+'</urlset>').encode())
            prev=charlas.initial(self.c)
            red_nacional.scan(self.c,self.cfg)
            charlas.observe_results(self.c,prev,student.now(),self.cfg)
            return json.loads(self.c.execute('SELECT report FROM discovery_runs ORDER BY id DESC LIMIT 1').fetchone()[0])
        add(1,'Charla de inteligencia artificial','Dirigida al estudiantado de informática')
        add(2,'Charla de robótica','Para el profesorado y público en general')
        first,=scan()['altas']
        self.assertEqual(first['origen'],'descubierto')
        self.assertEqual(first['recorrido'],[RED,INDEX,urls[0]])
        self.assertEqual({r[0] for r in self.c.execute("SELECT source_url FROM evidence WHERE field_path='agendaDirectory'")},{CENSO,RED})
        add(3,'Charla de IA generativa','Adreçada als estudiants de la facultat')
        second=scan()
        self.assertEqual(second['eventos'],{'nueva':1,'redescubierta':1})
        self.assertEqual(second['cobertura']['events']['municipios'],dict(total=1,altas=[],bajas=[]))
        self.assertEqual(second['altas'][0]['ficha'],urls[-1])
        self.assertEqual(red_nacional.metrics(self.c)['agendas_verificadas'],1)
        rastreo.verify_documents(self.c)

    def test_no_site_fabrication_or_double_count(self):
        self.cfg['watch']=[dict(adapter='symposium',url=INDEX)]
        red_nacional.scan(self.c,self.cfg)
        self.assertNotIn(INDEX,self.requests)
        for domain in ('universidad.es.example.org','universidad.org','universidad.edu'):
            html=RED_HTML.replace('universidad.es',domain).replace('de ejemplo','ajena')
            self.c.execute("DELETE FROM national_sites WHERE kind='symposium_network'")
            red_nacional.directory(self.c,self.cfg['directories'][1],page(RED,html))
            red_nacional.scan(self.c,dict(self.cfg,watch=[]))
        self.assertEqual(set(self.requests),{CENSO,RED})

    def test_campus_from_link_to_collective(self):
        self.web[UNI]='<a href="/estudiantes">Estudiantes</a><a href="https://otro.es/grupos">Asociaciones</a>'
        self.web[UNI+'estudiantes']='<a href="/grupos">Asociaciones de estudiantes</a>'
        self.web[UNI+'grupos']='<main><h1>Asociaciones de estudiantes</h1><article><h2>Club de robótica</h2></article></main>'
        for _ in range(2):
            cfg=red_nacional.campuses(self.c,self.cfg)
            red_estudiantil.scan(self.c,cfg)
        self.assertEqual(self.requests.count(UNI),1)
        self.assertNotIn('https://otro.es/grupos',self.requests)
        self.assertEqual(red_estudiantil.metrics(self.c)['colectivos'],1)
        org,=release.rows(self.c)['organizations']
        self.assertIsNone(org.get('city'))

    def test_esn_evidence_no_contact_no_duplicates(self):
        source=dict(url=ESN,adapter='esn')
        branch='https://esnejemplo.es/'
        self.web[branch]='<title>ESN Ejemplo</title>'
        html="""<tr><td class="views-field-field-section"></td>
            <td class="views-field-field-universidad">Universidad de ejemplo</td>
            <td class="views-field-city">Villarreal</td><td class="contact">personal@example.org</td>
            <td class="views-field-field-web"><a href="https://esnejemplo.es/">esnejemplo.es</a></td></tr>"""
        for _ in range(2):student.directories(self.c,source,page(ESN,html))
        data=red_nacional.metrics(self.c)
        self.assertEqual((data['secciones'],data['webs'],data['municipios']),(1,1,1))
        self.assertIsNone(self.c.execute("SELECT 1 FROM documents WHERE body LIKE '%personal@%'").fetchone())
        org,=release.rows(self.c)['organizations']
        self.assertEqual((org['name'],org['city']),('ESN Ejemplo','Vila-real'))

    def test_confirmed_gdg_online(self):
        root='https://gdg.community.dev/'
        slug='gdg-on-campus-ejemplo-murcia-spain'
        home=root+slug+'/'
        url=root+'events/details/google-'+slug+'-presents-talk/'
        title='GDG on Campus Ejemplo - Murcia, Spain'
        self.web[home]='<title>'+title+'</title>'
        entry=dict(url=home,city='Murcia',country='Spain')
        doc=page(root,'<script>localChapters = '+json.dumps([entry])+'</script>')
        student.directories(self.c,dict(url=root,adapter='gdg'),doc)
        src=dict(self.c.execute("SELECT * FROM organization_channels WHERE url=?",(home,)).fetchone())
        self.assertEqual(src['source_url'],root)
        src.update(name=title,url=url,adapter='detail',_channel=home)
        event=dict(chapter_title=title,chapter_slug=slug,url=url,status='Published',title='Charla de IA',id=773,
                   start_date_iso='2027-02-03T19:00:00+01:00',end_date_iso='2027-02-03T20:00:00+01:00')
        schema={'@type':'Event','url':url,'location':{'@type':'VirtualLocation'},'eventStatus':'https://schema.org/EventScheduled',
                'startDate':event['start_date_iso'],'endDate':event['end_date_iso'],
                'eventAttendanceMode':'https://schema.org/OnlineEventAttendanceMode'}
        def make(**changes):
            data=json.dumps(dict(props=dict(pageProps=dict(eventData=event))))
            return page(url,'<script id="__NEXT_DATA__">'+data+'</script><script type="application/ld+json">'+
                        json.dumps(dict(schema,**changes))+'</script>')
        for bad in [dict(url=None),dict(startDate='2027-02-02'),dict(eventStatus='https://schema.org/EventCancelled'),
                    dict(location={'@type':'Place'})]:
            self.assertIsNone(charlas.virtual_session(make(**bad)[2],url,event))
        student.structured(self.c,src,make())
        row,=release.rows(self.c)['events']
        self.assertEqual((row['modality'],row['type'],row.get('city'),row.get('coords')),('online','Charlas',None,None))
        self.assertEqual(self.c.execute("SELECT selector FROM evidence WHERE field_path='modality'").fetchone()[0],
                         'Event.eventAttendanceMode')
        rastreo.verify_documents(self.c)

    def test_scope_and_geography(self):
        for text in ['Dirixida ao estudantado','Ikasleei zuzendutako hitzaldia','Adreçada als estudiants']:
            self.assertTrue(symposium.audience_match(text))
        self.assertFalse(symposium.audience_match('Adreçada als estudiants i al públic general'))
        def located(town,province):
            return symposium.located(dict(location=dict(name='Recinto de '+town+' ('+province+')',
                      address=dict(addressLocality='Sevilla',addressCountry='España'))))
        self.assertIsNone(located('Málaga','Sevilla'))
        self.assertEqual(located('Dos Hermanas','Sevilla')['location']['address']['addressLocality'],'Dos Hermanas')
        self.assertEqual(divulgacion.municipality(dict(place='Aula A, Leganés, España')),'Leganés')
        self.assertIsNone(divulgacion.municipality(dict(place='Aula A, 28012, Leganés, España')))

    def test_sibling_contacts_are_never_clubs(self):
        html="""<main><h1>Asociaciones de estudiantes</h1>
          <div class="h4">Asociación IEEE Student Branch</div><ul>
          <li><a href="https://otro.es/">IEEE Student Network</a></li>
          <li><a href="https://rama.es/">Web oficial</a></li></ul>
          <h2>Club de software libre</h2><ul><li><a href="https://libre.es/">Web</a></li></ul></main>"""
        src=dict(root=UNI,url=UNI+'asociaciones/',university='Universidad de ejemplo')
        red_estudiantil.cards(self.c,src,page(src['url'],html))
        data=release.rows(self.c)['organizations']
        self.assertEqual(len(data),2)
        self.assertEqual({o['name']:o['channels'][0]['url'] for o in data},
            {'Asociación IEEE Student Branch':'https://rama.es/','Club de software libre':'https://libre.es/'})

    def test_university_redirect_needs_same_label_and_title(self):
        src=dict(url=UNI,university='Universidad de ejemplo')
        correct='<title>Inicio | Universidad de ejemplo</title>'
        target='https://www.universidad.gal/gl'
        self.assertEqual(red_nacional.destination(src,page(target,correct)),target)
        self.assertIsNone(red_nacional.destination(src,page(target,'<title>Otra</title>')))
        logo='<header><img alt="Universidad de ejemplo"></header>'
        self.assertEqual(red_nacional.destination(src,page(target,logo)),target)
        self.assertIsNone(red_nacional.destination(src,page('https://adversaria.es/',logo)))
        self.assertIsNone(red_nacional.destination(src,page('https://www.otra.gal/',correct)))

    def test_academic_host_aliases_are_limited_to_the_same_parent(self):
        from defusedxml.ElementTree import fromstring
        def domain(*hosts):
            rows=''.join('<url><loc>https://'+host+'/548/detail/x.html</loc></url>' for host in hosts)
            tree=fromstring('<urlset>'+rows+'</urlset>')
            return red_nacional.listing_host('myevent.ejemplo.es',tree)
        self.assertEqual(domain('esdeveniments.ejemplo.es'),'esdeveniments.ejemplo.es')
        self.assertEqual(domain('agenda.ejemplo.es','events.ejemplo.es'),'myevent.ejemplo.es')
        self.assertEqual(domain('agenda.ejemplo.es.otro.es'),'myevent.ejemplo.es')
