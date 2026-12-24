"""Recortes de Sarao y de las convocatorias comprobadas el 24-12-2026."""
from datetime import datetime, timedelta, timezone
import json
from unittest import TestCase
from unittest.mock import patch

import agregadores
import db
import descubrir
import descubridores as d
import estilos
import release
import seguimiento
import student

ROOT = d.SITE+'/sitemap.xml'
BATCH = d.SITE+'/hackathons'
DETAIL = d.SITE+'/evento/2027-02-19-hackuc3m-27'
OFFICIAL = 'https://www.hackuc3m.com/'
SITEMAP = """<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
<url><loc>https://saraoia.com/evento/2026-11-14-datathon-fme-2026</loc><lastmod>2026-11-14</lastmod></url>
<url><loc>https://saraoia.com/evento/2027-02-19-innovation-brekkie</loc></url>
<url><loc>https://saraoia.com/evento/2027-02-19-hackuc3m-27</loc></url>
<url><loc>https://saraoia.com/en/evento/2027-02-19-hackuc3m-27</loc></url>
</urlset>"""
HINT = {'@type':'Event','url':DETAIL,'name':"HackUC3M'27",'startDate':'2027-02-19T17:00:00+01:00',
        'location':{'@type':'Place','address':{'addressLocality':'Madrid','addressCountry':'ES'}},
        'organizer':{'@type':'Organization','name':'AI Student Collective Madrid y UC3M'},
        'offers':{'@type':'Offer','url':OFFICIAL}}
PAGE = """<h1>HackUC3M<span>’27</span></h1>El hackathon de la UC3M.
<p>19–20 febrero 2027<br><span>EPS · Campus de Leganés</span></p>
Retos de la industria. Talento universitario.
300 builders Estudiantes que pasan dos días en el campus de Leganés, en equipos de 3 a 5.
¿Cuándo y dónde es? El 19 y 20 de febrero de 2027, en la Escuela Politécnica Superior de la
Universidad Carlos III de Madrid, Campus de Leganés."""


def ld(data):
    return '<script type="application/ld+json">'+json.dumps(data)+'</script>'


class Discovery(TestCase):
    def setUp(self):
        self.c = db.connect(':memory:')
        self.addCleanup(self.c.close)
        student.setup(self.c)
        self.clock = datetime(2026,12,24,tzinfo=timezone.utc)
        for obj,key,fn in [(student,'now',lambda:self.clock.isoformat()),
                           (descubrir,'today',lambda:self.clock.date()),
                           (seguimiento,'today',lambda:str(self.clock.date()))]:
            p = patch.object(obj,key,fn)
            p.start()
            self.addCleanup(p.stop)
        self.pages = {ROOT:SITEMAP,BATCH:ld({'itemListElement':[{'item':HINT}]}),OFFICIAL:PAGE}

    def crawl(self,hours=0):
        self.clock += timedelta(hours=hours)
        calls = []
        def read(url,*,allow):
            if not allow(url):raise ValueError('Destino restringido')
            calls.append(url)
            return self.pages[url],url
        with patch.object(estilos,'fetch',side_effect=read):
            self.stats = agregadores.refresh(self.c,dict(descubridores=[dict(adapter='sarao',url=ROOT)]))
        return calls

    def test_season_language_and_lastmod(self):
        self.assertEqual(list(d.sitemap(SITEMAP)),[(DETAIL,'')])
        self.clock = datetime(2026,10,1,tzinfo=timezone.utc)
        self.assertEqual(next(d.sitemap(SITEMAP)),(d.SITE+'/evento/2026-11-14-datathon-fme-2026','2026-11-14'))
        self.clock += timedelta(days=80)
        self.pages[BATCH] = ld([])
        self.pages[DETAIL] = ld(HINT)
        self.assertEqual(self.crawl(),[ROOT,BATCH,DETAIL,OFFICIAL])
        self.assertEqual(self.crawl(),[])
        self.assertEqual(self.crawl(24),[ROOT,BATCH,OFFICIAL])
        self.pages[ROOT] = SITEMAP.replace(DETAIL+'</loc>',DETAIL+'</loc><lastmod>2026-12-22</lastmod>')
        self.assertEqual(self.crawl(24),[ROOT,BATCH,DETAIL,OFFICIAL])
        self.assertEqual(self.stats['sarao_duplicate'],1)
        self.assertNotIn(DETAIL,self.crawl(24))

    def test_primary_evidence_and_withdrawal(self):
        self.assertEqual(self.crawl(),[ROOT,BATCH,OFFICIAL])
        event, = release.rows(self.c)['events']
        self.assertEqual((event['city'],event['start'],event['end']),('Leganés','2027-02-19','2027-02-20'))
        self.assertEqual({s['url'] for s in event['sources']},{OFFICIAL})
        self.assertEqual(self.c.execute("SELECT json_extract(payload,'$.nivel') FROM events").fetchone()[0],
                         'universitario')
        self.pages[ROOT] = '<urlset/>'
        self.pages[OFFICIAL] = PAGE+' Evento cancelado'
        self.assertEqual(self.crawl(24),[ROOT,OFFICIAL])
        self.assertEqual(release.rows(self.c)['events'],[])
        self.pages[OFFICIAL] = PAGE
        self.crawl(24)
        self.assertEqual(release.rows(self.c)['events'][0]['id'],event['id'])

    def test_no_audience_retry_and_expiry(self):
        self.pages[OFFICIAL] = PAGE.replace('Estudiantes que pasan','Profesionales que pasan')
        self.crawl()
        self.assertEqual(release.rows(self.c)['events'],[])
        self.assertEqual(self.crawl(11),[])
        self.assertEqual(self.crawl(1),[OFFICIAL])
        self.assertEqual(self.crawl(12),[ROOT,BATCH])
        self.assertEqual(self.crawl(12),[OFFICIAL])
        self.assertEqual(self.crawl(24*30),[ROOT,BATCH])
        self.assertFalse(self.c.execute('SELECT 1 FROM aggregate_pages WHERE url=?',(OFFICIAL,)).fetchone())

    def test_no_access_to_restricted_hops_even_after_redirect(self):
        for host in ('eventbrite.es','tickets.eventbrite.com','taikai.network','hackathonhub.eu',
                     'www.globalgamejam.org','hack.devpost.com','t.me','saraoia.com','forms.gle'):
            self.assertFalse(d.allowed('https://'+host+'/e/123'))
        restricted = dict(HINT,offers={'url':'https://globalgamejam.org/jam-sites/2027/gg27-gandia-game-jam'})
        self.pages[BATCH] = ld(restricted)
        self.assertEqual(self.crawl(),[ROOT,BATCH])
        self.pages[BATCH] = ld(dict(restricted,organizer=dict(HINT['organizer'],url=OFFICIAL)))
        self.assertEqual(self.crawl(24),[ROOT,BATCH,OFFICIAL])

    def test_foreign_and_conflicting_faq(self):
        self.pages[BATCH] = ld(dict(HINT,location={'address':{'addressLocality':'Madrid','addressCountry':'US'}}))
        self.assertEqual(self.crawl(),[ROOT,BATCH])
        self.pages[BATCH] = ld(HINT)
        self.pages[ROOT] = SITEMAP.replace(DETAIL+'</loc>',DETAIL+'</loc><lastmod>2026-12-25</lastmod>')
        self.pages[OFFICIAL] = PAGE+' El hackathon se celebrará el 2 de marzo de 2027.'
        self.crawl(24)
        self.assertEqual(release.rows(self.c)['events'],[])

    def test_luma_organization_and_nested_links(self):
        url = 'https://luma.com/gg7e7g5o'
        self.pages[BATCH] = ld(dict(HINT,offers={'url':url}))
        # El sitio de la comunidad se enlaza en su bloque Website, no en la sede.
        self.pages[url] = '<a aria-label="Website: techriders.es/" href="https://www.techriders.es/?utm_source=luma"></a>'
        self.pages['https://www.techriders.es/'] = 'Acercamos las últimas tendencias a estudiantes, profesionales y entusiastas.'
        self.assertEqual(self.crawl(),[ROOT,BATCH,url])
        self.assertEqual(self.crawl(),['https://www.techriders.es/'])
        self.assertEqual(release.rows(self.c)['events'],[])

    def test_signed_luma_event_not_site_or_calendar(self):
        url = 'https://luma.com/5ac4ppqw'
        name = 'AI Socratic Madrid x IE University - CGC'
        event = {'@type':'Event','name':name,'url':url,'startDate':'2027-01-14T17:30:00+01:00',
                 'endDate':'2027-01-14T20:00:00+01:00','location':HINT['location'],
                 'organizer':[{'@type':'Organization','name':'AI Socratic - Madrid','url':'https://luma.com/aimadrid'}],
                 'description':'Engineers, founders, researchers, policymakers and students are all welcome.'}
        self.pages[BATCH] = ld(dict(HINT,offers={'url':url}))
        heading = '<h1>'+name+'</h1>'
        self.pages[url] = heading+ld(dict(event,description='Engineers, founders, researchers.'))
        self.crawl()
        self.assertFalse(release.rows(self.c)['events'])
        self.pages[url] = heading+ld(event)
        self.crawl(12)
        item, = release.rows(self.c)['events']
        self.assertEqual((item['sourceUrl'],item['start']),(url,'2027-01-14'))

    def test_association_organizer_required_for_programme(self):
        site = 'https://asociacioniacus.es/'
        url = 'https://etsiidia.asociacioniacus.es/'
        org = {'@type':'Organization','@id':url+'#organizacion','name':'IACUS','url':site}
        event = {'@type':'Event','name':'ETSIIdIA 2027 — ETSII dIA · Evento IA Sevilla','url':url+'programa/',
                 'startDate':'2027-01-25T09:00:00+01:00','organizer':{'@id':org['@id']},
                 'location':{'@type':'Place','address':{'addressCountry':'ES','addressLocality':'Sevilla'}}}
        self.pages[BATCH] = ld(dict(HINT,offers={'url':url}))
        self.pages[url] = (ld({'@graph':[org,event]})+'<h1>ETSIIdIA (ETSII dIA) · Evento IA Sevilla</h1>'
                           '<article>Evento de Inteligencia Artificial en Sevilla organizado por la asociación estudiantil IACUS.'
                           ' Se celebra el 25 de enero de 2027 desde las 9:00</article><article>¿Dónde está la ETSII?</article>')
        self.crawl()
        self.assertFalse(release.rows(self.c)['events'])
        student.organization(self.c,(site,'IACUS',None),'IACUS','Club','IACUS',links=[site],ident='iacus')
        self.crawl(12)
        item, = release.rows(self.c)['events']
        self.assertEqual((item['organizationId'],item['eligibility']),('iacus','organizer'))

    def test_limited_batch(self):
        with patch.object(d,'LIMIT',1):
            self.pages[BATCH] = ld([])
            self.pages[DETAIL] = ld(HINT)
            self.assertEqual(self.crawl(),[ROOT,BATCH,DETAIL])
            self.assertEqual(self.crawl(),[OFFICIAL])
            self.assertEqual(self.crawl(),[])

    def test_denial_is_not_a_transient_failure(self):
        def read(url,*,allow):
            if url==OFFICIAL:raise ValueError('HTTP 403')
            return self.pages[url],url
        with patch.object(estilos,'fetch',side_effect=read):
            report = agregadores.refresh(self.c,dict(descubridores=[dict(adapter='sarao',url=ROOT)]))
        self.assertEqual(report['sarao_restricted'],1)
        self.assertEqual(self.crawl(24),[ROOT,BATCH])
        self.assertFalse(release.rows(self.c)['events'])
