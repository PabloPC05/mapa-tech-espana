import json
from datetime import date
from unittest import TestCase
from unittest.mock import patch
from bs4 import BeautifulSoup
import campus_sources as campus
import db,student,release


def page(url,html):
    soup=BeautifulSoup(html,'html.parser')
    return url,student.plain(soup),soup


class Discovery(TestCase):
    def setUp(self):
        clock=patch('descubrir.today',return_value=date(2026,12,21))
        clock.start()
        self.addCleanup(clock.stop)
        self.c=db.connect(':memory:')
        self.addCleanup(self.c.close)
        student.setup(self.c)
        self.site='https://club.example.org/'
        self.org=student.organization(self.c,(self.site,'Club de estudiantes',None),'Club','Club','Club de estudiantes','UPC','Barcelona',[self.site])

    def events(self):
        return release.rows(self.c)['events']

    def test_external_only_explicit_detail_from_verified_channel(self):
        url='https://luma.com/abc12345'
        row=dict(name='Taller de Linux',url=url,startDate='2099-01-03',endDate='2099-01-03',
                 location=dict(address=dict(addressLocality='Madrid',addressCountry='ES')))
        row['@type']='Event'
        def get(target):
            if target==self.site:return page(target,f'<a href="{url}">Participar</a>')
            return page(target,'<script type="application/ld+json">'+json.dumps(row)+'</script>')
        with patch.object(student,'document',side_effect=get):
            row['organizer']={'name':'Otra asociación'}
            student.channels(self.c,dict(events=[]))
            self.assertFalse(self.events())
            del row['organizer']
            student.channels(self.c,dict(events=[]))
            self.assertFalse(self.events())
            row['organizer']={'name':'Club'}
            student.channels(self.c,dict(events=[]))
            self.assertEqual(self.events()[0]['organizationId'],self.org)
            self.assertEqual(self.c.execute("SELECT source_url FROM evidence WHERE field_path='channelLink'").fetchone()[0],self.site)

    def test_per_group_quota_and_old_links(self):
        other='https://otro.example.org/'
        student.organization(self.c,(other,'Otro club',None),'Otro','Club','Otro',links=[other])
        def get(target):
            return page(target,''.join(f'<a href="/events/{year}/{n}">Taller</a>' for year in (2023,2027) for n in range(10)))
        with patch.object(student,'document',side_effect=get) as fetch:
            student.channels(self.c,dict(events=[]))
        for site in [self.site,other]:
            self.assertEqual(sum(call.args[0].startswith(site+'events/2027/') for call in fetch.call_args_list),6)
        self.assertFalse(any('2023' in call.args[0] for call in fetch.call_args_list))

    def test_gdg_chapter_scope_and_partial_index(self):
        root='https://gdg.community.dev/'
        slug='gdg-on-campus-university'
        url=root+'events/details/google-'+slug+'-presents-taller/'
        student.channel(self.c,self.org,root+slug+'/',self.site)
        src=dict(self.c.execute("SELECT * FROM organization_channels WHERE url LIKE '%gdg.community%'").fetchone())
        src['name']='Club'
        xml=f'<urlset><loc>{url}</loc><loc>{url.replace(slug,slug+"-otro")}</loc></urlset>'
        with patch.object(campus.estilos,'fetch',side_effect=[ValueError('404'),(xml,''),('<urlset/>','')]):
            self.assertEqual(list(campus.gdg_links(self.c,[src])),
                             [(dict(src,_listing=root+'sitemap-events-2027-02.xml'),url)])
        status=self.c.execute('SELECT failures,last_ok FROM organization_channels WHERE id=?',(src['id'],)).fetchone()
        self.assertEqual(tuple(status),(1,None))
        self.assertTrue(student.organizer_matches(self.c,src,dict(url=url)))
        self.assertFalse(student.organizer_matches(self.c,src,dict(url=url.replace(slug,slug+'-otro'),organizer='Club')))

    def test_mlh_filters_country_and_idempotent(self):
        url='https://www.mlh.com/seasons/2099/events'
        event=dict(id='xyz',name='Hack Test',status='pending',startsAt='2099-01-10T23:15:00Z',
                   endsAt='2099-01-12T12:00:00Z',formatType='physical',websiteUrl='https://hack.example.org/',
                   venueAddress=dict(country='ES',city='Toledo'))
        rows=[dict(event,id='foreign',venueAddress=dict(country='US',city='Toledo')),event,
              dict(event,id='student',description='For university students only')]
        doc=page(url,'<script data-page="app">'+json.dumps(dict(props=dict(upcomingEvents=rows)))+'</script>')
        for _ in range(2):campus.mlh(self.c,doc)
        self.assertTrue(self.c.execute("SELECT id FROM review_queue WHERE reason='mlh_eligibility'").fetchone())
        self.assertEqual([(e['start'],e['city']) for e in self.events()],[('2099-01-11','Toledo')])
        self.assertEqual(student.discovery_counts(self.c),dict(eventos_descubiertos=1,eventos_manuales=0))

    def test_school_calendar_needs_matching_association(self):
        src=dict(university='UPC',city='Barcelona',venues=['Edificio A'])
        base='BEGIN:VCALENDAR\nVERSION:2.0\nBEGIN:VEVENT\nUID:1\nDTSTART:20990101T080000\nDTEND:20990101T120000\nSUMMARY:Club 2099\nLOCATION:Edificio A\nDESCRIPTION:<a href="SITE">Club</a>\nEND:VEVENT\nEND:VCALENDAR'
        for site,count in [('https://unknown.org/',0),(self.site,1)]:
            campus.school_calendar(self.c,src,('https://example.org/agenda',base.replace('SITE',site).encode(),None))
            self.assertEqual(len(self.events()),count)

    def test_unstructured_requires_literal_owner_date_and_city(self):
        url=self.site+'events/test'
        src=dict(id=student.key(self.org,self.site),organization_id=self.org,adapter='detail',name='Club',kind='website')
        html='<h1>Taller de robótica</h1><p>Fecha: 5 de marzo de 2099</p><p>Organiza: Club</p>'
        student.structured(self.c,src,page(url,html))
        self.assertFalse(self.events())
        student.structured(self.c,src,page(url,html+'<p>Ciudad: Madrid</p>'))
        self.assertEqual(self.events()[0]['city'],'Madrid')

    def test_regional_nested_source_and_two_sites(self):
        index='https://olimpiada-informatica.org/participa/'
        title='Olimpiada Informática de Extremadura'
        url='https://regional.example.org/'
        pages={index:page(index,f'olimpiadas informáticas regionales <strong><a href="{url}">{title}</a></strong>'),
               'https://olimpiada-informatica.org/':page(index,'concurso individual de programación algorítmica para alumnos de grado medio'),
               url:page(url,title+' se celebrará simultáneamente en Mérida y en Cáceres el día 5 de febrero de 2099')}
        with patch.object(student,'document',side_effect=pages.__getitem__):
            for _ in range(2):student.each(self.c,[dict(url=index,adapter='olympiads')],student.watch)
        self.assertEqual(sorted(e['city'] for e in self.events()),['Cáceres','Mérida'])

    def test_uc3m_campus_and_external_channel(self):
        url='https://www.uc3m.es/clubes'
        html='Asociaciones de estudiantes<a class="noEnlace">Getafe</a>'
        html+='<div class="row texto"><h2>Club IA</h2>Inteligencia artificial<a href="https://otro.example.org/">Web</a></div>'
        html+='<a class="noEnlace">Leganés</a><div class="row texto"><h2>Club Robot</h2>Robótica</div>'
        student.directories(self.c,dict(adapter='uc3m'),page(url,html))
        found={r['name']:r for r in release.rows(self.c)['organizations']}
        self.assertEqual(found['Club IA']['city'],'Getafe')
        self.assertEqual(found['Club IA']['website'],'https://otro.example.org/')
        self.assertEqual(found['Club Robot']['city'],'Leganés')

    def test_relative_club_link_and_protected_email(self):
        doc=page(self.site,'<a href="/cdn-cgi/l/email-protection#1a">Contacto</a><a href="/club">Web</a>')
        self.assertEqual(list(campus.websites(doc[2].select('a'),self.site)),[self.site+'club'])

    def test_team_only_official_link(self):
        url='https://directory.example.org/equipo/test'
        doc=page(url,'<a href="https://unrelated.org/">Patrocinador</a><a href="https://team.example.org/">Web oficial</a>')
        campus.profile(self.c,dict(team=self.org,url=url),doc)
        self.assertEqual(self.c.execute('SELECT url FROM organization_channels WHERE source_url=?',(url,)).fetchall()[0][0],'https://team.example.org/')
        self.assertEqual(self.c.execute('SELECT count(*) FROM organization_channels WHERE source_url=?',(url,)).fetchone()[0],1)

    def school(self,dates,link='URL:https://club.example.org/rust',**config):
        src=dict(university='UPC',city='Barcelona',venues=['Edificio A'],**config)
        body=('BEGIN:VCALENDAR\nVERSION:2.0\nBEGIN:VEVENT\nUID:1\n'+dates+
              '\nSUMMARY:Taller de Rust\nLOCATION:Edificio A\n'+link+'\nEND:VEVENT\nEND:VCALENDAR')
        campus.school_calendar(self.c,src,('https://example.org/agenda',body.encode(),None))
        return self.events()

    def test_school_calendar_exclusive_end_and_recurring(self):
        rows=self.school('DTSTART;VALUE=DATE:20270101\nDTEND;VALUE=DATE:20270103\nRRULE:FREQ=WEEKLY;COUNT=4')
        self.assertEqual(sorted(row['end'] for row in rows),['2027-01-02','2027-01-09','2027-01-16'])

    def test_series_master_and_single_exception(self):
        dates='DTSTART;VALUE=DATE:20270101\nDTEND;VALUE=DATE:20270103\nRRULE:FREQ=WEEKLY;COUNT=4'
        self.assertEqual(len(self.school(dates)),3)
        rows=self.school('RECURRENCE-ID;VALUE=DATE:20270108\nSTATUS:CANCELLED')
        self.assertEqual(sorted(r['start'] for r in rows),['2027-01-01','2027-01-15'])
        self.assertFalse(self.school(dates+'\nSTATUS:CANCELLED'))

    def test_school_calendar_local_day_and_ambiguous_link(self):
        dates='DTSTART:20270101T233000Z\nDTEND:20270102T011000Z'
        self.assertFalse(self.school(dates,shared_domains=['example.org']))
        self.assertFalse(self.school(dates,'DESCRIPTION:Patrocina https://club.example.org/'))
        row,=self.school(dates)
        self.assertEqual((row['start'],row['end']),('2027-01-02','2027-01-02'))
        self.assertIn('00:30',row['startAt'])

    def test_calendar_unique_verified_domain_without_title_match(self):
        src=dict(university='UPC',city='Barcelona',venues=['Edificio A'])
        body=b'BEGIN:VCALENDAR\nVERSION:2.0\nBEGIN:VEVENT\nUID:1\nDTSTART:20990101T080000\nDTEND:20990101T120000\nSUMMARY:Taller de Rust\nLOCATION:Edificio A\nURL:https://www.club.example.org/rust\nEND:VEVENT\nEND:VCALENDAR'
        doc=('https://example.org/agenda',body,None)
        self.c.execute('UPDATE organization_channels SET enabled=0,verified_at=NULL')
        campus.school_calendar(self.c,src,doc)
        self.assertFalse(self.events())
        self.c.execute("UPDATE organization_channels SET enabled=1,verified_at='2026-01-01'")
        other=student.organization(self.c,(self.site,'Otro',None),'Otro','Club','Otro','UPC','Barcelona',[self.site+'otro'])
        campus.school_calendar(self.c,src,doc)
        self.assertFalse(self.events())
        self.c.execute('UPDATE organization_channels SET enabled=0 WHERE organization_id=?',(other,))
        campus.school_calendar(self.c,src,doc)
        self.assertEqual(self.events()[0]['organizationId'],self.org)

    def test_redirected_club_and_short_name(self):
        self.c.execute("UPDATE organizations SET name='ACM Capítulo de Estudiantes' WHERE id=?",(self.org,))
        short='https://lu.ma/test'
        final='https://luma.com/test/'
        def get(target):
            if target==self.site:return page('https://www.club.example.org/es/',f'<a href="{short}">Ver</a>')
            row=dict(name='Taller de Linux',url=final.rstrip('/'),startDate='2099-01-03',endDate='2099-01-03',
                     organizer=dict(name='ACM UPM'),location=dict(address=dict(addressLocality='Madrid',addressCountry='ES')))
            row['@type']='Event'
            return page(final,'<script type="application/ld+json">'+json.dumps(row)+'</script>')
        with patch.object(student,'document',side_effect=get):
            student.channels(self.c,dict(events=[]))
        self.assertEqual([x['organizationId'] for x in self.events()],[self.org])
        self.assertFalse(student.same_landing(self.site,'https://other.example.org/es/'))
        self.assertFalse(student.same_landing(self.site,'https://club.example.org/other-club/'))

    def test_modality_metadata_only(self):
        url=self.site+'events/test'
        src=dict(id=student.key(self.org,self.site),organization_id=self.org,adapter='detail',name='Club',kind='website')
        html='<h1>Taller de robótica</h1><p>Fecha: 5 de marzo de 2099</p><p>Organiza: Club</p><p>Ciudad: Madrid</p>'
        for suffix in ['<p>Modalidad: Online</p>','<dl><dt>Estado</dt><dd>Aplazado</dd></dl>']:
            student.structured(self.c,src,page(url,html+suffix))
        self.assertFalse(self.events())
        student.structured(self.c,src,page(url,html+'<p>Inscripción online</p><footer>¿Se puede participar online? No.</footer>'))
        self.assertEqual(len(self.events()),1)

    def test_multilingual_regional(self):
        for phrase,city in [('es celebrarà el 5 de febrer de 2099 a Barcelona','Barcelona'),
                            ('tindrà lloc el 5 de febrer del 2099 a València','Valencia'),
                            ('celebrarase o 5 de febreiro de 2099 en Ourense','Ourense'),
                            ('2099ko otsailaren 5ean Bilbon izango da','Bilbao')]:
            found=list(campus.regional_sessions(self.c,phrase,[]))
            self.assertEqual([(r[0],r[2]) for r in found],[(city,date(2099,2,5))])
        for bad in ['Se celebrará el 5 de febrero de 2099 en la Universidad de Vigo',
                    'Se celebrará el 5 de febrero de 2099 en Madrid y en Sevilla']:
            self.assertFalse(list(campus.regional_sessions(self.c,bad,[])))

    def test_absolute_edition_must_belong_to_region(self):
        title='Olimpíada Informàtica Catalana'
        url='https://region.example.org/'
        home=page(url,'<a href="https://other.example.org/2027/">Otra</a><a href="'+url+'2027/">Final</a>')
        src=dict(name=title,url=url,index=url,audience=(url,'Estudiantes','Estudiantes'))
        with patch.object(student,'document',return_value=page(url+'2027/',title+' se celebrarà el 5 de febrer de 2027 a Barcelona')) as fetch:
            campus.regional(self.c,src,home)
            fetch.assert_called_once_with(url+'2027/')
        self.assertEqual(self.events()[0]['city'],'Barcelona')

    def test_profile_only_until_official_site_is_known(self):
        url='https://directory.example.org/equipo/test'
        team=student.organization(self.c,(self.site,'Team',None),'Team','Formula Student','Team')
        student.proof(self.c,'organization',team,(self.site,url,'a'),'profile',url,url)
        self.assertEqual(len(student.missing_profiles(self.c)),1)
        campus.profile(self.c,student.missing_profiles(self.c)[0],page(url,'<a href="https://team.example.org/">Web oficial</a>'))
        self.assertEqual(student.missing_profiles(self.c),[])

    def test_new_tech_club_with_unknown_name(self):
        src=dict(adapter='fdi',university='UCM',city='Madrid')
        html=''.join('<div class="contenido_vcard"><h2>'+name+'</h2></div>' for name in ['Club de Robótica Nova','Tuna de Informática'])
        campus.faculty(self.c,src,page(self.site,html))
        self.assertEqual([r[0] for r in self.c.execute("SELECT name FROM organizations WHERE id<>?",(self.org,))],['Club de Robótica Nova'])

    def test_city_before_time_and_date_ranges(self):
        for phrase,city,quote,last in [
            ('En Barcelona se celebrará el 5 de febrero de 2099 a las 10:00.','Barcelona','Barcelona',5),
            ('Se celebrará del 5 al 6 de febrero de 2099 en València','Valencia','València',6),
            ('En La Coruña se celebrará el 5-6 de febrero de 2099 a las 10:00.','A Coruña','La Coruña',6),
            ('Es celebrarà el 5–6 de febrer de 2099 a Alacant','Alicante','Alacant',6),
            ('2099ko otsailaren 5ean Bilbon izango da','Bilbao','Bilbo',5)]:
            with self.subTest(phrase=phrase):
                [row]=campus.regional_sessions(self.c,phrase,[])
                self.assertEqual((row[0],row[5],row[3]),(city,quote,date(2099,2,last)))
        bad='En Barcelona se celebrará el 5 de febrero de 2099 en Madrid y en Sevilla.'
        self.assertFalse(list(campus.regional_sessions(self.c,bad,[])))

    def test_changed_platform_paths_require_verified_final_url(self):
        for short,final,club,alias in [
            ('https://lu.ma/event/evt-test','https://luma.com/rust','Hackers@UPC','HackUPC'),
            ('https://eventbrite.es/e/12345','https://www.eventbrite.es/e/curso-tickets-12345','Core Dumped','Core Dumped UPM'),
            ('https://luma.com/event/evt-test','https://luma.com/taller','Libre Lab UCM','LibreLab')]:
            src=dict(id=student.key(self.org,self.site),organization_id=self.org,name=club,
                     url=short,final=final,direct=(self.site,short))
            item=dict(url=final+'/',organizer=alias)
            self.assertTrue(student.organizer_matches(self.c,src,item))
            self.assertFalse(student.organizer_matches(self.c,src,dict(item,organizer='Otro club')))
            self.assertFalse(student.organizer_matches(self.c,src,dict(item,url=final+'2')))
            self.assertFalse(student.organizer_matches(self.c,dict(src,final='https://other.example.org/'),item))
        self.assertFalse(student.abbreviated('ACM UPM','ACM UCM'))
