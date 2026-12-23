"""Relectura de una misma fuente, con catálogos aislados y fechas fijas."""
from datetime import date
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from bs4 import BeautifulSoup
import convocatorias, db, rastreo, release, student


def page(url,html):
    soup=BeautifulSoup(html,'html.parser')
    return url,student.plain(soup),soup


class Continuidad(TestCase):
    def setUp(self):
        for target in ('descubrir.today','seguimiento.today'):
            self.enterContext(patch(target,return_value=date(2026,12,22) if target.startswith('desc') else '2026-12-22'))
        self.c=db.connect(':memory:')
        self.addCleanup(self.c.close)
        student.setup(self.c)
        self.url='https://club.example.org/eventos/taller'
        self.feed='https://club.example.org/agenda.ics'
        self.org=student.organization(self.c,(self.url,'Club de estudiantes',None),'Club','Club','Club de estudiantes')
        self.src=dict(name='Club',organization_id=self.org,kind='website',url=self.url)
        self.row=dict(name='Taller de Linux',url=self.url,startDate='2027-01-11',endDate='2027-01-11',
                      organizer={'name':'Club'},location={'address':{'addressLocality':'Madrid','addressCountry':'ES'}})
        self.row['@type']='Event'

    def detail(self,**changes):
        data=json.dumps(dict(self.row,**changes))
        student.structured(self.c,self.src,page(self.url,'<script type="application/ld+json">'+data+'</script>'))

    def events(self):
        return release.rows(self.c)['events']

    def calendar(self,extra='',name='Taller de Linux',url=True):
        student.channel(self.c,self.org,self.feed,self.url)
        raw='\r\n'.join(['BEGIN:VCALENDAR','VERSION:2.0','X-WR-CALNAME:Club','BEGIN:VEVENT','UID:weekly',
            'SUMMARY:'+name,'DTSTART;VALUE=DATE:20270111','DTEND;VALUE=DATE:20270112','LOCATION:Madrid, España',
            *(['URL:'+self.url] if url else []),*extra.splitlines(),'END:VEVENT','END:VCALENDAR',''])
        with patch('conectores.fetch',return_value=(raw,self.feed)):
            student.channels(self.c,{'events':[]})

    def test_fragment_publish(self):
        self.detail(url=self.url+'#info')
        self.assertEqual(self.events()[0]['url'],self.url+'#info')
        student.startup(self.c,dict(name='Demo',university='Universidad',program='Aula',quote='Demo creado por estudiantes',
            stage='proyecto',stageQuote='proyecto'),(self.url,'Demo creado por estudiantes, proyecto Aula',None))
        with TemporaryDirectory() as temp:
            path=Path(temp)
            (path/'index.html').write_text('<a href="agenda/">Agenda</a>')
            release.publish(self.c,path,migrate=True)
            self.assertTrue((path/'manifest.json').exists())

    def test_rename(self):
        self.detail()
        self.assertEqual(len(self.events()),1)
        ident=self.events()[0]['id']
        self.detail(name='Taller de Linux y Git')
        self.assertEqual([(r['id'],r['name']) for r in self.events()],[(ident,'Taller de Linux y Git')])

    def test_new_edition_same_structured_id(self):
        uid={'@id':self.url+'#event'}
        self.detail(**uid)
        first=self.events()[0]['id']
        self.c.execute("UPDATE events SET status='archived',state='past' WHERE id=?",(first,))
        self.detail(**uid,startDate='2028-01-11',endDate='2028-01-11')
        self.assertEqual([r['start'] for r in self.events()],['2028-01-11'])
        self.assertNotEqual(first,self.events()[0]['id'])
        self.detail(**uid,startDate='2028-01-13',endDate='2028-01-13')
        self.assertEqual([r['start'] for r in self.events()],['2028-01-13'])

    def test_calendar_keeps_registration(self):
        self.calendar()
        self.assertEqual(len(self.events()),1)
        self.detail(offers={'url':self.url+'/plazas','availability':'https://schema.org/InStock'})
        self.assertEqual(len(self.events()),1)
        reg=self.events()[0]['registration']
        self.calendar()
        self.assertEqual(self.events()[0].get('registration'),reg)
        count=lambda:self.c.execute('SELECT count(*) FROM revisions WHERE event_id IS NOT NULL').fetchone()[0]
        revisions=count()
        self.detail(offers={'url':self.url+'/plazas','availability':'https://schema.org/InStock'})
        self.calendar()
        self.assertEqual(count(),revisions)

    def test_refund_clause(self):
        self.detail()
        row=dict(self.row,name='Hackathon Linux',eventStatus='EventScheduled')
        html='<p>Si el evento es cancelado, se devolverá el importe.</p><script type="application/ld+json">'+json.dumps(row)+'</script>'
        convocatorias.detail(self.c,dict(index='hack_directory',url=self.url),page(self.url,html))
        self.assertEqual(len(self.events()),1)

    def test_exdate(self):
        rule='RRULE:FREQ=WEEKLY;COUNT=3'
        self.calendar(rule)
        self.assertEqual(len(self.events()),3)
        self.calendar(rule+'\nEXDATE;VALUE=DATE:20270118')
        self.assertEqual(sorted(r['start'] for r in self.events()),['2027-01-11','2027-01-25'])

    def test_degree_not_organization(self):
        src=dict(adapter='uab',city='Barcelona',university='UAB')
        student.directories(self.c,src,page(self.url,'<li><strong>Club d’Emprenedors</strong></li><li><strong>Màster en Ciberseguretat</strong></li>'))
        self.assertEqual({r['name'] for r in release.rows(self.c)['organizations']},{'Club','Club d’Emprenedors'})

    def test_unrelated_students_not_founders(self):
        src=dict(adapter='program',name='Demo',program='Aula',university='U',quote='estudiantes del Máster Universitario',
                 stage='proyecto',stageQuote='proyecto',published='03/03/2026')
        doc=page(self.url,'03/03/2026 Aula presenta el proyecto Demo. Asistieron estudiantes del Máster Universitario.')
        student.startup(self.c,src,doc)
        self.assertEqual(release.rows(self.c)['startups'],[])

    def test_student_workshop(self):
        self.calendar(name='Taller de soldadura')
        self.assertEqual([r['name'] for r in self.events()],['Taller de soldadura'])

    def test_calendar_without_url(self):
        self.calendar(url=False)
        self.assertEqual(len(self.events()),1)
        self.assertEqual(self.events()[0]['url'],self.feed)

    def test_independent_source_health(self):
        a=dict(adapter='association',url=self.url)
        b=dict(adapter='event',url=self.url)
        student.monitored(self.c,a,ValueError('fallo'))
        student.monitored(self.c,b,self.row)
        self.assertEqual(self.c.execute("SELECT failures FROM monitored WHERE url=?",(self.url,)).fetchone()[0],1)
        student.monitored(self.c,a,self.row)
        self.assertEqual(self.c.execute("SELECT failures FROM monitored WHERE url=?",(self.url,)).fetchone()[0],0)

    def test_scoped_schedule_does_not_disable_public_filter(self):
        import descubrir
        self.assertIsNone(descubrir.parse(dict(self.row,name='Taller de soldadura'),self.url))
        self.calendar(name='Taller de soldadura')
        stats=rastreo.metrics(self.c,dict(events=[],watch=[],startups=[],directories=[]))
        self.assertEqual(stats['ultima_lectura_calendarios']['leidos'],1)

    def test_exdate_only_applies_within_its_original_feed(self):
        rule='RRULE:FREQ=WEEKLY;COUNT=3'
        self.calendar(rule)
        for channel in (self.feed+'2',self.feed):
            rastreo.exclude_instance(self.c,self.org,channel,'another','weekly#2027-01-11','EXDATE','https://club.example.org/')
        self.assertEqual(len(self.events()),3)

    def test_unknown_city_not_taken_from_university(self):
        src=dict(adapter='ceet',url=self.url)
        def card(place):
            return f'''<div class="tmm_member"><b class="tmm_names">Consejo de Estudiantes</b>
                <span class="tmm_job">Escuela Politécnica{place}</span><p class="tmm_desc">Universidad de Madrid</p>
                <a href="https://university.example.org/">Universidad</a></div>'''
        doc=page(self.url,'<main class="tmm_socios">'+card(' de Cáceres')+card('')+'</main>')
        for _ in range(2):student.directories(self.c,src,doc)
        rows=[r for r in release.rows(self.c)['organizations'] if r['id']!=self.org]
        self.assertEqual([(r['city'],r['channels']) for r in rows],[('Cáceres',[])])
        self.assertEqual(self.c.execute("SELECT count(*) FROM review_queue WHERE reason='ceet_location'").fetchone()[0],1)
        rastreo.verify_documents(self.c)

    def test_ceet_auxiliary_contact_must_reference_the_same_campus(self):
        ref=dict(school='Escuela Superior',university='Universidad de Navarra',campus='Escuela Superior',
                 city='Pamplona',address='31006 Pamplona',source='https://campus.example.org/',channel=False)
        doc=page(self.url,'''<main class="tmm_socios"><div class="tmm_member">
            <b class="tmm_names">Delegación de Estudiantes</b><span class="tmm_job">Escuela Superior</span>
            <p class="tmm_desc">Universidad de Navarra</p></div></main>''')
        with patch.object(student,'document',return_value=page(ref['source'],'Rectorado 31006 Pamplona')):
            student.directories(self.c,dict(adapter='ceet',url=self.url,campuses=[ref]),doc)
        self.assertEqual([r['id'] for r in release.rows(self.c)['organizations']],[self.org])

    def test_olympiad_scope_and_invitation(self):
        src=dict(adapter='ioai',url='https://ioai-spain.org/es/')
        target=src['url']+'competitions/ioai-2026-2027/'
        listing=page(src['url'],f'<a href="{target}">El ciclo 2026–2027</a><a href="/archive">Otras ediciones</a>')
        body='''<div id="hero">IOAI España 2026–2027<a href="/es/sign-up/">Inscribirse</a></div>
        Los estudiantes de secundaria entrenan y prueban modelos reales de IA.
        <summary class="cycle-phases_row">Fase 1 13 – 14 feb 2027</summary>La fase 1 se celebra en línea.
        <summary class="cycle-phases_row">Fase 2 6 – 7 mar 2027</summary>La fase 2 también se celebra en línea.
        <summary class="cycle-phases_row">Final nacional 20 – 21 mar 2027</summary>
        Campamento de selección 22 – 28 mar 2027 Los estudiantes invitados entrenan.
        La fase regional puede realizarse en un centro autonómico u online.
        La final nacional y el campamento de selección son presenciales, en Barcelona.
        Final mundial 4 – 10 jul 2027 en Singapur.'''
        with patch.object(student,'document',return_value=page(target,body)):
            for _ in range(2):student.watch(self.c,src,listing)
        online,final,training=sorted(self.events(),key=lambda x:x['start'])
        self.assertEqual((online['modality'],online['city'],online['coords']),('online',None,None))
        self.assertEqual(online['registration']['url'],src['url']+'sign-up/')
        self.assertEqual((final['city'],final['start'],training['end']),('Barcelona','2027-03-20','2027-03-28'))
        self.assertNotIn('registration',training)
        self.assertEqual(self.c.execute("SELECT count(*) FROM review_queue WHERE reason='modality_review'").fetchone()[0],1)
        rastreo.verify_documents(self.c)

    def test_planned_date_is_not_confirmation(self):
        import hygiene
        from datetime import datetime,timezone
        root='https://aptecnotoledo.wixsite.com/aptt'
        target=root+'/single-post/olimpiada'
        heading='Lanzamiento de la II Olimpiada de la Tecnología Curso: 2026/27'
        listing=page(root,f'<a href="{target}">{heading}</a>')
        article=heading+'. II Olimpiada de Tecnología de Toledo, una iniciativa dirigida al alumnado de ESO y Bachillerato. Una final presencial en las instalaciones de la EIIA de Toledo, prevista para el 15 de junio de 2027.'
        src=dict(adapter='aptt',url=root)
        def run(body):
            with patch.object(student,'document',return_value=page(target,body)):
                student.watch(self.c,src,listing)
        run(article)
        first,=self.events()
        self.assertIsNone(first['start'])
        self.assertIn('prevista',first['expected'])
        hygiene.maintain(self.c,datetime(2027,6,16,tzinfo=timezone.utc))
        self.assertFalse(self.events())
        run(article.replace('prevista para el 15','que se celebrará el 19'))
        second,=self.events()
        self.assertEqual((second['id'],second['start']),(first['id'],'2027-06-19'))

    def test_incomplete_registration_does_not_cancel_competition(self):
        import programas
        body="""CyberLehia 2027 Fases de la competición
        Puede participar cualquier alumna o alumno de Centros Integrados de Formación Profesional de Euskadi.
        Primera fase (Online CTF): Del 14 al 18 de enero.
        Final: El 17 de marzo. Sede de la final: Bilbao ."""
        for extra in ('','. Si faltan datos, la inscripción quedará anulada.'):
            programas.cyberlehia(self.c,dict(url=self.url),page(self.url,body+extra))
            self.assertEqual(len(self.events()),2)

    def test_revisit_supplies_end(self):
        self.detail(endDate=None)
        self.assertIsNone(self.events()[0]['end'])
        html='<script type="application/ld+json">'+json.dumps(self.row)+'</script>'
        rastreo.check_status(self.c,{'url':self.url},page(self.url,html))
        self.assertEqual([r['end'] for r in self.events()],['2027-01-11'])

    def test_stale_feed_after_postponement(self):
        self.calendar()
        self.detail(eventStatus='https://schema.org/EventPostponed')
        self.assertIsNone(self.events()[0]['start'])
        self.calendar()
        self.assertIsNone(self.events()[0]['start'])

    def test_duplicate_after_venue_change(self):
        def event(oid,venue):
            link=f'https://{oid}.example.org/'
            data=dict(name='Taller de Linux',type='Talleres',url=link,city='Madrid',start='2027-01-11',end='2027-01-11',
                      place=dict(venue=venue))
            student.save_event(self.c,oid,data,self.org,(link,'Club de estudiantes',None),
                               dict(eligibility=('organizer','Club de estudiantes')))
        event('a','Centro Norte')
        event('b','Centro Sur')
        self.assertEqual(len(self.events()),2)
        event('b','Centro Norte')
        rastreo.audit_records(release.rows(self.c))
        self.assertTrue(self.c.execute("SELECT 1 FROM review_queue WHERE reason='possible_duplicate'").fetchone())

    def test_decline_after_known_transition(self):
        import hygiene
        from datetime import datetime,timezone
        student.startup(self.c,dict(name='Demo',university='Universidad',program='Aula',quote='Demo creado por estudiantes',
            stage='proyecto',stageQuote='proyecto'),(self.url,'Demo creado por estudiantes, proyecto Aula',None))
        self.detail(endDate=None)
        for day in ('2027-02-01','2027-03-01'):
            self.detail(url=self.url+'/'+day,startDate=day,endDate=day,name='Taller de Linux '+day)
        self.assertEqual(len(self.events()),3)
        with TemporaryDirectory() as temp:
            path=Path(temp)
            (path/'index.html').write_text('<a href="agenda/">Agenda</a>')
            release.publish(self.c,path,migrate=True)
            hygiene.maintain(self.c,datetime(2027,1,16,tzinfo=timezone.utc))
            self.assertEqual(len(self.events()),2)
            release.publish(self.c,path)

    def test_calendar_removal_needs_review(self):
        self.calendar()
        raw='BEGIN:VCALENDAR\r\nVERSION:2.0\r\nEND:VCALENDAR\r\n'
        with patch('conectores.fetch',return_value=(raw,self.feed)):
            student.channels(self.c,{'events':[]})
        self.assertEqual(len(self.events()),1)
        self.assertIsNotNone(self.c.execute("SELECT id FROM review_queue WHERE reason='missing_uid'").fetchone())

    def test_not_found_review(self):
        self.detail()
        student.monitored(self.c,dict(url=self.url,adapter='recheck'),ValueError('HTTP 404'))
        self.assertTrue(self.c.execute("SELECT id FROM review_queue WHERE source=? AND reason='missing_detail'",(self.url,)).fetchone())
        self.assertEqual(len(self.events()),1)

    def test_morning_label(self):
        import programas
        body='''2026/27 FIRST <div class="elementor-accordion-item">
        <h3 class="elementor-tab-title">FLL Madrid</h3>
        <table><tr><td>FIRST LEGO League</td><td>15 de enero de 2027 (MAÑANA)</td></tr></table></div>'''
        programas.first_calendar(self.c,page(self.url,body),(self.url,'Para estudiantes','estudiantes'))
        self.assertEqual([r['start']for r in self.events()],['2027-01-15'])

    def test_organizer_proof_is_not_just_name(self):
        student.channel(self.c,self.org,self.url,self.url)
        source=dict(id='club-hack',name='Club',city='Madrid',organization=self.org,quote='Club',type='Hackathons',dates='11 de enero de 2027')
        student.event(self.c,source,page(self.url,'Club Madrid 11 de enero de 2027'))
        self.assertTrue(self.c.execute("""SELECT 1 FROM evidence WHERE field_path='eligibility'
                   AND event_id='club-hack' AND quote='Club de estudiantes'""").fetchone())
