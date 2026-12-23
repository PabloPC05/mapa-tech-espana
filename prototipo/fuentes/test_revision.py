"""Revisión local de altas y comprobaciones de continuidad, sin consultas de red."""
from datetime import date
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from bs4 import BeautifulSoup
import db, rastreo, release, student, submit


class Review(TestCase):
    def setUp(self):
        for target in ['descubrir.today','seguimiento.today']:
            clock=patch(target,return_value=date(2026,12,22) if target.startswith('desc') else '2026-12-22')
            clock.start()
            self.addCleanup(clock.stop)
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path=Path(temp.name)/'decision.json'
        self.c=db.connect(self.path.with_suffix('.sqlite3'))
        self.addCleanup(self.c.close)
        student.setup(self.c)
        self.site='https://club.example.org/'
        self.event=dict(name='Prueba',quote='Para estudiantes',type='Talleres',city='Madrid',dates='23 de abril de 2027')

    def request(self,kind,fields):
        url=self.site+kind
        raw='<h1>'+fields['name']+'</h1><p>'+' '.join(fields.values())+'</p>'
        with patch('estilos.fetch',return_value=(raw,url)):
            ident=submit.enqueue(self.c,url,kind)
            submit.process(self.c)
        row=self.c.execute("SELECT status,draft_json FROM submissions WHERE id=?",(ident,)).fetchone()
        self.assertEqual(row['status'],'quarantine')
        decision=dict(submission=ident,reason='Fuente comprobada',pageHash=json.loads(row['draft_json'])['pageHash'],
                      kind=kind,fields=fields)
        self.path.write_text(json.dumps(decision))
        self.path.chmod(0o600)
        return ident,raw,url

    def test_promotion_has_owner_and_evidence(self):
        for kind,fields in [
            ('event',self.event),
            ('organization',dict(name='Club',quote='Club de estudiantes',city='Madrid',category='Club',university='Universidad de Ejemplo')),
            ('startup',dict(name='Idea',quote='Idea fundada por estudiantes',university='Universidad de Ejemplo',
                            program='Programa',published='21/12/2026',stage='proyecto',stageQuote='proyecto'))]:
            ident,raw,url=self.request(kind,fields)
            with patch('estilos.fetch',return_value=(raw,url)):
                revision=submit.approve(self.c,ident,self.path)
                with self.assertRaises(ValueError):submit.approve(self.c,ident,self.path)
            audit=self.c.execute('SELECT actor,reason FROM revisions JOIN revision_evidence ON id=revision_id WHERE id=?',(revision,)).fetchone()
            self.assertTrue(audit['actor'].startswith('local:'))
            self.assertEqual(audit['reason'],'Fuente comprobada')
            self.assertEqual(len(release.rows(self.c)[student.TABLE[kind]]),1)

    def test_modified_page_permissions_and_no_partial_writes(self):
        ident,raw,url=self.request('event',self.event)
        self.path.chmod(0o644)
        with self.assertRaises(PermissionError):submit.approve(self.c,ident,self.path)
        self.path.chmod(0o600)
        for actual in [raw+'<p>Cambio</p>',raw]:
            if actual==raw:
                record=json.loads(self.path.read_text())
                record['fields']['dates']='24 de mayo de 2028'
                self.path.write_text(json.dumps(record))
            with patch('estilos.fetch',return_value=(actual,url)):
                with self.assertRaises(ValueError):submit.approve(self.c,ident,self.path)
            self.assertEqual(self.c.execute("SELECT status FROM submissions").fetchone()[0],'quarantine')
            self.assertEqual(release.rows(self.c)['events'],[])

    def test_local_differences_in_auto(self):
        ident,raw,url=self.request('event',self.event)
        with patch('estilos.fetch',return_value=(raw,url)):submit.approve(self.c,ident,self.path)
        row={'@type':'Event','name':'Prueba','startDate':'2027-04-24','eventStatus':'https://schema.org/EventCancelled',
             'location':dict(name='Club',address=dict(addressLocality='Segovia',addressCountry='ES')),
             'offers':dict(url=self.site+'registro',availability='https://schema.org/InStock')}
        html='<script type="application/ld+json">'+json.dumps(row)+'</script>'
        with patch('estilos.fetch',return_value=(html,url)):
            data=submit.draft(url,'event')[0]
        diff,=submit.differences(self.c,dict(data,type='auto'))
        self.assertTrue({'city','venue','eventStatus','registration','startDate'}<=set(diff['changes']))

    def test_graduation_limit_and_incomplete_month(self):
        for i,birth in enumerate(('2024-02','2024-03-01','2024-02-29')):
            name='Equipo '+str(i)
            quote=f'{name} fundado el {birth} por graduados el 2022-02-28'
            src=dict(name=name,program='Aula',quote=quote,university='Universidad',stage='proyecto',
                     stageQuote='Proyecto',founder_basis='recent_graduate',graduated_on='2022-02-28',founded_on=birth)
            student.startup(self.c,src,(self.site,quote+' Proyecto Aula',None))
        self.assertEqual(self.c.execute("SELECT count(*) FROM review_queue WHERE reason='ambiguous_graduation'").fetchone()[0],3)
        birth='2024-02-28'
        quote=f'Equipo fundado el {birth} por graduados el 2022-02-28'
        student.startup(self.c,dict(src,quote=quote,founded_on=birth,name='Equipo'),(self.site,quote+' Proyecto Aula',None))
        row,=self.c.execute('SELECT founder_basis,founded_on FROM startups')
        self.assertEqual(tuple(row),('recent_graduate',birth))

    def test_website_and_coverage(self):
        student.organization(self.c,(self.site,'Club de estudiantes',None),'Club','Club','Club de estudiantes',
                             'Universidad','Barcelona',['https://club.example.org:443/',self.site])
        self.assertEqual(release.rows(self.c)['organizations'][0]['website'],self.site)
        config=dict(events=[dict(url=self.site.rstrip('/'))],startups=[dict(url='https://demo.example.org/')],
                    watch=[dict(url='https://eventos.uam.es/sitemap.xml',adapter='symposium',coverageRegion='Madrid')])
        channels,_=rastreo.coverage(self.c,config)
        self.assertEqual(sum(r['encontrados'] for r in channels),3)
        self.assertEqual(sum(r['sin_actividad_acreditada'] for r in channels),3)
        self.assertIn('Madrid',{r['territorio'] for r in channels})

    def test_date_collision_on_existing_record(self):
        for i,day in [(1,'2027-03-04'),(2,'2027-03-02'),(2,'2027-03-04')]:
            url=self.site+str(i)
            item=dict(name='Demo',city='Madrid',type='Talleres',start=day,end=day,url=url)
            raw=json.dumps(item)
            student.save_event(self.c,str(i),item,None,(url,raw,'Event'),dict(eligibility=('audience',raw)),reschedule=True)
        rastreo.audit_records(release.rows(self.c))
        self.assertEqual(self.c.execute("SELECT status FROM events WHERE id='2'").fetchone()[0],'quarantine')

    def test_published_gdg_has_new_date_outside_index(self):
        base='https://gdg.community.dev/gdg-on-campus-club/'
        url='https://gdg.community.dev/events/details/google-gdg-on-campus-club-presents-demo/'
        student.organization(self.c,(base,'Club de estudiantes',None),'Club','Club','Club de estudiantes',
                             'Universidad','Barcelona',[base])
        src=dict(self.c.execute("SELECT * FROM organization_channels").fetchone(),name='Club')
        def page(day):
            obj=dict(url=url,id=15,chapter_title='GDG on Campus · Club',title='Demo',venue_city='Barcelona',
                     venue_country_code='ES',start_date_iso=day,end_date_iso=day,status='Published')
            html='<script id="__NEXT_DATA__">'+json.dumps(dict(props=dict(pageProps=dict(eventData=obj))))+'</script>'
            return url,'',BeautifulSoup(html,'html.parser')
        student.structured(self.c,src,page('2027-01-21'))
        rastreo.check_status(self.c,dict(url=url),page('2027-01-25'))
        event,=release.rows(self.c)['events']
        self.assertEqual(event['start'],'2027-01-25')

    def test_no_end_verified_only_against_same_document(self):
        url=self.site+'calendario'
        student.organization(self.c,(self.site,'Club de estudiantes',None),'Club','Club','Club de estudiantes',
                             'Universidad','Barcelona',[self.site])
        src=dict(self.c.execute("SELECT * FROM organization_channels").fetchone(),name='Club')
        def page(name):
            obj={'@type':'Event','name':'Taller de Linux','url':url,'startDate':'2027-01-21',
                 'location':dict(address=dict(addressLocality='Barcelona',addressCountry='ES')),'description':name}
            html='<script type="application/ld+json">'+json.dumps(obj)+'</script>'
            return url,'',BeautifulSoup(html,'html.parser')
        student.structured(self.c,src,page('Demo'))
        self.c.execute("UPDATE events SET checked='2020-01-01',verified_at='2020-01-01'")
        rastreo.check_status(self.c,dict(url=url),page('Diferente'))
        checked,verified=self.c.execute('SELECT checked,verified_at FROM events').fetchone()
        self.assertNotEqual(checked,'2020-01-01')
        self.assertEqual(verified,'2020-01-01')
        rastreo.check_status(self.c,dict(url=url),page('Demo'))
        self.assertNotEqual(self.c.execute('SELECT verified_at FROM events').fetchone()[0],'2020-01-01')

    def test_escaped_literal_uses_the_original_document(self):
        q='Convocatoria de la asociación "Club"'
        raw=json.dumps(dict(description=q))
        quote=student.json_quote(raw,q)
        self.assertIn(quote,raw)
        self.assertNotIn(q,raw)
        with self.assertRaises(ValueError):student.json_quote(raw,'Otra convocatoria')

    def test_authenticated_corrections_and_obsolete_decision(self):
        for kind,before,after in [
            ('event',self.event,dict(type='CTF',dates='28 de abril de 2027',city='Segovia')),
            ('organization',dict(name='Club',quote='Club de estudiantes',city='Madrid',category='Club',
                                 university='Universidad de Ejemplo'),dict(category='Asociación',city='Segovia',university='Universidad Demo')),
            ('startup',dict(name='Idea',quote='Idea fundada por estudiantes',university='Universidad de Ejemplo',
                            program='Programa',published='21/12/2026',stage='proyecto',stageQuote='proyecto'),
             dict(name='Equipo',stage='constituida',quote='Equipo fundado por estudiantes',stageQuote='empresa constituida'))]:
            ident,raw,url=self.request(kind,before)
            with patch('estilos.fetch',return_value=(raw,url)):submit.approve(self.c,ident,self.path)
            table=student.TABLE[kind]
            target=self.c.execute(f'SELECT id FROM {table}').fetchone()[0]
            if kind=='startup':
                self.c.execute("UPDATE startups SET website='https://demo.example.org/'")
            ident,raw,url=self.request(kind,dict(before,**after))
            snapshot=json.loads(self.c.execute('SELECT draft_json FROM submissions WHERE id=?',(ident,)).fetchone()[0])
            revision=snapshot['differences'][0]['revision']
            decision=dict(json.loads(self.path.read_text()),target=target)
            with patch('estilos.fetch',return_value=(raw,url)):
                self.path.write_text(json.dumps(dict(decision,revision=revision-1)))
                with self.assertRaises(ValueError):submit.approve(self.c,ident,self.path)
                self.path.write_text(json.dumps(dict(decision,revision=revision)))
                submit.approve(self.c,ident,self.path)
            result,=self.c.execute(f"SELECT * FROM {table} WHERE status='active'")
            self.assertEqual(result['id'],target)
            if kind=='event':self.assertEqual((result['start'],result['category']),('2027-04-28','CTF'))
            if kind=='organization':self.assertEqual(result['kind'],'Asociación')
            if kind=='startup':self.assertEqual((result['website'],result['stage']),('https://demo.example.org/','constituida'))

    def test_regional_siblings_survive_duplicate_with_signup(self):
        import campus_sources as campus
        url=self.site+'2027/'
        title='Olimpiada de Informática'
        day=date(2027,3,5)
        entry=dict(name=title,url=self.site+'first',city='Madrid',start=str(day),end=str(day),type='Competiciones')
        student.save_event(self.c,'other',entry,None,(entry['url'],title,None),dict(eligibility=('audience',title)))
        item=dict(url=url,name=title,adapter='regional',index=self.site,audience=(self.site,'Para estudiantes','estudiantes'))
        sessions=[(town,None,day,day,'5 de marzo de 2027',town) for town in ('Madrid','Segovia')]
        html=f'<h1>{title}</h1><p>Madrid Segovia 5 de marzo de 2027</p><a href="/registro">Inscripción</a>'
        soup=BeautifulSoup(html,'html.parser')
        with patch.object(student,'read',return_value=(url,student.plain(soup),soup)),patch.object(campus,'regional_sessions',return_value=sessions):
            student.each(self.c,[item],campus.regional)
        events=release.rows(self.c)['events']
        self.assertEqual({e['city']for e in events},{'Madrid','Segovia'})
        self.assertEqual(next(e for e in events if e['city']=='Segovia')['registration']['url'],self.site+'registro')

    def test_nested_index_credit_and_clean_context(self):
        index=self.site+'sitemap.xml'
        def collect(c,src,doc):
            student.each(c,[dict(url=self.site,adapter='school')],leaf,nested=True)
        def leaf(c,src,doc):
            student.organization(c,(self.site,'Club de estudiantes',None),'Club','Club','Club de estudiantes',
                                 'Universidad','Barcelona')
        with patch.object(student,'read',return_value=(self.site,'',None)):
            student.each(self.c,[dict(url=index,adapter='school')],collect)
        channels,_=rastreo.coverage(self.c,dict(directories=[dict(url=index,adapter='school')]))
        self.assertEqual(channels[0]['sin_actividad_acreditada'],0)

    def test_correct_date_preserves_club_and_links(self):
        old_day='2027-01-21'
        url=self.site+'event'
        club=student.organization(self.c,(self.site,'Club de estudiantes',None),'Club','Club','Club de estudiantes',
                                  'Universidad','Madrid')
        item=dict(name='Prueba',type='Talleres',city='Madrid',url=url,start=old_day,end=old_day)
        student.save_event(self.c,'stable',item,club,(url,'Club',None),dict(eligibility=('organizer','Club')))
        ident,raw,url=self.request('event',self.event)
        snapshot=json.loads(self.c.execute("SELECT draft_json FROM submissions WHERE id=?",(ident,)).fetchone()[0])
        decision=dict(json.loads(self.path.read_text()),target='stable',revision=snapshot['differences'][0]['revision'])
        self.path.write_text(json.dumps(decision))
        with patch('estilos.fetch',return_value=(raw,url)):submit.approve(self.c,ident,self.path)
        self.assertEqual(tuple(self.c.execute("SELECT organization_id,start FROM events WHERE id='stable'").fetchone()),
                         (club,'2027-04-23'))
        self.assertEqual(self.c.execute("SELECT day FROM activity WHERE event_id='stable'").fetchone()[0],'2027-04-23')

    def test_postponed_in_discovery_total(self):
        day='2027-04-23'
        item=dict(name='Prueba',type='Talleres',city='Madrid',url=self.site,start=day,end=day)
        student.save_event(self.c,'postponed',item,None,(self.site,'Estudiantes',None),dict(eligibility=('audience','Estudiantes')))
        student.change(self.c,None,self.site,dict(name='Prueba',startDate=day),'EventPostponed',
                       (self.site,'EventPostponed','Event.eventStatus'))
        event,=release.rows(self.c)['events']
        self.assertEqual(event['eventState'],'postponed')
        self.assertEqual(student.discovery_counts(self.c)['eventos_descubiertos'],1)

    def test_calendar_requires_explicit_town(self):
        import conectores
        source=dict(url=self.site,city='Madrid',country='ES',_club_calendar=True)
        for street in ('','Aula 1.2','Salón de actos','Calle de Valencia, 12'):
            self.assertIsNone(conectores.calendar_city(source,street))
        self.assertEqual(conectores.calendar_city(source,'Aula 1.2, Barcelona, España'),'Barcelona')
        row=dict(title='Taller de Linux',description='',url=self.site+'dia',start_date='2027-01-03',
                 end_date='2027-01-04',venue={})
        with patch.object(conectores,'fetch',return_value=(json.dumps(dict(events=[row],total_pages=1)),self.site)):
            self.assertEqual(list(conectores.tribe(source)),[])

    def test_institutional_home_is_not_a_community_feed(self):
        import campus_sources as campus
        base='https://www.fib.upc.edu/asociaciones/'
        html='<a href="/">Inicio</a><a href="/ca/agenda/">Agenda</a><a href="https://upc.edu">UPC</a><a href="https://club.example.org/">Club</a>'
        soup=BeautifulSoup(html,'html.parser')
        self.assertEqual(list(campus.websites(soup.select('a[href]'),base)),[self.site])
        org=student.organization(self.c,(base,'Club de estudiantes',None),'Club','Club','Club de estudiantes',
                                 'Universidad','Barcelona',['https://www.upc.edu/','https://fib.upc.edu/es/agenda/'])
        self.assertFalse(self.c.execute("SELECT id FROM organization_channels WHERE organization_id=?",(org,)).fetchone())
        nested='https://fib.upc.edu/club'
        student.channel(self.c,org,nested,base)
        ch=dict(self.c.execute("SELECT * FROM organization_channels WHERE organization_id=?",(org,)).fetchone(),name='Club')
        self.assertFalse(student.organizer_matches(self.c,ch,dict(url=nested+'/evento/actividad')))

    def test_correction_is_rechecked_and_survives_next_ingestion(self):
        ident,raw,url=self.request('event',self.event)
        with patch('estilos.fetch',return_value=(raw+'<input type="hidden" name="nonce" value="k2">',url)):
            submit.approve(self.c,ident,self.path)
        code=self.c.execute("SELECT id FROM events").fetchone()[0]
        self.c.execute("UPDATE events SET verified_at='2024-01-01'")
        self.c.commit()
        old=dict(name='Prueba',type='Charlas',city='Segovia',url=url,start='2027-04-04',end='2027-04-04')
        student.save_event(self.c,code,old,None,(url,'Club',None),dict(eligibility=('audience','Club')))
        with patch('estilos.fetch',return_value=(raw,url)):submit.revalidate(self.c)
        active=self.c.execute("SELECT * FROM events").fetchone()
        self.assertEqual((active['status'],active['start'],active['category']),('active','2027-04-23','Talleres'))
        self.assertNotEqual(active['verified_at'],'2024-01-01')
        with patch('estilos.fetch',return_value=(raw.replace('23 de abril','29 de abril'),url)):submit.revalidate(self.c)
        self.assertTrue(self.c.execute("SELECT 1 FROM review_queue WHERE reason='approved_change'").fetchone())
        self.assertEqual(self.c.execute("SELECT start FROM events").fetchone()[0],'2027-04-23')

    def test_same_time_utc_and_local_with_two_venues(self):
        for city,hour in [('Madrid','11:00'),('Las Palmas de Gran Canaria','12:00')]:
            local=dict(city=city,name='Torneo',url=self.site+'1',start='2027-02-05',startAt='2027-02-05T12:00',
                       place=dict(address='Calle del Sol, 2'))
            utc=dict(local,url=self.site+'2',startAt='2027-02-05T'+hour+'Z')
            self.assertTrue(rastreo.equivalent(local,utc))
            self.assertFalse(rastreo.equivalent(local,dict(utc,place=dict(address='Calle de la Luna, 5'))))
            self.assertFalse(rastreo.equivalent(local,dict(utc,startAt='2027-02-05T15:00Z')))

    def test_concurrent_intake_when_writer_is_busy(self):
        import intake,hygiene
        from concurrent.futures import ThreadPoolExecutor
        path=self.path.with_suffix('.sqlite3')
        fields=dict(name='Proyecto',program='Programa',quote='estudiantes',stage='proyecto',
                    stageQuote='Proyecto',university='Universidad')
        uid=student.startup(self.c,fields,(self.site,'Proyecto Programa estudiantes',None))
        token='q'*44
        self.c.execute("INSERT INTO confirmations VALUES(?,?,?,datetime('now'),datetime('now','+1 day'),NULL)",
                       (hygiene.digest(token),uid,'demo@example.org'))
        self.c.commit()
        self.c.execute("BEGIN IMMEDIATE")
        with patch.object(submit,'DATABASE',path):
            with ThreadPoolExecutor(2) as pool:
                ids=list(pool.map(lambda _:intake.accept('/api/submit',dict(url=self.site)),range(2)))
            self.assertEqual(ids[0],ids[1])
            self.assertTrue(intake.accept('/api/confirm',dict(token=token)))
            self.assertIsNone(intake.accept('/api/confirm',dict(token=token)))
            self.assertNotIn(token.encode(),path.with_suffix('.inbox.sqlite3').read_bytes())
            self.c.commit()
            intake.flush(self.c)
            intake.flush(self.c)
            self.assertIsNone(intake.accept('/api/confirm',dict(token=token)))
        self.assertEqual(self.c.execute("SELECT id FROM submissions").fetchall()[0][0],ids[0])
        self.assertEqual(self.c.execute("SELECT count(*) FROM submissions").fetchone()[0],1)
        self.assertTrue(self.c.execute("SELECT last_confirmed_at FROM startups").fetchone()[0])

    def test_repeated_named_editions_never_remove_current(self):
        url=self.site+'calendario'
        day='2027-01-21'
        item=dict(name='Taller de Linux',type='Talleres',city='Madrid',url=url,start=day,end=day)
        student.save_event(self.c,'linux',item,None,(url,'Club',None),dict(eligibility=('audience','Club')))
        for dates in [['2026-01-21',day],[day,'2027-01-23']]:
            blocks=[{'@type':'Event','name':item['name'],'url':url,'startDate':x,'endDate':x,
                     'location':dict(address=dict(addressLocality='Madrid',addressCountry='ES'))} for x in dates]
            html='<script type="application/ld+json">'+json.dumps(blocks)+'</script>'
            rastreo.check_status(self.c,dict(url=url),(url,'',BeautifulSoup(html,'html.parser')))
            self.assertEqual(self.c.execute("SELECT status FROM events WHERE id='linux'").fetchone()[0],'active')

    def test_meetup_short_name_only_on_its_group(self):
        base='https://www.meetup.com/gpul/'
        group=student.organization(self.c,(base,'GPUL',None),'GPUL','Club','GPUL','Universidad','A Coruña',[base])
        src=dict(self.c.execute("SELECT * FROM organization_channels").fetchone(),name='GPUL')
        for path,match in [('gpul',True),('otro',False)]:
            row=dict(organizer='GPUL',url='https://www.meetup.com/'+path+'/events/123/')
            self.assertEqual(student.organizer_matches(self.c,src,row),match)

    def test_auto_hints_allow_verified_kind(self):
        fields=dict(self.event,name='Taller de la asociación sobre startups')
        ident,raw,url=self.request('auto',fields)
        decision=dict(json.loads(self.path.read_text()),kind='event')
        self.path.write_text(json.dumps(decision))
        with patch('estilos.fetch',return_value=(raw,url)):submit.approve(self.c,ident,self.path)
        self.assertEqual(release.rows(self.c)['events'][0]['name'],fields['name'])

    def test_project_site_has_a_founding_date_without_publication(self):
        fields=dict(name='Equipo',quote='Equipo fundado por estudiantes el 2026-10-25',program='Programa de ideas',
                    university='Universidad de Ejemplo',stage='proyecto',stageQuote='proyecto',
                    founded_on='2026-10-25',sourceKind='project')
        ident,raw,url=self.request('startup',fields)
        with patch('estilos.fetch',return_value=(raw,url)):submit.approve(self.c,ident,self.path)
        self.assertEqual(self.c.execute("SELECT founded_on FROM startups").fetchone()[0],fields['founded_on'])

    def test_intake_write_during_crawl(self):
        from email.message import Message
        from io import BytesIO
        from unittest.mock import Mock
        import intake
        handler=Mock()
        handler.path='/api/submit'
        handler.server.server_port=8753
        handler.client_address=('127.0.0.1',2)
        handler.headers=Message()
        handler.headers['Content-Type']='application/json'
        handler.headers['Origin']='http://127.0.0.1:8753'
        handler.wfile=BytesIO()
        data=json.dumps(dict(url=self.site,kind='startup')).encode()
        handler.rfile=BytesIO(data)
        handler.headers['Content-Length']=str(len(data))
        self.c.commit()
        self.c.execute("BEGIN IMMEDIATE")
        with patch.object(submit,'DATABASE',self.path.with_suffix('.sqlite3')):
            self.assertIsNone(intake.receive(handler))
            handler.send_response.assert_called_once_with(202)
            self.c.rollback()
            intake.flush(self.c)
        self.assertEqual(self.c.execute("SELECT id FROM submissions").fetchone()[0],json.loads(handler.wfile.getvalue())['id'])

    def test_eligible_organizer_without_audience_keywords(self):
        club=student.organization(self.c,(self.site,'GPUL',None),'GPUL','Club','GPUL','Universidad','Madrid')
        fields=dict(self.event,quote='Organiza GPUL',organization=club)
        ident,raw,url=self.request('event',fields)
        with patch('estilos.fetch',return_value=(raw,url)):submit.approve(self.c,ident,self.path)
        self.assertEqual(tuple(self.c.execute('SELECT organization_id,eligibility FROM events').fetchone()),(club,'organizer'))

    def test_conference_organizer_not_audience(self):
        import programas
        body="""<h3>JORNADAS DE SEGURIDAD Y CIBERDEFENSA</h3>26 y 27 de enero de 2027.
            Salón de Actos de la Escuela Politécnica Superior de la Universidad de Alcalá.
            Organizan las Delegaciones de Estudiantes de la Escuela Politécnica Superior."""
        soup=BeautifulSoup(body,'html.parser')
        other=self.site+'escuela'
        with patch('estilos.fetch',return_value=('Escuela Politécnica Superior 28805 Alcalá de Henares (Madrid)',other)):
            programas.ciberseg(self.c,dict(url=self.site,location=other),(self.site,student.plain(soup),soup))
        event,=release.rows(self.c)['events']
        self.assertEqual(event['eligibility'],'organizer')
        self.assertTrue(event['organizationId'])

    def test_short_origin_not_credited_by_another_channel(self):
        feeds=[self.site+'a.ics',self.site+'b.ics']
        org=student.organization(self.c,(self.site,'Club',None),'Club','Club','Club','Universidad','Madrid',feeds)
        item=dict(name='Taller',city='Madrid',url=self.site+'taller',start='2027-01-21',end='2027-01-21',type='Talleres')
        student.save_event(self.c,'taller',item,org,(feeds[0],'Taller','VEVENT'),dict(eligibility=('organizer','Taller')))
        channels,_=rastreo.coverage(self.c,{})
        self.assertEqual(sum(r['sin_actividad_acreditada'] for r in channels),1)

    def test_recover_quarantine(self):
        for kind,fields in [
            ('event',self.event),
            ('organization',dict(name='Club',quote='Club de estudiantes',city='Madrid',category='Club',university='Universidad de Ejemplo')),
            ('startup',dict(name='Idea',quote='Idea fundada por estudiantes',university='Universidad de Ejemplo',
                            program='Programa',published='21/12/2026',stage='proyecto',stageQuote='proyecto'))]:
            with self.subTest(kind=kind):
                ident,raw,url=self.request(kind,fields)
                with patch('estilos.fetch',return_value=(raw,url)):submit.approve(self.c,ident,self.path)
                table=student.TABLE[kind]
                target=self.c.execute(f'SELECT id FROM {table}').fetchone()[0]
                self.c.execute(f"UPDATE {table} SET status='quarantine',status_reason='review' WHERE id=?",(target,))
                ident,raw,url=self.request(kind,fields)
                snapshot=json.loads(self.c.execute('SELECT draft_json FROM submissions WHERE id=?',(ident,)).fetchone()[0])
                self.assertEqual([row['id']for row in snapshot['differences']],[target])
                revision=snapshot['differences'][0]['revision']
                decision=dict(json.loads(self.path.read_text()),target=target)
                with patch('estilos.fetch',return_value=(raw,url)):
                    self.path.write_text(json.dumps(dict(decision,revision=revision-1)))
                    with self.assertRaises(ValueError):submit.approve(self.c,ident,self.path)
                    self.path.write_text(json.dumps(dict(decision,revision=revision)))
                    submit.approve(self.c,ident,self.path)
                self.assertEqual(self.c.execute(f"SELECT status FROM {table} WHERE id=?",(target,)).fetchone()[0],'active')
