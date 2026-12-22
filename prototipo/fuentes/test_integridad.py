"""Regresiones de ciclo de vida y procedencia de sesiones estudiantiles."""
from datetime import datetime,timezone
import json
from unittest import TestCase
from unittest.mock import patch
from bs4 import BeautifulSoup
import db,release,student


class Lifecycle(TestCase):
    def setUp(self):
        self.c=db.connect(':memory:')
        self.addCleanup(self.c.close)
        student.setup(self.c)
        self.site='https://club.example.org/'
        self.org=student.organization(self.c,(self.site,'Club de estudiantes',None),
            'Club','Club','Club de estudiantes','UPC','Barcelona',[self.site])
        self.src=dict(self.c.execute('SELECT * FROM organization_channels').fetchone(),name='Club')
        self.url=self.site+'events/taller'

    def ingest(self,state='EventScheduled',date='2098-01-03',city='Barcelona',title='Taller de Linux',**extra):
        obj={'@type':'Event','name':title,'eventStatus':state,'startDate':date+'T12:00:00+01:00',
             'location':dict(address=dict(addressLocality=city,addressCountry='ES')),'url':self.url,**extra}
        soup=BeautifulSoup('<script type="application/ld+json">'+json.dumps(obj)+'</script>','html.parser')
        student.structured(self.c,self.src,(self.url,'',soup))
        return release.rows(self.c)['events']

    def test_cancelled_in_utc_on_previous_day(self):
        self.ingest(date='2098-05-02')
        student.change(self.c,self.org,self.url,
            dict(name='Taller de Linux',startDate='2098-05-01T22:30:00Z'),
            'EventCancelled',(self.url,'Cancelled','Event.status'))
        self.assertEqual(self.c.execute('SELECT status FROM events').fetchone()[0],'archived')
        self.assertFalse(release.rows(self.c)['events'])

    def test_cancel_after_removal_from_index(self):
        import rastreo
        self.ingest()
        items=[dict(name='Incompleto',startDate='TBD'),dict(name='Taller de Linux',eventStatus='EventCancelled')]
        html=''.join('<script type="application/ld+json">'+json.dumps(dict({'@type':'Event'},**i))+'</script>'
                     for i in items)
        rastreo.check_status(self.c,dict(url=self.url),(self.url,'',BeautifulSoup(html,'html.parser')))
        self.assertFalse(release.rows(self.c)['events'])

    def test_cancellation_matching_heading_only(self):
        import rastreo
        self.ingest()
        for heading,expected in [('Otro evento',1),('Taller de Linux',0)]:
            label=heading+' · Cancelado'
            soup=BeautifulSoup('<h1>'+label+'</h1>','html.parser')
            rastreo.check_status(self.c,dict(url=self.url),(self.url,label,soup))
            self.assertEqual(len(release.rows(self.c)['events']),expected)
        rastreo.verify_documents(self.c)

    def test_student_discount_does_not_prove_audience(self):
        from symposium import audience_match
        for line in ('Descuento para estudiantes de la UAB', 'Abierto a estudiantes, investigadores y PDI',
                     'Prioridad para estudiantes de la UAH', 'Tarifas especiales para estudiantes de la USC'):
            self.assertIsNone(audience_match(line))
        self.assertTrue(audience_match('Taller dirigido a estudiantes de informática'))

    def test_postponement_then_cancel(self):
        before=self.ingest()[0]
        self.assertIn('startAt',before)
        for _ in range(2):
            delayed=self.ingest('EventPostponed')[0]
            self.assertIsNone(delayed['start'])
            self.assertNotIn('startAt',delayed)
            self.assertEqual(delayed['eventState'],'postponed')
        self.assertFalse(self.ingest('EventCancelled'))
        self.assertEqual(release.cancellations(self.c)[0]['id'],before['id'])

    def test_postponement_then_reschedule(self):
        ident=self.ingest()[0]['id']
        self.ingest('EventPostponed')
        rows=self.ingest('EventRescheduled','2098-01-15',previousStartDate='2098-01-03')
        self.assertEqual([(r['id'],r['start']) for r in rows],[(ident,'2098-01-15')])

    def test_event_cannot_clear_review_or_manual_hold(self):
        item=self.ingest()[0]
        for reason in ('manual','missing_eligibility','status_review','student_review'):
            self.c.execute("UPDATE events SET status='quarantine',status_reason=?",(reason,))
            self.assertFalse(self.ingest())
            self.assertIsNone(student.verify(self.c,'event',item['id'],(self.url,'Club',None),
                                              dict(eligibility=('organizer','Club'))))
            self.assertEqual(self.c.execute("SELECT status FROM events").fetchone()[0],'quarantine')

    def test_sponsors_are_visible_and_repeated_cancellation_is_silent(self):
        details=self.ingest(sponsor={'@type':'Organization','name':'Patrocinador'})
        self.assertEqual(details[0]['sponsors'],['Patrocinador'])
        for _ in range(2):self.assertFalse(self.ingest('EventCancelled'))
        self.assertFalse(self.c.execute("SELECT 1 FROM review_queue WHERE reason='change_without_match'").fetchall())

    def test_recheck_changed_date_quarantines_even_without_index(self):
        import rastreo
        self.ingest()
        raw=json.dumps({'@type':'Event','name':'Taller de Linux','startDate':'2098-01-10','endDate':'2098-01-10',
                       'eventStatus':'EventScheduled','url':self.url})
        soup=BeautifulSoup('<script type="application/ld+json">'+raw+'</script>','html.parser')
        rastreo.check_status(self.c,dict(url=self.url),(self.url,'',soup))
        self.assertFalse(release.rows(self.c)['events'])
        self.assertEqual(self.c.execute('SELECT status FROM events').fetchone()[0],'quarantine')

    def test_bad_jsonld_timestamp_does_not_hide_second_record(self):
        valid={'@type':'Event','name':'Taller de Linux','url':self.url,'startDate':'2098-01-03T22:00:00',
               'location':dict(address=dict(addressLocality='Barcelona',addressCountry='ES'))}
        entries=[dict(valid,name='Hora errónea',startDate='2098-01-03 9:00'),valid]
        soup=BeautifulSoup('<script type="application/ld+json">'+json.dumps(entries)+'</script>','html.parser')
        student.structured(self.c,self.src,(self.url,'',soup))
        self.assertEqual([x['name'] for x in release.rows(self.c)['events']],['Taller de Linux'])

    def test_different_urls_do_not_duplicate_a_session(self):
        import rastreo
        current=self.ingest()[0]
        other=dict(current,url='https://luma.com/abc')
        student.save_event(self.c,'other',other,None,(other['url'],'Estudiantes',None),
                           dict(eligibility=('audience','Estudiantes')))
        self.assertEqual(len(release.rows(self.c)['events']),1)
        self.assertTrue(self.c.execute("SELECT 1 FROM review_queue WHERE reason='possible_duplicate'").fetchone())
        with self.assertRaisesRegex(ValueError,'Sesión repetida'):
            rastreo.audit_records(dict(events=[current,other]))

    def test_social_links_do_not_become_homepage(self):
        student.organization(self.c,(self.site,'Equipo de estudiantes',None),'Equipo','Equipo','Equipo de estudiantes',
              'UPC','Barcelona',['https://www.linkedin.com/company/club','https://x.com/club','https://equipo.example.org'])
        row=next(o for o in release.rows(self.c)['organizations'] if o['name']=='Equipo')
        self.assertEqual(row['website'],'https://equipo.example.org')
        self.assertEqual(len(row['channels']),1)
        self.assertEqual(row['activityStatus'],'pending')

    def test_quarantine_sticky(self):
        ident=self.ingest()[0]['id']
        for _ in range(2):self.assertFalse(self.ingest(city='Madrid'))
        self.assertEqual(tuple(self.c.execute("SELECT status,status_reason FROM events WHERE id=?",(ident,)).fetchone()),
                         ('quarantine','changed_session'))
        self.assertEqual(self.c.execute("SELECT count(*) FROM revisions WHERE status='quarantine' AND actor='ingest'").fetchone()[0],1)

    def test_spurious_cancellation(self):
        self.ingest()
        self.assertEqual(len(self.ingest('EventCancelled',organizer={'name':'Otro club'})),1)

    def test_decline(self):
        stamp=datetime(2027,2,4,23,10,tzinfo=timezone.utc)
        rows=[dict(end='2027-02-04')]*4+[dict(end='2027-02-06')]*6
        release.check_decline(rows,6,'events',stamp)
        with self.assertRaisesRegex(ValueError,'30 %'):release.check_decline(rows,4,'events',stamp)
        # En las islas aún es día 4 y los anuncios sin fecha siguen vigentes.
        with self.assertRaises(ValueError):
            release.check_decline([dict(end='2027-02-04',timezone='Atlantic/Canary'),dict(end=None)],1,'events',stamp)

    def test_platforms(self):
        for profile,target,owner in [('https://www.eventbrite.es/o/club-111','https://eventbrite.com/e/taller-22','https://eventbrite.com/o/club-111/'),
                                     ('https://lu.ma/club','https://luma.com/taller','https://luma.com/club')]:
            student.channel(self.c,self.org,profile,self.site)
            item=dict(url=target,organizer='Club')
            src=dict(self.src,id=student.key(self.org,profile),owners=[owner])
            self.assertTrue(student.organizer_matches(self.c,src,item))
            self.assertFalse(student.organizer_matches(self.c,dict(src,owners=[owner+'otro']),item))
            direct=dict(self.src,url=profile,final=owner,direct=(self.site,profile),owners=[owner])
            self.assertTrue(student.organizer_matches(self.c,direct,item))
            self.assertFalse(student.organizer_matches(self.c,direct,dict(item,organizer='Otro')))

    def test_no_invented_end_date_or_automatic_expiry(self):
        import hygiene
        row,=self.ingest()
        self.assertIsNone(row['end'])
        self.assertFalse(self.c.execute("SELECT id FROM evidence WHERE field_path='end'").fetchall())
        hygiene.maintain(self.c,datetime(2098,1,5,tzinfo=timezone.utc))
        self.assertEqual(self.c.execute("SELECT status_reason FROM events").fetchone()[0],'unknown_duration')
        self.assertEqual(self.c.execute("SELECT count(*) FROM activity").fetchone()[0],0)
        self.assertTrue(self.c.execute("SELECT id FROM review_queue WHERE reason='unknown_duration'").fetchone())

    def test_unlisted_session_still_checked(self):
        import rastreo
        self.ingest()
        raw=json.dumps({'@type':'Event','name':'Taller de Linux','eventStatus':'EventPostponed'})
        doc=(self.url,'',BeautifulSoup('<script type="application/ld+json">'+raw+'</script>','html.parser'))
        with patch.object(student,'document',return_value=doc) as fetch:
            rastreo.revisit(self.c,'2098-01-02')
            fetch.assert_called_once_with(self.url)
        self.assertEqual(tuple(self.c.execute('SELECT state,start FROM events').fetchone()),('postponed',None))

    def test_one_unambiguous_identity_across_school_sources(self):
        same=student.organization(self.c,(self.site,'Club de estudiantes',None),
            'Club','Club','Club de estudiantes','UPC','Barcelona',[self.site])
        self.assertEqual(self.org,same)
        self.assertFalse(student.abbreviated('IEEE Barcelona','IEEE Madrid'))
        self.assertFalse(student.abbreviated('UPM Programación','UPM Deportes'))

    def test_inactive_channel_can_reactivate(self):
        import hygiene
        self.c.execute("UPDATE organizations SET last_activity_at='2022-01-01'")
        hygiene.maintain(self.c,datetime(2027,1,1,tzinfo=timezone.utc))
        self.assertFalse(release.rows(self.c)['organizations'])
        obj={'@type':'Event','name':'Workshop','startDate':'2098-01-03','endDate':'2098-01-03',
             'location':dict(address=dict(addressLocality='Barcelona',addressCountry='ES')),'url':self.url}
        soup=BeautifulSoup('<script type="application/ld+json">'+json.dumps(obj)+'</script>','html.parser')
        with patch.object(student,'document',return_value=(self.site,'',soup)):
            student.channels(self.c,dict(events=[]))
        self.assertEqual(release.rows(self.c)['organizations'][0]['id'],self.org)

    def test_exact_session_from_index_then_verified_channel(self):
        event=dict(city='Barcelona',name='Taller de Linux',url=self.url+'/',type='Talleres',
                   start='2098-01-03',end='2098-01-03')
        student.save_event(self.c,'idx',event,None,(self.url,'Para estudiantes',None),
                           dict(eligibility=('audience','Para estudiantes')))
        found,=self.ingest(endDate='2098-01-03',city='Barcelona')
        self.assertEqual((found['id'],found['organizationId']),('idx',self.org))
        student.save_event(self.c,'idx',event,None,(self.url,'Para estudiantes',None),
                           dict(eligibility=('audience','Para estudiantes')))
        found,=release.rows(self.c)['events']
        self.assertEqual((found['organizationId'],found['startAt']),(self.org,'2098-01-03T12:00:00+01:00'))
        self.assertEqual(found['organizationRoles'],[dict(organizationId=self.org,role='organizer')])

    def test_bevy_short_title_when_cancelled(self):
        url='https://gdg.community.dev/events/details/google-gdg-on-campus-club-presents-demo/'
        student.save_event(self.c,'gdg-demo',dict(name='GDG on Campus · Demo',city='Barcelona',type='Charlas',
            url=url,start='2098-01-03',end='2098-01-03'),self.org,(url,'Club',None),dict(eligibility=('organizer','Club')))
        student.change(self.c,self.org,url,dict(name='Demo',startDate='2098-01-03'),'EventCancelled',
                       (url,'Cancelled','Event.eventStatus'))
        self.assertEqual(self.c.execute('SELECT state FROM events').fetchone()[0],'cancelled')

    def test_canary_last_hour_is_not_past(self):
        stamp=datetime(2027,2,4,23,30,tzinfo=timezone.utc)
        with patch('seguimiento.now',return_value=stamp):
            for ident,city in [('islands','Santa Cruz de Tenerife'),('mainland','Madrid')]:
                item=dict(name='Taller',type='Talleres',url=self.url,city=city,start='2027-02-04',end='2027-02-04')
                student.save_event(self.c,ident,item,None,(self.url,'Clase para estudiantes',None),
                                   dict(eligibility=('audience','estudiantes')))
        self.assertEqual(dict(self.c.execute('SELECT id,status FROM events')),dict(islands='active',mainland='archived'))

    def test_platform_aliases_one_event_and_cancellation(self):
        import rastreo
        for num,(first,alias) in enumerate((
                ('https://lu.ma/evento','https://luma.com/evento/?utm_campaign=club'),
                ('https://eventbrite.es/e/12345','https://www.eventbrite.com/e/demo-12345'))):
            item=dict(city='Barcelona',name='Taller de Linux',type='Talleres',start=f'2098-01-0{3+num}',end=f'2098-01-0{3+num}')
            fields=dict(eligibility=('organizer','Club'))
            ids=[]
            for url in (first,alias):
                ids.append(rastreo.session(self.c,self.org,dict(item,url=url),(url,'Club',None),dict(fields),single=True))
            self.assertTrue(ids[0])
            self.assertEqual(ids[0],ids[1])
            self.assertEqual(len(release.rows(self.c)['events']),1)
            student.change(self.c,self.org,alias,dict(name='Linux con Club',startDate=item['start']),
                           'EventCancelled',(alias,'Cancelled','Event.status'))
            self.assertFalse(release.rows(self.c)['events'])

    def test_approved_sponsors_and_normalized_place_survive_identical_ingest(self):
        item=dict(city='Barcelona',name='Taller de Linux',url=self.url,type='Talleres',
                  place=dict(venue='Barcelona'),start='2098-01-03',end='2098-01-03')
        doc=(self.url,'Club con patrocinio de Aula',None)
        for idx in range(3):
            values=dict(item)
            fields=dict(eligibility=('organizer','Club'))
            if idx==0:
                fields['sponsors']=(['Aula'],'patrocinio de Aula')
                values['sponsors']=['Aula']
            student.save_event(self.c,'one',values,self.org,doc,fields)
            total=self.c.execute('SELECT count(*) FROM revisions').fetchone()[0]
            if idx==1:previous=total
            if idx==2:self.assertEqual(previous,total)
            self.assertEqual(release.rows(self.c)['events'][0]['sponsors'],['Aula'])

    def test_ics_midnight_in_canaries_and_incompatible_dates(self):
        import conectores
        feed=self.site+'fechas.ics'
        row='BEGIN:VEVENT\nUID:1\nSUMMARY:Taller de programación en Python\nURL:'+self.url+'\n'
        row+='DTSTART:20980103T233000Z\nDTEND:20980104T010000Z\nLOCATION:Las Palmas de Gran Canaria, España\nEND:VEVENT\n'
        mixed=row.replace('DTEND:20980104T010000Z','DTEND;VALUE=DATE:20980104').replace('UID:1','UID:2')
        calendar='BEGIN:VCALENDAR\nVERSION:2.0\n'+mixed+row+'END:VCALENDAR'
        source=dict(url=feed,kind='ical',city='Las Palmas de Gran Canaria')
        with patch.object(conectores,'fetch',return_value=(calendar,feed)):
            result,=conectores.calendar(source)
        self.assertEqual(result['start'],'2098-01-03')
        self.assertTrue(source['_issues'])

    def test_cancelled_session_cannot_return_with_a_different_id(self):
        self.ingest()
        self.assertFalse(self.ingest('EventCancelled'))
        self.assertFalse(self.ingest())
        self.assertEqual(self.c.execute("SELECT count(*) FROM events").fetchone()[0],1)

    def test_gdg_sponsors_and_ticket_source(self):
        base='https://gdg.community.dev/gdg-on-campus-club/'
        url='https://gdg.community.dev/events/details/google-gdg-on-campus-club-presents-demo/'
        student.channel(self.c,self.org,base,self.site)
        src=dict(self.src,id=student.key(self.org,base),url=base)
        entry=dict(url=url,id=14,chapter_title='GDG on Campus · Club',title='Demo',venue_city='Barcelona',
                   venue_country_code='ES',start_date_iso='2099-01-20',end_date_iso='2099-01-20',status='Published')
        sponsor=dict(company='Patrocinador',visible=True,event=14,sponsor_type='sponsor')
        extras={'/event_sponsor/':dict(data=dict(results=[sponsor]))}
        body=dict(eventData=entry,customBlockData=dict(prefetchedData=extras))
        html='<script id="__NEXT_DATA__">'+json.dumps(dict(props=dict(pageProps=body)))+'</script>'
        html+='<script>Globals.eventInfo.tickets = [{"event":14,"visible":true,"sale_start_date":"2098-12-01"}];</script>'
        student.structured(self.c,src,(url,'',BeautifulSoup(html,'html.parser')))
        event,=release.rows(self.c)['events']
        self.assertEqual(event['sponsors'],['Patrocinador'])
        ticket=self.c.execute("SELECT body FROM documents d JOIN evidence e ON e.document_sha256=d.digest WHERE field_path='registration'").fetchone()
        self.assertIn('Globals.eventInfo.tickets',ticket[0])

    def test_meetup_calendar_group_and_tracking_url(self):
        url='https://www.meetup.com/es-ES/club/events/?utm_source=abc'
        student.channel(self.c,self.org,url,self.site)
        with patch('conectores.fetch',return_value=('BEGIN:VCALENDAR\nVERSION:2.0\nEND:VCALENDAR',url)) as fetch,patch.object(
                student,'document',return_value=(self.site,'',BeautifulSoup('','html.parser'))):
            student.channels(self.c,dict(events=[]))
        fetch.assert_called_once_with('https://www.meetup.com/es-ES/club/events/ical/')

    def test_shared_url_and_independent_sessions(self):
        import rastreo
        for day in ('03','27'):
            label='Taller '+day
            item=dict(city='Barcelona',name=label,url=self.url,type='Talleres',start='2098-01-'+day,end='2098-01-'+day)
            student.save_event(self.c,day,item,self.org,(self.url,'Club',None),dict(eligibility=('organizer','Club')))
        rastreo.review_status(self.c,self.url,'Cancelados todos los talleres')
        self.assertFalse(release.rows(self.c)['events'])
        self.assertEqual(self.c.execute("SELECT count(*) FROM events WHERE status='quarantine'").fetchone()[0],2)

    def test_calendar_redirect(self):
        url=self.site+'club.ics'
        student.channel(self.c,self.org,url,url)
        for i,status in enumerate(('CONFIRMED','CANCELLED')):
            raw=f"""BEGIN:VCALENDAR
VERSION:2.0
BEGIN:VEVENT
UID:42
SUMMARY:Taller de programación en Python
URL:{self.url}
DTSTART:20980103T120000
STATUS:{status}
LOCATION:Barcelona, España
END:VEVENT
END:VCALENDAR"""
            with patch('conectores.fetch',return_value=(raw,self.site+str(i)+'.ics')),patch.object(
                    student,'document',return_value=(self.site,'',BeautifulSoup('','html.parser'))):
                student.channels(self.c,dict(events=[]))
            self.assertEqual(len(release.rows(self.c)['events']),1-i)
        self.assertEqual(self.c.execute("SELECT source_url FROM evidence WHERE field_path='eventState'").fetchone()[0],
                         self.site+'1.ics')

    def test_platform_name_without_link(self):
        profile='https://www.eventbrite.es/o/club-111'
        student.channel(self.c,self.org,profile,self.site)
        self.src.update(id=student.key(self.org,profile),url=profile)
        self.url='https://eventbrite.com/e/taller-22'
        self.assertFalse(self.ingest(organizer={'name':'Club'}))

    def test_publish_retry_after_scan(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        import worker
        with TemporaryDirectory() as temp,patch.object(student,'refresh') as refresh,patch.object(
                worker,'backup'),patch.object(worker,'enrich',return_value={}) as enrich,patch.object(
                worker.release,'publish',side_effect=[ValueError('fallo de publicación'),{}]):
            root=Path(temp)
            with self.assertRaises(ValueError):worker.cycle(self.c,'full',root)
            self.assertTrue(self.c.execute("SELECT 1 FROM jobs WHERE name='student_scanned'").fetchone())
            worker.cycle(self.c,'tick',root)
            refresh.assert_called_once()
            self.assertEqual(enrich.call_count,2)
            self.assertTrue(self.c.execute("SELECT 1 FROM jobs WHERE name='student_full'").fetchone())
            self.assertFalse(self.c.execute("SELECT 1 FROM jobs WHERE name='student_scanned'").fetchone())

    def test_description_interval(self):
        from rastreo import description_interval
        valid='Hackathon de software libre. Del 26 al 28 de febrero de 2027.'
        self.assertEqual(tuple(map(str,description_interval(valid))),('2027-02-26','2027-02-28'))
        self.assertEqual(description_interval(valid+' Inscripciones cerradas.'),description_interval(valid))
        self.assertIsNone(description_interval('Inscripciones '+valid))
        self.assertIsNone(description_interval(valid+' Segunda fecha 10 de julio de 2027'))

    def test_calendar_from_description_without_seed(self):
        obj={'@type':'Event','name':'HackCampus','url':self.site.rstrip('/'),
             'location':dict(address=dict(addressLocality='Barcelona',addressCountry='ES')),
             'description':'Hackathon de estudiantes. Del 4 al 6 de febrero de 2098. Inscripciones cerradas.'}
        soup=BeautifulSoup('<script type="application/ld+json">'+json.dumps(obj)+'</script>','html.parser')
        with patch.object(student,'document',return_value=(self.site,'',soup)):
            student.channels(self.c,dict(events=[]))
        event,=release.rows(self.c)['events']
        self.assertEqual((event['start'],event['end'],event['type']),('2098-02-04','2098-02-06','Hackathons'))
