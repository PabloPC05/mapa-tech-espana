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
            self.assertEqual(list(campus.gdg_links(self.c,[src])),[(src,url)])
        self.assertTrue(student.organizer_matches(self.c,src,dict(url=url)))
        self.assertFalse(student.organizer_matches(self.c,src,dict(url=url.replace(slug,slug+'-otro'),organizer='Club')))

    def test_mlh_filters_country_and_idempotent(self):
        url='https://www.mlh.com/seasons/2099/events'
        event=dict(id='xyz',name='Hack Test',status='pending',startsAt='2099-01-10T23:15:00Z',
                   endsAt='2099-01-12T12:00:00Z',formatType='physical',websiteUrl='https://hack.example.org/',
                   venueAddress=dict(country='ES',city='Toledo'))
        rows=[dict(event,id='foreign',venueAddress=dict(country='US',city='Toledo')),event]
        doc=page(url,'<script data-page="app">'+json.dumps(dict(props=dict(upcomingEvents=rows)))+'</script>')
        for _ in range(2):campus.mlh(self.c,doc)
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

    def test_team_only_official_link(self):
        url='https://directory.example.org/equipo/test'
        doc=page(url,'<a href="https://unrelated.org/">Patrocinador</a><a href="https://team.example.org/">Web oficial</a>')
        campus.profile(self.c,dict(team=self.org,url=url),doc)
        self.assertEqual(self.c.execute('SELECT url FROM organization_channels WHERE source_url=?',(url,)).fetchall()[0][0],'https://team.example.org/')
        self.assertEqual(self.c.execute('SELECT count(*) FROM organization_channels WHERE source_url=?',(url,)).fetchone()[0],1)
