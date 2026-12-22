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
        self.assertEqual(event['recorrido'],[self.directory,self.site,slug,self.url])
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

    def test_profile_contacts_from_card_only(self):
        import listados
        target=self.directory+'club'
        html='<main><h1>Club</h1><p>Web: <a href="https://club.example.com/">Sitio</a></p>' \
             '<aside><p>Twitter: <a href="https://x.com/centro">Centro</a></p></aside>' \
             '<p>Twitter: <a href="https://x.com/nuestroclub">Perfil</a></p></main>'
        src=dict(org=self.org,_channel=self.directory,title='Club')
        listados.directory_profile(self.c,src,page(target,html.replace('Club','Otro')))
        self.assertEqual(list(charlas.ownership(self.c)),[])
        listados.directory_profile(self.c,src,page(target,html))
        self.assertEqual([x[:2]for x in charlas.ownership(self.c)],[('nuestroclub','club')])
        self.assertEqual(self.c.execute("SELECT source_url FROM organization_channels WHERE url='https://club.example.com/'").fetchone()[0],target)
        with self.assertRaises(ValueError):listados.directory_profile(self.c,src,page(self.site,html))

    def test_social_links_do_not_become_scrapeable_websites(self):
        items=page(self.site,'<a href="http://linkedin.com/company/club">Perfil</a>'
                  '<a href="https://sponsor.example.org/">Patrocina</a>')[2].select('a')
        charlas.links_in_card(self.c,self.org,self.directory,items,social_only=True)
        self.assertEqual(charlas.social_links(self.c)[self.org],[dict(kind='LinkedIn',url='https://linkedin.com/company/club')])
        self.assertEqual(self.c.execute("SELECT count(*) FROM organization_channels").fetchone()[0],1)

    def test_request_only_is_not_a_session(self):
        previous=charlas.initial(self.c)
        row=dict(self.row,description='Actividad adecuada para público: ESO. PONENTE: A. Se acordará con el centro. '
            'ZONA GEOGRÁFICA Comunidad de Madrid FECHAS DISPONIBLES: 1 de febrero de 2027. Posibilidad de evento',
            location={'name':'Centro educativo'})
        charlas.school_offer(self.c,self.url,row)
        self.assertEqual(len(charlas.offers(self.c)),1)
        self.assertFalse(release.rows(self.c)['events'])
        for count in (1,0):
            charlas.observe_results(self.c,previous,student.now(),self.config)
            result=charlas.metrics(self.c)['ultimo_ciclo']
            self.assertEqual(result['reservas']['nuevos_ia'],count)
            self.assertFalse(result['altas'])
            previous=charlas.initial(self.c)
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

    def test_club_calendar_checks_each_session(self):
        import conectores
        feed=self.site+'feed.ics'
        data='BEGIN:VCALENDAR\nVERSION:2.0\nX-WR-CALNAME:Club\n'
        for i,kind in enumerate(('Festa','Talks','Seminari')):
            lines=['BEGIN:VEVENT',f'UID:{i}',f'SUMMARY:Charla sobre IA {i}',f'CATEGORIES:{kind}',
                   'DTSTART:20270201T130000Z','DTEND:20270201T130000Z',
                   'LOCATION:Barcelona, España','URL:'+self.url+str(i)]
            if i==1:lines.append('ORGANIZER;CN=Otra entidad:mailto:example@example.org')
            data+='\n'.join(lines+['END:VEVENT',''])
        data+='END:VCALENDAR\n'
        src=dict(self.src,url=feed,country='ES',_club_calendar=True,_capture=True)
        with patch.object(conectores,'fetch',return_value=(data,feed)):
            rows=list(conectores.calendar(src))
        self.assertEqual(len(rows),2)
        self.assertEqual(src['_out_of_scope'],{'0'})
        self.assertTrue(all('endAt' not in row for row in rows))
        self.assertEqual(rows[0]['organizer'],'Otra entidad')
        self.assertFalse(rows[1].get('organizer'))

    def test_updated_categories_only_park_the_matching_calendar_uid(self):
        import rastreo
        feed=self.site+'feed.ics'
        src=dict(self.src,url=feed,_raw='BEGIN:VEVENT\nUID:1\nCATEGORIES:Party\nEND:VEVENT')
        pages={self.site:self.jsonld(url=self.site)}
        with patch.object(student,'document',side_effect=pages.__getitem__):
            student.channels(self.c,self.config)
        event=release.rows(self.c)['events'][0]
        self.c.execute("INSERT INTO session_keys VALUES(?,?,?,?)",(self.org,feed,'1',event['id']))
        rastreo.review_calendar_uid(self.c,src,'another','calendar_scope')
        self.assertEqual(len(release.rows(self.c)['events']),1)
        rastreo.review_calendar_uid(self.c,src,'1','calendar_scope')
        self.assertFalse(release.rows(self.c)['events'])
        self.assertEqual(self.c.execute("SELECT status_reason FROM events WHERE id=?",(event['id'],)).fetchone()[0],'calendar_scope')

    def test_followup_rss_reads_only_due_feed_and_new_session(self):
        src=self.src
        feed=self.site+'feed/'
        home=page(self.site,'<link rel="alternate" type="application/rss+xml" href="/feed/">')
        initial=charlas.initial(self.c)
        agendas.feed_links(self.c,src,home)
        charlas.observe_results(self.c,initial,student.now(),self.config)
        due=agendas.due_feeds(self.c)
        self.assertEqual(due,{src['id']:feed})
        body='<rss><channel><item><title>Xerrada</title><link>'+self.url+'</link></item></channel></rss>'
        before=charlas.initial(self.c)
        with patch.object(student.estilos,'fetch',return_value=(body.encode(),feed))as fetch, \
                patch.object(student,'document',return_value=self.jsonld())as read, \
                patch.object(charlas,'signals')as signals:
            student.channels(self.c,self.config,scheduled=True,due=due)
        fetch.assert_called_once_with(feed,binary=True)
        read.assert_called_once_with(self.url)
        signals.assert_not_called()
        charlas.observe_results(self.c,before,student.now(),self.config,periodic=True)
        stats=charlas.metrics(self.c)
        self.assertEqual(stats['ultimo_ciclo']['altas'][0]['recorrido'],[self.directory,self.site,feed,self.url])
        self.assertEqual(stats['ultimo_barrido']['altas'],[])
        self.assertEqual(agendas.due_feeds(self.c),{})
        self.c.execute("UPDATE monitored SET last_attempt=datetime('now','-4 hours'),failures=1")
        self.assertEqual(agendas.due_feeds(self.c),{})
        self.c.execute("UPDATE monitored SET failures=0")
        self.assertEqual(agendas.due_feeds(self.c),due)
        self.c.execute("UPDATE organization_channels SET enabled=0")
        self.assertEqual(agendas.due_feeds(self.c),{})

    def test_calendar_export_and_feed_scope(self):
        src=dict(self.src,_channel=self.site,url=self.site+'agenda/')
        doc=page(src['url'],'<a href="?ical=1">Calendario</a><a href="https://otro.example.org/all.ics">Calendario</a>'
                      '<link rel="alternate" type="application/rss+xml" href="/feed/">')
        agendas.feed_links(self.c,src,doc)
        agendas.feed_links(self.c,src,doc)
        self.assertEqual([r[0] for r in self.c.execute("SELECT url FROM organization_channels WHERE kind='ical'")],
                         [src['url']+'?ical=1'])
        rss='<rss><channel><item><title>Xerrada</title><link>'+self.url+'</link></item><item><title>Seminari</title><link>https://otro.example.org/ia</link></item></channel></rss>'
        found=[]
        with patch.object(student.estilos,'fetch',return_value=(rss.encode(),self.site+'feed/')):
            agendas.feeds(self.c,[self.src],lambda source,url:found.append(url))
        self.assertEqual(found,[self.url])
        self.assertFalse(release.rows(self.c)['events'])

    def test_published_by_club_not_reposted_and_not_future(self):
        for author,stamp,expected in [('Invitado','2026',None),('Club','2027',None),('Club','2026','2026-12-01')]:
            rss='<rss xmlns:dc="http://purl.org/dc/elements/1.1/"><channel><item><title>Xerrada</title><link>'+self.url+'</link><dc:creator>'+author+'</dc:creator><pubDate>Tue, 01 Dec '+stamp+' 12:00:00 +0100</pubDate></item></channel></rss>'
            agendas.publication(self.c,self.src,(self.site+'feed/',rss,None),panorama.rss_items(rss)[0])
            self.assertEqual(self.c.execute("SELECT last_activity_at FROM organizations WHERE id=?",(self.org,)).fetchone()[0],expected)
        self.assertFalse(release.rows(self.c)['events'])

    def test_missing_end_same_one_day_event(self):
        from medir_descubrimiento import contrast
        a=dict(id='a',url=self.url,type='Charlas',start='2027-02-01',end='2027-02-01',name='IA')
        result=contrast([a],[dict(a,id='b',end=None,name='IA en la ciudad')])
        self.assertEqual(result['eventos'],{'titulo_modificado':1})

    def test_multi_session_replacement_with_no_prior_date(self):
        def read(days,cancel=False):
            rows=[dict(self.row,startDate=day,endDate=day,
                       eventStatus='EventCancelled' if cancel and pos==0 else 'EventScheduled')
                  for pos,day in enumerate(days)]
            student.structured(self.c,self.src,page(self.url,
                 '<script type="application/ld+json">'+json.dumps(rows)+'</script>'))
        read(['2027-01-20','2027-01-26'])
        read(['2027-01-21','2027-01-26'])
        self.assertEqual(sorted(e['start'] for e in release.rows(self.c)['events']),['2027-01-21','2027-01-26'])
        read(['2027-01-21','2027-01-26'],True)
        self.assertEqual([e['start'] for e in release.rows(self.c)['events']],['2027-01-26'])
        self.assertTrue(self.c.execute("SELECT 1 FROM review_queue WHERE reason='missing_occurrence'").fetchone())

    def test_organizer_requires_role_and_unique_official_site(self):
        symposium.detail(self.c,dict(url=self.url),self.jsonld(organizer={}))
        for label,expected in [('Patrocina',None),('Organiza',self.org)]:
            doc=page(self.url,f'<p>{label}</p><div><a href="{self.site}">Club</a></div>')
            agendas.credit(self.c,doc)
            self.assertEqual(release.rows(self.c)['events'][0]['organizationId'],expected)

    def test_campus_prefetch_orders_current_before_archive(self):
        import rastreo
        profile='https://gdg.community.dev/gdg-on-campus-facultad-spain/'
        base='https://gdg.community.dev/events/details/google-gdg-on-campus-facultad-spain-presents-'
        student.channel(self.c,self.org,profile,self.directory)
        src=dict(self.c.execute('SELECT * FROM organization_channels WHERE url=?',(profile,)).fetchone(),name='Club')
        def item(day):
            return dict(chapter_id=7,title='Charla de IA',url=base+str(day)+'/',start_date=f'2026-12-{day}T08:30:00Z')
        props=dict(chapterData=dict(id=7,title='Club',url=profile),
                   customBlockData=dict(prefetchedData=[item(15),item(28),dict(item(29),chapter_id=8)]))
        node='<script id="__NEXT_DATA__">'+json.dumps(dict(props=dict(pageProps=props)))+'</script>'
        queue=[]
        charlas.chapter(self.c,src,page(profile,node),lambda src,target:queue.append(dict(src,url=target)))
        self.assertEqual([e['url']for e in queue],[base+'28/'])
        entries={base+str(day)+'/':(0,dict(src,url=base+str(day)+'/')) for day in range(10,18)}
        entries[queue[0]['url']]=(0,queue[0])
        self.assertEqual(rastreo.batch(self.c,{'club':entries})[0]['url'],base+'28/')
        self.assertEqual(self.c.execute('SELECT last_activity_at FROM organizations').fetchone()[0],'2026-12-15')
        data=dict(props=dict(pageProps=dict(eventData=dict(title='Charla de IA',url=base+'28/',
                  start_date_iso='2026-12-28T08:30:00Z',end_date_iso='2026-12-28T10:30:00Z',status='Published'))))
        student.structured(self.c,queue[0],page(base+'28/','<script id="__NEXT_DATA__">'+json.dumps(data)+'</script>'))
        self.assertFalse(release.rows(self.c)['events'])
        self.assertTrue(self.c.execute("SELECT 1 FROM review_queue WHERE reason='incomplete_chapter_event'").fetchone())

    def test_news_and_incomplete_details_have_review(self):
        import convocatorias
        source=self.site+'news'
        url=self.site+'noticias/datos'
        doc=page(source,'<a href="/noticias/datos">Datathon de estudantes</a>')
        article=page(url,'<main><h1>Datathon de estudantes</h1><p>Para alumnado de grao.</p></main>')
        with patch.object(student,'document',return_value=article):
            convocatorias.news(self.c,dict(adapter='school_news',url=source),doc)
        src=dict(self.src,adapter='detail')
        student.structured(self.c,src,page(self.url,'<main><h1>Xerrada IA</h1><time datetime="2027-03-16">Marzo</time></main>'))
        student.structured(self.c,src,self.jsonld(location={}))
        reasons={v[0]for v in self.c.execute("SELECT reason FROM review_queue")}
        self.assertTrue({'school_news_review','future_unstructured','incomplete_structured_event'}<=reasons)
        self.assertFalse(release.rows(self.c)['events'])

    def test_speaker_card_uses_venue_not_chapter_city(self):
        src=dict(self.src,adapter='detail',url=self.url,_channel=self.site,club_city='Barcelona')
        html="""<h1>Club x IA aplicada</h1><p>Ponente: Aula Abierta</p>
        <div><i class="fa-calendar"></i>14/01/2027 10:30 - 12:00</div>
        <div><i class="fa-map-marker-alt"></i>Aula 24, Barcelona</div>"""
        student.structured(self.c,src,page(self.url,html.replace('Barcelona','por anunciar')))
        self.assertFalse(release.rows(self.c)['events'])
        student.structured(self.c,src,page(self.url,html))
        record,=release.rows(self.c)['events']
        self.assertEqual((record['start'],record['city'],record['type']),('2027-01-14','Barcelona','Charlas'))
        student.structured(self.c,src,page(self.url,html.replace('2027','2026')))
        self.assertEqual(self.c.execute("SELECT last_activity_at FROM organizations").fetchone()[0],'2026-01-14')

    def test_duplicates_need_same_site_institution_city_and_alias(self):
        import listados
        other=student.organization(self.c,(self.directory,'Club Barcelona',None),'Club Barcelona','Club',
                              'Club Barcelona','UPC','Barcelona',[self.site])
        foreign=student.organization(self.c,(self.directory,'Club Barcelona',None),'Club Barcelona','Club',
                              'Club Barcelona','UB','Barcelona',[self.site])
        listados.consolidate(self.c)
        self.assertEqual(len(release.rows(self.c)['organizations']),3)
        self.c.execute("UPDATE organization_channels SET enabled=0 WHERE organization_id=?",(foreign,))
        listados.consolidate(self.c)
        self.assertEqual(self.c.execute('SELECT status FROM organizations WHERE id=?',(other,)).fetchone()[0],'archived')
