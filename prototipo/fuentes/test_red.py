"""Pruebas con sitios sintéticos. Ninguno forma parte de la configuración real."""
import json,os,time
from datetime import datetime,timezone,date
from urllib.robotparser import RobotFileParser
from unittest import TestCase
from unittest.mock import patch
import db,diario,estilos,student,charlas,red_estudiantil as red,indices_web,release,rastreo
from test_charlas import page


class Recorrido(TestCase):
    def setUp(self):
        self.c=db.connect(':memory:')
        self.addCleanup(self.c.close)
        student.setup(self.c)
        self.root='https://escuela.example.org/'
        self.directory=self.root+'colectivos'
        self.home='https://club.example.org/'
        self.group='Club de Robótica'
        self.config=dict(directories=[dict(url=self.root,adapter='fib',university='Universidad del Campus')],watch=[],events=[])
        for p in (patch.dict(os.environ,{},clear=True),patch.object(estilos,'policies',{}),
                  patch('descubrir.today',return_value=date(2026,12,22)),patch('seguimiento.today',return_value='2026-12-22')):
            p.start()
            self.addCleanup(p.stop)

    def test_verified_local_acronym(self):
        site='https://lug.escuela.example.org/'
        student.organization(self.c,(self.directory,'LUG',None),'LUG','Club','LUG',links=[site])
        src=dict(self.c.execute('SELECT * FROM organization_channels').fetchone(),name='LUG')
        event=dict(url=site+'taller',organizer='Linux Users Group (LUG)')
        self.assertTrue(student.organizer_matches(self.c,src,event))
        for bad in [dict(organizer='Grupo (LUGX)'),dict(url=self.home+'taller')]:
            self.assertFalse(student.organizer_matches(self.c,src,{**event,**bad}))
        student.organization(self.c,(self.directory,'Grupo 2',None),'Grupo 2','Club','Grupo 2',links=[site])
        self.assertFalse(student.organizer_matches(self.c,src,event))

    def test_shared_path_and_compressed_indexes(self):
        import gzip
        site=self.home+'es/club'
        self.assertTrue(student.campus.within(site,site+'/charla'))
        for target in (site+'es/evento',site+'/%2e%2e/facultad',self.home+'es/agenda'):
            self.assertFalse(student.campus.within(site,target))
        self.assertEqual(indices_web.unpack(gzip.compress(b'<urlset/>')),b'<urlset/>')
        with self.assertRaises(ValueError):indices_web.unpack(gzip.compress(b'a'*100),limit=99)

    def test_unqualified_address_is_not_a_verified_channel(self):
        import listados
        for num in range(2):
            label='Laboratorio de Robótica '+str(num)
            org=student.organization(self.c,(self.directory,label,None),label,'Club',label)
            for raw in ('grupo'+str(num)+'.example.org','enlace.html','127.0.0.1','datos@otro.org','otro.org/../club'):
                node=page(self.directory,'<a href="'+raw+'">Web</a>')[2].a
                listados.site_hint(self.c,org,self.directory,node)
        self.assertEqual(self.c.execute('SELECT count(*) FROM site_candidates').fetchone()[0],2)
        self.assertFalse(self.c.execute('SELECT 1 FROM organization_channels').fetchone())
        with patch.object(student,'document',side_effect=lambda u:page(u,'<h1>Laboratorio de Robótica 1</h1>')) as read:
            listados.verify_sites(self.c)
            listados.verify_sites(self.c)
            self.assertEqual(read.call_count,2)
        rows=self.c.execute('SELECT url,source_url FROM organization_channels').fetchall()
        self.assertEqual([tuple(r) for r in rows],[('https://grupo1.example.org',self.directory)])
        rastreo.verify_documents(self.c)

    def test_from_directory_to_next_cycle(self):
        portal=self.root+'alumnos'
        site_map=self.home+'sitemap.xml'
        sub=self.home+'posts.xml'
        detail=self.home+'charla-inteligencia-artificial'
        root=page(self.root,'<a href="alumnos">Estudiantes</a><a href="https://otro.example.org/">Asociaciones</a>')
        cards=f'''<main><h1>Asociaciones de estudiantes</h1>
          <article><h2>{self.group}</h2><a href="{self.home}">Web</a>
          <a href="https://sponsor.example.org/">Patrocinador</a></article>
          <article><h2>Club de Teatro</h2></article></main>'''
        pages={portal:page(portal,'<a href="colectivos">Asociaciones de estudiantes</a>'),
               self.directory:page(self.directory,cards),self.home:page(self.home,'<h1>Club</h1>')}
        red.observe(self.c,self.config['directories'][0],root)
        with patch.object(student,'document',side_effect=pages.__getitem__):
            red.scan(self.c,self.config)
            self.assertEqual(red.metrics(self.c)['enlaces'],2)
            red.scan(self.c,self.config)
            self.assertEqual(red.metrics(self.c)['colectivos'],1)
        self.assertEqual([r[0] for r in self.c.execute('SELECT url FROM organization_channels')],[self.home])
        rules=RobotFileParser()
        rules.parse(['Sitemap: '+site_map,'Sitemap: https://falso.example.org/sitemap.xml'])
        estilos.policies['club.example.org']=(time.monotonic()+3600,rules)
        documents={site_map:(f'<sitemapindex><sitemap><loc>{sub}</loc></sitemap></sitemapindex>'.encode(),site_map),
            sub:(f'<urlset><url><loc>{detail}</loc></url></urlset>'.encode(),sub)}
        event={'@type':'Event','name':'Charla de inteligencia artificial','url':detail,'startDate':'2027-02-01',
               'endDate':'2027-02-01','organizer':{'name':self.group},
               'eventAttendanceMode':'https://schema.org/OfflineEventAttendanceMode',
               'location':dict(name='Auditorio',address=dict(addressLocality='Barcelona',addressCountry='ES'))}
        pages[detail]=page(detail,'<script type="application/ld+json">'+json.dumps(event)+'</script>')
        def cycle():
            previous=charlas.initial(self.c)
            with patch.object(student,'document',side_effect=pages.__getitem__),patch.object(
                estilos,'fetch',side_effect=lambda u,**kw:documents[u]):
                student.channels(self.c,self.config)
            charlas.observe_results(self.c,previous,student.now(),self.config)
            return charlas.metrics(self.c)['ultimo_ciclo']
        self.assertFalse(cycle()['altas'])
        self.assertEqual(indices_web.metrics(self.c)['indices'],2)
        news=cycle()['altas']
        self.assertEqual(news[0]['recorrido'],[self.root,portal,self.directory,self.home,
            self.home+'robots.txt',site_map,sub,detail])
        self.assertEqual(news[0]['origen'],'descubierto')
        self.assertEqual(cycle()['eventos'],{'conservada':1})  # Se vuelve a leer el índice raíz.
        self.assertEqual(cycle()['eventos'],{'redescubierta':1})
        self.assertEqual(len(release.rows(self.c)['events']),1)
        rastreo.verify_documents(self.c)

    def test_scope_and_expired_portals(self):
        for link in ['https://otro.es/charla','https://club.example.org.evil.example.org/charla',
                     self.home+'sitio/%2e%2e/charla',self.home+'archivo/charla',self.home+'sitio/?t=xxx']:
            self.assertFalse(indices_web.scoped(self.home+'sitio/',link))
        root=page(self.root,'<a href="colectivos">Asociaciones</a>')
        red.observe(self.c,self.config['directories'][0],root)
        self.c.execute("UPDATE campus_paths SET seen=datetime('now','-16 days')")
        with patch.object(student,'document') as retrieve:
            red.scan(self.c,self.config)
            retrieve.assert_not_called()

    def test_limited_model_review(self):
        body='<article><h1>Charla de IA</h1><p>Nos vemos el 4 de marzo de 2027 en el Aula Norte.</p></article>'
        src=dict(adapter='detail',url=self.home,organization_id='club')
        answer=dict(start=dict(value='2027-03-04',quote='4 de marzo de 2027'),
                    venue=dict(value='Aula inventada',quote='Aula Norte'))
        with patch.dict(os.environ,OSIX_OLLAMA_MODEL='simulado'),patch('evidencia._request',return_value=answer) as model:
            for html in [body+body,body.replace('2027','2020'),body.replace('Nos vemos el','Fin de inscripción el')]:
                charlas.future_review(self.c,src,page(self.home,html))
            model.assert_not_called()
            for _ in range(2):charlas.future_review(self.c,src,page(self.home,body))
            model.assert_called_once()
        suggestions=[json.loads(r[4])for r in self.c.execute("SELECT * FROM review_queue WHERE reason='model_review'")]
        self.assertEqual(suggestions[0]['fields'],dict(start=answer['start']))
        self.assertEqual(suggestions[0]['source'],self.home)
        self.assertFalse(release.rows(self.c)['events'])

    def test_day_counts_only_confirmed_published_novel_titles(self):
        now=datetime(2026,12,22,22,58,tzinfo=timezone.utc)
        event=dict(id='a',type='Charlas',name='Charla de IA',url=self.home+'a',city='Toledo',
                   start='2027-02-02',eventState='confirmed',verifiedAt='2026-12-22')
        diario.published(self.c,[event],now)
        self.assertEqual(diario.metrics(self.c)[0]['desglose'],{'carga_inicial':1})
        later=now.replace(hour=23)
        new=dict(event,id='b',name='Charla de IA aplicada',url=self.home+'b')
        repeat=dict(event,id='c',start='2027-03-02')
        duplicate=dict(event,id='d',url=event['url']+'?utm_source=x',name='Otro nombre')
        manual=dict(event,id='e',url=self.home+'e',name='Charla añadida')
        fixed=dict(event,id='f',url=self.home+'f',name='Charla configurada')
        waiting=dict(event,id='g',url=self.home+'g',name='Pendiente',eventState='unconfirmed')
        rejected=dict(event,id='h',url=self.home+'h',name='Sin verificar')
        result=[new,repeat,duplicate,manual,fixed,waiting,dict(event,type='Talleres')]
        def stage():
            diario.stage(self.c,now.isoformat(),[dict(id=r['id'],origen={'e':'manual','f':'ficha_configurada'}.get(r['id'],'descubierto'),
                         recorrido=[self.root,self.home,r['url']],canal=self.home) for r in [*result,rejected]])
        stage()
        self.assertEqual(len(diario.metrics(self.c)),1)
        diario.published(self.c,result,later)
        stage()
        diario.published(self.c,result,later)
        data=diario.metrics(self.c)[0]
        self.assertEqual((data['dia'],data['eventos_desconocidos'],data['charlas_ia']),('2026-12-23',1,1))
        self.assertEqual(data['desglose'],dict(nueva=1,repeticion=1,redescubierta=1,manual=1,
            ficha_configurada=1,pendiente=1,reclasificada=1))
        self.assertEqual(data['nuevos'][0]['id'],'b')
        self.assertEqual(data['por_canal'],{self.home:1})
        self.assertEqual(data['ciclos_publicados'],2)

    def test_society_register_is_not_its_homepage(self):
        c=self.c
        root='https://facultad.campus.es/estudiantes'
        url='https://facultad.campus.es/clubes'
        roster='https://www.campus.es/registro/asociacionismo/grupos'
        src=dict(root=root,parent=root,url=url,depth=1,kind='groups',adapter='campus_index',university='Universidad del Campus')
        doc=page(url,f'''<main><h1>Asociaciones de estudiantes</h1>
             <li><a href="{roster}">Club de Linux</a></li>
             <li><a href="https://otro.es/asociaciones/">Club de Electrónica</a></li>
             <li><a href="https://cuentas.campus.es/asociaciones/">Club de Robótica</a></li>
             </main>''')
        red.observe(c,src,doc)
        red.cards(c,src,doc)
        self.assertEqual(list(r[0]for r in c.execute("SELECT url FROM campus_paths")),[roster])
        self.assertFalse(c.execute('SELECT 1 FROM organization_channels WHERE source_url=?',(url,)).fetchone())
        self.assertFalse(red.related('https://centro.edu.es/','https://edu.es/asociaciones/'))
        self.assertFalse(red.related(root,'https://www.campus.es/blog/'))

    def test_alias_needs_the_same_site_and_campus(self):
        ident=student.organization(self.c,(self.root,'GLUG',None),'GLUG','Club','GLUG','Universidad del Campus',
                                  links=['https://glug.example.org/agenda/'])
        src=dict(root=self.root,parent=self.root,url=self.directory,depth=1,kind='groups',
                 adapter='campus_index',university='Universidad del Campus')
        doc=page(self.directory,'<h1>Asociaciones</h1><li><a href="http://glug.example.org/">GLUG (Grupo Linux)</a></li>')
        red.cards(self.c,src,doc)
        self.assertEqual(self.c.execute('SELECT name FROM organizations WHERE id=?',(ident,)).fetchone()[0],'GLUG')
        self.assertTrue(self.c.execute("SELECT 1 FROM organization_channels WHERE organization_id=? AND url='https://glug.example.org/'",(ident,)).fetchone())
        self.assertEqual(red.metrics(self.c)['colectivos'],1)
        self.assertEqual(self.c.execute('SELECT count(*) FROM organizations').fetchone()[0],1)

    def test_national_card_separates_organization_and_campus(self):
        src=dict(url=self.directory,adapter='ceet')
        html='''<div class="tmm_socios"><div class="tmm_member">
          <h3 class="tmm_names">Delegación de Estudiantes</h3>
          <div class="tmm_job">Escuela de Telecomunicación</div>
          <p class="tmm_desc">Universidad de Granada</p>
          <a class="tmm_sociallink" href="https://x.com/DelegacionTel">X</a>
          <a class="tmm_sociallink" href="https://instagram.com/universidad/">Centro</a>
          <a class="tmm_sociallink" href="https://www.escuela.es/">Escuela</a></div></div>'''
        student.directories(self.c,src,page(self.directory,html))
        group=release.rows(self.c)['organizations'][0]
        self.assertIsNone(group['city'])
        self.assertIsNone(group['website'])
        self.assertEqual([x['url']for x in group['channels']],['https://x.com/delegaciontel'])
