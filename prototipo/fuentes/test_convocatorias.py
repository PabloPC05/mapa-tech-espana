"""Pruebas sin red de los índices y la publicación de convocatorias enlazadas."""
from datetime import date,datetime,timedelta,timezone
import json
import socket
import subprocess
from unittest import TestCase
from unittest.mock import patch
import convocatorias as m
import db,programas,rastreo,release,student
from test_agendas import page


class Calls(TestCase):
    def setUp(self):
        for target in ['descubrir.today','seguimiento.today']:
            clock=patch(target,return_value=date(2026,12,22) if target.startswith('desc') else '2026-12-22')
            clock.start()
            self.addCleanup(clock.stop)
        self.c=db.connect(':memory:')
        self.addCleanup(self.c.close)
        student.setup(self.c)
        self.base='https://agenda.example.org/'
        self.target='https://club.example.org/hack'
        self.src=dict(url=self.base,adapter='hack_directory')
        self.obj={'@type':'Event','name':'Hackathon Robótica','url':self.target,
                  'startDate':'2027-02-01','endDate':'2027-02-02',
                  'description':'Hackathon dirigido a estudiantes de informática',
                  'eventStatus':'https://schema.org/EventScheduled',
                  'eventAttendanceMode':'https://schema.org/OfflineEventAttendanceMode',
                  'location':dict(name='Biblioteca',address=dict(addressLocality='Madrid',addressCountry='ES'))}
        self.listing=dict(self.obj,offers=dict(url=self.target),description='Abierto a todos')

    def catalogue(self,*listings):
        data={'@type':'ItemList','itemListElement':[{'item':item} for item in listings]}
        return page(self.base,'<script type="application/ld+json">'+json.dumps(data)+'</script>')

    def run_item(self,**changes):
        body='<script type="application/ld+json">'+json.dumps(dict(self.obj,**changes))+'</script>'
        with patch.object(student,'document',return_value=page(self.target,body)):
            student.watch(self.c,self.src,self.catalogue(self.listing))
        return release.rows(self.c)['events']

    def test_organizer_dates_without_invented_campus(self):
        html='<title>Ciclo de software</title><h2>1 y 2 de febrero de 2027</h2>Organizado por estudiantes de primer curso.'
        with patch.object(student,'document',return_value=page(self.target,html)):
            student.watch(self.c,self.src,self.catalogue(self.listing))
        self.assertFalse(release.rows(self.c)['events'])
        draft=json.loads(self.c.execute("SELECT draft FROM review_queue WHERE reason='student_organizer'").fetchone()[0])
        self.assertEqual((draft['start'],draft['end']),('2027-02-01','2027-02-02'))
        self.assertNotIn('city',draft)

    def test_primary_not_aggregator_and_fields_have_selectors(self):
        for _ in range(2):
            event,=self.run_item()
            self.assertEqual((event['start'],event['end'],event['type']),('2027-02-01','2027-02-02','Hackathons'))
            self.assertEqual({s['url'] for s in event['sources']},{self.base,self.target})
        fields=dict(self.c.execute("SELECT field_path,selector FROM evidence WHERE event_id=?",(event['id'],)))
        self.assertEqual((fields['eligibility'],fields['city']),('Event.description','Event.location.address.addressLocality'))
        rastreo.verify_documents(self.c)

    def test_no_invented_signup_and_new_revision(self):
        self.target='https://luma.com/abc'
        self.listing['offers']['url']=self.target
        self.obj.pop('url')
        before,=self.run_item()
        self.assertNotIn('registration',before)
        after,=self.run_item(name='Hackathon Robótica educativa')
        self.assertEqual(before['id'],after['id'])
        snapshots=[json.loads(r[0]) for r in self.c.execute("SELECT payload FROM revisions WHERE actor='student' ORDER BY id")]
        self.assertEqual([s['name'] for s in snapshots],[before['name'],after['name']])

    def test_cancellation_beats_visible_notice(self):
        event,=self.run_item()
        body='Cancelado<script type="application/ld+json">'+json.dumps(dict(self.obj,eventStatus='EventCancelled'))+'</script>'
        with patch.object(student,'document',return_value=page(self.target,body)):
            student.watch(self.c,self.src,self.catalogue(self.listing))
        self.assertEqual(self.c.execute('SELECT status FROM events WHERE id=?',(event['id'],)).fetchone()[0],'archived')

    def test_directory_local_end_and_multiple_editions(self):
        self.listing['location']['address']['addressCountry']='España'
        self.listing['endDate']='2027-02-01T23:15Z'
        other=dict(self.listing,startDate='2027-03-05',endDate='2027-03-06')
        body='<script type="application/ld+json">'+json.dumps(self.obj)+'</script>'
        with patch.object(student,'document',return_value=page(self.target,body)):
            student.watch(self.c,self.src,self.catalogue(self.listing,other))
        event,=release.rows(self.c)['events']
        self.assertEqual(event['end'],'2027-02-02')

    def test_cancellation_matches_one_edition(self):
        event,=self.run_item()
        self.assertFalse(self.run_item(eventStatus='EventCancelled'))
        self.assertFalse(self.run_item())
        state,=self.c.execute('SELECT status FROM events WHERE id=?',(event['id'],)).fetchone()
        self.assertEqual(state,'archived')

    def test_no_assumption_from_university_venue(self):
        for change in (dict(description='Open to students and professionals'),dict(description='En el campus'),
                       dict(eventStatus='EventCancelled'),dict(eventAttendanceMode='OnlineEventAttendanceMode'),
                       dict(startDate='2027-02-02'),dict(url='https://unrelated.example.org/'),
                       dict(location={'address':{'addressCountry':'VE','addressLocality':'Valencia'}})):
            self.assertFalse(self.run_item(**change),change)

    def test_index_does_not_replace_editorial_or_revive_archived(self):
        student.save_event(self.c,'stable',dict(name='Nombre editorial',type='Hackathons',city='Madrid',
            url=self.target,start='2027-02-01',end='2027-02-02',sponsors=['Patrocinador']),
            None,(self.target,'Para estudiantes',None),dict(eligibility=('audience','Para estudiantes')))
        item,=self.run_item()
        self.assertEqual(item['id'],'stable')
        self.assertIn('Patrocinador',self.c.execute("SELECT payload FROM events WHERE id='stable'").fetchone()[0])
        self.c.execute("UPDATE events SET status='archived'")
        self.assertFalse(self.run_item())

    def test_shared_campaign_ids_keep_real_query(self):
        self.assertEqual(m.identity('https://www.club.es/e/?utm_source=a&item=20'),m.identity('https://club.es/e?item=20'))
        self.assertNotEqual(m.identity('https://club.es/e?item=21'),m.identity('https://club.es/e?item=20'))
        self.assertEqual(m.identity('https://www.urjc.es/i-d-i/100-encuentro'),m.identity('https://www.urjc.es/futuros/100-encuentro'))
        self.assertNotEqual(m.identity('https://otro.es/i-d-i/100-encuentro'),m.identity('https://otro.es/futuros/100-encuentro'))

    def test_budget_and_rotation(self):
        rows=[dict(self.listing,startDate=f'2027-02-{n:02d}',offers=dict(url=self.target+str(n))) for n in range(1,13)]
        visits=[]
        def fetch(url):
            visits.append(url)
            return page(url,'<h1>Hackathon</h1>')
        with patch.object(student,'document',side_effect=fetch):
            for _ in range(2):student.watch(self.c,self.src,self.catalogue(*reversed(rows)))
        self.assertEqual(len(visits),20)
        self.assertEqual(set(visits[:10]),{self.target+str(n) for n in range(1,11)})
        self.assertEqual(len(set(visits)),12)

    def test_sessions_one_article_distinct_dates(self):
        source=dict(self.src,adapter='school_visits')
        doc=page(self.base,'<a href="/actividad">Hackathon de creación</a>')
        session="""<h2>Hackathon de creación</h2> Dirigido a estudiantes de FP.
        En el Centro de Innovación de Móstoles. Fechas: 4 de marzo de 2027 LIBRE
        22 de abril de 2027 LIBRE 23 de abril de 2027 COMPLETO Horario: 9:00"""
        for html in [session,session.replace(' 4 de',' 04 de')]:
            with patch.object(student,'document',return_value=page(self.base+'actividad',html)):
                student.watch(self.c,source,doc)
            self.assertEqual(sorted(r['start'] for r in release.rows(self.c)['events']),['2027-03-04','2027-04-22'])

    def test_fp_map_and_links(self):
        src=dict(self.src,adapter='fp_sitemap')
        target=self.base+'hackathon-fp'
        body='<h1>Hackathon FP</h1> 19 de enero de 2027 Palacio de Congresos Valladolid Inscríbete aquí. Un hackathon que estudiantes de FP diseñan.'
        xml=f'<urlset><url><loc>{target}</loc><lastmod>2026-11-11</lastmod></url></urlset>'
        with patch.object(student,'document',return_value=page(target,body)):
            student.watch(self.c,src,(self.base,xml.encode(),None))
        event,=release.rows(self.c)['events']
        self.assertEqual((event['city'],event['place']['venue']),('Valladolid','Palacio de Congresos'))

    def test_secondary_eligibility(self):
        src=dict(self.src,adapter='stem_programs')
        index=page(self.base,'<a href="/robot">Robotics Challenge</a>')
        program='Robotics Challenge 17 ABRIL 2027 GRAN FINAL en Burgos. A estudiantes desde ESO, Bachillerato, FP y Universidad.'
        detail=page(self.base+'robot',program+f'<a href="{self.target}">WEB OFICIAL</a>')
        linked=program+' Dirigido a alumnos de ESO, Bachillerato, FP.'
        for body in [linked+' Cancelado',linked]:
            with patch.object(student,'document',side_effect=[detail,page(self.target,body)]):
                student.watch(self.c,src,index)
        event,=release.rows(self.c)['events']
        self.assertEqual((event['type'],event['city']),('Competiciones','Burgos'))
        self.assertTrue(self.c.execute("SELECT 1 FROM review_queue WHERE reason='status_review'").fetchone())

    def test_university_bulletin_requires_link_to_program(self):
        src=dict(self.src,adapter='school_news')
        index=page(self.base,'<a href="/es/noticias/tech-challenge">Tech Challenge</a>')
        target='https://techchallenge.example.org/'
        news=page(self.base+'es/noticias/tech-challenge',f'<a href="{target}">Web</a>')
        detail=page(target,"""<h1>Tech Challenge</h1> Gran Final 17–18 abril 2027 Presencial, Las Rozas, Madrid.
        Gran Final Fin de semana 17–18 de abril de 2027 Hackathon internacional dirigido a estudiantes.""")
        with patch.object(student,'document',side_effect=[news,detail]):
            student.watch(self.c,src,index)
        event,=release.rows(self.c)['events']
        self.assertEqual((event['city'],event['end']),('Las Rozas de Madrid','2027-04-18'))
        self.assertEqual(len(event['sources']),3)

    def test_eligibility_lost_for_conference_only(self):
        data="""<h3>JORNADAS DE SEGURIDAD Y CIBERDEFENSA</h3>26 y 27 de enero de 2027.
        Salón de Actos de la Escuela Politécnica Superior de la Universidad de Alcalá.
        <a href="/talleres">Talleres</a>"""
        workshop='<h2>Talleres</h2>Dirigidos a estudiantes de la UAH <h3>27 de enero de 2027</h3><span>9:00 · Aula 1</span><h4>Workshop A</h4>'
        src=dict(self.src,location=self.target)
        for claim in ['Organizan las Delegaciones de Estudiantes de la Escuela Politécnica Superior','']:
            with patch('estilos.fetch',return_value=('Escuela Politécnica Superior 28805 Alcalá de Henares (Madrid)',self.target)),\
                 patch.object(student,'document',return_value=page(self.base+'talleres',workshop)):
                programas.ciberseg(self.c,src,page(self.base,data+claim))
        event,=release.rows(self.c)['events']
        self.assertEqual(event['type'],'Talleres')
        limited=workshop.replace('Dirigidos a','Aforo limitado, con prioridad para')
        with patch('estilos.fetch',return_value=('Escuela Politécnica Superior 28805 Alcalá de Henares (Madrid)',self.target)),patch.object(
                student,'document',return_value=page(self.base+'talleres',limited)):
            programas.ciberseg(self.c,src,page(self.base,data))
        self.assertFalse(release.rows(self.c)['events'])
        self.assertTrue(self.c.execute("SELECT 1 FROM events WHERE status_reason='missing_eligibility'").fetchone())

    def test_security_news_does_not_create_dates_or_events(self):
        import actualidad
        source=dict(self.src,adapter='rss',section='student_security',publisher='Escuelas')
        item="""<item><title>National Cyber League</title><link>https://agenda.example.org/noticia</link>
        <pubDate>Wed, 18 Nov 2026 12:00:00 GMT</pubDate><description>Dirigida al alumnado de secundaria.
        Fase clasificatoria entre el 11 y el 22 de enero de 2027.</description></item>"""
        for audience,count in [('al profesorado',0),('al alumnado',1)]:
            xml='<rss><channel>'+item.replace('al alumnado',audience)+'</channel></rss>'
            student.watch(self.c,source,(self.base,xml.encode(),None))
            self.assertEqual(len(actualidad.latest(self.c)),count)
            self.assertFalse(release.rows(self.c)['events'])

    def test_network_health(self):
        self.assertEqual(rastreo.diagnostic(socket.gaierror()),'dns')
        self.assertEqual(rastreo.diagnostic(subprocess.CalledProcessError(60,'private')),'certificado')
        self.assertEqual(rastreo.diagnostic(ValueError('robots')),'robots')
        self.assertEqual(rastreo.diagnostic(ValueError('HTTP 403')),'HTTP 403')
        student.organization(self.c,(self.base,'Club de estudiantes',None),'Club','Club','Club de estudiantes',
                             'UPC','Barcelona',[self.base])
        with patch.object(student,'document',side_effect=TimeoutError()) as request:
            student.channels(self.c,dict(events=[]))
            student.channels(self.c,dict(events=[]),scheduled=True)
            self.assertEqual(request.call_count,1)
        with patch.object(student,'document',return_value=page(self.base,'')):
            student.channels(self.c,dict(events=[]))
        self.assertEqual(self.c.execute('SELECT failures FROM organization_channels').fetchone()[0],0)
        self.assertEqual(rastreo.metrics(self.c,dict(events=[]))['fuentes_con_error'],0)

    def test_previous_index_remains_visible_without_paging(self):
        for url in (self.base,self.target):
            for _ in range(3):student.monitored(self.c,dict(url=url,adapter='symposium'),TimeoutError())
        sources=dict(events=[],watch=[dict(url=self.base,adapter='symposium')])
        rows={r['url']:r for r in rastreo.monitored_sources(self.c,sources)}
        self.assertTrue(rows[self.base]['vigente'])
        self.assertFalse(rows[self.target]['vigente'])
        self.assertEqual(len(rows),2)
        self.assertEqual(rastreo.metrics(self.c,sources)['fuentes_con_error'],1)

    def test_health_counts_times_and_failed_cycles(self):
        stamp=datetime.now(timezone.utc).replace(microsecond=0)
        for delay,mode,ok in [(96,'full',True),(6,'full',True),(3,'tick',False),(0,'tick',True)]:
            summary=rastreo.history(self.c,(stamp-timedelta(hours=delay)).isoformat(),mode,ok)
        self.assertEqual([summary[k] for k in ('ciclos','completos','correctos','intervalo_maximo_minutos')],[3,1,2,180])
